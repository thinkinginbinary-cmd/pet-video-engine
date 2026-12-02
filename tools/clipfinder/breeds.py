"""many_dogs mode: find footage per breed, and keep only shots that pass the breed check.

For each breed the run goes through the sources in the pack's order and stops once the
breed has `target` good shots in the library:
  0. Free stock video first (Pexels, Pixabay, Coverr): HD, no logos or text; other sources wait until
     the stock candidates are used up.
  1. Wikimedia Commons: breed photos and videos under a free license (CC0, public domain,
     CC BY, CC BY-SA), credited to their authors. Photos are animated later (pan and zoom).
  2. Stock: Pixabay and Coverr breed footage.
  3. Instagram and Pinterest through Serper (Google results), per breed and tag.
Every shot is checked like any other (real dog, no text or watermark, dog detected) and,
in addition, by the breed check: CLIP must rank the searched breed first among look-alikes.

Never logs in, never uses cookies, never works around a block: a source that cannot be
reached or that blocks is stopped for the run and listed in the report.
Everything about breeds (names, searches, look-alikes) comes from the pack.
"""
from __future__ import annotations

import hashlib

import html
import re
import time
from collections import Counter, deque

import requests

from . import download, lanes, library, overlay_pages, pauses, vision, web
from .config import OUT, Settings, load_env, load_pack, read_json, write_json
from .credits import build_credits
from .process import process_pending
from .records import NeverUse, load_rejects, load_source
from .download import BotCheck
from .run import Run, _write_run_json, fetch
from .youtube_breed import YtGate, fetch_youtube, youtube_breed_candidates
from .sheets import contact_sheet

COMMONS_API = "https://en.wikipedia.org/w/api.php"  # Commons files via the shared repository
COMMONS_SEARCH = "https://api.wikimedia.org/core/v1/commons/search/page"
FREE_LICENSE = re.compile(r"^(cc0|cc[- ]zero|public domain|pd\b|pd-|cc[- ]by(-sa)?( [\d.]+)?$)", re.I)
VIDEO_MIME = ("video/webm", "video/ogg", "video/mp4")
PHOTO_MIME = ("image/jpeg", "image/png", "image/webp")
MAX_COMMONS_VIDEO_BYTES = 80 * 2**20
ALL_BREED_LANES = ["stock", "wikimedia", "serper", "youtube"]
STOCK = ("pexels", "pixabay", "coverr")  # free stock video sites, searched and downloaded first


def _plain(htmltext: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", htmltext or "")).strip()


# ---------------------------------------------------------------- Wikimedia Commons
def _commons_query(params: dict, run: Run) -> list[dict]:
    """File details (imageinfo) for Commons files. commons.wikimedia.org does not answer on this network, so
    details come from en.wikipedia.org's API, which serves Commons files as its shared repository."""
    full = {"action": "query", "format": "json", "prop": "imageinfo",
            "iiprop": "url|mime|size|extmetadata", "iiurlwidth": "1920", **params}

    def call():
        return web.get_json(COMMONS_API, params=full)

    data, cached = web.cached_call("wikimedia", full, call)
    run.count("wikimedia", cached)
    pages = list((data.get("query") or {}).get("pages", {}).values())
    for p in pages:  # shared-repository files have no local page id: use a stable id from the title
        p.setdefault("pageid", int(hashlib.sha1(p.get("title", "").encode()).hexdigest()[:12], 16))
    return pages


def _commons_titles(q: str, run: Run, limit: int) -> list[str]:
    """File titles from Commons' search, through Wikimedia's public API gateway (api.wikimedia.org)."""
    params = {"q": q, "limit": str(min(100, limit))}

    def call():
        return web.get_json(COMMONS_SEARCH, params=params)

    data, cached = web.cached_call("wikimedia", {"gateway": 1, **params}, call)
    run.count("wikimedia", cached)
    return [p["title"] for p in (data or {}).get("pages", []) if p.get("title", "").startswith("File:")]


def commons_search(breed_key: str, breed: dict, run: Run, limit: int = 60) -> list[dict]:
    """Free-license photos and videos of a breed from its Commons categories and a file search."""
    cfg = breed.get("commons", {})
    titles: list[str] = []
    for cat in cfg.get("categories", []):
        titles += _commons_titles("incategory:" + cat.removeprefix("Category:").replace(" ", "_"), run, limit)
    if cfg.get("search"):
        for ft in ("video", "bitmap"):
            titles += _commons_titles(f"{cfg['search']} filetype:{ft}", run, limit)
    titles = list(dict.fromkeys(titles))
    pages: dict[int, dict] = {}
    for i in range(0, len(titles), 40):
        for p in _commons_query({"titles": "|".join(titles[i:i + 40])}, run):
            pages[p["pageid"]] = p
    out, skipped = [], Counter()
    for p in pages.values():
        ii = (p.get("imageinfo") or [{}])[0]
        meta = ii.get("extmetadata") or {}
        lic = _plain(meta.get("LicenseShortName", {}).get("value", ""))
        artist = _plain(meta.get("Artist", {}).get("value", ""))
        mime = ii.get("mime", "")
        if not FREE_LICENSE.match(lic):
            skipped[f"license '{lic or 'unknown'}'"] += 1
            continue
        if not artist:
            skipped["no author to credit"] += 1
            continue
        if mime in VIDEO_MIME:
            if (ii.get("size") or 0) > MAX_COMMONS_VIDEO_BYTES:
                skipped["video file too big"] += 1
                continue
            url, ext, media = ii["url"], "." + ii["url"].rsplit(".", 1)[-1].lower(), "video"
        elif mime in PHOTO_MIME:
            url, ext, media = ii.get("thumburl") or ii["url"], ".jpg" if "jpeg" in mime else "." + mime.split("/")[1], "photo"
        else:
            skipped[f"file type {mime}"] += 1
            continue
        out.append({"lane": "wikimedia", "platform": "wikimedia", "platform_id": str(p["pageid"]),
                    "url": "https://commons.wikimedia.org/wiki/" + p.get("title", "").replace(" ", "_"),
                    "handle": artist[:80], "creator_name": artist[:80], "creator_url": None,
                    "title": p.get("title", ""), "description": _plain(meta.get("ImageDescription", {}).get("value", ""))[:500],
                    "license": lic, "license_url": _plain(meta.get("LicenseUrl", {}).get("value", "")) or None,
                    "breed": breed_key, "query": f"Commons: {breed['name']}",
                    "extra": {"file_url": url, "ext": ext, "media": media, "duration": 0}})
    for why, n in skipped.items():
        run.log(f"  wikimedia: skipped {n} file(s): {why}")
    # Videos first (real motion), then photos.
    out.sort(key=lambda c: c["extra"]["media"] != "video")
    return out


# ---------------------------------------------------------------- stock and Serper, per breed
def stock_breed_candidates(pack: dict, breed_key: str, breed: dict, env: dict, run: Run) -> list[dict]:
    out = []
    # The breed's own search words (several names people use), then the pack's templates on the main name.
    qs = list(breed.get("stockQueries") or [])
    qs += [t.format(subject=breed["query"]) for t in pack.get("stockSubject", {}).get("queries", ["{subject}"])]
    qs = list(dict.fromkeys(q.strip() for q in qs))
    sites = (("pexels", lanes.pexels_search), ("pixabay", lanes.pixabay_search), ("coverr", lanes.coverr_search))
    for q in qs:
        for name, fn in sites:
            if name in run.stopped or (name == "pexels" and not env.get("PEXELS_API_KEY")):
                continue
            try:
                found = fn(q, env, run)
            except Exception as e:
                run.log(f"  {name} error: {e}")
                continue
            for c in found:
                if (c["extra"].get("duration") or 0) > 60:
                    continue
                if any(o["platform"] == c["platform"] and o["platform_id"] == c["platform_id"] for o in out):
                    continue  # the same video found by another search word
                c.update(breed=breed_key, why=f"{name} search '{q}' for {breed['name']}")
                out.append(c)
    return out


def serper_breed_candidates(pack: dict, breed_key: str, breed: dict, env: dict, run: Run) -> list[dict]:
    cands = lanes.serper_round1(pack, breed["query"], env, run, subreddits=breed.get("subreddits"))
    seen, out = set(), []
    for c in cands:
        if c["platform_id"] in seen:
            continue
        seen.add(c["platform_id"])
        c.update(breed=breed_key, why=f"Google result for '{c['query']}'")
        out.append(c)
    return out


# ---------------------------------------------------------------- the run
PER_SOURCE = 3  # shots kept / counted per source video in breed runs
MIN_SHORT_SIDE = 720  # the final's quality gate (no clip under 720p): smaller shots don't count toward a target


def breed_shots(breed_key: str) -> list[dict]:
    """Library shots that passed the breed check for this breed and are usable sharp in the final (720p or better;
    rejected and removed ones left out). Smaller ones stay in the library for blurred backgrounds only."""
    ok = [m for m in library.load_catalog() if m.get("breed") == breed_key and m["kind"] == "subject"
          and (m.get("media") == "photo" or min(m.get("width", 0), m.get("height", 0)) >= MIN_SHORT_SIDE)]
    # Variety (owner, 2026-12-02): at most PER_SOURCE shots of one source video count toward a target, so a
    # breed with five shots from one video keeps searching for others.
    per: Counter = Counter()
    out = []
    for m in ok:
        if per[m["source_id"]] < PER_SOURCE:
            per[m["source_id"]] += 1
            out.append(m)
    return out


def find_breeds(pack_name: str, breed_keys: list[str], run_id: str, s: Settings, *, target: int,
                lane_names: list[str], max_downloads: int, targets: dict[str, int] | None = None,
                budget_min: float = 90.0) -> Run:
    """targets: shots wanted per breed (from the script, plan/shot_targets.py); others use `target`.
    budget_min: the whole run's time budget. Each breed gets an equal share of what is left, so no breed
    waits on another; when a share runs out the run moves on with what it has (owner rule, 2026-11-27)."""
    t_end = time.time() + budget_min * 60
    targets = targets or {}
    s.max_segments_per_source = min(s.max_segments_per_source, PER_SOURCE)  # variety: 3 shots per source video
    pack = load_pack(pack_name)
    env = load_env()
    never = NeverUse()
    run = Run(run_id, s)
    unknown = [b for b in breed_keys if b not in pack.get("breeds", {})]
    if unknown:
        raise SystemExit(f"Not in the pack's breed list: {', '.join(unknown)}. Add them to src/packs/{pack_name}/clipfinder.json")
    run.log(f"Breed run '{run_id}' (many_dogs): {', '.join(breed_keys)}; targets "
            f"{', '.join(f'{k} {targets.get(k, target)}' for k in breed_keys)}; time budget {budget_min:.0f} min; "
            f"sources: {', '.join(lane_names)}")
    text_pages = overlay_pages.rebuild(run.log)

    if any(l in lane_names for l in ("serper", "youtube")):
        download.update_ytdlp(run.log)  # before every run that downloads with yt-dlp
    gate = YtGate(run)
    for bi, key in enumerate(breed_keys):
        breed = pack["breeds"][key]
        target_all = target
        target = targets.get(key, target_all)
        breed_end = time.time() + max(0.0, t_end - time.time()) / (len(breed_keys) - bi)
        have = len(breed_shots(key))
        run.log(f"== {breed['name']}: {have} good shots already in the library")
        if have >= target or time.time() >= t_end:
            if have < target:
                run.log(f"  time budget used up: {breed['name']} keeps the {have} shots it has")
            target = target_all
            continue
        # 1) Every source's candidates, grouped by platform.
        pools: dict[str, deque] = {}
        for lane in lane_names:
            if lane == "wikimedia":
                if "wikimedia" in run.stopped:
                    continue
                try:
                    cands = commons_search(key, breed, run)
                except requests.exceptions.ConnectionError as e:
                    host = "commons.wikimedia.org"
                    why = ("cannot reach " + host + " from this network (the name lookup fails; other Wikimedia "
                           "sites work, so the block is on this network, not Wikimedia)") if "resolve" in str(e).lower()                         else f"cannot reach {host}: {str(e)[:120]}"
                    run.stop_platform("wikimedia", why)
                    continue
                run.log(f"  wikimedia: {len(cands)} free-license files")
            elif lane == "stock":
                cands = stock_breed_candidates(pack, key, breed, env, run)
                n = Counter(c["platform"] for c in cands)
                run.log(f"  stock: {len(cands)} results ({', '.join(f'{p} {k}' for p, k in n.most_common()) or 'none'}"
                        f"{'' if env.get('PEXELS_API_KEY') else '; Pexels skipped: no PEXELS_API_KEY in .env'})")
            elif lane == "serper":
                cands = serper_breed_candidates(pack, key, breed, env, run)
                n = Counter(c["platform"] for c in cands)
                run.log(f"  serper: {len(cands)} public post links ({', '.join(f'{p} {k}' for p, k in n.most_common())})")
            elif lane == "youtube":
                if gate.state() == "done":
                    continue
                cands = youtube_breed_candidates(pack, key, breed, env, run, never)
            else:
                continue
            for c in cands:
                if overlay_pages.skip(c, text_pages):
                    continue  # page of text-overlay compilations (owner rule)
                pools.setdefault(c["platform"], deque()).append(c)
        # 2) Take turns across platforms, so no source waits for another. YouTube takes its turn only
        #    when its gate allows (1 a minute, 30-minute pause after a bot check); the others keep going.
        downloads = 0
        per_creator: Counter = Counter()
        batch: list[str] = []

        def flush():
            nonlocal batch
            if batch:
                vision.unload_all()
                process_pending(run.sources, pack, s, run.log)
                batch = []
                run.log(f"  {breed['name']}: {len(breed_shots(key))} good shots so far")

        while pools and len(breed_shots(key)) < target:
            if time.time() >= breed_end:
                run.log(f"  {breed['name']}: this breed's share of the time budget is used up; moving on")
                break
            moved = False
            # Owner rule (2026-12-02): free stock sites first for every breed (HD, no logos or text, so few are
            # rejected); the other platforms take turns only once the stock candidates are used up. Every clip
            # still goes through the same checks, Gemini's breed check included.
            first = breed.get("stockFirst") or STOCK[0]
            order = [first] + [p for p in STOCK if p != first]
            stock_left = [p for p in order if pools.get(p) and p not in run.stopped]
            if breed.get("stockFirst") and stock_left and stock_left[0] == breed["stockFirst"]:
                stock_left = stock_left[:1]  # this breed's best stock site is used up before the other stock sites
            for plat in (stock_left or list(pools)):
                q = pools[plat]
                if not q or (plat not in ("youtube", *STOCK) and downloads >= max_downloads) or plat in run.stopped:
                    pools.pop(plat, None)
                    continue
                if plat == "youtube":
                    st = gate.state()
                    if st == "done":
                        pools.pop(plat, None)
                        continue
                    if st != "go":
                        continue
                    c = q.popleft()
                    try:
                        rec = fetch_youtube(c, pack, key, breed, run, per_creator)
                        gate.used()
                    except BotCheck as e:
                        gate.bot_check(str(e))
                        q.appendleft(c)  # tried again after the pause; never worked around
                        continue
                else:
                    c = q.popleft()
                    known = load_source(f"{c['platform']}-{c['platform_id']}") is not None
                    rec = fetch(c, run, never)
                    # Only real new downloads count toward the budget (library sources cost nothing).
                    if rec and not known:
                        downloads += 1
                moved = True
                if rec:
                    batch.append(rec["source_id"])
                if len(batch) >= 6:
                    flush()
                if len(breed_shots(key)) >= target:
                    break
            if not moved and pools:
                # Only YouTube is left and it is waiting (its 1-minute gap, or a pause).
                st = gate.state()
                if not isinstance(st, float):
                    continue
                wait = st - time.time()
                if wait > s.youtube_gap_seconds + 5:
                    if gate.waited:
                        run.log("  youtube: still paused and nothing else left to search; it resumes on the next run")
                        break
                    gate.waited = True
                    flush()
                    run.log(f"  youtube: paused, every other source is done; waiting {wait / 60:.0f} min "
                            f"(until {time.strftime('%H:%M', time.localtime(st))}), then it continues")
                time.sleep(max(1.0, min(wait, breed_end - time.time())))
        flush()
        text_pages = overlay_pages.rebuild(run.log)
        run.log(f"== {breed['name']}: {len(breed_shots(key))} good shots (target {target})")
        target = target_all

    run.save_progress()
    _write_run_json(run, pack_name, ", ".join(breed_keys), lane_names)
    rj = read_json(run.dir / "run.json")
    rj["breeds"] = breed_keys
    write_json(run.dir / "run.json", rj)
    return run


def breed_report(run_id: str, pack_name: str) -> str:
    """Per-breed counts, why shots were rejected, contact sheets and credits."""
    pack = load_pack(pack_name)
    rdir = OUT / "clipfinder" / run_id
    run = read_json(rdir / "run.json")
    sheets_dir = rdir / "contact_sheets"
    sheets_dir.mkdir(parents=True, exist_ok=True)
    reasons = Counter()
    for line in (rdir / "run.log").read_text(encoding="utf-8").splitlines():
        if ": rejected (" in line:
            r = line.split(": rejected (", 1)[1]
            reasons[r.split(":")[0].split(" (")[0].strip(" )")[:60]] += 1
    md = [f"# Breed clip report: {run_id}", "", f"Mode: many_dogs. Took {run['minutes']} min.", "",
          "| Source | Paid calls | Free (cached) |", "|---|---|---|"]
    for lane in sorted(set(run["paid_queries"]) | set(run["cached_queries"])):
        md.append(f"| {lane} | {run['paid_queries'].get(lane, 0)} | {run['cached_queries'].get(lane, 0)} |")
    md.append("")
    gem = ("not built yet, so CLIP only (a GEMINI_API_KEY is set)" if load_env().get("GEMINI_API_KEY")
           else "off (no GEMINI_API_KEY in .env), so CLIP only")
    md += [f"Breed check: CLIP zero-shot against look-alike breeds (min score {pack.get('breedCheck', {}).get('minScore', 0.45)}). Gemini second check: {gem}.", ""]
    if run["stopped_platforms"]:
        md += ["**Sources stopped this run:**", ""] + [f"- {k}: {v}" for k, v in run["stopped_platforms"].items()] + [""]
    yt = Counter(m["source"]["platform"] for k in run["breeds"] for m in breed_shots(k))
    md += ["Sources: Pixabay, Coverr, Wikimedia Commons, YouTube (official API, all licenses, paced: 1 a minute, max 60 "
           "a run), and public Instagram, Pinterest, Reddit, Dailymotion and Facebook posts found via Google (Serper). "
           "No logins, no cookies; posts that need a login are skipped.", ""]
    md += ["## Shots per breed", "", "| Breed | Good shots | Videos | Photos | From |", "|---|---|---|---|---|"]
    used = []
    for key in run["breeds"]:
        shots = breed_shots(key)
        used += shots
        vids = [m for m in shots if m.get("media", "video") == "video"]
        photos = [m for m in shots if m.get("media") == "photo"]
        src = Counter(m["source"]["platform"] for m in shots)
        md.append(f"| {pack['breeds'][key]['name']} | {len(shots)} | {len(vids)} | {len(photos)} | "
                  f"{', '.join(f'{p} {n}' for p, n in src.most_common())} |")
        if shots:
            p = contact_sheet(shots[:36], f"{pack['breeds'][key]['name']}: {len(shots)} shots that passed the breed check",
                              sheets_dir / f"breed_{key}.jpg",
                              label=lambda m: f"{m['shot_id'][-16:]} {m.get('media', 'video')}\n"
                                              f"{(m.get('breed_check') or {}).get('score', 0):.2f} | {m['source']['creator_handle']}"[:90])
            md.append("")
            md.append(f"Contact sheet: {p}")
            md.append("")
    md += ["", "## Why shots were rejected", ""] + [f"- {r}: {n}" for r, n in reasons.most_common()] + [""]
    if run["failures"]:
        md += [f"Failed downloads: {len(run['failures'])}", ""]
    hand = load_rejects()
    if hand:
        md += [f"Shots rejected by hand (rejected_shots.json): {len(hand)}", ""]
    sources = [load_source(s) for s in dict.fromkeys(m["source_id"] for m in used)]
    if sources:
        credits = build_credits(sources, f"clips found in {run_id}")
        (rdir / "credits.txt").write_text(credits, encoding="utf-8")
        md += ["## Credits", "", f"Also saved as {rdir / 'credits.txt'}", "", "```", credits, "```"]
    paused = pauses.status()
    if paused:
        md += ["", "## Paused sources", ""] + [f"- {k}: paused until {v['until_text']} ({v['reason'][:120]}). "
                                               "It is used again automatically after that." for k, v in paused.items()]
    (rdir / "report.md").write_text("\n".join(md), encoding="utf-8")
    return str(rdir / "report.md")


__all__ = ["find_breeds", "breed_report", "commons_search", "ALL_BREED_LANES"]
