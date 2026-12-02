"""Turns downloaded files into checked, tagged shots, in memory-safe stages.

Stage 1  cut       (no AI)        split each file into shot candidates; save sample frames as JPGs
Stage 2  clip      (CLIP only)    subject / POV check, tags, frame embedding
Stage 3  ocr       (EasyOCR only) text / watermark check -> skipped, never cleaned
Stage 4  detect    (Mask R-CNN only) subject box, head track, mask, mouth score;
                                  POV shots are rejected if any subject (e.g. a dog) is in them
Stage 5  appear    (CLIP only)    appearance embedding of the subject crops
Stage 6  finalize  (no AI)        per-source cap, shot file, proxy, thumbnail, <shot_id>.json

Only one model is in memory at a time, one shot is processed at a time, and every
result is written to the candidate's cand.json straight away. A stage skips
candidates that already have its result, so a crashed run resumes where it stopped.
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path

import cv2
import numpy as np

from . import media, memsafe, vision
from .config import PROXIES, Settings, load_env, read_json, write_json
from .gemini import Gemini, GeminiError, GeminiQuota
from .quality import shot_quality
from .records import load_rejects, load_source, save_source, source_dir

STAGES = ["clip", "ocr", "detect", "appear", "gemini"]
CAND_LIMIT = {"subject": 12, "pov": 6}  # candidates checked per source (2x the keep cap)
KEEP_CAP_POV = 2
PHOTO_EXT = (".jpg", ".jpeg", ".png", ".webp")
OCR_POINTS = (0.12, 0.31, 0.5, 0.69, 0.88)  # where in each shot the text check looks


def _sample_times(a: float, b: float, per_sec: float, cap: int) -> list[float]:
    n = max(2, min(cap, int((b - a) * per_sec)))
    return list(np.linspace(a + 0.05, b - 0.05, n))


def _pending_dir(source_id: str) -> Path:
    return source_dir(source_id) / "pending"


def _load_frames(cdir: Path, prefix: str) -> list[np.ndarray]:
    out = []
    for p in sorted(cdir.glob(f"{prefix}*.jpg")):
        im = cv2.imread(str(p))
        if im is not None:
            out.append(cv2.cvtColor(im, cv2.COLOR_BGR2RGB))
    return out


def _save_rgb(rgb: np.ndarray, path: Path) -> None:
    cv2.imwrite(str(path), cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])


def _reject(cand: dict, cdir: Path, reason: str, log) -> None:
    cand["status"] = "rejected"
    cand["reason"] = reason
    write_json(cdir / "cand.json", cand)
    log(f"    {cand['shot_id']}: rejected ({reason})")


# ---------------------------------------------------------------- stage 1: cut
def mark_for_processing(rec: dict, files: list[tuple[str, float, int]], kind: str, pov_key: str | None) -> None:
    """Remember what this source needs, so a resumed run knows how to process it."""
    rec["process"] = {"kind": kind, "pov_key": pov_key, "files": [[str(f), o, i] for f, o, i in files]}
    rec["cut_ok"] = False
    rec["processed_ok"] = False
    save_source(rec)


def cut_source(rec: dict, s: Settings, log, only: set[str] | None = None) -> None:
    """Split files into candidates; save 2/s sample frames (512 px) and 3 OCR frames (720 px).
    only: cut just these shot ids (a targeted recheck); the other shots keep their earlier result."""
    if rec.get("cut_ok"):
        return
    pd = _pending_dir(rec["source_id"])
    shutil.rmtree(pd, ignore_errors=True)
    kind = rec["process"]["kind"]
    limit = CAND_LIMIT[kind]
    n = 0
    for fpath, offset, start_index in rec["process"]["files"]:
        path = Path(fpath)
        if not path.exists():
            log(f"    {rec['source_id']}: file missing ({path.name}), skipped")
            continue
        if path.suffix.lower() in PHOTO_EXT:
            if only is not None and f"{rec['source_id']}_{start_index:02d}" not in only:
                n += 1
                continue
            _cut_photo(rec, path, pd, n, start_index, kind, log)
            n += 1
            continue
        info = media.probe(path)
        spans = media.split_shots(path, min_len=s.min_shot_seconds, max_len=s.max_segment_seconds)
        for k, (a, b) in enumerate(spans):
            if n >= limit:
                break
            memsafe.wait_for_memory(log)
            shot_id = f"{rec['source_id']}_{start_index + k:02d}"
            if only is not None and shot_id not in only:
                n += 1
                continue
            cdir = pd / shot_id
            cdir.mkdir(parents=True, exist_ok=True)
            times = _sample_times(a, b, 2, 10)
            frames = media.grab_frames(path, times, 512)
            # OCR frames spread evenly through the shot (not just its ends, where captions fade in and out)
            ocr = media.grab_frames(path, [a + f * (b - a) for f in OCR_POINTS], 720)
            for i, f in enumerate(frames):
                _save_rgb(f, cdir / f"f{i:02d}.jpg")
            for i, f in enumerate(ocr):
                _save_rgb(f, cdir / f"o{i}.jpg")
            cand = {"shot_id": shot_id, "source_id": rec["source_id"], "kind": kind,
                    "pov_key": rec["process"]["pov_key"], "file": str(path), "a": a, "b": b, "offset": offset,
                    "times": [float(t) for t in times], "info": info, "order": n, "status": "pending",
                    "breed": rec.get("breed"), "media": "video"}
            write_json(cdir / "cand.json", cand)
            n += 1
            if len(frames) < 2:
                _reject(cand, cdir, "could not read frames", log)
    rec["cut_ok"] = True
    save_source(rec)


def _cut_photo(rec: dict, path: Path, pd: Path, n: int, start_index: int, kind: str, log) -> None:
    """A photo is one candidate: the same checks as a shot, on one frame."""
    shot_id = f"{rec['source_id']}_{start_index:02d}"
    cdir = pd / shot_id
    cdir.mkdir(parents=True, exist_ok=True)
    bgr = cv2.imread(str(path))
    cand = {"shot_id": shot_id, "source_id": rec["source_id"], "kind": kind, "pov_key": rec["process"]["pov_key"],
            "file": str(path), "a": 0.0, "b": 0.0, "offset": 0.0, "times": [0.0], "order": n, "status": "pending",
            "breed": rec.get("breed"), "media": "photo", "info": {}}
    if bgr is None:
        write_json(cdir / "cand.json", cand)
        _reject(cand, cdir, "could not read the photo", log)
        return
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    h, w = rgb.shape[:2]
    cand["info"] = {"width": w, "height": h, "fps": None, "duration": 0.0}
    _save_rgb(_resize_w(rgb, 512), cdir / "f00.jpg")
    _save_rgb(_resize_w(rgb, 720), cdir / "o0.jpg")
    write_json(cdir / "cand.json", cand)


def _resize_w(rgb: np.ndarray, width: int) -> np.ndarray:
    h, w = rgb.shape[:2]
    if w <= width:
        return rgb
    return cv2.resize(rgb, (width, int(round(h * width / w))), interpolation=cv2.INTER_AREA)


# ---------------------------------------------------------------- stages 2-5
def _stage_clip(cand: dict, cdir: Path, pack: dict, log) -> None:
    frames = _load_frames(cdir, "f")
    emb = vision.image_embeddings(frames)
    cand["frame_embedding"] = np.round(vision.mean_embedding(emb), 4).tolist()
    cand["brightness"] = media.brightness(frames)
    sub = pack["subject"]
    if cand["kind"] == "subject":
        subj = vision.subject_score(emb, sub["presentPrompts"], sub["rejectPrompts"])
        cand["subject_score"] = round(subj, 3)
        if subj < 0.5:
            return _reject(cand, cdir, f"CLIP: not a real {sub['word']} shot, score {subj:.2f}", log)
        if sub.get("safetyRejectPrompts"):
            why = _safety_check(cand, emb, sub)
            if why:
                # CLIP cannot tell play, training or a leash walk from an attack (it flagged 25 harmless
                # Cane Corso shots). When Gemini checks this shot it makes the welfare call with the
                # precise rule; CLIP rejects on its own only when no Gemini check will run.
                if _gemini_will_check(cand, pack, log):
                    cand["safety"]["flag_only"] = True
                else:
                    return _reject(cand, cdir, why, log)
        if cand.get("breed"):
            why = _breed_check(cand, emb, pack)
            if why:
                # CLIP mixes up some breeds on clean stock footage (Pexels' "great dane in lush outdoor farm
                # setting" scored as a Presa Canario). When a stock site's own title names the breed, Gemini
                # makes the breed call instead; a shot Gemini doesn't confirm is still rejected (2026-12-02).
                if _stock_title_names_breed(cand, pack) and _gemini_will_check(cand, pack, log):
                    cand["breed_check"]["flag_only"] = True
                else:
                    return _reject(cand, cdir, why, log)
        tags = vision.tag_scores(emb, {t: v["prompts"] for t, v in pack["tags"].items()})
        cand["tags"] = tags
        cand["top_tags"] = sorted(tags, key=tags.get, reverse=True)[:3]
    else:
        pov_key = cand["pov_key"]
        povs = {k: v for k, v in pack["pov"].items() if not k.startswith("_")}
        classes = {key: vision.class_embedding(v["prompts"]) for key, v in povs.items()}
        decoys = {f"other:{r}": vision.class_embedding([r]) for r in pack.get("povRejectPrompts", [])}
        probs = vision.softmax_scores(emb, {**classes, **decoys}).mean(axis=0)
        allp = {key: float(p) for key, p in zip(list(classes) + list(decoys), probs)}
        cand["pov_scores"] = {key: round(allp[key], 4) for key in classes}
        subj = cand["pov_scores"].get(pov_key, 0.0)
        cand["subject_score"] = round(subj, 3)
        best = max(allp, key=allp.get)
        if best != pov_key or subj < 0.35:
            return _reject(cand, cdir, f"does not clearly show '{pov_key}': best match "
                                       f"'{best.replace('other:', '')}' {allp[best]:.2f}, wanted {subj:.2f}", log)
        want = povs[pov_key]
        if want.get("against"):
            vs = vision.softmax_scores(emb, {"want": vision.class_embedding(want["prompts"]),
                                             "against": vision.class_embedding(want["against"])})[:, 0].mean()
            if vs < 0.5:
                return _reject(cand, cdir, f"looks like '{want['against'][0]}', not '{want['prompts'][0]}'", log)
    cand["clip"] = True
    write_json(cdir / "cand.json", cand)


def _safety_check(cand: dict, emb, sub: dict) -> str | None:
    """Animal welfare: no aggressive, fighting, caged or injured animals (prompts come from the pack)."""
    classes = {"ok": vision.class_embedding(sub.get("safetyOkPrompts") or sub["presentPrompts"]),
               **{r: vision.class_embedding([r]) for r in sub["safetyRejectPrompts"]}}
    probs = vision.softmax_scores(emb, classes).mean(axis=0)
    worst, score = max(zip(list(classes)[1:], probs[1:]), key=lambda t: t[1])
    cand["safety"] = {"worst": worst, "score": round(float(score), 3)}
    if score >= sub.get("safetyMaxScore", 0.5):
        return f"safety: looks like {worst.replace('a photo of ', '')} ({score:.2f})"
    return None


def _breed_check(cand: dict, emb, pack: dict) -> str | None:
    """many_dogs mode: the shot must show the breed it was searched for, never a look-alike."""
    breeds = pack.get("breeds", {})
    key = cand["breed"]
    if key not in breeds:
        return f"breed '{key}' is not in the pack's breed list"
    bc = pack.get("breedCheck", {})
    others = {k: v["prompts"] for k, v in breeds.items() if k != key}
    # geminiOnlyContrast: near-identical look-alikes CLIP can't separate (husky / malamute). CLIP skips them; the
    # Gemini second check still names them as the alternatives it must rule out.
    skip = set(breeds[key].get("excludeContrast", [])) | set(breeds[key].get("geminiOnlyContrast", []))
    others.update({c: [c] for c in bc.get("contrast", []) if c not in skip})
    r = vision.breed_check(emb, breeds[key]["prompts"], others)
    cand["breed_check"] = r
    if not r["top"] or r["score"] < bc.get("minScore", 0.45):
        other = r["best_other"].replace("a photo of ", "")
        return (f"breed check: not clearly a {breeds[key]['name']} ({r['score']:.2f}); "
                f"looks more like {other} ({r['best_other_score']:.2f})")
    return None


def _stage_ocr(cand: dict, cdir: Path, pack: dict, log) -> None:
    text = vision.find_text(_load_frames(cdir, "o"))
    if text:
        return _reject(cand, cdir, f"text or watermark on screen: {', '.join(text[:3])}", log)
    cand["ocr"] = True
    write_json(cdir / "cand.json", cand)


def _stage_detect(cand: dict, cdir: Path, pack: dict, log) -> None:
    sub = pack["subject"]
    frames = _load_frames(cdir, "f")
    if cand["kind"] == "pov":
        # A POV cutaway is what the dog sees: no dog may be in it (it would read as a second character).
        idx = list(range(0, len(frames), max(1, len(frames) // 4)))[:4]
        dets = vision.detect_subject([frames[i] for i in idx], sub["detectorClass"], min_score=0.5)
        hits = [d["score"] for d in dets if d]
        if hits:
            return _reject(cand, cdir, f"a {sub['word']} is in the shot (detector {max(hits):.2f}); "
                                       "POV cutaways must not show one", log)
        cand["detect"] = True
        write_json(cdir / "cand.json", cand)
        return
    if cand.get("media") == "photo":
        return _detect_photo(cand, cdir, frames, sub, log)
    a, b = cand["a"], cand["b"]
    times = cand["times"]
    det_idx = list(range(0, len(frames), max(1, len(frames) // 6)))[:6]
    dets = vision.detect_subject([frames[i] for i in det_idx], sub["detectorClass"])
    hit = sum(d is not None for d in dets)
    if hit < max(1, int(0.5 * len(dets))):
        return _reject(cand, cdir, f"detector found the {sub['word']} in only {hit}/{len(dets)} frames", log)
    det_times = [times[i] - a for i in det_idx]
    track = vision.smooth_track(det_times, dets, b - a)
    cand["track"] = {"fps": vision.TRACK_FPS, "format": "head_x,head_y,box_x1,box_y1,box_x2,box_y2 (0..1)",
                     "head_point_source": "estimated from mask", "frames": track}
    info = cand["info"]
    mid = min(range(len(dets)), key=lambda j: (dets[j] is None, abs(det_idx[j] - len(frames) // 2)))
    m = dets[mid]["mask"].astype(np.uint8) * 255
    out_w = min(info["width"], 1920)
    out_h = int(round(info["height"] * out_w / info["width"]))
    cv2.imwrite(str(cdir / "mask.png"), cv2.resize(m, (out_w, out_h), interpolation=cv2.INTER_LINEAR))
    cand["mask_time"] = round(det_times[mid], 3)
    k = 0
    for j, d in enumerate(dets):
        if not d:
            continue
        f = frames[det_idx[j]]
        H, W = f.shape[:2]
        x1, y1, x2, y2 = d["box"]
        px, py = 0.08 * (x2 - x1), 0.08 * (y2 - y1)
        c = f[int(max(0, y1 - py) * H):int(min(1, y2 + py) * H), int(max(0, x1 - px) * W):int(min(1, x2 + px) * W)]
        if c.size:
            _save_rgb(c, cdir / f"crop{k}.jpg")
            k += 1
    gray = media.grab_gray_sequence(Path(cand["file"]), a, b, 10, 320)
    cand["mouth"] = vision.mouth_movement(gray, track, 10)
    del gray
    cand["detect"] = True
    write_json(cdir / "cand.json", cand)


def _detect_photo(cand: dict, cdir: Path, frames: list, sub: dict, log) -> None:
    det = vision.detect_subject(frames[:1], sub["detectorClass"])[0] if frames else None
    if det is None:
        return _reject(cand, cdir, f"detector found no {sub['word']} in the photo", log)
    cand["track"] = {"fps": vision.TRACK_FPS, "format": "head_x,head_y,box_x1,box_y1,box_x2,box_y2 (0..1)",
                     "head_point_source": "estimated from mask",
                     "frames": [[round(float(v), 4) for v in det["head"] + det["box"]]]}
    info = cand["info"]
    out_w = min(info["width"], 1920)
    out_h = int(round(info["height"] * out_w / info["width"]))
    m = det["mask"].astype(np.uint8) * 255
    cv2.imwrite(str(cdir / "mask.png"), cv2.resize(m, (out_w, out_h), interpolation=cv2.INTER_LINEAR))
    cand["mask_time"] = 0.0
    f = frames[0]
    H, W = f.shape[:2]
    x1, y1, x2, y2 = det["box"]
    c = f[int(y1 * H):int(y2 * H), int(x1 * W):int(x2 * W)]
    if c.size:
        _save_rgb(c, cdir / "crop0.jpg")
    cand["mouth"] = {"score": 0.0, "events": []}
    cand["detect"] = True
    write_json(cdir / "cand.json", cand)


def _stage_appear(cand: dict, cdir: Path, pack: dict, log) -> None:
    if cand["kind"] == "subject":
        crops = _load_frames(cdir, "crop")
        cand["appearance_embedding"] = np.round(vision.mean_embedding(vision.image_embeddings(crops)), 4).tolist()
    cand["appear"] = True
    write_json(cdir / "cand.json", cand)


_GEMINI: dict[str, Gemini] = {}


STOCK_LANES = ("pexels", "pixabay", "coverr")


def _squash(t: str) -> str:
    return re.sub(r"[^a-z]", "", (t or "").lower())


def _stock_title_names_breed(cand: dict, pack: dict) -> bool:
    """A stock clip whose own title or tags name the breed (breed name or its stock search words, without
    'dog'/'puppy'), e.g. 'great dane in lush outdoor farm setting' or Pixabay tags 'dog, pitbull, pet'."""
    rec = load_source(cand["source_id"]) or {}
    if rec.get("lane") not in STOCK_LANES:
        return False
    breed = pack["breeds"].get(cand["breed"]) or {}
    words = [breed.get("name", "")] + list(breed.get("stockQueries") or [])
    names = {_squash(re.sub(r"\b(dogs?|puppy|puppies|running)\b", "", w.lower())) for w in words}
    names = {n for n in names if len(n) >= 4}
    title = _squash(f"{rec.get('title', '')} {rec.get('description') or ''}")
    return any(n in title for n in names)


def _gemini_will_check(cand: dict, pack: dict, log) -> bool:
    return bool(cand.get("breed")) and cand["kind"] == "subject" and _gemini_client(pack, log) is not None


def _gemini_client(pack: dict, log) -> Gemini | None:
    """The Gemini checker, or None when there is no key or the pack switches it off."""
    cfg = (pack.get("breedCheck") or {}).get("gemini") or {}
    key = load_env().get("GEMINI_API_KEY")
    if not key or not cfg.get("enabled", False):
        return None
    models = cfg.get("models") or ["gemini-3.8-flash", "gemini-3.5-flash-lite"]
    name = "|".join(models)
    if name not in _GEMINI:
        _GEMINI[name] = Gemini(key, models, cfg.get("requestsPerMinute", 8), cfg.get("dailyCap", 200), log)
    return _GEMINI[name]


def _stage_gemini(cand: dict, cdir: Path, pack: dict, log) -> None:
    """Second check for breed searches: breed, welfare, on-screen text, real footage, and better tags."""
    g = _gemini_client(pack, log) if cand.get("breed") and cand["kind"] == "subject" else None
    if g is None:
        cand["gemini"] = True
        cand["gemini_check"] = {"skipped": "no breed search, no GEMINI_API_KEY, or switched off in the pack"}
        write_json(cdir / "cand.json", cand)
        return
    frames = _load_frames(cdir, "f")
    # start, middle and end, so aggression late in a shot is seen too
    pick = frames if len(frames) <= 3 else [frames[0], frames[len(frames) // 2], frames[-1]]
    breeds = pack["breeds"]
    key = cand["breed"]
    others = [v["name"] for k, v in breeds.items() if k != key] + [
        c.replace("a photo of an ", "").replace("a photo of a ", "") for c in pack["breedCheck"].get("contrast", [])
        if c not in breeds[key].get("excludeContrast", [])]
    tags = {t: v["prompts"][0] for t, v in pack["tags"].items()}
    ans = g.check(pick, breeds[key]["name"], others, tags)  # GeminiQuota / GeminiError go to the driver
    cand["gemini_check"] = ans
    min_conf = pack["breedCheck"]["gemini"].get("minConfidence", 0.6)
    if not ans.get("real_footage"):
        return _reject(cand, cdir, "gemini: not real footage (drawing, render or AI image)", log)
    if ans.get("aggression_or_injury"):
        return _reject(cand, cdir, f"gemini safety: {ans.get('welfare_notes') or 'aggression, injury or distress'}", log)
    if ans.get("on_screen_text"):
        return _reject(cand, cdir, "gemini: text or watermark on screen", log)
    conf = float(ans.get("breed_confidence") or 0)
    if not ans.get("is_breed") or conf < min_conf:
        return _reject(cand, cdir, f"gemini breed check: looks like {ans.get('breed_seen')} ({conf:.2f}), "
                                   f"not clearly a {breeds[key]['name']}", log)
    if ans.get("tags"):
        for t in ans["tags"]:
            cand["tags"][t] = max(cand["tags"].get(t, 0.0), 0.6)
        cand["top_tags"] = sorted(ans["tags"], key=lambda t: -cand["tags"].get(t, 0.0))[:3]
    cand["gemini"] = True
    write_json(cdir / "cand.json", cand)


_FUNCS = {"clip": _stage_clip, "ocr": _stage_ocr, "detect": _stage_detect, "appear": _stage_appear,
          "gemini": _stage_gemini}
_LABEL = {"clip": "CLIP checks (subject, tags, POV)", "ocr": "EasyOCR text/watermark check",
          "detect": "Mask R-CNN detection, head track, masks", "appear": "CLIP appearance (which dog)",
          "gemini": "Gemini second check (breed, safety, text, tags)"}


def _cands(source_ids: list[str]) -> list[tuple[dict, Path]]:
    out = []
    for sid in source_ids:
        pd = _pending_dir(sid)
        for cdir in sorted(pd.glob("*")) if pd.exists() else []:
            c = read_json(cdir / "cand.json")
            if c:
                out.append((c, cdir))
    return out


# ---------------------------------------------------------------- stage 6: finalize
def _finalize_source(rec: dict, s: Settings, log) -> list[dict]:
    sid = rec["source_id"]
    shots_dir = source_dir(sid) / "shots"
    shots_dir.mkdir(parents=True, exist_ok=True)
    cap = s.max_segments_per_source if rec["process"]["kind"] == "subject" else KEEP_CAP_POV
    passed = sorted([c for c, _ in _cands([sid]) if c["status"] == "pending" and all(c.get(st) for st in STAGES)],
                    key=lambda c: c["order"])
    kept = []
    rejected = load_rejects()
    # Shots kept earlier stay (a targeted recheck only adds shots); they count toward the cap.
    redo = {c["shot_id"] for c, _ in _cands([sid])}
    earlier = [x for x in rec.get("shots") or [] if x not in redo and (shots_dir / f"{x}.json").exists()]
    cap = max(0, cap - len(earlier))
    for cand in passed:
        if cand["shot_id"] in rejected:
            log(f"    {cand['shot_id']}: rejected (rejected by hand: {rejected[cand['shot_id']]})")
            continue
        if len(kept) >= cap:
            log(f"    {cand['shot_id']}: not kept (cap of {cap} shots per source reached)")
            continue
        memsafe.wait_for_memory(log)
        cdir = _pending_dir(sid) / cand["shot_id"]
        shot_id, a, b, info = cand["shot_id"], cand["a"], cand["b"], cand["info"]
        src = Path(cand["file"])
        if cand.get("media") == "photo":
            kept.append(_finalize_photo(cand, cdir, shots_dir, rec, log))
            continue
        meta = {"shot_id": shot_id, "source_id": sid, "kind": cand["kind"],
                "start": round(cand["offset"] + a, 3), "end": round(cand["offset"] + b, 3), "duration": round(b - a, 3),
                "width": info["width"], "height": info["height"], "fps": info["fps"],
                "orientation": "vertical" if info["height"] > info["width"] * 1.1 else
                               ("square" if info["height"] > info["width"] * 0.9 else "horizontal"),
                "brightness": cand["brightness"], "tag_hint": rec.get("tag_hint"),
                "subject_score": cand["subject_score"]}
        if cand["kind"] == "subject":
            meta.update(tags=cand["tags"], top_tags=cand["top_tags"], track=cand["track"],
                        mouth=cand["mouth"], appearance_embedding=cand["appearance_embedding"])
            shutil.copy(cdir / "mask.png", shots_dir / f"{shot_id}_mask.png")
            meta["mask"] = {"file": f"{shot_id}_mask.png", "time": cand["mask_time"]}
        else:
            meta.update(pov_key=cand["pov_key"], pov_scores=cand["pov_scores"])
        meta["frame_embedding"] = cand["frame_embedding"]
        meta.update(media="video", breed=cand.get("breed"), breed_check=cand.get("breed_check"),
                    gemini_check=cand.get("gemini_check"))
        clip_path = shots_dir / f"{shot_id}.mp4"
        media.cut_shot(src, a, b, clip_path)
        proxy_path = PROXIES / f"{shot_id}.mp4"
        media.make_proxy(clip_path, proxy_path)
        frames = sorted(cdir.glob("f*.jpg"))
        thumb = shots_dir / f"{shot_id}.jpg"
        im = cv2.imread(str(frames[len(frames) // 2]))
        media.save_jpg(cv2.cvtColor(im, cv2.COLOR_BGR2RGB), thumb)
        meta["files"] = {"clip": clip_path.name, "thumb": thumb.name,
                         "proxy": str(proxy_path.relative_to(PROXIES.parents[1]))}
        meta["quality"] = shot_quality(clip_path, meta["duration"])
        write_json(shots_dir / f"{shot_id}.json", meta)
        kept.append(meta)
        log(f"    {shot_id}: kept ({b - a:.1f}s, {', '.join(meta.get('top_tags', [])) or cand['pov_key']})")
    rec["shots"] = earlier + [m["shot_id"] for m in kept]
    rec["processed_ok"] = True
    save_source(rec)
    shutil.rmtree(_pending_dir(sid), ignore_errors=True)
    return kept


def _finalize_photo(cand: dict, cdir: Path, shots_dir: Path, rec: dict, log) -> dict:
    shot_id = cand["shot_id"]
    rgb = cv2.cvtColor(cv2.imread(cand["file"]), cv2.COLOR_BGR2RGB)
    img = _resize_w(rgb, 1920)
    _save_rgb(img, shots_dir / f"{shot_id}.jpg")
    proxy = PROXIES / f"{shot_id}.jpg"
    proxy.parent.mkdir(parents=True, exist_ok=True)
    _save_rgb(_resize_w(rgb, 960), proxy)
    shutil.copy(cdir / "mask.png", shots_dir / f"{shot_id}_mask.png")
    h, w = img.shape[:2]
    meta = {"shot_id": shot_id, "source_id": rec["source_id"], "kind": cand["kind"], "media": "photo",
            "start": 0.0, "end": 0.0, "duration": 0.0, "width": w, "height": h, "fps": None,
            "orientation": "vertical" if h > w * 1.1 else ("square" if h > w * 0.9 else "horizontal"),
            "brightness": cand["brightness"], "tag_hint": rec.get("tag_hint"), "subject_score": cand["subject_score"],
            "tags": cand["tags"], "top_tags": cand["top_tags"], "track": cand["track"], "mouth": cand["mouth"],
            "appearance_embedding": cand["appearance_embedding"], "frame_embedding": cand["frame_embedding"],
            "mask": {"file": f"{shot_id}_mask.png", "time": 0.0},
            "breed": cand.get("breed"), "breed_check": cand.get("breed_check"),
            "gemini_check": cand.get("gemini_check"),
            "files": {"image": f"{shot_id}.jpg", "thumb": f"{shot_id}.jpg",
                      "proxy": str(proxy.relative_to(PROXIES.parents[1]))}}
    meta["quality"] = shot_quality(shots_dir / f"{shot_id}.jpg", None, is_photo=True)
    write_json(shots_dir / f"{shot_id}.json", meta)
    log(f"    {shot_id}: kept (photo, {', '.join(meta['top_tags'])})")
    return meta


# ---------------------------------------------------------------- driver
def process_pending(source_ids: list[str], pack: dict, s: Settings, log) -> None:
    """Runs every stage over every not-yet-processed source in source_ids. Safe to call again after a crash."""
    todo = []
    for sid in dict.fromkeys(source_ids):
        rec = load_source(sid)
        if rec and not rec.get("removed") and rec.get("process") and not rec.get("processed_ok"):
            todo.append(rec)
    if not todo:
        return
    log(f"== Processing {len(todo)} sources in stages (one model at a time, {memsafe.THREADS} threads)")
    log("  stage: cutting shots and saving sample frames")
    for rec in todo:
        try:
            cut_source(rec, s, log)
        except Exception as e:
            log(f"    {rec['source_id']}: could not cut ({e}); will retry next run")
    ids = [r["source_id"] for r in todo]
    for st in STAGES:
        work = [(c, d) for c, d in _cands(ids) if c["status"] == "pending" and not c.get(st)]
        if not work:
            continue
        log(f"  stage: {_LABEL[st]} on {len(work)} shots")
        for cand, cdir in work:
            memsafe.wait_for_memory(log, memsafe.IN_STAGE_MIN_FREE_GB)
            try:
                _FUNCS[st](cand, cdir, pack, log)
            except GeminiQuota as e:
                log(f"  !! Gemini paused: {e}. The shots still waiting are checked on the next run.")
                break
            except GeminiError as e:
                log(f"    {cand['shot_id']}: Gemini check failed ({e}); kept waiting for the next run")
            except Exception as e:
                _reject(cand, cdir, f"processing error in {st}: {str(e)[:120]}", log)
        vision.unload_all()
    log("  stage: writing kept shots, files and proxies")
    for rec in todo:
        rec = load_source(rec["source_id"])
        if not rec.get("cut_ok"):
            continue
        waiting = [c for c, _ in _cands([rec["source_id"]]) if c["status"] == "pending" and not all(c.get(st) for st in STAGES)]
        if waiting:
            log(f"    {rec['source_id']}: {len(waiting)} shot(s) still waiting for a check; finished on the next run")
            continue
        _finalize_source(rec, s, log)
