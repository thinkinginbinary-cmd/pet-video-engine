"""Source records, the never-use list and the takedown log.

Every downloaded file has a source record (library/clips/<source_id>/source.json):
platform, URL, creator handle, date found, permission status and license.
"""
from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

from .config import CLIPS, REJECTS_FILE, SOURCES_FILE, TAKEDOWNS_FILE, read_json, write_json

PERMISSION_VALUES = ("none", "asked", "granted")


def today() -> str:
    return dt.date.today().isoformat()


def norm_handle(h: str | None) -> str:
    return (h or "").strip().lstrip("@").lower()


def norm_url(u: str) -> str:
    u = u.strip().split("?")[0].split("#")[0].rstrip("/").lower()
    return re.sub(r"^https?://(www\.|m\.|vm\.)?", "", u)


def new_source(*, source_id: str, lane: str, platform: str, url: str, creator_handle: str | None,
               creator_name: str | None = None, creator_url: str | None = None, title: str = "",
               license: str | None = None, license_url: str | None = None, query: str = "",
               tag_hint: str | None = None, extra: dict | None = None) -> dict:
    return {
        "source_id": source_id,
        "lane": lane,
        "platform": platform,
        "url": url,
        "creator_handle": creator_handle,
        "creator_name": creator_name,
        "creator_url": creator_url,
        "title": title,
        "date_found": today(),
        "permission_status": "none",
        "license": license,
        "license_url": license_url,
        "query": query,
        "tag_hint": tag_hint,
        "removed": False,
        **(extra or {}),
    }


def source_dir(source_id: str) -> Path:
    return CLIPS / source_id


def load_source(source_id: str) -> dict | None:
    return read_json(source_dir(source_id) / "source.json")


def save_source(rec: dict) -> None:
    write_json(source_dir(rec["source_id"]) / "source.json", rec)


def all_sources() -> list[dict]:
    out = []
    if CLIPS.exists():
        for p in sorted(CLIPS.glob("*/source.json")):
            out.append(read_json(p))
    return out


class NeverUse:
    """Checks the never-use list (sources.json) plus every takedown."""

    def __init__(self):
        cfg = read_json(SOURCES_FILE, {})
        self.creators = {norm_handle(c) for c in cfg.get("blockedCreators", [])}
        self.broadcast = [w.lower() for w in cfg.get("broadcasterWords", [])]
        self.phrases = [p.lower() for p in cfg.get("licensingPhrases", [])]
        self.urls = {norm_url(u) for u in cfg.get("blockedUrls", [])}
        for e in read_json(TAKEDOWNS_FILE, {"entries": []})["entries"]:
            if e.get("handle"):
                self.creators.add(norm_handle(e["handle"]))
            if e.get("url"):
                self.urls.add(norm_url(e["url"]))

    def check(self, *, url: str = "", handle: str | None = None, creator_name: str | None = None,
              title: str = "", description: str = "") -> str | None:
        """Returns a reason string if the source must not be used, else None."""
        if url and norm_url(url) in self.urls:
            return "URL is on the never-use / takedown list"
        for who in (handle, creator_name):
            w = norm_handle(who)
            if not w:
                continue
            squashed = re.sub(r"[^a-z0-9]", "", w)
            for c in self.creators:
                cs = re.sub(r"[^a-z0-9]", "", c)
                if w == c or (len(cs) >= 4 and cs == squashed):
                    return f"creator '{who}' is on the never-use / takedown list"
                if len(cs) >= 6 and cs in squashed:
                    return f"creator '{who}' looks like blocked company '{c}'"
            for b in self.broadcast:
                if re.search(rf"\b{re.escape(b)}\b", w):
                    return f"creator '{who}' looks like a TV/news broadcaster ('{b}')"
        text = f"{title}\n{description}".lower()
        for p in self.phrases:
            if p in text:
                return f"description mentions licensing ('{p}')"
        for c in self.creators:
            if len(c) >= 6 and re.search(rf"\b{re.escape(c)}\b", text):
                return f"title/description mentions blocked company '{c}'"
        return None


def add_takedown(target: str, note: str = "") -> dict:
    data = read_json(TAKEDOWNS_FILE, {"entries": []})
    entry = {"date": today(), "note": note}
    if re.match(r"^https?://", target.strip()):
        entry["url"] = target.strip()
    else:
        entry["handle"] = norm_handle(target)
    data["entries"].append(entry)
    write_json(TAKEDOWNS_FILE, data)
    return entry


# ---------------------------------------------------------------- shots rejected by hand
def load_rejects() -> dict[str, str]:
    """shot_id -> reason, for every shot the owner rejected after looking at it."""
    return {e["shot_id"]: e.get("reason", "") for e in read_json(REJECTS_FILE, {"entries": []})["entries"]}


def add_rejects(shot_ids: list[str], reason: str) -> list[str]:
    """Adds shots to rejected_shots.json. They are left out of the catalog, picks and every later run."""
    data = read_json(REJECTS_FILE, {"_about": "Shots rejected by hand after review. Add with: clipfinder reject "
                                              "<shot_id> ... --reason '...'. They are never kept or picked again.",
                                    "entries": []})
    have = {e["shot_id"] for e in data["entries"]}
    added = [s for s in shot_ids if s not in have]
    data["entries"] += [{"shot_id": s, "date": today(), "reason": reason} for s in added]
    write_json(REJECTS_FILE, data)
    return added
