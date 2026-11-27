"""Living engravings: illustrations split into layers with SAM2, and their moving parts prepared for animation.

  tools/.venv/Scripts/python -I tools/depth/living.py --project extinct-breeds

SAM2 (facebook/sam2.1-hiera-small, Apache-2.0, through transformers; downloads once to HF_HOME on D:) cuts the
figures (animals, people) out of every engraving, drawing and painting in projects/<p>/regions.json, using the
region boxes as prompts. That gives:
  - near.png: the figures on transparency (they move a little more than the plate: parallax);
  - far.jpg: the plate with the figures painted out (OpenCV inpainting), so nothing tears when the near layer moves.
Images listed under "living" in plan.config.json also get animated parts:
  - wheel: a wheel that turns. The rim and spokes are rebuilt from the engraving's own lines (the rim unwrapped
    around the hub, a clean spoke copied to every spoke angle) into wheel.png; the original rim and spokes are
    painted out of the plate; the braces and hub in front of the wheel stay on top (over.png). The renderer turns
    wheel.png about the hub.
  - fire: SAM2's mask of the flames (fire_mask.png); the renderer flickers the image inside it.
  - smoke: a point above the fire where soft smoke rises (drawn in code).
Writes the layer files next to the image (library/archive/...) and records them in regions.json under "living".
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
MODEL = "facebook/sam2.1-hiera-small"
FIGURE_WORDS = ("dog", "person", "woman", "man", "child", "people", "figure", "animal")
ILLUSTRATION = ("engraving_or_print", "drawing", "painting", "modern_illustration")


class Sam:
    def __init__(self):
        import torch
        from transformers import Sam2Model, Sam2Processor

        self.torch = torch
        self.m = Sam2Model.from_pretrained(MODEL).eval()
        self.p = Sam2Processor.from_pretrained(MODEL)

    def masks(self, img: Image.Image, boxes: list[list[float]]) -> list[np.ndarray]:
        """One mask per box (boxes in pixels)."""
        if not boxes:
            return []
        inp = self.p(images=img, input_boxes=[boxes], return_tensors="pt")
        with self.torch.no_grad():
            out = self.m(**inp, multimask_output=False)
        ms = self.p.post_process_masks(out.pred_masks, inp["original_sizes"])[0]
        return [m[0].numpy().astype(bool) for m in ms]


def feather(mask: np.ndarray, px: float) -> np.ndarray:
    a = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), px)
    return np.clip(a * 1.6 - 0.3, 0, 1)


def figures(sam: Sam, path: Path, reg: dict, only: list[int] | None = None) -> dict | None:
    """Near layer: the figures (or only the listed regions); far plate: the figures painted out."""
    img = Image.open(path).convert("RGB")
    w, h = img.size
    boxes = [[r["box"][0] * w, r["box"][1] * h, r["box"][2] * w, r["box"][3] * h] for i, r in enumerate(reg["regions"])
             if (i in only if only is not None else any(k in r["what"].lower() for k in FIGURE_WORDS))
             and (r["box"][2] - r["box"][0]) * (r["box"][3] - r["box"][1]) < 0.7]
    if not boxes:
        return None
    m = np.zeros((h, w), bool)
    for mk in sam.masks(img, boxes):
        m |= mk
    share = m.mean()
    if share < 0.03 or share > 0.6:
        return None
    rgb = np.array(img)
    alpha = feather(m, 1.2)
    near = np.dstack([rgb, (alpha * 255).astype(np.uint8)])
    hole = cv2.dilate(m.astype(np.uint8), np.ones((9, 9), np.uint8))
    far = cv2.inpaint(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), hole, 7, cv2.INPAINT_TELEA)
    stem = path.with_suffix("")
    Image.fromarray(near).save(f"{stem}_sam_near.png")
    cv2.imwrite(f"{stem}_sam_far.jpg", far, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return {"near": f"{stem.relative_to(ROOT).as_posix()}_sam_near.png", "far": f"{stem.relative_to(ROOT).as_posix()}_sam_far.jpg",
            "share": round(float(share), 3)}


# ---------------------------------------------------------------- the turning wheel


def wheel(path: Path, box: list[float], spokes: int, out_dir: Path) -> dict:
    """Rebuild a spoked wheel from an engraving so it can turn. Returns its files and hub position."""
    bgr = cv2.imread(str(path))
    h, w = bgr.shape[:2]
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    ink = 255 - gray  # line art: ink is bright here
    x0, y0, x1, y1 = int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h)
    pad = int(0.08 * (x1 - x0))
    x0, y0, x1, y1 = max(0, x0 - pad), max(0, y0 - pad), min(w, x1 + pad), min(h, y1 + pad)
    crop = cv2.GaussianBlur(gray[y0:y1, x0:x1].astype(np.uint8), (0, 0), 1.5)
    bw = x1 - x0
    # candidate rims; keep the one whose radial ink profile has the sharpest thin ring (a rim, not braces)
    cands = []
    for p2 in (40, 30, 22, 16):
        cs = cv2.HoughCircles(crop, cv2.HOUGH_GRADIENT, dp=1.0, minDist=4, param1=110, param2=p2,
                              minRadius=int(0.22 * bw), maxRadius=int(0.48 * bw))
        if cs is not None:
            cands += [tuple(c) for c in cs[0][:40]]
    if not cands:
        raise SystemExit(f"{path.name}: no wheel rim found")

    def ring_score(c):
        ccx, ccy, rr = c[0] + x0, c[1] + y0, c[2]
        RM_ = int(rr * 1.3)
        pol = cv2.warpPolar(ink, (RM_, 360), (float(ccx), float(ccy)), RM_, cv2.WARP_POLAR_LINEAR)
        ring = pol[:, int(rr * 0.9):int(rr * 1.1)]
        # a rim: at most radii in the band, every angle has two dark outlines -> high per-angle max, consistent
        per = ring.max(axis=1)
        return float(np.median(per) - 0.5 * per.std())

    cx, cy, R = max(cands, key=ring_score)
    cx, cy = cx + x0, cy + y0
    # radial ink profile -> the rim band (strongest ring near R)
    RM = int(R * 1.35)
    polar = cv2.warpPolar(ink, (RM, 720), (float(cx), float(cy)), RM, cv2.WARP_POLAR_LINEAR)  # rows: angle, cols: radius
    prof = np.median(polar, axis=0)
    lo, hi = int(0.8 * R), min(RM - 1, int(1.12 * R))
    peak = lo + int(np.argmax(prof[lo:hi]))
    thr = prof[peak] * 0.45 + np.median(prof[int(0.5 * R):int(0.75 * R)]) * 0.55
    r_in = peak
    while r_in > lo and prof[r_in] > thr:
        r_in -= 1
    r_out = peak
    while r_out < RM - 1 and prof[r_out] > thr:
        r_out += 1
    r_in, r_out = max(1, r_in - 1), r_out + 1
    r_hub = int(0.12 * R)
    # angular profiles: spokes (between hub and rim) and braces (ink that continues outside the rim)
    ang_in = polar[:, int(0.35 * R):int(0.75 * R)].mean(axis=1)
    ang_out = polar[:, min(RM - 2, r_out + 3):min(RM - 1, int(1.3 * R))].mean(axis=1)
    sm = lambda a, k=7: np.convolve(np.r_[a[-k:], a, a[:k]], np.ones(k) / k, "same")[k:-k]
    ang_in, ang_out = sm(ang_in), sm(ang_out)
    brace = ang_out > (np.median(ang_out) + 0.9 * ang_out.std())
    brace = cv2.dilate(brace.astype(np.uint8)[:, None], np.ones((15, 1), np.uint8))[:, 0].astype(bool)
    # spoke phase: the rotation of a regular n-spoke star that best matches the inner ink (braces ignored)
    step = 720 // spokes
    score = [np.sum(ang_in[[(p + k * step) % 720 for k in range(spokes)]] * ~brace[[(p + k * step) % 720 for k in range(spokes)]])
             for p in range(step)]
    phase = int(np.argmax(score))
    spoke_rows = [(phase + k * step) % 720 for k in range(spokes)]
    # the cleanest spoke: highest contrast, not under a brace
    clean = max((r for r in spoke_rows if not brace[r]), key=lambda r: ang_in[r] - ang_in[(r + step // 2) % 720])
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32)
    prgb = cv2.warpPolar(rgb, (RM, 720), (float(cx), float(cy)), RM, cv2.WARP_POLAR_LINEAR)
    # spoke width in pixels: the ink span around the clean spoke at mid radius (outlines included)
    rm = int(0.55 * R)
    around = [(clean + d) % 720 for d in range(-20, 21)]
    col = sm(polar[around, rm - 3:rm + 4].mean(axis=1), 3)
    base = np.percentile(col, 30)
    inside = np.where(col > base + 0.35 * (col.max() - base))[0]
    span_rows = (inside.max() - inside.min() + 1) if len(inside) else 8
    half_px = max(3.0, min(5.5, rm * np.radians(span_rows * 0.5) / 2 + 1.0))
    r_in2, r_out2 = max(r_hub + 2, r_in - 3), min(RM - 1, r_out + 3)
    wp = np.zeros_like(prgb)
    wa = np.zeros(polar.shape, np.float32)
    rim = prgb[:, r_in2:r_out2].copy()
    for a_ in np.where(brace)[0]:
        for k in range(1, spokes):
            b_ = (a_ + k * step) % 720
            if not brace[b_]:
                rim[a_] = prgb[b_, r_in2:r_out2]
                break
    wp[:, r_in2:r_out2] = rim
    wa[:, r_in2:r_out2] = 1
    rows_all = np.arange(720)
    for c in range(r_hub, r_in2):
        hw = np.degrees(np.arctan(half_px / max(c, 1))) * 2  # rows (0.5 deg each)
        hwr = int(np.ceil(hw)) + 1
        src = [(clean + d) % 720 for d in range(-hwr, hwr + 1)]
        tmpl = prgb[src, c]
        for r in spoke_rows:
            dst = [(r + d) % 720 for d in range(-hwr, hwr + 1)]
            wp[dst, c] = tmpl
            wa[dst, c] = np.clip(hw + 0.5 - np.abs(np.arange(-hwr, hwr + 1)), 0, 1)
    back = lambda p_: cv2.warpPolar(p_, (w, h), (float(cx), float(cy)), RM, cv2.WARP_POLAR_LINEAR | cv2.WARP_INVERSE_MAP)
    wrgb = back(wp)
    walpha = back(wa)
    wl = np.zeros((h, w, 4), np.uint8)
    wl[..., :3] = np.clip(wrgb, 0, 255).astype(np.uint8)
    wl[..., 3] = (np.clip(cv2.GaussianBlur(walpha, (0, 0), 0.5), 0, 1) * 255).astype(np.uint8)
    # the plate without the original rim and spokes (inpainted), braces and hub kept
    orig = np.zeros(polar.shape, np.float32)
    orig[:, r_in2 - 1:min(RM - 1, r_out2 + 1)] = 1
    for c in range(r_hub, r_in2):
        hwr = int(np.ceil(np.degrees(np.arctan((half_px + 2) / max(c, 1))) * 2))
        for r in spoke_rows:
            orig[[(r + d) % 720 for d in range(-hwr, hwr + 1)], c] = 1
    orig[brace] = 0
    hole = (back(orig) > 0.5).astype(np.uint8)
    plate = cv2.inpaint(bgr, hole, 5, cv2.INPAINT_TELEA)
    # braces and hub, opaque, on top of the turning wheel
    ov = np.zeros(polar.shape, np.float32)
    ov[brace, :int(1.3 * R)] = 1
    ov[:, :r_hub + 2] = 1
    over_m = back(ov) > 0.5
    over = np.zeros((h, w, 4), np.uint8)
    over[..., :3] = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    over[..., 3] = (feather(over_m, 0.8) * 255).astype(np.uint8)
    stem = out_dir / path.stem
    Image.fromarray(wl, "RGBA").save(f"{stem}_wheel.png")
    Image.fromarray(over, "RGBA").save(f"{stem}_over.png")
    cv2.imwrite(f"{stem}_plate.jpg", plate, [cv2.IMWRITE_JPEG_QUALITY, 93])
    rel = lambda s: Path(s).relative_to(ROOT).as_posix()
    return {"wheel": rel(f"{stem}_wheel.png"), "over": rel(f"{stem}_over.png"), "plate": rel(f"{stem}_plate.jpg"),
            "hub": [round(float(cx) / w, 4), round(float(cy) / h, 4)], "radius": round(float(R) / w, 4),
            "spokes": spokes, "rim": [int(r_in), int(r_out)], "braceShare": round(float(brace.mean()), 3)}


def fire(sam: Sam, path: Path, box: list[float], out_dir: Path) -> dict:
    img = Image.open(path).convert("RGB")
    w, h = img.size
    m = sam.masks(img, [[box[0] * w, box[1] * h, box[2] * w, box[3] * h]])[0]
    a = feather(m, 3.0)
    f = out_dir / f"{path.stem}_fire_mask.png"
    Image.fromarray((a * 255).astype(np.uint8), "L").save(f)
    ys, xs = np.where(m)
    top = [float(xs.mean()) / w, float(ys.min()) / h] if len(xs) else [(box[0] + box[2]) / 2, box[1]]
    return {"fireMask": f.relative_to(ROOT).as_posix(), "fireBox": box, "smokeFrom": [round(top[0], 4), round(top[1], 4)],
            "fireShare": round(float(m.mean()), 4)}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    a = ap.parse_args()
    pdir = ROOT / "projects" / a.project
    regions = json.loads((pdir / "regions.json").read_text(encoding="utf-8"))
    picks = json.loads((pdir / "archive.picks.json").read_text(encoding="utf-8"))["items"]
    cfg = json.loads((pdir / "plan.config.json").read_text(encoding="utf-8"))
    living = (cfg.get("shots") or {}).get("living", {})
    kind = {im["file"]: (im.get("gemini") or {}).get("image_kind") for it in picks.values() for im in it.get("images", [])}
    sam = Sam()
    for f, reg in regions.items():
        path = ROOT / f
        out: dict = {}
        if kind.get(f) in ILLUSTRATION:
            spec0 = living.get(Path(f).name) or {}
            lay = figures(sam, path, reg, spec0.get("figures"))
            if lay:
                out["layers"] = lay
        spec = living.get(Path(f).name)
        if spec:
            if spec.get("wheel") is not None:
                out.update(wheel(path, reg["regions"][spec["wheel"]]["box"], spec.get("spokes", 6), path.parent))
            if spec.get("fire") is not None:
                out.update(fire(sam, path, reg["regions"][spec["fire"]]["box"], path.parent))
                out["smoke"] = bool(spec.get("smoke"))
        reg["living"] = out or None
        print(f"{Path(f).name}: {', '.join(sorted(out)) or 'nothing to animate'}", flush=True)
    (pdir / "regions.json").write_text(json.dumps(regions, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
