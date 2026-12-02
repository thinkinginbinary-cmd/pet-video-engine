"""NOT USED since 2 Dec 2026 (owner): depth cut-outs left a smeared halo around the dog, so the planner and the
components show every photo whole and flat. Kept only for reference; RUN-NEXT jobs no longer run it.

2.5D layers for archive stills with Depth Anything V2 Small (Apache-2.0).

  tools/.venv/Scripts/python -I tools/depth/depth.py --project extinct-breeds

For every image in projects/<project>/archive.picks.json:
  - estimates relative depth (near = bright) with depth-anything/Depth-Anything-V2-Small-hf (downloads once to
    HF_HOME on D:);
  - splits the still into a near layer (the subject, feathered alpha) and a far plate in which the near region is
    painted out (OpenCV inpainting), so the near layer can move over it without showing a hole;
  - skips the split when the still has no usable depth (flat objects, a near region under 6% or over 65% of
    the frame): the component then does a plain push.
Writes library/archive/<project>/<item>/<name>_far.jpg and _near.png, and records them in the picks file
(images[].layers, images[].depth_ok).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
MODEL = "depth-anything/Depth-Anything-V2-Small-hf"


def layers(img: np.ndarray, depth: np.ndarray) -> tuple[np.ndarray, np.ndarray, float] | None:
    h, w = img.shape[:2]
    d = cv2.resize(depth.astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    d = (d - d.min()) / (d.max() - d.min() + 1e-6)
    d8 = (d * 255).astype(np.uint8)
    t, _ = cv2.threshold(cv2.GaussianBlur(d8, (0, 0), 3), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    near = (d8 > t).astype(np.uint8)
    # keep the main near blobs, drop specks
    n, lab, stats, _ = cv2.connectedComponentsWithStats(near, 8)
    keep = np.zeros_like(near)
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] > 0.01 * w * h:
            keep[lab == i] = 1
    frac = float(keep.mean())
    if frac < 0.06 or frac > 0.65:
        return None
    k = max(3, int(0.012 * max(w, h)) | 1)
    keep = cv2.morphologyEx(keep, cv2.MORPH_CLOSE, np.ones((k, k), np.uint8))
    alpha = cv2.GaussianBlur(keep.astype(np.float32), (0, 0), max(2.0, 0.004 * max(w, h)))
    alpha = np.clip(alpha * 1.15, 0, 1)
    # Far plate: paint out a slightly larger region than the near layer covers.
    hole = cv2.dilate(keep, np.ones((k * 3, k * 3), np.uint8))
    s = 900 / max(w, h) if max(w, h) > 900 else 1.0
    small = cv2.resize(img, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
    hs = cv2.resize(hole, (small.shape[1], small.shape[0]), interpolation=cv2.INTER_NEAREST)
    filled = cv2.inpaint(small, hs * 255, 9, cv2.INPAINT_TELEA)
    filled = cv2.resize(filled, (w, h), interpolation=cv2.INTER_CUBIC)
    filled = cv2.GaussianBlur(filled, (0, 0), 1.2)
    far = np.where(hole[..., None] > 0, filled, img)
    rgba = np.dstack([img, (alpha * 255).astype(np.uint8)])
    return far, rgba, frac


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--redo", action="store_true")
    a = ap.parse_args()
    picks_path = ROOT / "projects" / a.project / "archive.picks.json"
    picks = json.loads(picks_path.read_text(encoding="utf-8"))
    from transformers import pipeline

    pipe = pipeline("depth-estimation", model=MODEL, device="cpu")
    for key, it in picks["items"].items():
        for im in it.get("images", []):
            if im.get("layers") is not None and not a.redo:
                continue
            src = ROOT / im["file"]
            pil = Image.open(src).convert("RGB")
            depth = np.array(pipe(pil)["depth"], dtype=np.float32)
            rgb = cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)
            got = layers(rgb, depth)
            if got is None:
                im["layers"] = False
                im["depth_ok"] = False
                print(f"  {key}/{src.name}: flat (no usable depth), plain push")
            else:
                far, rgba, frac = got
                fp = src.with_name(src.stem + "_far.jpg")
                np_ = src.with_name(src.stem + "_near.png")
                cv2.imwrite(str(fp), far, [cv2.IMWRITE_JPEG_QUALITY, 92])
                cv2.imwrite(str(np_), rgba)  # BGR + alpha
                rel = lambda p: str(p.relative_to(ROOT)).replace("\\", "/")
                im["layers"] = {"far": rel(fp), "near": rel(np_)}
                im["depth_ok"] = True
                im["near_fraction"] = round(frac, 3)
                print(f"  {key}/{src.name}: near layer {frac:.0%} of the frame")
            picks_path.write_text(json.dumps(picks, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
