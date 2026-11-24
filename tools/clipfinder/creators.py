"""One-creator work: list a creator's public posts, compare creators on a sample, and
run a search on a single creator (single-dog mode).

Listing uses yt-dlp on the creator's public profile page: no login, no cookies, honest
user agent, paced. If the platform shows a bot check, that platform stops for the run
and nothing tries to get around it. Only platforms whose profile pages list without a
login are supported here (TikTok today); others fall back to the Serper creator search.

Everything niche-specific (tag names, the title words that hint at a tag) comes from the pack.
"""
from __future__ import annotations

import json
import re
from collections import Counter

import numpy as np

from . import download, library
from .config import CACHE, OUT, Settings, load_pack, read_json, write_json
from .download import BotCheck
from .process import process_pending
from .records import NeverUse, load_source
from .run import Run, _write_run_json, fetch

PROFILE_URL = {"tiktok": "https://www.tiktok.com/@{handle}"}
CREATOR_CACHE = CACHE / "creators"
MAX_POST_SECONDS = 90  # longer posts are usually compilations or talking-head videos


def parse_creator(s: str) -> tuple[str, str]:
    """'tiktok:@goldenbearollie' -> ('tiktok', 'goldenbearollie')."""
    platform, _, handle = s.partition(":")
    if not handle:
        raise SystemExit(f"Write creators as platform:@handle, e.g. tiktok:@goldenbearollie (got '{s}')")
    return platform.lower(), handle.lstrip("@")


def list_posts(platform: str, handle: str, refresh: bool = False) -> list[dict]:
    """Every public post on the creator's profile (cached in cache/creators/)."""
    path = CREATOR_CACHE / f"{platform}-{handle}.json"
    if path.exists() and not refresh:
        return read_json(path)
    if platform not in PROFILE_URL:
        raise SystemExit(f"Listing a {platform} profile needs a login there, which we never do. "
                         "Use the Serper creator search (find --main-dog-posts) or clips-inbox/links.txt.")
    code, out, err = download._run(["--flat-playlist", "--dump-json", PROFILE_URL[platform].format(handle=handle)],
                                   timeout=900)
    if code != 0:
        raise download._classify(err)
    rows = [json.loads(line) for line in out.splitlines() if line.strip().startswith("{")]
    posts = [{k: r.get(k) for k in ("id", "title", "description", "view_count", "like_count", "duration", "timestamp")}
             for r in rows]
    write_json(path, posts)
    return posts


def _candidate(platform: str, handle: str, post: dict, why: str, tag: str | None) -> dict:
    url = f"https://www.tiktok.com/@{handle}/video/{post['id']}"
    return {"lane": "creator", "platform": platform, "platform_id": post["id"], "url": url, "handle": handle,
            "creator_name": None, "creator_url": PROFILE_URL[platform].format(handle=handle),
            "title": post.get("title") or "", "description": post.get("description") or "", "tag": tag,
            "query": f"public profile of @{handle}", "license": None, "license_url": None, "why": why, "extra": {}}


def _usable(post: dict) -> bool:
    d = post.get("duration") or 0
    return 3 <= d <= MAX_POST_SECONDS


def _tag_for_title(post: dict, words: dict[str, list[str]]) -> str | None:
    text = f"{post.get('title') or ''} {post.get('description') or ''}".lower()
    for tag, ws in words.items():
        if any(re.search(rf"\b{re.escape(w.lower())}", text) for w in ws):
            return tag
    return None


# ---------------------------------------------------------------- per-creator numbers
def creator_stats(run: Run, platform: str, handle: str, pack: dict, focus: list[str]) -> dict:
    """Numbers for one creator's downloaded posts in this run."""
    sids = [s for s in run.sources if s.startswith(platform + "-")
            and ((load_source(s) or {}).get("creator_handle") or "").lower() == handle.lower()]
    shots = [m for m in library.load_catalog() if m["source_id"] in sids and m["kind"] == "subject"]
    library.mark_duplicates(shots)
    shots = [m for m in shots if not m.get("duplicate_of")]
    clusters = library.cluster_subjects(shots) if shots else []
    main = clusters[0] if clusters else None
    main_ids = set(main["shot_ids"]) if main else set()
    cov = library.tag_coverage(shots, list(pack["tags"]))
    main_cov = {t: [i for i in ids if i in main_ids] for t, ids in cov.items()}

    checked, text_rej, posts_with_text = 0, 0, set()
    for line in (run.dir / "run.log").read_text(encoding="utf-8").splitlines():
        m = re.search(r"\s(\S+?)_\d\d: (kept|rejected|not kept) \((.*)", line)
        if not m or m.group(1) not in sids:
            continue
        checked += 1
        if m.group(2) == "rejected" and m.group(3).startswith("text or watermark"):
            text_rej += 1
            posts_with_text.add(m.group(1))
    tops = [m["tags"][m["top_tags"][0]] for m in shots if m.get("top_tags")]
    return {
        "creator": f"@{handle}", "platform": platform, "posts_sampled": len(sids),
        "shots_checked": checked, "shots_kept": len(shots),
        "shots_rejected_for_text": text_rej,
        "posts_with_text_on_screen": len(posts_with_text),
        "posts_without_text": len(sids) - len(posts_with_text),
        "kept_per_post": round(len(shots) / max(1, len(sids)), 2),
        "dogs_found": len(clusters),
        "main_dog_shots": len(main_ids),
        "main_dog_share": round(len(main_ids) / max(1, len(shots)), 2),
        "tags_covered_by_main_dog": sum(1 for v in main_cov.values() if v),
        "focus_tags_main_dog": {t: len(main_cov.get(t, [])) for t in focus},
        "clear_expression": round(float(np.mean(tops)), 3) if tops else 0.0,
        "mouth_movement": round(float(np.mean([m["mouth"]["score"] for m in shots if m.get("mouth")] or [0])), 3),
        "main_cluster": main["cluster_id"] if main else None,
    }


def expressiveness(st: dict, n_tags: int) -> float:
    """0..1: how many different expressions the main dog showed, how clearly, and how much the mouth moves."""
    return round(0.5 * st["tags_covered_by_main_dog"] / n_tags + 0.3 * min(1.0, st["clear_expression"] / 0.6)
                 + 0.2 * min(1.0, st["mouth_movement"] / 0.5), 3)


def score(st: dict, n_tags: int) -> float:
    """Overall pick score: usable single-dog shots per post, expressiveness, and how much clean footage exists."""
    clean = st["posts_without_text"] / max(1, st["posts_sampled"])
    usable = min(1.0, st["main_dog_shots"] / max(1, st["posts_sampled"]) / 3)
    supply = min(1.0, st["public_posts_usable"] / 150)
    return round(0.35 * usable + 0.3 * expressiveness(st, n_tags) + 0.2 * clean + 0.15 * supply, 3)


# ---------------------------------------------------------------- compare
def compare(pack_name: str, creators: list[str], run_id: str, sample: int, s: Settings) -> dict:
    pack = load_pack(pack_name)
    focus = [k for k in pack.get("creatorTitleWords", {}) if not k.startswith("_")]
    never = NeverUse()
    run = Run(run_id, s)
    results = []
    for spec in creators:
        platform, handle = parse_creator(spec)
        try:
            posts = list_posts(platform, handle)
        except BotCheck as e:
            run.stop_platform(platform, str(e))
            continue
        usable = [p for p in posts if _usable(p)]
        run.log(f"== @{handle} on {platform}: {len(posts)} public posts, {len(usable)} between 3 and "
                f"{MAX_POST_SECONDS} s; sampling {sample} spread across the whole profile")
        idx = np.linspace(0, len(usable) - 1, min(sample, len(usable))).round().astype(int) if usable else []
        for i in dict.fromkeys(idx):
            fetch(_candidate(platform, handle, usable[i], f"comparison sample of @{handle}", None), run, never)
            if platform in run.stopped:
                break
        process_pending(run.sources, pack, s, run.log)
        st = creator_stats(run, platform, handle, pack, focus)
        st["public_posts"] = len(posts)
        st["public_posts_usable"] = len(usable)
        st["expressiveness"] = expressiveness(st, len(pack["tags"]))
        st["score"] = score(st, len(pack["tags"]))
        results.append(st)
    results.sort(key=lambda r: -r["score"])
    sampled = [r for r in results if r["posts_sampled"]]
    # No winner from video counts alone: every creator must have had footage checked.
    winner = results[0]["creator"] if results and len(sampled) == len(results) else None
    out = {"creators": results, "winner": winner,
           "note": None if winner else "no winner: not every creator had footage downloaded and checked",
           "stopped_platforms": run.stopped}
    write_json(run.dir / "comparison.json", out)
    _write_run_json(run, pack_name, "creator comparison", ["creator"])
    return out


# ---------------------------------------------------------------- single-creator search
def _round_robin(hinted: dict[str, list], focus: list[str]) -> list[tuple[dict, str]]:
    out = []
    while any(hinted.values()):
        for t in focus:
            if hinted.get(t):
                out.append((hinted[t].pop(0), t))
    return out


def _profile_order(pack: dict, platform: str, handle: str, focus: list[str], run: Run) -> list[tuple[dict, str | None]]:
    """Platforms whose public profile lists without a login: titles that hint at a focus tag first, then by views."""
    posts = [p for p in list_posts(platform, handle) if _usable(p)]
    words = {t: pack.get("creatorTitleWords", {}).get(t, []) for t in focus}
    hinted: dict[str, list[dict]] = {t: [] for t in focus}
    rest = []
    for p in sorted(posts, key=lambda p: -(p.get("view_count") or 0)):
        t = _tag_for_title(p, words)
        (hinted[t] if t else rest).append(p)

    def cand(p, t):
        why = f"@{handle} public profile; " + (f"title hints at '{t}'" if t else "next most-viewed post")
        return _candidate(platform, handle, p, why, t)

    order = [(cand(p, t), t) for p, t in _round_robin(hinted, focus)] + [(cand(p, None), None) for p in rest]
    run.log(f"  {len(posts)} usable public posts; {sum(1 for _, t in order if t)} have titles that hint at a focus tag")
    return order


def _search_order(pack: dict, platform: str, handle: str, focus: list[str], run: Run, pages: int):
    """Platforms whose profiles need a login to list (Instagram): find the creator's public posts
    through Google results (Serper). Posts found by a focus-tag search come first."""
    from .config import load_env
    from .lanes import serper_creator_round

    env = load_env()
    cands = serper_creator_round(pack, platform, handle, env, run, pages=pages, tags_first=focus)
    seen, hinted, rest = set(), {t: [] for t in focus}, []
    for c in cands:
        if c["platform_id"] in seen:
            continue
        seen.add(c["platform_id"])
        c["lane"] = "creator"
        c["why"] = f"@{handle} single-creator run; Google result for '{c['query']}'"
        (hinted[c["tag"]] if c.get("tag") in hinted else rest).append(c)
    order = _round_robin(hinted, focus) + [(c, c.get("tag")) for c in rest]
    run.log(f"  {len(order)} public posts by @{handle} found through Google "
            f"({run.queries['serper']} paid + {run.cached['serper']} cached searches); "
            f"{sum(1 for _, t in order if t in focus)} found by a focus-tag search")
    return order


def _links_order(path, platform: str, handle: str, run: Run) -> list[tuple[dict, str | None]]:
    """Post links the owner copied from the creator's public page (one per line, optional tag after a space)."""
    from pathlib import Path

    from .lanes import links_inbox

    out = []
    for c in links_inbox(Path(path)):
        if c["platform"] != platform:
            run.log(f"  links file: {c['url']} is not a {platform} post, skipped")
            continue
        c.update(handle=handle, lane="creator", why=f"@{handle} single-creator run; link pasted by the owner")
        out.append((c, c.get("tag")))
    run.log(f"  {len(out)} {platform} post links from {path}")
    return out


def find_creator(pack_name: str, spec: str, run_id: str, s: Settings, *, target_shots: int, focus: list[str],
                 per_tag: int, max_posts: int, batch: int = 8, pages: int = 3, links: str | None = None) -> Run:
    """Works through one creator's public posts, focus-tag posts first. Checks in batches and
    stops when the main dog has target_shots shots and every focus tag has per_tag shots, or
    when max_posts posts were tried. TikTok: lists the public profile. Instagram and others:
    Google results (Serper), up to `pages` result pages per search. `links`: a text file of post
    links the owner copied from the creator's public page; these are used first."""
    pack = load_pack(pack_name)
    platform, handle = parse_creator(spec)
    never = NeverUse()
    run = Run(run_id, s)
    run.main_dog_handles = [(platform, handle, 0)]
    run.log(f"Single-creator run '{run_id}': @{handle} on {platform}, target {target_shots} main-dog shots, "
            f"{per_tag}+ each for {', '.join(focus)}")
    order = _links_order(links, platform, handle, run) if links else []
    if platform in PROFILE_URL:
        order += _profile_order(pack, platform, handle, focus, run)
    else:
        order += _search_order(pack, platform, handle, focus, run, pages)
    ids, order = set(), [(c, t) for c, t in order if not (c["platform_id"] in ids or ids.add(c["platform_id"]))]

    tried = 0
    st = None
    for i in range(0, len(order), batch):
        if tried >= max_posts or platform in run.stopped:
            break
        for c, _t in order[i:i + batch]:
            if tried >= max_posts:
                break
            fetch(c, run, never)
            tried += 1
        process_pending(run.sources, pack, s, run.log)
        st = creator_stats(run, platform, handle, pack, focus)
        short = [t for t, n in st["focus_tags_main_dog"].items() if n < per_tag]
        run.log(f"  after {tried} posts: {st['shots_kept']} shots kept, {st['main_dog_shots']} of the main dog; "
                f"still short: {', '.join(short) or 'none'}")
        write_json(run.dir / "creator_stats.json", st)
        if st["main_dog_shots"] >= target_shots and not short:
            run.log("  target reached")
            break
    run.save_progress()
    _write_run_json(run, pack_name, f"@{handle}", ["creator"])
    rj = read_json(run.dir / "run.json")
    rj["single_creator"] = {"platform": platform, "handle": handle, "posts_tried": tried, "stats": st}
    write_json(run.dir / "run.json", rj)
    return run
