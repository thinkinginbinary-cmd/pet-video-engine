"""Platform pauses that outlive a run (cache/platform_pauses.json).

When a platform shows a bot check, we do not work around it: that platform is paused for a fixed
time (YouTube: 30 minutes, set by the owner) and every other source keeps running. A later run, or
the same run once the time has passed, uses it again. Never cookies, logins or bot-check workarounds:
a pause is only waiting.
"""
from __future__ import annotations

import datetime as dt
import time

from .config import CACHE, read_json, write_json

FILE = CACHE / "platform_pauses.json"


def _load() -> dict:
    return read_json(FILE, {}) or {}


def pause(platform: str, minutes: float, reason: str) -> float:
    """Pauses a platform; returns the time it may be used again (epoch seconds)."""
    until = time.time() + minutes * 60
    data = _load()
    data[platform] = {"until": until, "until_text": f"{dt.datetime.fromtimestamp(until):%Y-%m-%d %H:%M}",
                      "reason": reason[:300]}
    write_json(FILE, data)
    return until


def paused_until(platform: str) -> float:
    """0 when the platform may be used now, else the epoch time its pause ends."""
    p = _load().get(platform)
    if not p:
        return 0.0
    if p["until"] <= time.time():
        data = _load()
        data.pop(platform, None)
        write_json(FILE, data)
        return 0.0
    return float(p["until"])


def status() -> dict:
    return {k: v for k, v in _load().items() if v["until"] > time.time()}
