"""Search lanes. Each returns candidate dicts; nothing is downloaded here.

candidate = {lane, platform, url, platform_id, handle, creator_name, creator_url, title,
             description, tag, query, license, license_url, extra}
"""
from __future__ import annotations

import re
from collections import Counter

from . import web
from .config import Settings

# ---------------------------------------------------------------- URL parsing
TIKTOK = re.compile(r"tiktok\.com/@([\w.\-]+)/video/(\d+)", re.I)
INSTA = re.compile(r"instagram\.com/(?:([\w.]+)/)?(?:reel|reels|p)/([\w\-]+)", re.I)
PIN = re.compile(r"pinterest\.[a-z.]+/pin/(?:[\w\-]*--)?(\d+)", re.I)
YT = re.compile(r"(?:youtube\.com/(?:watch\?v=|shorts/)|youtu\.be/)([\w\-]{11})", re.I)
VIMEO = re.compile(r"vimeo\.com/(?:video/)?(\d+)", re.I)
REDDIT = re.compile(r"reddit\.com/r/([\w]+)/comments/([a-z0-9]+)", re.I)
DAILY = re.compile(r"(?:dailymotion\.com/video/|dai\.ly/)([a-z0-9]+)", re.I)
FB = re.compile(r"facebook\.com/(?:(?:[\w.\-]+)/videos/(?:[\w.\-]+/)?(\d+)|watch/?\?v=(\d+)|reel/(\d+))", re.I)


def parse_post_url(url: str, title: str = "", snippet: str = "") -> dict | None:
    """Platform, post id and (when visible) creator handle from a post URL."""
    if m := TIKTOK.search(url):
        return {"platform": "tiktok", "platform_id": m.group(2), "handle": m.group(1),
                "url": f"https://www.tiktok.com/@{m.group(1)}/video/{m.group(2)}"}
    if m := INSTA.search(url):
        handle = m.group(1) if m.group(1) not in (None, "reel", "reels", "p") else None
        if not handle:
            hm = re.search(r"\(@([\w.]+)\)", title) or re.search(r"^([\w.]{3,30}) on Instagram", title) \
                 or re.search(r"@([\w.]{3,30})", title + " " + snippet)
            handle = hm.group(1) if hm else None
        return {"platform": "instagram", "platform_id": m.group(2), "handle": handle,
                "url": f"https://www.instagram.com/reel/{m.group(2)}/"}
    if m := PIN.search(url):
        return {"platform": "pinterest", "platform_id": m.group(1), "handle": None,
                "url": f"https://www.pinterest.com/pin/{m.group(1)}/"}
    if m := YT.search(url):
        return {"platform": "youtube", "platform_id": m.group(1), "handle": None,
                "url": f"https://www.youtube.com/watch?v={m.group(1)}"}
    if m := REDDIT.search(url):
        return {"platform": "reddit", "platform_id": m.group(2), "handle": None, "subreddit": m.group(1),
                "url": f"https://www.reddit.com/r/{m.group(1)}/comments/{m.group(2)}/"}
    if m := DAILY.search(url):
        return {"platform": "dailymotion", "platform_id": m.group(1), "handle": None,
                "url": f"https://www.dailymotion.com/video/{m.group(1)}"}
    if m := FB.search(url):
        vid = next(g for g in m.groups() if g)
        return {"platform": "facebook", "platform_id": vid, "handle": None, "url": url.split("&")[0]}
    if m := VIMEO.search(url):
        return {"platform": "vimeo", "platform_id": m.group(1), "handle": None, "url": f"https://vimeo.com/{m.group(1)}"}
    return None


# ---------------------------------------------------------------- Serper (Google results for IG / TikTok / Pinterest)
class SerperBudget(Exception):
    pass


def serper_query(q: str, env: dict, run, page: int = 1) -> list[dict]:
    if run.queries["serper"] >= run.settings.serper_queries_per_video:
        raise SerperBudget(f"Serper budget of {run.settings.serper_queries_per_video} queries used up")
    body = {"q": q, "num": 10, **({"page": page} if page > 1 else {})}  # page 1 keeps the old cache keys

    def call():
        return web.post_json("https://google.serper.dev/search", body=body,
                             headers={"X-API-KEY": env["SERPER_API_KEY"]})

    data, cached = web.cached_call("serper", {"endpoint": "search", **body}, call)
    run.count("serper", cached)
    return data.get("organic", []) + data.get("videos", [])


def serper_round1(pack: dict, subject: str, env: dict, run, subreddits: list[str] | None = None) -> list[dict]:
    """One Google search per tag and platform template. A template with {subreddit} runs once per
    subreddit in `subreddits` (breed subreddits); with none given, that platform is skipped."""
    out = []
    for tag, tv in pack["tags"].items():
        queries = []
        for platform, tmpl in pack["serper"]["platforms"].items():
            if "{subreddit}" in tmpl:
                queries += [(platform, tmpl.format(subject=subject, query=tv["query"], subreddit=r)) for r in subreddits or []]
            else:
                queries.append((platform, tmpl.format(subject=subject, query=tv["query"])))
        for platform, q in queries:
            try:
                hits = serper_query(q, env, run)
            except SerperBudget as e:
                run.log(f"  {e}")
                return out
            except Exception as e:  # network / API error: log and continue
                run.log(f"  serper error on '{q}': {e}")
                continue
            for h in hits:
                p = parse_post_url(h.get("link", ""), h.get("title", ""), h.get("snippet", ""))
                if not p or p["platform"] != platform:
                    continue
                out.append({**p, "lane": "serper", "tag": tag, "query": q, "title": h.get("title", ""),
                            "description": h.get("snippet", ""), "creator_name": None, "creator_url": None,
                            "license": None, "license_url": None, "extra": {}})
    return out


def main_dog_candidates(cands: list[dict], n: int) -> list[tuple[str, str, int]]:
    """Group round-1 hits by creator handle; the creators with the most distinct posts win."""
    seen = {(c["platform"], (c["handle"] or "").lower(), c["platform_id"]) for c in cands if c["handle"]}
    counts = Counter((p, h) for p, h, _ in seen)
    return [(p, h, k) for (p, h), k in counts.most_common() if k >= 2][:n]


def serper_creator_round(pack: dict, platform: str, handle: str, env: dict, run, *, pages: int = 1,
                         tags_first: list[str] | None = None) -> list[dict]:
    """One creator's posts through Google results: a plain search, then one per tag
    (tags_first first). Up to `pages` result pages per search; stops paging when a page adds nothing."""
    tmpl = pack["serper"]["creatorQueries"].get(platform)
    if not tmpl:
        return []
    out, seen = [], set()
    first = [t for t in (tags_first or []) if t in pack["tags"]]
    tag_order = first + [t for t in pack["tags"] if t not in first]
    queries = [(t, tmpl.format(handle=handle, query=pack["tags"][t]["query"])) for t in first] + \
              [(None, tmpl.format(handle=handle, query="").strip())] + \
              [(t, tmpl.format(handle=handle, query=pack["tags"][t]["query"])) for t in tag_order[len(first):]]
    for tag, q in queries:
        for page in range(1, pages + 1):
            try:
                hits = serper_query(q, env, run, page)
            except SerperBudget as e:
                run.log(f"  {e}")
                return out
            except Exception as e:
                run.log(f"  serper error on '{q}': {e}")
                break
            new = 0
            for h in hits:
                p = parse_post_url(h.get("link", ""), h.get("title", ""), h.get("snippet", ""))
                if p and p["platform"] == platform and (p["handle"] or handle).lower() == handle.lower():
                    p["handle"] = p["handle"] or handle
                    new += p["platform_id"] not in seen
                    seen.add(p["platform_id"])
                    out.append({**p, "lane": "serper-main-dog", "tag": tag, "query": q, "title": h.get("title", ""),
                                "description": h.get("snippet", ""), "creator_name": None, "creator_url": None,
                                "license": None, "license_url": None, "extra": {"main_dog_candidate": handle}})
            if not new:
                break
    return out


# ---------------------------------------------------------------- YouTube Data API v3
def _iso_dur(s: str) -> int:
    m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s or "")
    if not m:
        return 0
    d, h, mi, se = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + se


def youtube_search(q: str, env: dict, run, *, cc: bool, n: int = 10) -> list[dict]:
    params = {"part": "snippet", "q": q, "type": "video", "maxResults": n, "safeSearch": "strict",
              "videoEmbeddable": "true", "relevanceLanguage": "en"}
    if cc:
        params["videoLicense"] = "creativeCommon"

    def call():
        return web.get_json("https://www.googleapis.com/youtube/v3/search", params={**params, "key": env["YOUTUBE_API_KEY"]})

    data, cached = web.cached_call("youtube", {"endpoint": "search", **params}, call)
    run.count("youtube", cached, cost=100)
    ids = [it["id"]["videoId"] for it in data.get("items", []) if it.get("id", {}).get("videoId")]
    if not ids:
        return []
    vparams = {"part": "snippet,contentDetails,status", "id": ",".join(ids)}

    def call2():
        return web.get_json("https://www.googleapis.com/youtube/v3/videos", params={**vparams, "key": env["YOUTUBE_API_KEY"]})

    vdata, cached2 = web.cached_call("youtube", {"endpoint": "videos", **vparams}, call2)
    run.count("youtube", cached2, cost=1)
    out = []
    for v in vdata.get("items", []):
        sn, st = v["snippet"], v.get("status", {})
        lic = st.get("license")
        thumbs = sn.get("thumbnails", {})
        thumb = (thumbs.get("high") or thumbs.get("medium") or thumbs.get("default") or {}).get("url")
        out.append({"platform": "youtube", "platform_id": v["id"], "url": f"https://www.youtube.com/watch?v={v['id']}",
                    "handle": sn.get("channelTitle"), "creator_name": sn.get("channelTitle"),
                    "creator_url": f"https://www.youtube.com/channel/{sn.get('channelId')}",
                    "title": sn.get("title", ""), "description": sn.get("description", ""),
                    "license": "CC BY 3.0" if lic == "creativeCommon" else None,
                    "license_url": "https://creativecommons.org/licenses/by/3.0/" if lic == "creativeCommon" else None,
                    "extra": {"duration": _iso_dur(v.get("contentDetails", {}).get("duration")), "thumbnail": thumb,
                              "made_for_kids": st.get("madeForKids"), "channel_id": sn.get("channelId")},
                    "lane": "youtube", "query": q})
    return out


# ---------------------------------------------------------------- Vimeo (Creative Commons only, commercial-OK licenses)
VIMEO_OK = {"by": ("CC BY", "https://creativecommons.org/licenses/by/3.0/"),
            "by-sa": ("CC BY-SA", "https://creativecommons.org/licenses/by-sa/3.0/"),
            "cc0": ("CC0", "https://creativecommons.org/publicdomain/zero/1.0/")}


def vimeo_search(q: str, env: dict, run, n: int = 100) -> list[dict]:
    """Downloads only through the API's own download links, which exist only when the creator
    allows downloads AND the token has the 'Video Files' scope. Never through a login."""
    params = {"query": q, "filter": "CC", "per_page": n, "sort": "relevant",
              "fields": "uri,name,description,link,duration,license,width,height,user.name,user.link,"
                        "privacy.view,privacy.download,download.link,download.width,download.height,download.quality"}

    def call():
        return web.get_json("https://api.vimeo.com/videos", params=params,
                            headers={"Authorization": "bearer " + env["VIMEO_API_KEY"],
                                     "Accept": "application/vnd.vimeo.*+json;version=3.4"})

    data, cached = web.cached_call("vimeo", params, call)
    run.count("vimeo", cached)
    out = []
    for v in data.get("data", []):
        lic = (v.get("license") or "").lower()
        vid = v["uri"].rsplit("/", 1)[-1]
        user = v.get("user") or {}
        handle = (user.get("link") or "").rstrip("/").rsplit("/", 1)[-1] or user.get("name")
        item = {"platform": "vimeo", "platform_id": vid, "url": v.get("link") or f"https://vimeo.com/{vid}",
                "handle": handle, "creator_name": user.get("name"), "creator_url": user.get("link"),
                "title": v.get("name") or "", "description": v.get("description") or "",
                "license": None, "license_url": None, "lane": "vimeo", "query": q,
                "extra": {"duration": v.get("duration"), "vimeo_license": lic,
                          "creator_allows_download": bool((v.get("privacy") or {}).get("download"))}}
        links = sorted([d for d in (v.get("download") or []) if d.get("link") and (d.get("height") or 0) <= 1080],
                       key=lambda d: d.get("height") or 0, reverse=True)
        if links:
            item["extra"]["file_url"] = links[0]["link"]
        if lic in VIMEO_OK:
            item["license"], item["license_url"] = VIMEO_OK[lic]
        out.append(item)
    return out


# ---------------------------------------------------------------- stock: Pixabay and Coverr
def pixabay_search(q: str, env: dict, run, n: int = 10) -> list[dict]:
    params = {"q": q, "per_page": n, "safesearch": "true", "video_type": "film"}

    def call():
        return web.get_json("https://pixabay.com/api/videos/", params={**params, "key": env["PIXABAY_API_KEY"]})

    data, cached = web.cached_call("pixabay", params, call)
    run.count("pixabay", cached)
    out = []
    for h in data.get("hits", []):
        vids = h.get("videos", {})
        pick = next((vids[k] for k in ("large", "medium", "small") if vids.get(k, {}).get("url") and vids[k].get("width", 0) <= 1920), None)
        if not pick:
            continue
        out.append({"platform": "pixabay", "platform_id": str(h["id"]), "url": h["pageURL"], "handle": h.get("user"),
                    "creator_name": h.get("user"), "creator_url": f"https://pixabay.com/users/{h.get('user')}-{h.get('user_id')}/",
                    "title": h.get("tags", ""), "description": "", "license": "Pixabay Content License",
                    "license_url": "https://pixabay.com/service/license-summary/", "lane": "pixabay", "query": q,
                    "extra": {"duration": h.get("duration"), "file_url": pick["url"]}})
    return out


def pexels_search(q: str, env: dict, run, n: int = 15) -> list[dict]:
    """Pexels videos (free Pexels License, credited to the videographer). Needs PEXELS_API_KEY in .env."""
    params = {"query": q, "per_page": n, "orientation": "landscape"}

    def call():
        return web.get_json("https://api.pexels.com/videos/search", params=params,
                            headers={"Authorization": env["PEXELS_API_KEY"]})

    data, cached = web.cached_call("pexels", params, call)
    run.count("pexels", cached)
    out = []
    for h in data.get("videos", []):
        files = [f for f in h.get("video_files", []) if f.get("link") and (f.get("file_type") or "").endswith("mp4")
                 and 0 < (f.get("width") or 0) <= 1920]
        if not files:
            continue
        pick = max(files, key=lambda f: f["width"])
        u = h.get("user") or {}
        slug = (h.get("url") or "").rstrip("/").split("/")[-1]
        out.append({"platform": "pexels", "platform_id": str(h["id"]), "url": h.get("url"),
                    "handle": u.get("name") or "Pexels", "creator_name": u.get("name"), "creator_url": u.get("url"),
                    "title": slug.replace("-", " "), "description": "", "license": "Pexels License",
                    "license_url": "https://www.pexels.com/license/", "lane": "pexels", "query": q,
                    "extra": {"duration": h.get("duration"), "file_url": pick["link"]}})
    return out


def coverr_search(q: str, env: dict, run, n: int = 10) -> list[dict]:
    params = {"query": q, "urls": "true", "page_size": n}

    def call():
        return web.get_json("https://api.coverr.co/videos", params=params,
                            headers={"Authorization": "Bearer " + env["COVERR_API_KEY"]})

    data, cached = web.cached_call("coverr", params, call)
    run.count("coverr", cached)
    out = []
    for h in data.get("hits", []):
        if h.get("is_premium") or h.get("is_ai_generated"):
            continue
        urls = h.get("urls") or {}
        f = urls.get("mp4_download") or urls.get("mp4")
        if not f:
            continue
        cid = h.get("contributor_id")
        out.append({"platform": "coverr", "platform_id": str(h["id"]), "url": f"https://coverr.co/videos/{h.get('slug')}",
                    "handle": f"coverr-contributor-{cid}" if cid else "Coverr",
                    "creator_name": "Coverr" if not cid else f"Coverr contributor {cid}",
                    "creator_url": "https://coverr.co", "title": h.get("title", ""), "description": h.get("description", ""),
                    "license": "Coverr License", "license_url": "https://coverr.co/license", "lane": "coverr", "query": q,
                    "extra": {"duration": float(h.get("duration") or 0), "file_url": f, "coverr_id": h["id"],
                              "credit_note": "filmmaker not named by Coverr"}})
    return out


def coverr_report_download(coverr_id: str, env: dict) -> None:
    """Coverr asks API users to report each download."""
    try:
        web.session().patch(f"https://api.coverr.co/videos/{coverr_id}/stats/downloads",
                            headers={"Authorization": "Bearer " + env["COVERR_API_KEY"]}, timeout=15)
    except Exception:
        pass


# ---------------------------------------------------------------- manual inbox
def links_inbox(path) -> list[dict]:
    out = []
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        url, *rest = line.split()
        p = parse_post_url(url)
        if not p:
            out.append({"platform": "other", "platform_id": re.sub(r"\W+", "_", url)[-40:], "url": url, "handle": None})
            p = out.pop()
        out.append({**p, "lane": "links-inbox", "tag": rest[0] if rest else None, "query": "manual link",
                    "title": "", "description": "", "creator_name": None, "creator_url": None,
                    "license": None, "license_url": None, "extra": {}})
    return out


__all__ = ["Settings"]
