"""many_dogs mode: find footage per breed, and keep only shots that pass the breed check.

For each breed the run goes through the sources in the pack's order and stops once the
breed has `target` good shots in the library:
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

import html
import re
from collections import Counter

import requests

from . import lanes, library, web
from .config import OUT, Settings, load_env, load_pack, read_json, write_json
from .credits import build_credits
from .process import process_pending
from .records import NeverUse, load_rejects, load_source
from .run import Run, _write_run_json, fetch
from .sheets import contact_sheet

COMMONS_API = "https://commons.wikimedia.org/w/api.php"
FREE_LICENSE = re.compile(r"^(cc0|cc[- ]zero|public domain|pd\b|pd-|cc[- ]by(-sa)?( [\d.]+)?$)", re.I)
VIDEO_MIME = ("video/webm", "video/ogg", "video/mp4")
PHOTO_MIME = ("image/jpeg", "image/png", "image/webp")
MAX_COMMONS_VIDEO_BYTES = 80 * 2**20
ALL_BREED_LANES = ["wikimedia", "stock", "serper"]


def _plain(htmltext: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", htmltext or "")).strip()


# ---------------------------------------------------------------- Wikimedia Commons
def _commons_query(params: dict, run: Run) -> list[dict]:
    full = {"action": "query", "format": "json", "prop": "imageinfo",
            "iiprop": "url|mime|size|extmetadata", "iiurlwidth": "1920", **params}

    def call():
        return web.get_json(COMMONS_API, params=full)

    data, cached = web.cached_call("wikimedia", full, call)
    run.count("wikimedia", cached)
    return list((data.get("query") or {}).get("pages", {}).values())


def commons_search(breed_key: str, breed: dict, run: Run, limit: int = 60) -> list[dict]:
    """Free-license photos and videos of a breed from its Commons categories and a file search."""
    cfg = breed.get("commons", {})
    pages: dict[int, dict] = {}
    for cat in cfg.get("categories", []):
        for p in _commons_query({"generator": "categorymembers", "gcmtitle": cat, "gcmtype": "file",
                                 "gcmlimit": str(limit)}, run):
            pages[p["pageid"]] = p
    if cfg.get("search"):
        for ft in ("video", "bitmap"):
            for p in _commons_query({"generator": "search", "gsrsearch": f"{cfg['search']} filetype:{ft}",
                                     "gsrnamespace": "6", "gsrlimit": str(limit)}, run):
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
                    "url": ii.get("descriptionurl") or f"https://commons.wikimedia.org/?curid={p['pageid']}",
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
    for tmpl in pack.get("stockSubject", {}).get("queries", ["{subject}"]):
        q = tmpl.format(subject=breed["query"])
        for name, fn in (("pixabay", lanes.pixabay_search), ("coverr", lanes.coverr_search)):
            if name in run.stopped:
                continue
            try:
                found = fn(q, env, run)
            except Exception as e:
                run.log(f"  {name} error: {e}")
                continue
            for c in found:
                if (c["extra"].get("duration") or 0) > 60:
                    continue
                c.update(breed=breed_key, why=f"{name} search '{q}' for {breed['name']}")
                out.append(c)
    return out


def serper_breed_candidates(pack: dict, breed_key: str, breed: dict, env: dict, run: Run) -> list[dict]:
    cands = lanes.serper_round1(pack, breed["query"], env, run)
    seen, out = set(), []
    for c in cands:
        if c["platform_id"] in seen:
            continue
        seen.add(c["platform_id"])
        c.update(breed=breed_key, why=f"Google result for '{c['query']}'")
        out.append(c)
    return out


# ---------------------------------------------------------------- the run
def breed_shots(breed_key: str) -> list[dict]:
    """Library shots that passed the breed check for this breed (rejected and removed ones left out)."""
    return [m for m in library.load_catalog() if m.get("breed") == breed_key and m["kind"] == "subject"]


def find_breeds(pack_name: str, breed_keys: list[str], run_id: str, s: Settings, *, target: int,
                lane_names: list[str], max_downloads: int) -> Run:
    pack = load_pack(pack_name)
    env = load_env()
    never = NeverUse()
    run = Run(run_id, s)
    unknown = [b for b in breed_keys if b not in pack.get("breeds", {})]
    if unknown:
        raise SystemExit(f"Not in the pack's breed list: {', '.join(unknown)}. Add them to src/packs/{pack_name}/clipfinder.json")
    run.log(f"Breed run '{run_id}' (many_dogs): {', '.join(breed_keys)}; target {target} shots per breed; "
            f"sources: {', '.join(lane_names)}")

    for key in breed_keys:
        breed = pack["breeds"][key]
        have = len(breed_shots(key))
        run.log(f"== {breed['name']}: {have} good shots already in the library")
        downloads = 0
        for lane in lane_names:
            if len(breed_shots(key)) >= target:
                break
            if lane == "wikimedia":
                if "wikimedia" in run.stopped:
                    continue
                try:
                    cands = commons_search(key, breed, run)
                except requests.exceptions.ConnectionError as e:
                    host = "commons.wikimedia.org"
                    why = ("cannot reach " + host + " from this network (the name lookup fails; other Wikimedia "
                           "sites work, so the block is on this network, not Wikimedia)") if "resolve" in str(e).lower() \
                        else f"cannot reach {host}: {str(e)[:120]}"
                    run.stop_platform("wikimedia", why)
                    continue
                run.log(f"  wikimedia: {len(cands)} free-license files")
            elif lane == "stock":
                cands = stock_breed_candidates(pack, key, breed, env, run)
                run.log(f"  stock: {len(cands)} Pixabay/Coverr results")
            elif lane == "serper":
                cands = serper_breed_candidates(pack, key, breed, env, run)
                run.log(f"  serper: {len(cands)} Instagram/Pinterest post links")
            else:
                continue
            # Download and check in small batches; stop as soon as the breed has enough shots.
            batch: list[str] = []
            for c in cands:
                if downloads >= max_downloads or len(breed_shots(key)) >= target:
                    break
                if c["platform"] in run.stopped:
                    continue
                known = load_source(f"{c['platform']}-{c['platform_id']}") is not None
                rec = fetch(c, run, never)
                if rec:
                    # Only real new downloads count toward the budget; sources already in the library
                    # from earlier runs cost nothing and must not use it up before the next lane runs.
                    if not known:
                        downloads += 1
                    batch.append(rec["source_id"])
                if len(batch) >= 6:
                    process_pending(run.sources, pack, s, run.log)
                    batch = []
                    run.log(f"  {breed['name']}: {len(breed_shots(key))} good shots so far")
            process_pending(run.sources, pack, s, run.log)
        run.log(f"== {breed['name']}: {len(breed_shots(key))} good shots (target {target})")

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
        md += ["## Credits", "", "```", build_credits(sources, f"clips found in {run_id}"), "```"]
    (rdir / "report.md").write_text("\n".join(md), encoding="utf-8")
    return str(rdir / "report.md")


__all__ = ["find_breeds", "breed_report", "commons_search", "ALL_BREED_LANES"]
