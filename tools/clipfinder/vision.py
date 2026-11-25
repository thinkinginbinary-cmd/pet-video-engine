"""Local AI checks, all on CPU, all models cached on D:.

- CLIP (OpenCLIP ViT-B-32, laion2b weights, MIT license): tags shots, checks the
  subject is really there, filters thumbnails, gives appearance embeddings.
- EasyOCR (Apache-2.0): finds watermarks, handles and burned-in captions -> shot is skipped.
- torchvision Mask R-CNN (BSD): subject box and mask per sampled frame -> smoothed head track.
- OpenCV optical flow: mouth-movement score in the lower half of the head box.

The subject class name and every prompt come from the pack, never from here.
"""
from __future__ import annotations

import gc
import re
from functools import lru_cache

import cv2
import numpy as np

from . import memsafe
from .config import EASYOCR_DIR

TRACK_FPS = 30
cv2.setNumThreads(memsafe.THREADS)

# ---------------------------------------------------------------- one model at a time
_loaded: dict[str, object] = {}


def _use(name: str, loader):
    """Returns the named model, unloading every other model first (only one in memory)."""
    if name in _loaded:
        return _loaded[name]
    unload_all()
    memsafe.wait_for_memory()
    memsafe.limit_torch()
    _loaded[name] = loader()
    return _loaded[name]


def unload_all() -> None:
    if _loaded:
        _loaded.clear()
        gc.collect()


# ---------------------------------------------------------------- CLIP
def _load_clip():
    import open_clip

    model, _, preprocess = open_clip.create_model_and_transforms("ViT-B-32", pretrained="laion2b_s34b_b79k")
    model.eval()
    tok = open_clip.get_tokenizer("ViT-B-32")
    return model, preprocess, tok


def _clip():
    return _use("clip", _load_clip)


@lru_cache(maxsize=512)
def text_embedding(prompt: str) -> np.ndarray:
    import torch

    model, _, tok = _clip()
    with torch.no_grad():
        e = model.encode_text(tok([prompt])).float()
    e = e / e.norm(dim=-1, keepdim=True)
    return e[0].numpy()


def class_embedding(prompts: list[str]) -> np.ndarray:
    e = np.mean([text_embedding(p) for p in prompts], axis=0)
    return e / np.linalg.norm(e)


def image_embeddings(images: list[np.ndarray]) -> np.ndarray:
    import torch
    from PIL import Image

    if not images:
        return np.zeros((0, 512), dtype=np.float32)
    model, preprocess, _ = _clip()
    batch = torch.stack([preprocess(Image.fromarray(im)) for im in images])
    with torch.no_grad():
        e = model.encode_image(batch).float()
    e = e / e.norm(dim=-1, keepdim=True)
    return e.numpy()


def softmax_scores(img_emb: np.ndarray, classes: dict[str, np.ndarray]) -> np.ndarray:
    """(n_images, n_classes) probabilities, CLIP-style (logit scale 100)."""
    mat = np.stack(list(classes.values()))
    logits = 100.0 * img_emb @ mat.T
    logits -= logits.max(axis=1, keepdims=True)
    p = np.exp(logits)
    return p / p.sum(axis=1, keepdims=True)


def subject_score(img_emb: np.ndarray, present: list[str], reject: list[str]) -> float:
    """Mean probability that frames show the real subject, against the reject prompts."""
    classes = {"present": class_embedding(present), **{r: class_embedding([r]) for r in reject}}
    return float(softmax_scores(img_emb, classes)[:, 0].mean()) if len(img_emb) else 0.0


def tag_scores(img_emb: np.ndarray, tags: dict[str, list[str]]) -> dict[str, float]:
    """Per tag: the best frame's probability among all tags."""
    classes = {t: class_embedding(p) for t, p in tags.items()}
    probs = softmax_scores(img_emb, classes)
    best = probs.max(axis=0)
    return {t: round(float(v), 4) for t, v in zip(classes, best)}


def breed_check(img_emb: np.ndarray, target: list[str], others: dict[str, list[str]]) -> dict:
    """Zero-shot breed check: the target breed's prompts against look-alike breeds.
    Returns the target's mean probability, whether it ranks first, and the best other breed."""
    classes = {"__target__": class_embedding(target), **{k: class_embedding(v) for k, v in others.items()}}
    probs = softmax_scores(img_emb, classes).mean(axis=0)
    names = list(classes)
    order = np.argsort(-probs)
    best_other = next(names[i] for i in order if names[i] != "__target__")
    return {"score": round(float(probs[0]), 4), "top": bool(order[0] == 0),
            "best_other": best_other, "best_other_score": round(float(probs[names.index(best_other)]), 4)}


def mean_embedding(img_emb: np.ndarray) -> np.ndarray:
    m = img_emb.mean(axis=0)
    return m / (np.linalg.norm(m) + 1e-9)


# ---------------------------------------------------------------- OCR
def _load_ocr():
    import easyocr

    EASYOCR_DIR.mkdir(parents=True, exist_ok=True)
    return easyocr.Reader(["en"], gpu=False, model_storage_directory=str(EASYOCR_DIR),
                          user_network_directory=str(EASYOCR_DIR / "user"), verbose=False)


def _ocr():
    return _use("ocr", _load_ocr)


# Strict on purpose: a missed watermark is worse than a skipped shot.
# EasyOCR defaults are text_threshold 0.7 / low_text 0.4; lower values find fainter text.
OCR_MIN_CONF = 0.35
OCR_TEXT_THRESHOLD = 0.5
OCR_LOW_TEXT = 0.3


def _boost_contrast(rgb: np.ndarray) -> np.ndarray:
    """Local contrast boost (CLAHE on lightness) so faint, see-through or low-contrast text stands out."""
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
    lab[:, :, 0] = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8)).apply(lab[:, :, 0])
    return cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)


def find_text(frames: list[np.ndarray], min_conf: float = OCR_MIN_CONF) -> list[str]:
    """Readable text in any frame (watermark, @handle, captions). Empty list = clean.
    Each frame is read twice: as is, and contrast-boosted for faint text."""
    found = []
    for f in frames:
        for img in (f, _boost_contrast(f)):
            for _box, text, conf in _ocr().readtext(img, text_threshold=OCR_TEXT_THRESHOLD, low_text=OCR_LOW_TEXT):
                alnum = re.sub(r"[^A-Za-z0-9@]", "", text)
                if conf >= min_conf and len(alnum) >= 3:
                    found.append(f"{text} ({conf:.2f})")
            if found:
                return found
    return found


# ---------------------------------------------------------------- detection + head track
def _load_detector():
    from torchvision.models.detection import MaskRCNN_ResNet50_FPN_Weights, maskrcnn_resnet50_fpn

    w = MaskRCNN_ResNet50_FPN_Weights.DEFAULT
    m = maskrcnn_resnet50_fpn(weights=w)
    m.eval()
    return m, list(w.meta["categories"])


def _detector():
    return _use("detector", _load_detector)


def detect_subject(frames: list[np.ndarray], class_name: str, min_score: float = 0.6) -> list[dict | None]:
    """Per frame: best box of the subject class (normalized 0..1), head point and mask, or None."""
    import torch

    model, cats = _detector()
    if class_name not in cats:
        raise ValueError(f"detector has no class '{class_name}'")
    cls = cats.index(class_name)
    out = []
    for f in frames:
        h, w = f.shape[:2]
        x = torch.from_numpy(f).permute(2, 0, 1).float() / 255.0
        with torch.no_grad():
            r = model([x])[0]
        keep = [(i, float(s)) for i, (l, s) in enumerate(zip(r["labels"], r["scores"])) if int(l) == cls and s >= min_score]
        if not keep:
            out.append(None)
            continue
        i, s = max(keep, key=lambda t: t[1])
        x1, y1, x2, y2 = [float(v) for v in r["boxes"][i]]
        mask = (r["masks"][i, 0].numpy() > 0.5)
        hx, hy = head_point(mask, (x1, y1, x2, y2))
        out.append({"score": round(s, 3), "box": [x1 / w, y1 / h, x2 / w, y2 / h], "head": [hx / w, hy / h],
                    "mask": mask})
    return out


def head_point(mask: np.ndarray, box) -> tuple[float, float]:
    """Estimate: centroid of the top 35% of the subject's mask (usually the head).
    Can be overridden by hand in the shot's review file."""
    x1, y1, x2, y2 = box
    ys, xs = np.nonzero(mask)
    if len(ys) < 20:
        return (x1 + x2) / 2, y1 + 0.28 * (y2 - y1)
    top = ys.min() + 0.35 * (ys.max() - ys.min())
    sel = ys <= top
    return float(xs[sel].mean()), float(ys[sel].mean())


def smooth_track(times: list[float], dets: list[dict | None], duration: float) -> list[list[float]] | None:
    """Per output frame (30 fps): [head_x, head_y, x1, y1, x2, y2], normalized, interpolated and smoothed."""
    pts = [(t, d["head"] + d["box"]) for t, d in zip(times, dets) if d]
    if not pts:
        return None
    n = max(1, int(round(duration * TRACK_FPS)))
    ts = np.arange(n) / TRACK_FPS
    src_t = np.array([p[0] for p in pts])
    vals = np.array([p[1] for p in pts])
    cols = [np.interp(ts, src_t, vals[:, k]) for k in range(6)]
    arr = np.stack(cols, axis=1)
    win = 9
    if n > win:
        kernel = np.ones(win) / win
        padded = np.pad(arr, ((win // 2, win // 2), (0, 0)), mode="edge")
        arr = np.stack([np.convolve(padded[:, k], kernel, mode="valid") for k in range(6)], axis=1)
    return np.round(arr, 4).tolist()


def head_box(track_row: list[float]) -> list[float]:
    """Square-ish head box around the head point, sized from the subject box."""
    hx, hy, x1, y1, x2, y2 = track_row
    side = 0.5 * min(x2 - x1, y2 - y1) if (x2 - x1) and (y2 - y1) else 0.2
    return [max(0, hx - side / 2), max(0, hy - side / 2), min(1, hx + side / 2), min(1, hy + side / 2)]


# ---------------------------------------------------------------- mouth movement
def mouth_movement(gray: list[np.ndarray], track: list[list[float]], seq_fps: float = 10) -> dict:
    """Optical flow in the lower half of the head box, minus camera motion and whole-head motion.
    High values usually mean licks, yawns, chews or barks. A heuristic, not a lip reader."""
    if len(gray) < 2 or not track:
        return {"score": 0.0, "events": []}
    series = []
    for i in range(1, len(gray)):
        a, b = gray[i - 1], gray[i]
        h, w = a.shape
        flow = cv2.calcOpticalFlowFarneback(a, b, None, 0.5, 3, 15, 3, 5, 1.2, 0)
        flow -= np.median(flow.reshape(-1, 2), axis=0)  # camera motion
        mag = np.linalg.norm(flow, axis=2)
        fi = min(len(track) - 1, int(i / seq_fps * TRACK_FPS))
        x1, y1, x2, y2 = head_box(track[fi])
        X1, X2 = int(x1 * w), max(int(x1 * w) + 2, int(x2 * w))
        Y1, Ym, Y2 = int(y1 * h), int((y1 + y2) / 2 * h), max(int((y1 + y2) / 2 * h) + 2, int(y2 * h))
        lower = mag[Ym:Y2, X1:X2]
        upper = mag[Y1:Ym, X1:X2]
        if lower.size == 0 or upper.size == 0:
            series.append(0.0)
            continue
        series.append(max(0.0, float(lower.mean() - upper.mean())))
    s = np.array(series)
    score = float(np.tanh(np.percentile(s, 90) / 1.5))
    events = [round(i / seq_fps, 2) for i, v in enumerate(s, start=1) if v > 1.5]
    return {"score": round(score, 3), "events": events[:20]}
