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

import shutil
from pathlib import Path

import cv2
import numpy as np

from . import media, memsafe, vision
from .config import PROXIES, Settings, read_json, write_json
from .records import load_rejects, load_source, save_source, source_dir

STAGES = ["clip", "ocr", "detect", "appear"]
CAND_LIMIT = {"subject": 12, "pov": 6}  # candidates checked per source (2x the keep cap)
KEEP_CAP_POV = 2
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


def cut_source(rec: dict, s: Settings, log) -> None:
    """Split files into candidates; save 2/s sample frames (512 px) and 3 OCR frames (720 px)."""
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
        info = media.probe(path)
        spans = media.split_shots(path, min_len=s.min_shot_seconds, max_len=s.max_segment_seconds)
        for k, (a, b) in enumerate(spans):
            if n >= limit:
                break
            memsafe.wait_for_memory(log)
            shot_id = f"{rec['source_id']}_{start_index + k:02d}"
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
                    "times": [float(t) for t in times], "info": info, "order": n, "status": "pending"}
            write_json(cdir / "cand.json", cand)
            n += 1
            if len(frames) < 2:
                _reject(cand, cdir, "could not read frames", log)
    rec["cut_ok"] = True
    save_source(rec)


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


def _stage_appear(cand: dict, cdir: Path, pack: dict, log) -> None:
    if cand["kind"] == "subject":
        crops = _load_frames(cdir, "crop")
        cand["appearance_embedding"] = np.round(vision.mean_embedding(vision.image_embeddings(crops)), 4).tolist()
    cand["appear"] = True
    write_json(cdir / "cand.json", cand)


_FUNCS = {"clip": _stage_clip, "ocr": _stage_ocr, "detect": _stage_detect, "appear": _stage_appear}
_LABEL = {"clip": "CLIP checks (subject, tags, POV)", "ocr": "EasyOCR text/watermark check",
          "detect": "Mask R-CNN detection, head track, masks", "appear": "CLIP appearance (which dog)"}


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
        write_json(shots_dir / f"{shot_id}.json", meta)
        kept.append(meta)
        log(f"    {shot_id}: kept ({b - a:.1f}s, {', '.join(meta.get('top_tags', [])) or cand['pov_key']})")
    rec["shots"] = [m["shot_id"] for m in kept]
    rec["processed_ok"] = True
    save_source(rec)
    shutil.rmtree(_pending_dir(sid), ignore_errors=True)
    return kept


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
            except Exception as e:
                _reject(cand, cdir, f"processing error in {st}: {str(e)[:120]}", log)
        vision.unload_all()
    log("  stage: writing kept shots, files and proxies")
    for rec in todo:
        rec = load_source(rec["source_id"])
        if rec.get("cut_ok"):
            _finalize_source(rec, s, log)
