"""Facebook pages whose videos are mostly text-overlay compilations (owner rule, 2026-11-27): skipped.

A page goes on the list when at least half of its shots that reached the text check (the dog shots; title cards
are already dropped by CLIP) were rejected for on-screen text (EasyOCR or Gemini). The list lives in cache/text_overlay_pages.json, is rebuilt from every run
log on each breed run, and grows as runs find more such pages. Candidates from a listed page are never downloaded.
"""
from __future__ import annotations

import re
from collections import defaultdict
from urllib.parse import urlparse

from .config import CACHE, OUT, read_json, write_json
from .records import load_source

PATH = CACHE / "text_overlay_pages.json"
MIN_SHOTS = 3
SHARE = 0.5
_LINE = re.compile(r"\s(facebook-\S+?)_\d\d: (kept|rejected|not kept) \((.*)")


def page_of(url: str) -> str | None:
    """'DogumentaryTV' for https://www.facebook.com/DogumentaryTV/videos/..., None for watch/reel links."""
    u = urlparse(url)
    if "facebook.com" not in u.netloc:
        return None
    parts = [p for p in u.path.split("/") if p]
    if len(parts) >= 2 and parts[1] == "videos" and parts[0] not in ("watch", "reel", "share"):
        return parts[0].lower()
    return None


def rebuild(log=print) -> set[str]:
    shots: dict[str, list[bool]] = defaultdict(list)  # source -> [rejected for text?]
    seen: set[str] = set()
    for f in (OUT / "clipfinder").glob("*/run.log"):
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            m = _LINE.search(line)
            if not m:
                continue
            key = m.group(0).split(":")[0].strip()
            if key in seen:
                continue
            seen.add(key)
            if m.group(2) == "rejected" and m.group(3).startswith(("CLIP", "breed check")):
                continue  # dropped before the text check
            shots[m.group(1)].append(m.group(2) == "rejected" and "text or watermark" in m.group(3))
    per_page: dict[str, list[bool]] = defaultdict(list)
    for sid, flags in shots.items():
        rec = load_source(sid)
        page = page_of(rec["url"]) if rec else None
        if page:
            per_page[page] += flags
    old = read_json(PATH, {"pages": {}})["pages"]
    pages = dict(old)
    for page, flags in per_page.items():
        if len(flags) >= MIN_SHOTS and sum(flags) / len(flags) >= SHARE:
            if page not in pages:
                log(f"  facebook page '{page}' skipped from now on: {sum(flags)} of {len(flags)} shots had text on screen")
            pages[page] = {"shots": len(flags), "withText": sum(flags)}
    write_json(PATH, {"rule": "Facebook pages whose videos are mostly text-overlay compilations are skipped",
                      "pages": pages})
    return set(pages)


def skip(c: dict, pages: set[str]) -> bool:
    return c.get("platform") == "facebook" and page_of(c.get("url", "")) in pages
