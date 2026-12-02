"""The `find` run, in memory-safe stages:

  1. download   every lane fetches its posts (no AI, except CLIP thumbnail/preview picks for YouTube)
  2. process    cut shots, then each AI check as its own pass, one model at a time (process.py)
  3. report     contact sheets, picks, credits

Progress is saved after every download and every checked shot. Running the same
command again (same --run name) resumes where it stopped: searches come from the
cache, downloaded files are reused, and finished checks are not repeated.

Rules: public posts only, never log in, never use cookies. A post that needs a
login is skipped and listed in the report. A bot check stops that platform.
"""
from __future__ import annotations

import datetime as dt
import shutil
import time
from collections import Counter
from pathlib import Path

import numpy as np

from . import download, lanes, media, memsafe, vision, web
from .config import LINKS_FILE, OUT, PREVIEWS, Settings, load_env, load_pack, read_json, write_json
from .download import BotCheck, DownloadFailed, LoginRequired
from .process import mark_for_processing, process_pending
from .records import NeverUse, load_source, new_source, save_source, source_dir

VIDEO_EXT = (".mp4", ".mkv", ".webm", ".mov", ".ogv", ".jpg", ".jpeg", ".png", ".webp")  # photos too


class Run:
    def __init__(self, run_id: str, settings: Settings):
        self.id = run_id
        self.settings = settings
        self.dir = OUT / "clipfinder" / run_id
        self.dir.mkdir(parents=True, exist_ok=True)
        self.logfile = open(self.dir / "run.log", "a", encoding="utf-8")
        self.queries = Counter()  # paid calls per lane
        self.cached = Counter()  # free (cached) calls per lane
        self.youtube_units = 0
        self.consecutive_fail = Counter()
        self.started = time.time()
        p = read_json(self.dir / "progress.json", {}) or {}
        self.stopped: dict[str, str] = p.get("stopped", {})
        self.failures: list[dict] = p.get("failures", [])
        self.skipped: list[dict] = p.get("skipped", [])
        self.sources: list[str] = p.get("sources", [])
        self.main_dog_handles = p.get("main_dog_handles", [])
        self.no_retry = {x["url"] for x in self.skipped}
        # YouTube is never stopped across runs: after a bot check it is paused for a fixed time
        # (pauses.py) and a later run uses it again.
        self.stopped.pop("youtube", None)
        if p:
            self.log(f"Resuming run '{run_id}': {len(self.sources)} sources already downloaded")

    def log(self, msg: str) -> None:
        line = f"[{dt.datetime.now():%H:%M:%S}] {msg}"
        print(line, flush=True)
        self.logfile.write(line + "\n")
        self.logfile.flush()

    def save_progress(self) -> None:
        write_json(self.dir / "progress.json", {
            "stopped": self.stopped, "failures": self.failures, "skipped": self.skipped,
            "sources": list(dict.fromkeys(self.sources)), "main_dog_handles": self.main_dog_handles})

    def add_source(self, sid: str) -> None:
        if sid not in self.sources:
            self.sources.append(sid)
        self.save_progress()

    def count(self, lane: str, cached: bool, cost: int = 1) -> None:
        if cached:
            self.cached[lane] += 1
        else:
            self.queries[lane] += 1
            if lane == "youtube":
                self.youtube_units += cost

    def stop_platform(self, platform: str, reason: str) -> None:
        if platform not in self.stopped:
            self.stopped[platform] = reason
            hint = "" if platform == "vimeo" else " Use clips-inbox/links.txt for this platform."
            self.log(f"  !! STOPPED {platform} for this run: {reason}.{hint}")
            self.save_progress()


def _raw_file(source_id: str) -> Path | None:
    return next((p for p in source_dir(source_id).glob("raw.*") if p.suffix in VIDEO_EXT), None)


def _files_for(rec: dict) -> list[tuple[Path, float, int]]:
    """The files a source was downloaded into: whole post (raw.*) or YouTube segments."""
    raw = _raw_file(rec["source_id"])
    if raw:
        return [(raw, 0.0, 0)]
    segs = (rec.get("extra") or {}).get("segments") or []
    out = []
    for i, (a, _b) in enumerate(segs):
        f = next((p for p in (source_dir(rec["source_id"]) / "segments").glob(f"seg{i:02d}.*") if p.suffix in VIDEO_EXT), None)
        if f:
            out.append((f, float(a), i * 10))
    return out


def fetch(c: dict, run: Run, never: NeverUse, *, kind: str = "subject", pov_key: str | None = None) -> dict | None:
    """Stage 1 for one candidate: download it and write its source record. No AI here."""
    s = run.settings
    platform = c["platform"]
    source_id = f"{platform}-{c['platform_id']}"
    if platform in run.stopped or c["url"] in run.no_retry:
        return None
    old = load_source(source_id)
    if old:
        if old.get("removed"):
            return None
        if not old.get("processed_ok") and not old.get("process"):
            files = _files_for(old)
            if files:
                mark_for_processing(old, files, kind, pov_key)
        run.add_source(source_id)
        return old
    why = never.check(url=c["url"], handle=c.get("handle"), creator_name=c.get("creator_name"),
                      title=c.get("title", ""), description=c.get("description", ""))
    if why:
        run.skipped.append({"url": c["url"], "reason": why})
        run.log(f"  skip {c['url']}: {why}")
        return None
    memsafe.wait_for_memory(run.log)
    d = source_dir(source_id)
    run.log(f"  download {platform} {c['url']}  (tag hint: {c.get('tag') or pov_key or '-'})")
    try:
        if c.get("extra", {}).get("file_url"):  # stock API gives a direct file
            path = d / ("raw" + c["extra"].get("ext", ".mp4"))
            web.download_file(c["extra"]["file_url"], path, gap=s.request_gap_seconds)
            info = {}
        else:
            max_sec = 120 if platform == "vimeo" else (180 if platform in ("youtube", "other", "reddit", "dailymotion", "facebook") else None)
            path, info = download.download_post(c["url"], d, max_seconds=max_sec)
        run.consecutive_fail[platform] = 0
    except BotCheck as e:
        shutil.rmtree(d, ignore_errors=True)
        run.failures.append({"url": c["url"], "reason": f"bot check: {e}"})
        run.stop_platform(platform, f"bot check / block message ({e})")
        return None
    except LoginRequired as e:
        shutil.rmtree(d, ignore_errors=True)
        run.skipped.append({"url": c["url"], "reason": f"needs a login, skipped (we never log in): {str(e)[:150]}"})
        run.no_retry.add(c["url"])
        run.log("    skipped: needs a login (we never log in)")
        run.save_progress()
        return None
    except (DownloadFailed, Exception) as e:
        shutil.rmtree(d, ignore_errors=True)
        run.failures.append({"url": c["url"], "reason": str(e)[:300]})
        run.log(f"    failed, skipped: {str(e)[:160]}")
        run.consecutive_fail[platform] += 1
        if run.consecutive_fail[platform] >= 5:
            run.stop_platform(platform, "5 downloads in a row failed")
        run.save_progress()
        return None
    time.sleep(s.download_gap_seconds)

    handle = c.get("handle") or info.get("uploader_id") or info.get("uploader") or info.get("channel")
    creator_name = c.get("creator_name") or info.get("uploader") or info.get("channel")
    creator_url = c.get("creator_url") or info.get("uploader_url") or info.get("channel_url")
    why = never.check(url=c["url"], handle=handle, creator_name=creator_name,
                      title=info.get("title") or c.get("title", ""), description=info.get("description") or "")
    if why or not handle:
        shutil.rmtree(d, ignore_errors=True)
        reason = why or "no creator handle found, so it cannot be credited"
        run.skipped.append({"url": c["url"], "reason": reason})
        run.log(f"    dropped: {reason}")
        run.save_progress()
        return None
    if c.get("lane") == "coverr":
        lanes.coverr_report_download(c["extra"]["coverr_id"], load_env())
    rec = new_source(source_id=source_id, lane=c["lane"], platform=platform, url=info.get("webpage_url") or c["url"],
                     creator_handle=handle, creator_name=creator_name, creator_url=creator_url,
                     title=info.get("title") or c.get("title", ""), license=c.get("license"),
                     license_url=c.get("license_url"), query=c.get("query", ""), tag_hint=c.get("tag") or pov_key,
                     extra={"why_found": c.get("why"), **{k: v for k, v in c.get("extra", {}).items() if k not in ("file_url",)}})
    if c.get("breed"):
        rec["breed"] = c["breed"]  # many_dogs mode: every shot is checked as this breed
    mark_for_processing(rec, [(path, 0.0, 0)], kind, pov_key)
    run.add_source(source_id)
    return rec


# ---------------------------------------------------------------- lanes (download stage)
def lane_serper(pack, subject, env, run, never):
    s = run.settings
    run.log("== Lane 2: Instagram / TikTok / Pinterest through Serper (Google results)")
    cands = lanes.serper_round1(pack, subject, env, run)
    run.log(f"  round 1: {len(cands)} post links from {run.queries['serper']} paid + {run.cached['serper']} cached queries")
    write_json(run.dir / "serper_round1.json", cands)

    # main-dog candidates: creators with the most posts
    mains = lanes.main_dog_candidates(cands, s.main_dog_candidates)
    run.main_dog_handles = mains
    for platform, handle, k in mains:
        run.log(f"  main-dog candidate: @{handle} on {platform} ({k} matching posts in round 1)")

    chosen, seen = [], set()
    per_tag_platform = Counter()
    for c in cands:
        key = (c["platform"], c["platform_id"])
        if key in seen or per_tag_platform[(c["tag"], c["platform"])] >= s.posts_per_tag_per_platform:
            continue
        if never.check(url=c["url"], handle=c["handle"], title=c["title"], description=c["description"]):
            continue
        seen.add(key)
        per_tag_platform[(c["tag"], c["platform"])] += 1
        c["why"] = f"Google result for '{c['query']}'"
        chosen.append(c)

    for platform, handle, _k in mains:
        r2 = lanes.serper_creator_round(pack, platform, handle, env, run)
        run.log(f"  round 2 on @{handle}: {len(r2)} post links")
        n = 0
        for c in r2:
            key = (c["platform"], c["platform_id"])
            if key in seen or n >= s.main_dog_posts:
                continue
            seen.add(key)
            n += 1
            c["why"] = f"main-dog candidate @{handle}; Google result for '{c['query']}'"
            chosen.append(c)
    run.save_progress()
    run.log(f"  downloading {len(chosen)} posts")
    for i, c in enumerate(chosen, 1):
        run.log(f"  [{i}/{len(chosen)}]")
        fetch(c, run, never)


def lane_youtube(pack, subject, env, run, never):
    """Search, CLIP thumbnail filter, 144p preview, CLIP ranking of preview shots, then a
    segment-only download of the best shots. CLIP is the only model loaded in this lane."""
    s = run.settings
    run.log("== Lane 1: YouTube (official API, Creative Commons first)")
    tags = s.youtube_tags or list(pack["tags"])
    all_tags = {t: v["prompts"] for t, v in pack["tags"].items()}
    sub = pack["subject"]
    per_creator = Counter()
    for tag in tags:
        if "youtube" in run.stopped:
            break
        q = pack["youtube"]["query"].format(subject=subject, query=pack["tags"][tag]["query"])
        try:
            found = lanes.youtube_search(q, env, run, cc=s.youtube_cc_first)
            if s.youtube_cc_first and len([f for f in found if f["license"]]) < 2:
                found += lanes.youtube_search(q, env, run, cc=False)
        except Exception as e:
            run.log(f"  youtube API error: {e}")
            continue
        taken = 0
        for c in found:
            if taken >= s.youtube_videos_per_tag or "youtube" in run.stopped:
                break
            source_id = f"youtube-{c['platform_id']}"
            if source_id in run.sources:  # resumed run: already downloaded for this tag
                taken += 1
                continue
            if load_source(source_id) or c["url"] in run.no_retry:
                continue
            if c["extra"]["duration"] > 20 * 60 or c["extra"]["duration"] < 5:
                continue
            why = never.check(url=c["url"], handle=c["handle"], creator_name=c["creator_name"], title=c["title"],
                              description=c["description"])
            if why:
                run.skipped.append({"url": c["url"], "reason": why})
                continue
            if per_creator[c["handle"]] >= s.max_segments_per_creator:
                continue
            memsafe.wait_for_memory(run.log)
            thumb_path = PREVIEWS / f"{c['platform_id']}_thumb.jpg"
            try:
                web.download_file(c["extra"]["thumbnail"], thumb_path, gap=0.5)
                import cv2
                img = cv2.cvtColor(cv2.imread(str(thumb_path)), cv2.COLOR_BGR2RGB)
                ts = vision.subject_score(vision.image_embeddings([img]), pack["youtube"]["thumbKeepPrompts"], sub["rejectPrompts"])
            except Exception as e:
                run.log(f"  thumbnail check failed for {c['url']}: {e}")
                continue
            if ts < 0.5:
                run.skipped.append({"url": c["url"], "reason": f"thumbnail filter: does not look like real footage ({ts:.2f})"})
                run.no_retry.add(c["url"])
                run.log(f"  thumbnail rejected ({ts:.2f}): {c['title'][:60]}")
                continue
            pdir = PREVIEWS / c["platform_id"]
            run.log(f"  preview 144p: {c['title'][:70]}  [{c['license'] or 'standard YouTube license'}]")
            try:
                ppath, _ = download.download_preview(c["url"], pdir, s.preview_max_seconds)
            except BotCheck as e:
                run.stop_platform("youtube", str(e))
                break
            except LoginRequired as e:
                run.skipped.append({"url": c["url"], "reason": f"needs a login, skipped (we never log in): {str(e)[:150]}"})
                run.no_retry.add(c["url"])
                run.log("    skipped: needs a login (we never log in)")
                continue
            except Exception as e:
                run.failures.append({"url": c["url"], "reason": str(e)[:300]})
                run.log(f"    preview failed: {str(e)[:160]}")
                continue
            spans = media.split_shots(ppath, min_len=1.5, max_len=s.max_segment_seconds)
            ranked = []
            for a, b in spans[:60]:
                fr = media.grab_frames(ppath, list(np.linspace(a + 0.1, b - 0.1, 3)), 256)
                if len(fr) < 2:
                    continue
                emb = vision.image_embeddings(fr)
                subj = vision.subject_score(emb, sub["presentPrompts"], sub["rejectPrompts"])
                if subj < 0.5:
                    continue
                tscore = vision.tag_scores(emb, all_tags)[tag]
                ranked.append((tscore * subj, tscore, subj, a, b))
            ranked.sort(reverse=True)
            room = min(3, s.max_segments_per_source, s.max_segments_per_creator - per_creator[c["handle"]])
            best = ranked[:room]
            if not best:
                run.log("    no shot in the preview matched; skipped")
                run.no_retry.add(c["url"])
                run.skipped.append({"url": c["url"], "reason": f"no preview shot matched '{tag}'"})
                continue
            segs = [(a, b) for *_x, a, b in sorted(best, key=lambda r: r[3])]
            c["why"] = (f"YouTube search '{q}'; {'Creative Commons' if c['license'] else 'standard license (credited)'}; "
                        f"best {len(best)} of {len(ranked)} preview shots for '{tag}' "
                        f"(CLIP match {', '.join(f'{r[1]:.2f}' for r in best)})")
            d = source_dir(source_id)
            try:
                files = download.download_segments(c["url"], d / "segments", segs)
            except BotCheck as e:
                run.stop_platform("youtube", str(e))
                shutil.rmtree(d, ignore_errors=True)
                break
            except Exception as e:
                run.failures.append({"url": c["url"], "reason": str(e)[:300]})
                run.log(f"    segment download failed: {str(e)[:160]}")
                shutil.rmtree(d, ignore_errors=True)
                continue
            rec = new_source(source_id=source_id, lane="youtube", platform="youtube", url=c["url"],
                             creator_handle=c["handle"], creator_name=c["creator_name"], creator_url=c["creator_url"],
                             title=c["title"], license=c["license"], license_url=c["license_url"], query=q, tag_hint=tag,
                             extra={"why_found": c["why"], "segments": segs, "channel_id": c["extra"]["channel_id"]})
            save_source(rec)
            mark_for_processing(rec, _files_for(rec), "subject", None)
            run.add_source(source_id)
            per_creator[c["handle"]] += len(segs)
            taken += 1
    vision.unload_all()


def lane_vimeo(pack, subject, env, run, never):
    s = run.settings
    run.log("== Extra lane: Vimeo (Creative Commons only: CC BY, CC BY-SA, CC0)")
    try:
        found = lanes.vimeo_search(pack["vimeo"]["query"].format(subject=subject, query="").strip(), env, run)
    except Exception as e:
        run.log(f"  vimeo API error: {e}")
        return
    taken = no_links = 0
    for c in found:
        if taken >= s.vimeo_videos:
            break
        if not c["license"]:
            run.skipped.append({"url": c["url"], "reason": f"Vimeo license '{c['extra']['vimeo_license']}' does not allow commercial use or edits"})
            continue
        if (c["extra"].get("duration") or 0) > 900:
            continue
        if not c["extra"].get("creator_allows_download"):
            run.skipped.append({"url": c["url"], "reason": "Vimeo: creator has downloads switched off"})
            continue
        if not c["extra"].get("file_url"):
            no_links += 1
            run.skipped.append({"url": c["url"], "reason": "Vimeo: creator allows downloads, but the API gave no link "
                                                         "(the token needs the 'Video Files' scope)"})
            continue
        c["why"] = f"Vimeo Creative Commons search ({c['license']})"
        if fetch(c, run, never):
            taken += 1
    if no_links:
        run.stop_platform("vimeo", f"{no_links} usable CC videos allow downloads, but the Vimeo token has no "
                                   "'Video Files' scope, so the API gives no download links. Make a new token with "
                                   "Public + Video Files at developer.vimeo.com and replace VIMEO_API_KEY")


def _pov_got(run: Run, lane_name: str, key: str) -> int:
    """Sources in this run, from this stock lane and for this POV, that produced at least one kept shot."""
    n = 0
    for sid in run.sources:
        rec = load_source(sid)
        if rec and rec["lane"] == lane_name and rec.get("tag_hint") == key and rec.get("shots") and not rec.get("removed"):
            n += 1
    return n


def lane_stock(pack, env, run, never):
    """In rounds: download a few candidates per POV with the next search phrase, check them,
    and only search again for POVs that are still short."""
    s = run.settings
    run.log("== Lane 3: stock POV cutaways (Pixabay and Coverr)")
    povs = {k: v for k, v in pack["pov"].items() if not k.startswith("_") and (not s.povs or k in s.povs)}
    qlists = {k: [v["query"]] + [q for q in v.get("queries", []) if q != v["query"]] for k, v in povs.items()}
    for rnd in range(max(len(q) for q in qlists.values())):
        fetched = False
        for key, qs in qlists.items():
            if rnd >= len(qs):
                continue
            q = qs[rnd]
            for lane_name, fn in (("pixabay", lanes.pixabay_search), ("coverr", lanes.coverr_search)):
                if _pov_got(run, lane_name, key) >= s.stock_per_pov:
                    continue
                try:
                    found = fn(q, env, run)
                except Exception as e:
                    run.log(f"  {lane_name} error: {e}")
                    continue
                tries = 0
                for c in found:
                    if tries >= s.stock_tries_per_query:
                        break
                    if (c["extra"].get("duration") or 0) > 40:
                        continue
                    sid = f"{c['platform']}-{c['platform_id']}"
                    if sid in run.sources:
                        continue
                    c["why"] = f"{lane_name} search '{q}' for POV '{key}'"
                    tries += 1
                    if fetch(c, run, never, kind="pov", pov_key=key):
                        fetched = True
        if fetched:
            process_pending(run.sources, pack, s, run.log)


def lane_links(pack, run, never):
    cands = lanes.links_inbox(LINKS_FILE)
    if not cands:
        return
    run.log(f"== Manual inbox: {len(cands)} links in clips-inbox/links.txt")
    for c in cands:
        c["why"] = "pasted by the owner into clips-inbox/links.txt"
        fetch(c, run, never)


def _write_run_json(run: Run, pack_name: str, subject: str, lane_names: list[str]) -> None:
    write_json(run.dir / "run.json", {
        "run_id": run.id, "pack": pack_name, "subject": subject, "lanes": lane_names,
        "paid_queries": dict(run.queries), "cached_queries": dict(run.cached), "youtube_units": run.youtube_units,
        "serper_budget": run.settings.serper_queries_per_video, "stopped_platforms": run.stopped,
        "failures": run.failures, "skipped": run.skipped, "sources": list(dict.fromkeys(run.sources)),
        "main_dog_handles": run.main_dog_handles, "minutes": round((time.time() - run.started) / 60, 1),
    })


def find(pack_name: str, subject: str, run_id: str, settings: Settings, lane_names: list[str]) -> Run:
    env = load_env()
    pack = load_pack(pack_name)
    never = NeverUse()
    run = Run(run_id, settings)
    run.log(f"Clip finder run '{run_id}': pack={pack_name}, subject='{subject}', lanes={lane_names}, "
            f"{memsafe.free_gb():.1f} GB free memory")
    # Stage 1: downloads
    if "links" in lane_names:
        lane_links(pack, run, never)
    if "serper" in lane_names:
        lane_serper(pack, subject, env, run, never)
    if "youtube" in lane_names:
        lane_youtube(pack, subject, env, run, never)
    if "vimeo" in lane_names:
        lane_vimeo(pack, subject, env, run, never)
    # Stage 2: cut and check, one model at a time
    process_pending(run.sources, pack, settings, run.log)
    # Stock cutaways run in rounds (search again only for what is still short)
    if "stock" in lane_names:
        lane_stock(pack, env, run, never)
    run.save_progress()
    _write_run_json(run, pack_name, subject, lane_names)
    run.log(f"Done searching and importing in {(time.time() - run.started) / 60:.1f} min")
    return run


def recheck(pack_name: str, lanes_sel: list[str], run_id: str) -> Run:
    """Re-run the current checks on already-downloaded files (no new downloads)."""
    from .config import CLIPS, PROXIES
    from .records import all_sources

    pack = load_pack(pack_name)
    run = Run(run_id, Settings())
    ids = []
    for rec in all_sources():
        if rec.get("removed") or (lanes_sel and rec["lane"] not in lanes_sel):
            continue
        files = _files_for(rec)
        if not files:
            run.log(f"  {rec['source_id']}: no saved file, skipped")
            continue
        if rec["source_id"] not in run.sources:  # not yet reset in this (possibly resumed) recheck
            for sid in rec.get("shots", []):
                (PROXIES / f"{sid}.mp4").unlink(missing_ok=True)
            shutil.rmtree(CLIPS / rec["source_id"] / "shots", ignore_errors=True)
            kind = "pov" if rec["lane"] in ("pexels", "pixabay", "coverr") and not rec.get("breed") else "subject"
            rec["shots"] = []
            mark_for_processing(rec, files, kind, rec.get("tag_hint") if kind == "pov" else None)
            run.add_source(rec["source_id"])
        ids.append(rec["source_id"])
    process_pending(ids, pack, run.settings, run.log)
    _write_run_json(run, pack_name, "(recheck)", lanes_sel)
    return run


def recheck_rejected(pack_name: str, from_runs: list[str], reason: str, run_id: str,
                     lanes_sel: list[str] | None = None) -> Run:
    """Re-runs every check on just the shots that earlier runs rejected for `reason` (for example 'safety'
    after the safety rule changed). No downloads; shots kept earlier stay as they are. lanes_sel: only
    sources from these platforms (e.g. pexels pixabay coverr)."""
    import re

    from .process import cut_source

    pack = load_pack(pack_name)
    run = Run(run_id, Settings())
    if pack.get("breeds"):
        from .breeds import PER_SOURCE
        run.settings.max_segments_per_source = min(run.settings.max_segments_per_source, PER_SOURCE)
    pat = re.compile(r"\s(\S+_\d\d): rejected \(" + re.escape(reason))
    shots: dict[str, set[str]] = {}
    for r in from_runs:
        for line in (OUT / "clipfinder" / r / "run.log").read_text(encoding="utf-8").splitlines():
            m = pat.search(line)
            if m and (not lanes_sel or m[1].split("-", 1)[0] in lanes_sel):
                shots.setdefault(m[1].rsplit("_", 1)[0], set()).add(m[1])
    run.log(f"Recheck: {sum(map(len, shots.values()))} shots rejected for '{reason}' in {', '.join(from_runs)} "
            f"({len(shots)} sources); no downloads")
    ids = []
    for sid, only in sorted(shots.items()):
        rec = load_source(sid)
        if not rec or rec.get("removed") or not rec.get("process"):
            run.log(f"  {sid}: removed or no saved record, skipped")
            continue
        if not all(Path(f).exists() for f, _o, _i in rec["process"]["files"]):
            run.log(f"  {sid}: saved file missing, skipped")
            continue
        if sid not in run.sources:  # not yet cut in this (possibly resumed) recheck
            rec["cut_ok"] = False
            rec["processed_ok"] = False
            cut_source(rec, run.settings, run.log, only=only)
            run.add_source(sid)
        ids.append(sid)
    process_pending(ids, pack, run.settings, run.log)
    _write_run_json(run, pack_name, f"(recheck of '{reason}' rejects)", [])
    return run
