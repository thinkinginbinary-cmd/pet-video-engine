"""YouTube as a main source for breed searches (many_dogs mode).

Search: the official YouTube Data API v3, all licenses (not only Creative Commons). Creative Commons
wins only when quality is equal: candidates are ordered by a quality score (CLIP on the thumbnail:
real footage x this breed), rounded to one decimal, and only within the same score does a Creative
Commons video go first.

Download, per video: a 144p preview of the start, CLIP picks the best shots of this breed, then only
those segments are downloaded in full quality (each at most 5 s, CLAUDE.md). Every segment then goes
through the normal checks (real dog, no text, safety, CLIP breed check, Gemini Flash-Lite check), and
the channel is credited in credits.txt.

Pacing (YtGate): about one video a minute, at most 60 per run. A bot check pauses YouTube for 30
minutes (pauses.py) while all other sources keep running; we only wait, never work around it. A second
bot check in the same run stops YouTube until the next run. Never cookies, never a login.
"""
from __future__ import annotations

import shutil
import time
from collections import Counter

import numpy as np

from . import download, lanes, media, memsafe, pauses, vision, web
from .config import PREVIEWS
from .download import BotCheck, LoginRequired
from .process import mark_for_processing
from .records import NeverUse, load_source, new_source, save_source, source_dir


class YtGate:
    """Decides when the next YouTube download may start."""

    def __init__(self, run):
        self.run = run
        s = run.settings
        self.gap, self.cap, self.pause_min = s.youtube_gap_seconds, s.youtube_max_downloads, s.youtube_pause_minutes
        self.last = 0.0
        self.count = 0
        self.bot_checks = 0
        self.waited = False

    def state(self) -> str | float:
        """'go', 'done', or the epoch time it may go."""
        if "youtube" in self.run.stopped:
            return "done"
        if self.count >= self.cap:
            if self.count == self.cap:
                self.run.log(f"  youtube: {self.cap} downloads this run (the limit); the rest wait for the next run")
                self.count += 1
            return "done"
        until = pauses.paused_until("youtube")
        if until:
            return until
        nxt = self.last + self.gap
        return "go" if time.time() >= nxt else nxt

    def used(self) -> None:
        self.last = time.time()
        self.count += 1

    def bot_check(self, why: str) -> None:
        self.bot_checks += 1
        self.last = time.time()
        if self.bot_checks >= 2:
            self.run.stop_platform("youtube", f"second bot check this run ({why}); YouTube resumes on the next run")
            pauses.pause("youtube", self.pause_min, why)
            return
        until = pauses.pause("youtube", self.pause_min, why)
        self.run.log(f"  !! YouTube showed a bot check ({why[:120]}). Paused until {time.strftime('%H:%M', time.localtime(until))}; "
                     f"all other sources keep running. No cookies, no login, no workaround: we only wait.")


def _thumb_quality(c: dict, pack: dict, breed: dict, others: dict) -> float | None:
    import cv2

    path = PREVIEWS / f"{c['platform_id']}_thumb.jpg"
    web.download_file(c["extra"]["thumbnail"], path, gap=0.5)
    img = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)
    emb = vision.image_embeddings([img])
    real = vision.subject_score(emb, pack["youtube"]["thumbKeepPrompts"], pack["subject"]["rejectPrompts"])
    if real < 0.5:
        return None
    return real * vision.breed_check(emb, breed["prompts"], others)["score"]


def youtube_breed_candidates(pack: dict, key: str, breed: dict, env: dict, run, never: NeverUse) -> list[dict]:
    """All-license search per tag, thumbnail quality check, then ordered by quality (CC first on ties)."""
    if not env.get("YOUTUBE_API_KEY"):
        run.log("  youtube: no YOUTUBE_API_KEY in .env, lane skipped")
        return []
    others = {k: v["prompts"] for k, v in pack["breeds"].items() if k != key}
    seen, found = set(), []
    for tag, tv in pack["tags"].items():
        q = pack["youtube"]["query"].format(subject=breed["query"], query=tv["query"])
        try:
            hits = lanes.youtube_search(q, env, run, cc=False)
        except Exception as e:
            run.log(f"  youtube API error: {str(e)[:160]}")
            continue
        for rank, c in enumerate(hits):
            if c["platform_id"] in seen:
                continue
            seen.add(c["platform_id"])
            d = c["extra"]["duration"]
            if d < 5 or d > 20 * 60 or load_source(f"youtube-{c['platform_id']}") or c["url"] in run.no_retry:
                continue
            if never.check(url=c["url"], handle=c["handle"], creator_name=c["creator_name"], title=c["title"],
                           description=c["description"]):
                continue
            found.append({**c, "tag": tag, "breed": key, "rank": rank})
    memsafe.wait_for_memory(run.log)
    scored = []
    for c in found:
        try:
            qv = _thumb_quality(c, pack, breed, others)
        except Exception as e:
            run.log(f"  youtube thumbnail check failed for {c['url']}: {str(e)[:100]}")
            continue
        if qv is None:
            run.no_retry.add(c["url"])
            continue
        c["quality"] = round(qv, 3)
        scored.append(c)
    # Quality first; Creative Commons wins only between equal (rounded) quality.
    scored.sort(key=lambda c: (-round(c["quality"], 1), 0 if c["license"] else 1, c["rank"]))
    run.log(f"  youtube: {len(found)} videos found (all licenses), {len(scored)} pass the thumbnail check "
            f"({sum(1 for c in scored if c['license'])} Creative Commons)")
    return scored


def fetch_youtube(c: dict, pack: dict, key: str, breed: dict, run, per_creator: Counter) -> dict | None:
    """Preview, pick this breed's best shots, download only those segments (each <= 5 s).
    Raises BotCheck so the caller can pause YouTube."""
    s = run.settings
    source_id = f"youtube-{c['platform_id']}"
    if per_creator[c["handle"]] >= s.max_segments_per_creator:
        return None
    memsafe.wait_for_memory(run.log)
    lic = c["license"] or "standard YouTube license, credited"
    run.log(f"  youtube preview 144p: {c['title'][:70]}  [{lic}; quality {c['quality']:.2f}]")
    try:
        ppath, _ = download.download_preview(c["url"], PREVIEWS / c["platform_id"], s.preview_max_seconds)
    except LoginRequired as e:
        run.skipped.append({"url": c["url"], "reason": f"needs a login, skipped (we never log in): {str(e)[:150]}"})
        run.no_retry.add(c["url"])
        run.log("    skipped: needs a login (we never log in)")
        return None
    except BotCheck:
        raise
    except Exception as e:
        run.failures.append({"url": c["url"], "reason": str(e)[:300]})
        run.log(f"    preview failed: {str(e)[:160]}")
        return None
    others = {k: v["prompts"] for k, v in pack["breeds"].items() if k != key}
    sub = pack["subject"]
    ranked = []
    for a, b in media.split_shots(ppath, min_len=1.5, max_len=s.max_segment_seconds)[:60]:
        fr = media.grab_frames(ppath, list(np.linspace(a + 0.1, b - 0.1, 3)), 256)
        if len(fr) < 2:
            continue
        emb = vision.image_embeddings(fr)
        real = vision.subject_score(emb, sub["presentPrompts"], sub["rejectPrompts"])
        if real < 0.5:
            continue
        bc = vision.breed_check(emb, breed["prompts"], others)
        if not bc["top"]:
            continue
        ranked.append((real * bc["score"], a, min(b, a + s.max_segment_seconds)))
    ranked.sort(reverse=True)
    room = min(s.youtube_segments_per_video, s.max_segments_per_source, s.max_segments_per_creator - per_creator[c["handle"]])
    best = ranked[:room]
    if not best:
        run.log(f"    no {breed['name']} shot in the preview; skipped")
        run.no_retry.add(c["url"])
        run.skipped.append({"url": c["url"], "reason": f"no {breed['name']} shot in the preview"})
        return None
    segs = sorted((round(a, 2), round(b, 2)) for _sc, a, b in best)
    d = source_dir(source_id)
    try:
        download.download_segments(c["url"], d / "segments", segs)
    except BotCheck:
        shutil.rmtree(d, ignore_errors=True)
        raise
    except Exception as e:
        run.failures.append({"url": c["url"], "reason": str(e)[:300]})
        run.log(f"    segment download failed: {str(e)[:160]}")
        shutil.rmtree(d, ignore_errors=True)
        return None
    why = (f"YouTube search '{c['query']}'; {'Creative Commons' if c['license'] else 'standard license (credited)'}; "
           f"best {len(best)} of {len(ranked)} preview shots of {breed['name']}")
    rec = new_source(source_id=source_id, lane="youtube", platform="youtube", url=c["url"],
                     creator_handle=c["handle"], creator_name=c["creator_name"], creator_url=c["creator_url"],
                     title=c["title"], license=c["license"], license_url=c["license_url"], query=c["query"],
                     tag_hint=c["tag"], extra={"why_found": why, "segments": segs, "channel_id": c["extra"]["channel_id"]})
    rec["breed"] = key  # every segment is checked as this breed (CLIP + Gemini)
    save_source(rec)
    from .run import _files_for

    mark_for_processing(rec, _files_for(rec), "subject", None)
    run.add_source(source_id)
    per_creator[c["handle"]] += len(segs)
    run.log(f"    kept {len(segs)} segment(s) of at most {s.max_segment_seconds:.0f} s; channel credited: {c['handle']}")
    return rec
