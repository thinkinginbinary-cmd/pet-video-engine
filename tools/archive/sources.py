"""Archive image sources: open-access collections first, web image search last.

Each search returns candidates as dicts:
  {source, query, title, thumb, full, page, creator, date, license, license_url, width, height, raw_credit}
No logins, no cookies, honest user agent, paced requests (CLAUDE.md). Keys come from .env and are never logged.
"""
from __future__ import annotations

import html
import json
import os
import re
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
UA = "DogVideoEngineArchive/1.0 (open-access archive image research; personal documentary project)"
_last: dict[str, float] = {}
GAP = {"commons": 1.0, "loc": 3.0, "ia": 1.5, "si": 2.5, "met": 1.0, "aic": 1.0, "serper": 1.0, "cma": 1.0}


def env(name: str) -> str | None:
    if os.environ.get(name):
        return os.environ[name]
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.startswith(name + "="):
                return line.split("=", 1)[1].strip() or None
    return None


def _get(src: str, url: str, **kw):
    wait = _last.get(src, 0) + GAP.get(src, 1.0) - time.time()
    if wait > 0:
        time.sleep(wait)
    _last[src] = time.time()
    kw.setdefault("timeout", 40)
    kw.setdefault("headers", {})["User-Agent"] = UA
    for attempt in range(3):
        try:
            r = requests.get(url, **kw) if "json_body" not in kw else None
            if r is not None and r.status_code in (429, 503) and attempt < 2:
                time.sleep(10 * (attempt + 1))
                continue
            return r
        except requests.RequestException:
            if attempt == 2:
                return None
            time.sleep(4)
    return None


def _strip(s) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", str(s or ""))).strip()


def commons(q: str, n: int = 20) -> list[dict]:
    """Wikimedia Commons files. commons.wikimedia.org itself does not answer on this network, so the search goes
    through Wikimedia's public API gateway (api.wikimedia.org) and file details through en.wikipedia.org's API,
    which serves Commons files as its shared repository. Same files, same licence data; nothing is bypassed."""
    r = _get("commons", "https://api.wikimedia.org/core/v1/commons/search/page", params={"q": f"{q} filetype:bitmap", "limit": min(50, n)})
    if not r or r.status_code != 200:
        return []
    titles = [p["title"] for p in r.json().get("pages", []) if p["title"].startswith("File:")][:n]
    return commons_files(titles, q)


def commons_files(titles: list[str], q: str = "") -> list[dict]:
    out = []
    for i in range(0, len(titles), 40):
        r = _get("commons", "https://en.wikipedia.org/w/api.php", params={
            "action": "query", "format": "json", "titles": "|".join(titles[i:i + 40]), "prop": "imageinfo",
            "iiprop": "url|size|extmetadata|mime", "iiurlwidth": 900})
        if not r or r.status_code != 200:
            continue
        for p in (r.json().get("query") or {}).get("pages", {}).values():
            ii = (p.get("imageinfo") or [{}])[0]
            if not ii.get("mime", "").startswith("image/") or ii.get("mime") in ("image/svg+xml",):
                continue
            md = ii.get("extmetadata") or {}
            g = lambda k: _strip((md.get(k) or {}).get("value"))
            out.append({"source": "wikimedia_commons", "query": q, "title": p.get("title", "").removeprefix("File:"),
                        "thumb": ii.get("thumburl"), "full": ii.get("url"),
                        "page": "https://commons.wikimedia.org/wiki/" + p.get("title", "").replace(" ", "_"),
                        "creator": g("Artist"), "date": g("DateTimeOriginal") or g("DateTime"), "license": g("LicenseShortName"),
                        "license_url": g("LicenseUrl"), "width": ii.get("width"), "height": ii.get("height"),
                        "description": g("ImageDescription")[:400], "raw_credit": g("Credit")[:200]})
    return out


def loc(q: str, n: int = 20) -> list[dict]:
    r = _get("loc", "https://www.loc.gov/photos/", params={"q": q, "fo": "json", "c": n})
    if not r or r.status_code != 200:
        return []
    out = []
    for it in r.json().get("results", []):
        imgs = it.get("image_url") or []
        if not imgs:
            continue
        full = imgs[-1].split("#")[0]
        out.append({"source": "library_of_congress", "query": q, "title": it.get("title", ""), "thumb": imgs[0].split("#")[0],
                    "full": full, "page": it.get("url") or it.get("id"), "creator": ", ".join(it.get("contributor") or [])[:200],
                    "date": it.get("date", ""), "license": "; ".join(it.get("rights") or [])[:200] if isinstance(it.get("rights"), list) else str(it.get("rights") or "")[:200],
                    "license_url": "", "width": None, "height": None, "description": " ".join(it.get("description") or [])[:400]})
    return out


def internet_archive(q: str, n: int = 20) -> list[dict]:
    r = _get("ia", "https://archive.org/advancedsearch.php", params={
        "q": f"({q}) AND mediatype:image", "fl[]": ["identifier", "title", "creator", "date", "licenseurl", "rights"],
        "rows": n, "output": "json"})
    if not r or r.status_code != 200:
        return []
    out = []
    for d in r.json().get("response", {}).get("docs", []):
        ident = d["identifier"]
        out.append({"source": "internet_archive", "query": q, "title": _strip(d.get("title")), "thumb": f"https://archive.org/services/img/{ident}",
                    "full": None, "ia_id": ident, "page": f"https://archive.org/details/{ident}",
                    "creator": _strip(d.get("creator")), "date": str(d.get("date", "")), "license": _strip(d.get("rights"))[:200],
                    "license_url": d.get("licenseurl", ""), "width": None, "height": None, "description": ""})
    return out


def ia_full(c: dict) -> str | None:
    """The largest JPEG/PNG file of an Internet Archive image item."""
    r = _get("ia", f"https://archive.org/metadata/{c['ia_id']}")
    if not r or r.status_code != 200:
        return None
    files = [f for f in r.json().get("files", []) if re.search(r"\.(jpe?g|png|tif?f)$", f.get("name", ""), re.I)
             and "thumb" not in f.get("name", "").lower()]
    if not files:
        return None
    f = max(files, key=lambda f: int(f.get("size") or 0) if not f["name"].lower().endswith(("tif", "tiff")) else 0)
    return f"https://archive.org/download/{c['ia_id']}/{requests.utils.quote(f['name'])}"


def smithsonian(q: str, n: int = 20) -> list[dict]:
    key = env("SMITHSONIAN_API_KEY") or "DEMO_KEY"  # api.data.gov demo key: small hourly limit, no sign-up
    r = _get("si", "https://api.si.edu/openaccess/api/v1.0/search", params={"q": q, "rows": n, "api_key": key})
    if not r or r.status_code != 200:
        return []
    out = []
    for row in (r.json().get("response") or {}).get("rows", []):
        c = row.get("content") or {}
        dn = c.get("descriptiveNonRepeating") or {}
        media = ((dn.get("online_media") or {}).get("media")) or []
        for m in media[:3]:
            if m.get("type") != "Images":
                continue
            usage = (m.get("usage") or {}).get("access", "")
            res = {x.get("label"): x.get("content") for x in (m.get("resources") or [])}
            full = res.get("High-resolution JPEG") or res.get("Screen Image") or m.get("content")
            out.append({"source": "smithsonian_open_access", "query": q, "title": row.get("title", ""),
                        "thumb": m.get("thumbnail") or full, "full": full, "page": dn.get("record_link") or dn.get("guid"),
                        "creator": dn.get("data_source", ""), "date": "", "license": usage, "license_url": "",
                        "width": None, "height": None, "description": ""})
    return out


def met(q: str, n: int = 12) -> list[dict]:
    r = _get("met", "https://collectionapi.metmuseum.org/public/collection/v1/search", params={"hasImages": "true", "q": q})
    if not r or r.status_code != 200:
        return []
    out = []
    for oid in (r.json().get("objectIDs") or [])[:n]:
        o = _get("met", f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{oid}")
        if not o or o.status_code != 200:
            continue
        o = o.json()
        if not o.get("isPublicDomain") or not o.get("primaryImage"):
            continue
        out.append({"source": "met_museum_open_access", "query": q, "title": o.get("title", ""), "thumb": o.get("primaryImageSmall"),
                    "full": o.get("primaryImage"), "page": o.get("objectURL"), "creator": o.get("artistDisplayName", ""),
                    "date": o.get("objectDate", ""), "license": "Public domain (CC0)", "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
                    "width": None, "height": None, "description": o.get("medium", "")})
    return out


def artic(q: str, n: int = 15) -> list[dict]:
    r = _get("aic", "https://api.artic.edu/api/v1/artworks/search", params={
        "q": q, "limit": n, "fields": "id,title,image_id,artist_display,date_display,is_public_domain"})
    if not r or r.status_code != 200:
        return []
    out = []
    for o in r.json().get("data", []):
        if not o.get("is_public_domain") or not o.get("image_id"):
            continue
        base = f"https://www.artic.edu/iiif/2/{o['image_id']}/full"
        out.append({"source": "art_institute_chicago_open_access", "query": q, "title": o.get("title", ""), "thumb": f"{base}/400,/0/default.jpg",
                    "full": f"{base}/1686,/0/default.jpg", "page": f"https://www.artic.edu/artworks/{o['id']}",
                    "creator": o.get("artist_display", ""), "date": o.get("date_display", ""), "license": "Public domain (CC0)",
                    "license_url": "https://creativecommons.org/publicdomain/zero/1.0/", "width": None, "height": None, "description": ""})
    return out


def cleveland(q: str, n: int = 15) -> list[dict]:
    r = _get("cma", "https://openaccess-api.clevelandart.org/api/artworks/", params={"q": q, "has_image": 1, "cc0": 1, "limit": n})
    if not r or r.status_code != 200:
        return []
    out = []
    for o in r.json().get("data", []):
        im = (o.get("images") or {}).get("web") or {}
        if not im.get("url"):
            continue
        out.append({"source": "cleveland_museum_open_access", "query": q, "title": o.get("title", ""), "thumb": im["url"],
                    "full": ((o.get("images") or {}).get("print") or im).get("url"), "page": o.get("url"),
                    "creator": "; ".join(c.get("description", "") for c in o.get("creators") or [])[:200],
                    "date": o.get("creation_date", ""), "license": "CC0", "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
                    "width": None, "height": None, "description": ""})
    return out


def serper_images(q: str, n: int = 20) -> list[dict]:
    key = env("SERPER_API_KEY")
    if not key:
        return []
    wait = _last.get("serper", 0) + GAP["serper"] - time.time()
    if wait > 0:
        time.sleep(wait)
    _last["serper"] = time.time()
    try:
        r = requests.post("https://google.serper.dev/images", json={"q": q, "num": n}, timeout=40,
                          headers={"X-API-KEY": key, "Content-Type": "application/json", "User-Agent": UA})
    except requests.RequestException:
        return []
    if r.status_code != 200:
        return []
    out = []
    for it in r.json().get("images", [])[:n]:
        out.append({"source": "web_image_search", "query": q, "title": it.get("title", ""), "thumb": it.get("thumbnailUrl") or it.get("imageUrl"),
                    "full": it.get("imageUrl"), "page": it.get("link"), "creator": it.get("source", ""), "date": "",
                    "license": "unknown (found by web image search; credit and takedown on request)", "license_url": "",
                    "width": it.get("imageWidth"), "height": it.get("imageHeight"), "description": ""})
    return out


SOURCES = {"commons": commons, "loc": loc, "ia": internet_archive, "si": smithsonian, "met": met, "aic": artic,
           "cma": cleveland, "serper": serper_images}
