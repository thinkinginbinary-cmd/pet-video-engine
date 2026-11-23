"""Turns a downloaded file into checked, tagged shots with metadata JSON.

Per shot: CLIP subject check -> EasyOCR text/watermark check -> Mask R-CNN box,
head track and mask -> mouth score -> appearance embedding -> shot file, proxy,
thumbnail and <shot_id>.json. Rejected shots are logged with the reason and
no files are kept for them. Watermarked shots are skipped, never cleaned.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from . import media, vision
from .config import PROXIES, Settings, write_json
from .records import source_dir


def _sample_times(a: float, b: float, per_sec: float, cap: int) -> list[float]:
    n = max(2, min(cap, int((b - a) * per_sec)))
    return list(np.linspace(a + 0.05, b - 0.05, n))


def process_file(rec: dict, path: Path, pack: dict, s: Settings, log, *, kind: str = "subject",
                 pov_key: str | None = None, start_index: int = 0, offset: float = 0.0) -> list[dict]:
    """kind='subject' for main footage (dog clips), 'pov' for stock cutaways."""
    sub = pack["subject"]
    tags = {t: v["prompts"] for t, v in pack["tags"].items()}
    info = media.probe(path)
    spans = media.split_shots(path, min_len=s.min_shot_seconds, max_len=s.max_segment_seconds)
    shots_dir = source_dir(rec["source_id"]) / "shots"
    kept: list[dict] = []
    for k, (a, b) in enumerate(spans):
        cap = s.max_segments_per_source if kind == "subject" else 2
        if len(kept) >= cap:
            log(f"    cap reached: {cap} shots per source")
            break
        shot_id = f"{rec['source_id']}_{start_index + k:02d}"
        times = _sample_times(a, b, 2, 10)
        frames = media.grab_frames(path, times, 512)
        if len(frames) < 2:
            log(f"    {shot_id}: rejected (could not read frames)")
            continue
        emb = vision.image_embeddings(frames)

        if kind == "subject":
            subj = vision.subject_score(emb, sub["presentPrompts"], sub["rejectPrompts"])
            if subj < 0.5:
                log(f"    {shot_id}: rejected (CLIP: not a real {sub['word']} shot, score {subj:.2f})")
                continue
        else:
            povs = {k: v for k, v in pack["pov"].items() if not k.startswith("_")}
            classes = {key: vision.class_embedding(v["prompts"]) for key, v in povs.items()}
            decoys = {f"other:{r}": vision.class_embedding([r]) for r in pack.get("povRejectPrompts", [])}
            probs = vision.softmax_scores(emb, {**classes, **decoys}).mean(axis=0)
            allp = {key: float(p) for key, p in zip(list(classes) + list(decoys), probs)}
            pov_scores = {key: round(allp[key], 4) for key in classes}
            subj = pov_scores.get(pov_key, 0.0)
            best = max(allp, key=allp.get)
            if best != pov_key or subj < 0.35:
                log(f"    {shot_id}: rejected (does not clearly show '{pov_key}': best match '{best.replace('other:', '')}' "
                    f"{allp[best]:.2f}, wanted {subj:.2f})")
                continue
            want = povs[pov_key]
            if want.get("against"):
                vs = vision.softmax_scores(emb, {"want": vision.class_embedding(want["prompts"]),
                                                 "against": vision.class_embedding(want["against"])})[:, 0].mean()
                if vs < 0.5:
                    log(f"    {shot_id}: rejected (looks like '{want['against'][0]}', not '{want['prompts'][0]}')")
                    continue

        ocr_frames = media.grab_frames(path, [times[0], times[len(times) // 2], times[-1]], 720)
        text = vision.find_text(ocr_frames)
        if text:
            log(f"    {shot_id}: rejected (text or watermark on screen: {', '.join(text[:3])})")
            continue

        meta: dict = {
            "shot_id": shot_id, "source_id": rec["source_id"], "kind": kind,
            "start": round(offset + a, 3), "end": round(offset + b, 3), "duration": round(b - a, 3),
            "width": info["width"], "height": info["height"], "fps": info["fps"],
            "orientation": "vertical" if info["height"] > info["width"] * 1.1 else
                           ("square" if info["height"] > info["width"] * 0.9 else "horizontal"),
            "brightness": media.brightness(frames),
            "tag_hint": rec.get("tag_hint"),
        }

        if kind == "subject":
            meta["subject_score"] = round(subj, 3)
            meta["tags"] = vision.tag_scores(emb, tags)
            meta["top_tags"] = sorted(meta["tags"], key=meta["tags"].get, reverse=True)[:3]
            det_idx = list(range(0, len(frames), max(1, len(frames) // 6)))[:6]
            dets = vision.detect_subject([frames[i] for i in det_idx], sub["detectorClass"])
            hit = sum(d is not None for d in dets)
            if hit < max(1, int(0.5 * len(dets))):
                log(f"    {shot_id}: rejected (detector found the {sub['word']} in only {hit}/{len(dets)} frames)")
                continue
            det_times = [times[i] - a for i in det_idx]
            track = vision.smooth_track(det_times, dets, b - a)
            meta["track"] = {"fps": vision.TRACK_FPS, "format": "head_x,head_y,box_x1,box_y1,box_x2,box_y2 (0..1)",
                             "head_point_source": "estimated from mask", "frames": track}
            # one mask (middle frame) for freeze-frames
            mid = min(range(len(dets)), key=lambda j: (dets[j] is None, abs(det_idx[j] - len(frames) // 2)))
            m = dets[mid]["mask"].astype(np.uint8) * 255
            mask_path = shots_dir / f"{shot_id}_mask.png"
            shots_dir.mkdir(parents=True, exist_ok=True)
            out_w = min(info["width"], 1920)
            out_h = int(round(info["height"] * out_w / info["width"]))
            cv2.imwrite(str(mask_path), cv2.resize(m, (out_w, out_h), interpolation=cv2.INTER_LINEAR))
            meta["mask"] = {"file": mask_path.name, "time": round(det_times[mid], 3)}
            # appearance embedding from subject crops (which individual it is)
            crops = []
            for j, d in enumerate(dets):
                if not d:
                    continue
                f = frames[det_idx[j]]
                H, W = f.shape[:2]
                x1, y1, x2, y2 = d["box"]
                px, py = 0.08 * (x2 - x1), 0.08 * (y2 - y1)
                c = f[int(max(0, y1 - py) * H):int(min(1, y2 + py) * H), int(max(0, x1 - px) * W):int(min(1, x2 + px) * W)]
                if c.size:
                    crops.append(c)
            meta["appearance_embedding"] = np.round(vision.mean_embedding(vision.image_embeddings(crops)), 4).tolist()
            gray = media.grab_gray_sequence(path, a, b, 10, 320)
            meta["mouth"] = vision.mouth_movement(gray, track, 10)
        else:
            meta["pov_key"] = pov_key
            meta["pov_scores"] = pov_scores
            meta["subject_score"] = round(subj, 3)

        meta["frame_embedding"] = np.round(vision.mean_embedding(emb), 4).tolist()

        clip_path = shots_dir / f"{shot_id}.mp4"
        media.cut_shot(path, a, b, clip_path)
        proxy_path = PROXIES / f"{shot_id}.mp4"
        media.make_proxy(clip_path, proxy_path)
        thumb = shots_dir / f"{shot_id}.jpg"
        media.save_jpg(frames[len(frames) // 2], thumb)
        meta["files"] = {"clip": clip_path.name, "thumb": thumb.name, "proxy": str(proxy_path.relative_to(PROXIES.parents[1]))}
        write_json(shots_dir / f"{shot_id}.json", meta)
        kept.append(meta)
        label = ", ".join(meta.get("top_tags", [])) or pov_key
        log(f"    {shot_id}: kept ({b - a:.1f}s, {label})")
    return kept
