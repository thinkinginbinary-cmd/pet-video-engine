"""Paced, cached web requests with an honest user agent.

Every API answer is cached on disk (cache/search/<lane>/), so the same query
is never paid for twice. Keys are never written to the cache or logs.
"""
from __future__ import annotations

import hashlib
import json
import time
from urllib.parse import urlparse

import requests

from .config import SEARCH_CACHE, USER_AGENT, read_json, write_json

_last_call: dict[str, float] = {}
_session = requests.Session()
_session.headers["User-Agent"] = USER_AGENT


def pace(host: str, gap: float) -> None:
    now = time.time()
    wait = _last_call.get(host, 0) + gap - now
    if wait > 0:
        time.sleep(wait)
    _last_call[host] = time.time()


def cache_key(lane: str, request: dict) -> str:
    blob = json.dumps(request, sort_keys=True).encode()
    return f"{lane}/{hashlib.sha1(blob).hexdigest()[:20]}"


def cached_call(lane: str, request: dict, fn, gap: float = 1.5):
    """request: a description WITHOUT secrets (used as the cache key).
    fn: does the real call and returns parsed JSON. Returns (data, was_cached)."""
    key = cache_key(lane, request)
    path = SEARCH_CACHE / f"{key}.json"
    hit = read_json(path)
    if hit is not None:
        return hit["response"], True
    pace(lane, gap)
    data = fn()
    write_json(path, {"request": request, "fetched": time.strftime("%Y-%m-%d %H:%M:%S"), "response": data})
    return data, False


def get_json(url: str, *, params=None, headers=None, timeout=30):
    r = _session.get(url, params=params, headers=headers or {}, timeout=timeout)
    if r.status_code >= 400:
        raise RuntimeError(f"{urlparse(url).netloc} answered HTTP {r.status_code}: {r.text[:200]}")
    return r.json()


def post_json(url: str, *, body=None, headers=None, timeout=30):
    r = _session.post(url, json=body, headers=headers or {}, timeout=timeout)
    if r.status_code >= 400:
        raise RuntimeError(f"{urlparse(url).netloc} answered HTTP {r.status_code}: {r.text[:200]}")
    return r.json()


def download_file(url: str, dest, *, headers=None, gap: float = 2.0) -> None:
    pace(urlparse(url).netloc, gap)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with _session.get(url, headers=headers or {}, stream=True, timeout=120) as r:
        r.raise_for_status()
        tmp = dest.with_suffix(dest.suffix + ".part")
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(1 << 16):
                f.write(chunk)
        tmp.replace(dest)


def session() -> requests.Session:
    return _session
