"""Footage quality: a sharpness score for every shot (CLAUDE.md: sharp footage for hero moments).

Sharpness is measured on frames scaled to a 1080-pixel short side, up or down: that is roughly how big
the shot is on screen, so a small phone clip that has to be blown up scores as soft as it will look
(measured at its own small size it would score higher than a real 1080p clip). Each frame is cut into a 6 x 6 grid; the score is
the mean Laplacian variance of the sharpest quarter of the tiles, averaged over five frames. Using the
sharpest tiles rates the subject, so a dog in focus in front of a soft background still scores high,
and a shot that is soft everywhere (low bitrate, upscaled, motion blur) scores low.

Whether a shot may be used for a hero moment also depends on the space it fills (render/prepare.py):
a 1080 x 1920 phone clip is 1080p for a half-screen slot, not for a full 1920 x 1080 frame.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from . import media

GRID = 6
SHORT_SIDE = 1080


def frame_sharpness(rgb: np.ndarray) -> float:
    g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    h, w = g.shape
    if min(h, w) != SHORT_SIDE:
        k = SHORT_SIDE / min(h, w)
        g = cv2.resize(g, (round(w * k), round(h * k)), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
        h, w = g.shape
    lap = cv2.Laplacian(g, cv2.CV_64F)
    tiles = [lap[i * h // GRID:(i + 1) * h // GRID, j * w // GRID:(j + 1) * w // GRID].var()
             for i in range(GRID) for j in range(GRID)]
    tiles.sort(reverse=True)
    return float(np.mean(tiles[: max(1, len(tiles) // 4)]))


def shot_quality(path: Path, duration: float | None, is_photo: bool = False) -> dict:
    """{'sharpness', 'width', 'height'} for a clip or a photo (native frame size)."""
    if is_photo:
        bgr = cv2.imread(str(path))
        frames = [cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)]
    else:
        d = duration or media.probe(path)["duration"]
        frames = media.grab_frames(path, list(np.linspace(0.1, max(0.15, d - 0.1), 5)), None)
    frames = [f for f in frames if f is not None and f.size]
    if not frames:
        return {"sharpness": 0.0, "width": 0, "height": 0}
    h, w = frames[0].shape[:2]
    return {"sharpness": round(float(np.mean([frame_sharpness(f) for f in frames])), 1), "width": int(w), "height": int(h)}
