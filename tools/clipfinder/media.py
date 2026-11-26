"""ffmpeg / PySceneDetect helpers: probe, shot splitting, frames, shot files, proxies."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import cv2
import numpy as np


def probe(path: Path) -> dict:
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate,nb_frames:format=duration", "-of", "json", str(path)],
                       capture_output=True, text=True)
    j = json.loads(p.stdout or "{}")
    s = (j.get("streams") or [{}])[0]
    num, den = (s.get("r_frame_rate") or "30/1").split("/")
    fps = float(num) / float(den or 1) if float(den or 1) else 30.0
    if not 1 < fps < 121:
        fps = 30.0
    return {"width": int(s.get("width") or 0), "height": int(s.get("height") or 0), "fps": round(fps, 3),
            "duration": float((j.get("format") or {}).get("duration") or 0)}


def split_shots(path: Path, *, min_len: float, max_len: float, threshold: float = 27.0) -> list[tuple[float, float]]:
    """Scene cuts with PySceneDetect, then: drop shots under min_len, cut long ones into max_len pieces."""
    from scenedetect import ContentDetector, detect

    info = probe(path)
    try:
        scenes = detect(str(path), ContentDetector(threshold=threshold, min_scene_len=10))
        spans = [(a.get_seconds(), b.get_seconds()) for a, b in scenes]
    except Exception:
        spans = []
    if not spans:
        spans = [(0.0, info["duration"])]
    out = []
    for a, b in spans:
        a, b = a + 0.1, b - 0.1  # trim away cut frames
        while b - a >= min_len:
            end = min(b, a + max_len)
            if end - a >= min_len:
                out.append((round(a, 3), round(end, 3)))
            a = end
    return out


def grab_frames(path: Path, times: list[float], width: int | None = 512) -> list[np.ndarray]:
    """RGB frames at the given seconds, resized to `width` (None: native size)."""
    cap = cv2.VideoCapture(str(path))
    frames = []
    for t in times:
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, f = cap.read()
        if not ok:
            continue
        h, w = f.shape[:2]
        if width and w != width:
            f = cv2.resize(f, (width, int(h * width / w)), interpolation=cv2.INTER_AREA)
        frames.append(cv2.cvtColor(f, cv2.COLOR_BGR2RGB))
    cap.release()
    return frames


def grab_gray_sequence(path: Path, start: float, end: float, fps: float = 10, width: int = 320) -> list[np.ndarray]:
    cap = cv2.VideoCapture(str(path))
    cap.set(cv2.CAP_PROP_POS_MSEC, start * 1000)
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 30
    step = max(1, int(round(src_fps / fps)))
    out, i = [], 0
    while True:
        ok, f = cap.read()
        if not ok or cap.get(cv2.CAP_PROP_POS_MSEC) / 1000 > end:
            break
        if i % step == 0:
            h, w = f.shape[:2]
            f = cv2.resize(f, (width, int(h * width / w)), interpolation=cv2.INTER_AREA)
            out.append(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY))
        i += 1
    cap.release()
    return out


def _ffmpeg(args: list[str]) -> None:
    p = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError("ffmpeg failed: " + p.stderr[-400:])


def cut_shot(src: Path, start: float, end: float, dest: Path) -> None:
    """Frame-accurate shot file, at most 1920x1080 (keeps the original framing; no cropping)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    _ffmpeg(["-ss", f"{start:.3f}", "-to", f"{end:.3f}", "-i", str(src),
             "-vf", "scale='min(1920,iw)':'min(1080,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(dest)])


def make_proxy(src: Path, dest: Path) -> None:
    """Small draft proxy (fits 960x540)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    _ffmpeg(["-i", str(src), "-vf", "scale=960:540:force_original_aspect_ratio=decrease:force_divisible_by=2",
             "-c:v", "libx264", "-preset", "ultrafast", "-crf", "30", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "64k", str(dest)])


def save_jpg(rgb: np.ndarray, dest: Path, width: int = 480) -> None:
    h, w = rgb.shape[:2]
    img = cv2.resize(rgb, (width, int(h * width / w)), interpolation=cv2.INTER_AREA)
    dest.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(dest), cv2.cvtColor(img, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 85])


def brightness(frames: list[np.ndarray]) -> float:
    return round(float(np.mean([cv2.cvtColor(f, cv2.COLOR_RGB2GRAY).mean() for f in frames]) / 255), 3) if frames else 0.0
