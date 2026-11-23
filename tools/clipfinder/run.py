"""The `find` run: search every lane, download, split, check, tag, then group and report."""
from __future__ import annotations

import datetime as dt
import shutil
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from . import download, lanes, media, vision, web
from .config import LINKS_FILE, OUT, PREVIEWS, Settings, load_env, load_pack, write_json
from .download import BotCheck, DownloadFailed
from .process import process_file
from .records import NeverUse, load_source, new_source, save_source, source_dir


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
        self.stopped: dict[str, str] = {}
        self.failures: list[dict] = []
        self.skipped: list[dict] = []
        self.sources: list[str] = []
        self.consecutive_fail = Counter()
        self.started = time.time()

    def log(self, msg: str) -> None:
        line = f"[{dt.datetime.now():%H:%M:%S}] {msg}"
        print(line, flush=True)
        self.logfile.write(line + "\n")
        self.logfile.flush()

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


def acquire(c: dict, run: Run, pack: dict, never: NeverUse, *, kind: str = "subject", pov_key: str | None = None) -> list[dict]:
    """Download one candidate post, make its source record and process it into shots."""
    s = run.settings
    platform = c["platform"]
    source_id = f"{platform}-{c['platform_id']}"
    if platform in run.stopped:
        return []
    old = load_source(source_id)
    if old:
        if old.get("removed"):
            return []
        raw = next((p for p in source_dir(source_id).glob("raw.*") if p.suffix in (".mp4", ".mkv", ".webm", ".mov")), None)
        if not old.get("processed_ok") and raw:
            run.log(f"  resume: processing saved file for {source_id}")
            for f in (source_dir(source_id) / "shots").glob("*"):
                f.unlink()
            return _process(old, raw, run, pack, kind, pov_key, c)
        if source_id not in run.sources:
            run.sources.append(source_id)
        return _load_shots(source_id)
    why = never.check(url=c["url"], handle=c.get("handle"), creator_name=c.get("creator_name"),
                      title=c.get("title", ""), description=c.get("description", ""))
    if why:
        run.skipped.append({"url": c["url"], "reason": why})
        run.log(f"  skip {c['url']}: {why}")
        return []
    d = source_dir(source_id)
    run.log(f"  download {platform} {c['url']}  (tag hint: {c.get('tag') or '-'})")
    try:
        if c.get("extra", {}).get("file_url"):  # stock API gives a direct file
            web.download_file(c["extra"]["file_url"], d / "raw.mp4", gap=s.request_gap_seconds)
            path, info = d / "raw.mp4", {}
        else:
            max_sec = 120 if platform == "vimeo" else (180 if platform in ("youtube", "other") else None)
            path, info = download.download_post(c["url"], d, max_seconds=max_sec)
        run.consecutive_fail[platform] = 0
    except BotCheck as e:
        shutil.rmtree(d, ignore_errors=True)
        run.failures.append({"url": c["url"], "reason": f"bot check: {e}"})
        run.stop_platform(platform, f"bot check / block message ({e})")
        return []
    except (DownloadFailed, Exception) as e:
        shutil.rmtree(d, ignore_errors=True)
        run.failures.append({"url": c["url"], "reason": str(e)[:300]})
        run.log(f"    failed, skipped: {str(e)[:160]}")
        run.consecutive_fail[platform] += 1
        if run.consecutive_fail[platform] >= 5:
            run.stop_platform(platform, "5 downloads in a row failed (usually means login is required)")
        return []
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
        return []
    if c.get("lane") == "coverr":
        lanes.coverr_report_download(c["extra"]["coverr_id"], load_env())
    rec = new_source(source_id=source_id, lane=c["lane"], platform=platform, url=info.get("webpage_url") or c["url"],
                     creator_handle=handle, creator_name=creator_name, creator_url=creator_url,
                     title=info.get("title") or c.get("title", ""), license=c.get("license"),
                     license_url=c.get("license_url"), query=c.get("query", ""), tag_hint=c.get("tag") or pov_key,
                     extra={"why_found": c.get("why"), **{k: v for k, v in c.get("extra", {}).items() if k not in ("file_url",)}})
    save_source(rec)
    return _process(rec, path, run, pack, kind, pov_key, c)


def _process(rec, path, run, pack, kind, pov_key, c) -> list[dict]:
    try:
        shots = process_file(rec, path, pack, run.settings, run.log, kind=kind, pov_key=pov_key)
    except Exception as e:
        import traceback
        run.log(f"    processing error (will be retried next run from the saved file): {e}")
        run.logfile.write(traceback.format_exc())
        run.failures.append({"url": c["url"], "reason": f"processing error: {e}"})
        return []
    rec["shots"] = [m["shot_id"] for m in shots]
    rec["processed_ok"] = True
    save_source(rec)
    run.sources.append(rec["source_id"])
    return shots


def _load_shots(source_id: str) -> list[dict]:
    from .config import read_json

    return [read_json(p) for p in sorted((source_dir(source_id) / "shots").glob("*.json"))]


# ---------------------------------------------------------------- lanes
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
    run.log(f"  downloading {len(chosen)} posts")
    for c in chosen:
        acquire(c, run, pack, never)


def lane_youtube(pack, subject, env, run, never):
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
            if load_source(source_id):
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
            # CLIP thumbnail filter: drop animation, AI, slideshows, text-heavy, talking heads, news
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
                run.log(f"  thumbnail rejected ({ts:.2f}): {c['title'][:60]}")
                continue
            # 144p preview -> shots -> rank against the tag -> segment-only full-quality download
            pdir = PREVIEWS / c["platform_id"]
            run.log(f"  preview 144p: {c['title'][:70]}  [{c['license'] or 'standard YouTube license'}]")
            try:
                ppath, _ = download.download_preview(c["url"], pdir, s.preview_max_seconds)
            except BotCheck as e:
                run.stop_platform("youtube", str(e))
                break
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
                continue
            segs = [(a, b) for *_x, a, b in sorted(best, key=lambda r: r[3])]
            c["why"] = (f"YouTube search '{q}'; {'Creative Commons' if c['license'] else 'standard license (credited)'}; "
                        f"best {len(best)} of {len(ranked)} preview shots for '{tag}' "
                        f"(CLIP match {', '.join(f'{r[1]:.2f}' for r in best)})")
            c["tag"] = tag
            d = source_dir(f"youtube-{c['platform_id']}")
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
            rec = new_source(source_id=f"youtube-{c['platform_id']}", lane="youtube", platform="youtube", url=c["url"],
                             creator_handle=c["handle"], creator_name=c["creator_name"], creator_url=c["creator_url"],
                             title=c["title"], license=c["license"], license_url=c["license_url"], query=q, tag_hint=tag,
                             extra={"why_found": c["why"], "segments": segs, "channel_id": c["extra"]["channel_id"]})
            save_source(rec)
            shots = []
            for i, (f, (a, b)) in enumerate(zip(files, segs)):
                shots += process_file(rec, f, pack, s, run.log, start_index=i * 10, offset=a)
            rec["shots"] = [m["shot_id"] for m in shots]
            save_source(rec)
            run.sources.append(rec["source_id"])
            per_creator[c["handle"]] += len(shots)
            taken += 1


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
        if acquire(c, run, pack, never):
            taken += 1
    if no_links:
        run.stop_platform("vimeo", f"{no_links} usable CC videos allow downloads, but the Vimeo token has no "
                                   "'Video Files' scope, so the API gives no download links. Make a new token with "
                                   "Public + Video Files at developer.vimeo.com and replace VIMEO_API_KEY")


def lane_stock(pack, env, run, never):
    s = run.settings
    run.log("== Lane 3: stock POV cutaways (Pixabay and Coverr)")
    for key, pv in pack["pov"].items():
        if key.startswith("_") or (s.povs and key not in s.povs):
            continue
        queries = [pv["query"]] + [q for q in pv.get("queries", []) if q != pv["query"]]
        for lane_name, fn in (("pixabay", lanes.pixabay_search), ("coverr", lanes.coverr_search)):
            got = 0
            for q in queries:
                if got >= s.stock_per_pov:
                    break
                try:
                    found = fn(q, env, run)
                except Exception as e:
                    run.log(f"  {lane_name} error: {e}")
                    continue
                tries = 0
                for c in found:
                    if got >= s.stock_per_pov or tries >= s.stock_tries_per_query:
                        break
                    if (c["extra"].get("duration") or 0) > 40:
                        continue
                    c["why"] = f"{lane_name} search '{q}' for POV '{key}'"
                    tries += 1
                    if acquire(c, run, pack, never, kind="pov", pov_key=key):
                        got += 1


def lane_links(pack, run, never):
    cands = lanes.links_inbox(LINKS_FILE)
    if not cands:
        return
    run.log(f"== Manual inbox: {len(cands)} links in clips-inbox/links.txt")
    for c in cands:
        c["why"] = "pasted by the owner into clips-inbox/links.txt"
        acquire(c, run, pack, never)


def find(pack_name: str, subject: str, run_id: str, settings: Settings, lane_names: list[str]) -> Run:
    env = load_env()
    pack = load_pack(pack_name)
    never = NeverUse()
    run = Run(run_id, settings)
    run.main_dog_handles = []
    run.log(f"Clip finder run '{run_id}': pack={pack_name}, subject='{subject}', lanes={lane_names}")
    if "links" in lane_names:
        lane_links(pack, run, never)
    if "serper" in lane_names:
        lane_serper(pack, subject, env, run, never)
    if "youtube" in lane_names:
        lane_youtube(pack, subject, env, run, never)
    if "vimeo" in lane_names:
        lane_vimeo(pack, subject, env, run, never)
    if "stock" in lane_names:
        lane_stock(pack, env, run, never)
    write_json(run.dir / "run.json", {
        "run_id": run_id, "pack": pack_name, "subject": subject, "lanes": lane_names,
        "paid_queries": dict(run.queries), "cached_queries": dict(run.cached), "youtube_units": run.youtube_units,
        "serper_budget": settings.serper_queries_per_video, "stopped_platforms": run.stopped,
        "failures": run.failures, "skipped": run.skipped, "sources": run.sources,
        "main_dog_handles": run.main_dog_handles, "minutes": round((time.time() - run.started) / 60, 1),
    })
    run.log(f"Done searching and importing in {(time.time() - run.started) / 60:.1f} min")
    return run


def recheck(pack_name: str, lanes_sel: list[str], run_id: str) -> Run:
    """Re-run the current checks on already-downloaded files (no new downloads)."""
    from .config import PROXIES
    from .records import all_sources

    pack = load_pack(pack_name)
    run = Run(run_id, Settings())
    run.main_dog_handles = []
    for rec in all_sources():
        if rec.get("removed") or (lanes_sel and rec["lane"] not in lanes_sel):
            continue
        raw = next((p for p in source_dir(rec["source_id"]).glob("raw.*") if p.suffix in (".mp4", ".mkv", ".webm", ".mov")), None)
        if not raw:
            run.log(f"  {rec['source_id']}: no saved file (segment-only source), skipped")
            continue
        for f in (source_dir(rec["source_id"]) / "shots").glob("*"):
            f.unlink()
        for sid in rec.get("shots", []):
            (PROXIES / f"{sid}.mp4").unlink(missing_ok=True)
        kind = "pov" if rec["lane"] in ("pixabay", "coverr") else "subject"
        run.log(f"  recheck {rec['source_id']}")
        _process(rec, raw, run, pack, kind, rec.get("tag_hint") if kind == "pov" else None, {"url": rec["url"]})
    write_json(run.dir / "run.json", {"run_id": run_id, "pack": pack_name, "subject": "(recheck)", "lanes": lanes_sel,
                                      "paid_queries": {}, "cached_queries": {}, "youtube_units": 0,
                                      "serper_budget": 0, "stopped_platforms": {}, "failures": run.failures,
                                      "skipped": [], "sources": run.sources, "main_dog_handles": [],
                                      "minutes": round((time.time() - run.started) / 60, 1)})
    return run
