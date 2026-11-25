"""Paths, settings and pack loading for the clip finder.

The engine is niche-free: everything about the subject (tags, prompts, search
words, sound names) comes from src/packs/<pack>/clipfinder.json.
All big files stay inside the project on D: (library/, cache/, out/).
"""
from __future__ import annotations

import json
import os

from . import memsafe  # noqa: F401  (limits PyTorch/BLAS threads before torch is imported)
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIBRARY = ROOT / "library"
CLIPS = LIBRARY / "clips"
SFX_DIR = LIBRARY / "sfx"
MUSIC_DIR = LIBRARY / "music"
CACHE = ROOT / "cache"
SEARCH_CACHE = CACHE / "search"
PREVIEWS = CACHE / "footage" / "previews"
PROXIES = CACHE / "proxies"
TMP = CACHE / "tmp"
OUT = ROOT / "out"
SOURCES_FILE = ROOT / "sources.json"
TAKEDOWNS_FILE = ROOT / "takedowns.json"
REJECTS_FILE = ROOT / "rejected_shots.json"  # shots the owner rejected by hand
LINKS_FILE = ROOT / "clips-inbox" / "links.txt"
ASSETS_INBOX = ROOT / "assets-inbox"
PROJECTS = ROOT / "projects"

# Model caches on D: (never the C: user profile).
DEV_CACHE = Path(os.environ.get("DEV_CACHE", r"D:\dev-cache"))
os.environ.setdefault("HF_HOME", str(DEV_CACHE / "huggingface"))
os.environ.setdefault("TORCH_HOME", str(DEV_CACHE / "torch"))
EASYOCR_DIR = DEV_CACHE / "easyocr"
for _p in (TMP,):
    _p.mkdir(parents=True, exist_ok=True)
os.environ["TEMP"] = os.environ["TMP"] = os.environ["TMPDIR"] = str(TMP)

USER_AGENT = "dog-video-engine-clipfinder/0.1 (personal faceless channel tool; credits every creator)"


@dataclass
class Settings:
    """Engine defaults. Override with CLI flags."""

    serper_queries_per_video: int = 150  # BUILD_GUIDE: serperQueriesPerVideo
    youtube_cc_first: bool = True  # ccFirst
    max_segments_per_source: int = 6
    max_segments_per_creator: int = 15
    max_segment_seconds: float = 5.0  # CLAUDE.md: every clip segment used in a video is at most 5 s
    min_shot_seconds: float = 1.0
    target_shots_per_tag: int = 5  # tags below this are reported as "too few"
    posts_per_tag_per_platform: int = 1  # round 1 (Serper)
    main_dog_posts: int = 20  # round 2: posts fetched from the main-dog candidate
    main_dog_candidates: int = 2
    youtube_videos_per_tag: int = 1
    youtube_tags: list[str] = field(default_factory=list)  # empty = all tags
    vimeo_videos: int = 4
    stock_per_pov: int = 1  # per stock lane (Pixabay and Coverr)
    stock_tries_per_query: int = 3  # candidates checked per stock search
    povs: list[str] = field(default_factory=list)  # empty = all POV cutaways
    preview_max_seconds: int = 240
    request_gap_seconds: float = 1.5  # pacing between calls to one host
    download_gap_seconds: float = 3.0  # pacing between downloads
    # YouTube as a main source (owner, 2026-11-25): about 1 download a minute, at most 60 per run;
    # a bot check pauses YouTube for 30 minutes while every other source keeps running.
    youtube_gap_seconds: float = 60.0
    youtube_max_downloads: int = 60
    youtube_pause_minutes: float = 30.0
    youtube_segments_per_video: int = 3


def load_env() -> dict[str, str]:
    from dotenv import dotenv_values

    vals = {k: v for k, v in dotenv_values(ROOT / ".env").items() if v}
    return vals


def load_pack(name: str) -> dict:
    path = ROOT / "src" / "packs" / name / "clipfinder.json"
    if not path.exists():
        raise SystemExit(f"Pack settings not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def read_json(path: Path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)
