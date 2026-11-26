"""yt-dlp downloads of public posts.

Rules (CLAUDE.md): public posts only. Never log in to any platform and never use
cookies (no account, no browser cookies, no cookie files). A post that needs a
login is skipped (LoginRequired) and listed in the report. Honest user agent,
paced requests. A bot check / captcha / "sign in
to confirm you're not a bot" stops that platform (YouTube: a 30-minute pause, pauses.py)
while every other source keeps running; we never work around it.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from .config import CACHE, USER_AGENT

BOT_CHECK = re.compile(
    r"not a bot|sign in to confirm|captcha|cloudflare|challenge|too many requests|http error 429|"
    r"rate.?limit(?!.*login required)|unusual traffic|temporarily blocked",
    re.I,
)
LOGIN_NEEDED = re.compile(r"login required|log in|sign in|requires authentication|private|registered users|"
                          r"empty media response|not available", re.I)


class BotCheck(Exception):
    pass


class DownloadFailed(Exception):
    pass


class LoginRequired(DownloadFailed):
    """The post is not public without an account. We skip it; we never log in."""


FORBIDDEN = ("--cookies", "--cookies-from-browser", "--username", "--password", "--netrc", "--netrc-location",
             "--netrc-cmd", "--video-password", "--ap-username", "--ap-password", "--twofactor", "--add-header")


def _run(args: list[str], timeout: int = 600) -> tuple[int, str, str]:
    bad = [a for a in args if a.split("=")[0] in FORBIDDEN]
    if bad:
        raise RuntimeError(f"refused: {bad} would log in or send cookies, which the project rules forbid")
    cmd = [sys.executable, "-m", "yt_dlp",
           "--no-cookies", "--no-cookies-from-browser",
           "--user-agent", USER_AGENT,
           "--cache-dir", str(CACHE / "yt-dlp"),
           "--sleep-requests", "1", "--sleep-interval", "2", "--max-sleep-interval", "4",
           "--no-playlist", "--no-warnings", "--no-progress", "--no-mtime",
           "--js-runtimes", "node",
           *args]
    # Popen + tree kill, not subprocess.run(timeout=...): on Windows that only kills yt-dlp itself, and
    # the ffmpeg it starts for --download-sections keeps the pipes open, so the wait never ends (a stalled
    # segment once hung a run for 3 hours).
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_tree(p)
        try:
            out, err = p.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            out, err = "", ""
        return 1, out or "", f"ERROR: download timed out after {timeout} s (stalled), skipped"
    return p.returncode, out, err


def _kill_tree(p: subprocess.Popen) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True, timeout=60)
    else:
        p.kill()


def update_ytdlp(log) -> str:
    """Updates yt-dlp before a run (sites change often; an old yt-dlp fails or looks unusual).
    pip's cache follows PIP_CACHE_DIR (D:/dev-cache). Returns the version in use."""
    p = subprocess.run([sys.executable, "-m", "pip", "install", "--upgrade", "--quiet", "--disable-pip-version-check", "yt-dlp"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    v = subprocess.run([sys.executable, "-m", "yt_dlp", "--version"], capture_output=True, text=True, timeout=60).stdout.strip()
    if p.returncode != 0:
        log(f"  yt-dlp update failed (using {v or 'the installed version'}): {p.stderr.strip()[-200:]}")
    else:
        log(f"  yt-dlp is up to date: {v}")
    return v


def _classify(stderr: str) -> Exception:
    last = [l for l in stderr.strip().splitlines() if "ERROR" in l] or stderr.strip().splitlines()[-1:] or ["unknown error"]
    msg = last[-1][:300]
    if BOT_CHECK.search(stderr) and not re.search(r"login required", stderr, re.I):
        return BotCheck(msg)
    if LOGIN_NEEDED.search(stderr):
        return LoginRequired("needs a login or is not public: " + msg)
    return DownloadFailed(msg)


def probe_info(url: str) -> dict:
    """Metadata only, no download."""
    code, out, err = _run(["--skip-download", "--dump-json", url], timeout=180)
    if code != 0 or not out.strip():
        raise _classify(err)
    return json.loads(out.strip().splitlines()[-1])


def _clear(dest_dir: Path, stem: str) -> None:
    """Removes leftovers of an earlier attempt (a power cut can leave a half-written file or a .part),
    so yt-dlp never mistakes them for a finished download."""
    for p in dest_dir.glob(f"{stem}.*"):
        p.unlink(missing_ok=True)


def download_post(url: str, dest_dir: Path, *, max_height: int = 1080, max_seconds: int | None = None) -> tuple[Path, dict]:
    """Downloads one public post (whole, or the first max_seconds). Returns (file, info)."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    _clear(dest_dir, "raw")
    args = ["-f", f"bv*[height<={max_height}]+ba/b[height<={max_height}]/b",
            "--merge-output-format", "mp4", "--write-info-json",
            "-o", str(dest_dir / "raw.%(ext)s")]
    if max_seconds:
        args += ["--download-sections", f"*0-{max_seconds}"]
    code, out, err = _run(args + [url])
    if code != 0:
        raise _classify(err)
    return _collect(dest_dir, "raw")


def download_preview(url: str, dest_dir: Path, max_seconds: int) -> tuple[Path, dict]:
    """Low-quality (about 144p) preview of the start of a video, for choosing shots."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    _clear(dest_dir, "preview")
    args = ["-f", "wv*[height>=140]+wa/w[height>=140]/w", "-S", "+res", "--merge-output-format", "mp4",
            "--write-info-json", "--download-sections", f"*0-{max_seconds}",
            "-o", str(dest_dir / "preview.%(ext)s")]
    code, out, err = _run(args + [url])
    if code != 0:
        raise _classify(err)
    return _collect(dest_dir, "preview")


def download_segments(url: str, dest_dir: Path, segments: list[tuple[float, float]], max_height: int = 1080) -> list[Path]:
    """Full-quality download of only the chosen segments (segment-only, like the guide asks)."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    files = []
    for i, (a, b) in enumerate(segments):
        name = f"seg{i:02d}"
        _clear(dest_dir, name)
        args = ["-f", f"bv*[height<={max_height}]+ba/b[height<={max_height}]/b", "--merge-output-format", "mp4",
                "--download-sections", f"*{a:.2f}-{b:.2f}", "--force-keyframes-at-cuts",
                "-o", str(dest_dir / f"{name}.%(ext)s")]
        code, out, err = _run(args + [url])
        if code != 0:
            raise _classify(err)
        f = next((p for p in dest_dir.glob(f"{name}.*") if p.suffix in (".mp4", ".mkv", ".webm")), None)
        if f:
            files.append(f)
        time.sleep(2)
    return files


def _collect(dest_dir: Path, stem: str) -> tuple[Path, dict]:
    media = [p for p in dest_dir.glob(f"{stem}.*") if p.suffix.lower() in (".mp4", ".mkv", ".webm", ".mov")]
    if not media:
        raise DownloadFailed("yt-dlp finished but no video file was written (maybe a photo post)")
    info_p = dest_dir / f"{stem}.info.json"
    info = json.loads(info_p.read_text(encoding="utf-8")) if info_p.exists() else {}
    # keep only the fields we need, not the huge format list
    keep = ("id", "title", "description", "uploader", "uploader_id", "uploader_url", "channel", "channel_id",
            "channel_url", "webpage_url", "duration", "license", "upload_date", "width", "height", "extractor_key")
    info = {k: info.get(k) for k in keep}
    if info_p.exists():
        info_p.unlink()
    return media[0], info
