"""Location and object B-roll for a video: stock footage of the places and things the script names.

  tools/.venv/Scripts/python -I tools/broll/find.py --project extinct-breeds [--want 2] [--budget-min 60]

Reads projects/<p>/broll.json (one item per place or object: what Gemini must see, search queries, the script
phrases it goes under). Sources, in order: Pixabay videos (Pixabay Content License) and Coverr (Coverr License),
both free for commercial use; both APIs are official and keyed (.env PIXABAY_API_KEY, COVERR_API_KEY; keys are
never printed). AI-generated stock is skipped. For each item, candidates (16:9, at least 1920x1080) are
downloaded one at a time, paced, at their 1080p rendition, and cut into up to two segments of at most 5 s
(CLAUDE.md) that contain no cut. Gemini (Flash-Lite, cached) then checks frames of both segments: it must show
what the item says, with no readable text, logo or watermark, no dog (a dog in stock footage would be a breed
nobody checked), no animal hurt, hunted or in distress, real camera footage, and for 'period' items no modern
objects. Passing segments go to library/broll/<p>/<item>/ (1920x1080, H.264, no sound) with a source record
(platform, URL, creator, date found, licence) in projects/<p>/broll.picks.json. Re-runs keep earlier picks and
skip candidates already judged. Time budget: --budget-min, or JOB_END / JOB_MINUTES_LEFT from RUN-NEXT.bat.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "archive"))
import sources as S  # noqa: E402
from clipfinder.gemini import Gemini, GeminiQuota, GeminiError  # noqa: E402
from clipfinder.records import NeverUse  # noqa: E402

UA = "dog-video-engine-broll/0.1 (personal documentary channel tool; credits every creator)"
SEG = 5.0  # seconds, CLAUDE.md maximum clip segment
MAX_DOWNLOAD_S = 45
PROMPT_VERSION = "broll-1"
TMP = ROOT / "cache" / "tmp" / "broll"


def log(*a):
    print(*a, flush=True)


def load(p: Path, default=None):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


# ---------------------------------------------------------------- search


def pixabay(q: str, key: str) -> list[dict]:
    r = requests.get("https://pixabay.com/api/videos/", params={"key": key, "q": q, "per_page": 20, "safesearch": "true",
                                                              "video_type": "film"}, timeout=30, headers={"User-Agent": UA})
    if r.status_code == 429:
        log("      pixabay: rate limited, waiting 65 s")
        time.sleep(65)
        return []
    r.raise_for_status()
    out = []
    for h in r.json().get("hits", []):
        if h.get("isAiGenerated") or h.get("duration", 99) > MAX_DOWNLOAD_S:
            continue
        rends = [v for v in h["videos"].values() if v.get("url") and v.get("width", 0) >= 1920 and v.get("height", 0) >= 1080]
        if not rends:
            continue
        v = min(rends, key=lambda v: v["width"])  # the 1080p rendition, not 4K
        if abs(v["width"] / v["height"] - 16 / 9) > 0.05:
            continue
        out.append({"platform": "pixabay", "id": f"pixabay_{h['id']}", "url": h["pageURL"], "file": v["url"],
                    "creator": h.get("user") or "", "creator_url": f"https://pixabay.com/users/{h.get('user')}-{h.get('user_id')}/",
                    "title": h.get("tags", ""), "duration": h.get("duration"), "width": v["width"], "height": v["height"],
                    "license": "Pixabay Content License (free for commercial use, no attribution required)"})
    return out


def coverr(q: str, key: str) -> list[dict]:
    r = requests.get("https://api.coverr.co/videos", params={"query": q, "page_size": 20, "urls": "true"},
                     headers={"Authorization": f"Bearer {key}", "User-Agent": UA}, timeout=30)
    if r.status_code == 429:
        log("      coverr: rate limited, waiting 65 s")
        time.sleep(65)
        return []
    r.raise_for_status()
    out = []
    for h in r.json().get("hits", []):
        if h.get("is_ai_generated") or h.get("is_premium") or h.get("is_vertical"):
            continue
        if (h.get("max_width") or 0) < 1920 or (h.get("max_height") or 0) < 1080 or float(h.get("duration") or 99) > MAX_DOWNLOAD_S:
            continue
        if h.get("aspect_ratio") not in ("16:9", None):
            continue
        u = (h.get("urls") or {}).get("mp4_download") or (h.get("urls") or {}).get("mp4")
        if not u:
            continue
        out.append({"platform": "coverr", "id": f"coverr_{h['id']}", "url": f"https://coverr.co/videos/{h.get('slug')}", "file": u,
                    "creator": "Coverr", "creator_url": "https://coverr.co", "title": f"{h.get('title', '')}: {h.get('description', '')}",
                    "duration": float(h.get("duration") or 0), "width": 1920, "height": 1080, "coverr_id": h["id"],
                    "license": "Coverr License (free for commercial use, no attribution required)"})
    return out


# ---------------------------------------------------------------- footage


def download(url: str, dest: Path) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        with requests.get(url, stream=True, timeout=60, headers={"User-Agent": UA}) as r:
            if r.status_code != 200:
                log(f"      download refused (HTTP {r.status_code})")
                return False
            with open(dest, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
        return dest.stat().st_size > 100_000
    except requests.RequestException as e:
        log(f"      download failed: {type(e).__name__}")
        return False


def frames_at(path: Path, times: list[float]) -> list[np.ndarray]:
    cap = cv2.VideoCapture(str(path))
    out = []
    for t in times:
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, f = cap.read()
        if ok:
            out.append(f)
    cap.release()
    return out


def windows(path: Path) -> list[float]:
    """Start times of up to two 5 s windows with no cut inside (sampled at 6 fps; a cut is a big histogram jump)."""
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    dur = n / fps if n else 0
    step = max(1, int(round(fps / 6)))
    hists, ts = [], []
    i = 0
    while True:
        ok = cap.grab()
        if not ok:
            break
        if i % step == 0:
            ok, f = cap.retrieve()
            if not ok:
                break
            small = cv2.resize(f, (160, 90))
            h = cv2.calcHist([cv2.cvtColor(small, cv2.COLOR_BGR2HSV)], [0, 1], None, [16, 8], [0, 180, 0, 256])
            hists.append(cv2.normalize(h, h).flatten())
            ts.append(i / fps)
        i += 1
    cap.release()
    if dur < SEG + 0.4 or len(hists) < 4:
        return []
    cuts = [ts[k] for k in range(1, len(hists)) if cv2.compareHist(hists[k - 1], hists[k], cv2.HISTCMP_BHATTACHARYYA) > 0.45]
    ok = lambda s: s >= 0 and s + SEG <= dur - 0.2 and not any(s - 0.1 <= c <= s + SEG + 0.1 for c in cuts)
    starts = [s for s in np.arange(0.3, dur - SEG, 0.25) if ok(s)]
    if not starts:
        return []
    first = starts[len(starts) // 4] if len(starts) > 4 else starts[0]
    second = [s for s in starts if s >= first + SEG + 0.5]
    return [round(first, 2)] + ([round(second[len(second) // 2], 2)] if second else [])


def cut(src: Path, start: float, dest: Path) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{start:.2f}", "-i", str(src), "-t", f"{SEG:.2f}", "-an",
           "-vf", "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=30", "-c:v", "libx264", "-crf", "18",
           "-preset", "medium", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dest)]
    return subprocess.run(cmd).returncode == 0 and dest.exists()


SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "shows_subject": {"type": "BOOLEAN"},
        "description": {"type": "STRING"},
        "on_screen_text": {"type": "BOOLEAN"},
        "text_seen": {"type": "STRING"},
        "dog_visible": {"type": "BOOLEAN"},
        "animal_harmed": {"type": "BOOLEAN"},
        "modern_objects": {"type": "BOOLEAN"},
        "real_footage": {"type": "BOOLEAN"},
        "quality_ok": {"type": "BOOLEAN"},
    },
    "required": ["shows_subject", "description", "on_screen_text", "dog_visible", "animal_harmed", "modern_objects", "real_footage", "quality_ok"],
}


def prompt(show: str, n: int) -> str:
    return (f"These {n} images are frames from short stock-footage segments that a history documentary wants to use as "
            f"B-roll for: '{show}'.\n"
            "Answer strictly:\n"
            "- shows_subject: true only if the footage clearly shows that subject in every frame.\n"
            "- description: one sentence, what the frames show.\n"
            "- on_screen_text: true if ANY readable text, letters, numbers, caption, logo, watermark, brand name or sign with "
            "words is visible in any frame. text_seen: what it says.\n"
            "- dog_visible: true if a dog (or wolf, fox or any canine) appears in any frame, even small.\n"
            "- animal_harmed: true if any animal is hurt, killed, hunted, chased, trapped, bleeding, dead or in distress.\n"
            "- modern_objects: true if anything clearly modern is visible (cars, phones, plastic, electric lights, modern "
            "clothing, power lines, modern buildings or appliances).\n"
            "- real_footage: true only for real camera footage (not CGI, 3D render, animation or AI-generated).\n"
            "- quality_ok: true if sharp, well exposed and steady enough for a 1080p documentary.")


def judge(gem: Gemini, item: dict, seg_files: list[Path]) -> dict:
    jpgs = []
    for s in seg_files:
        for f in frames_at(s, [0.2, 2.5, 4.7]):
            small = cv2.resize(f, (640, 360))
            ok, buf = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 85])
            jpgs.append(buf.tobytes())
    ans = gem.ask(jpgs, prompt(item["show"], len(jpgs)), SCHEMA, cache_salt=PROMPT_VERSION)
    why = []
    if not ans.get("shows_subject"):
        why.append("does not show the subject")
    if ans.get("on_screen_text"):
        why.append(f"text on screen ({ans.get('text_seen') or 'unspecified'})")
    if ans.get("dog_visible"):
        why.append("a dog is visible")
    if ans.get("animal_harmed"):
        why.append("an animal is harmed or in distress")
    if not ans.get("real_footage"):
        why.append("not real footage")
    if not ans.get("quality_ok"):
        why.append("not sharp or steady enough")
    if item.get("period") and ans.get("modern_objects"):
        why.append("modern objects in a scene standing in for the past")
    return {"ok": not why, "why": why, "gemini": {k: ans.get(k) for k in SCHEMA["properties"]} | {"model": ans.get("model")}}


# ---------------------------------------------------------------- main


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--want", type=int, default=2, help="clips (source videos) per item")
    ap.add_argument("--max-tries", type=int, default=4, help="candidates judged per item per run")
    ap.add_argument("--budget-min", type=float, default=None)
    ap.add_argument("--only", nargs="*", help="item ids")
    a = ap.parse_args()

    if a.budget_min is not None:
        end = time.time() + a.budget_min * 60
    elif os.environ.get("JOB_END"):
        end = float(os.environ["JOB_END"])
    else:
        end = time.time() + float(os.environ.get("JOB_MINUTES_LEFT", 90)) * 60

    pdir = ROOT / "projects" / a.project
    manifest = load(pdir / "broll.json")
    picks_file = pdir / "broll.picks.json"
    picks = load(picks_file, {"items": {}})
    lib = ROOT / "library" / "broll" / a.project
    never = NeverUse()
    pk, ck = S.env("PIXABAY_API_KEY"), S.env("COVERR_API_KEY")
    gcfg = load(ROOT / "src" / "packs" / "breed-doc" / "clipfinder.json")["breedCheck"]["gemini"]
    gem = Gemini(S.env("GEMINI_API_KEY"), gcfg.get("models", ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]),
                 gcfg.get("requestsPerMinute", 8), daily_cap=max(400, gcfg.get("dailyCap", 200)), log=log)
    today = dt.date.today().isoformat()

    def save():
        picks_file.write_text(json.dumps(picks, ensure_ascii=False, indent=1), encoding="utf-8")

    seen_global = {c["sourceId"] for it in picks["items"].values() for c in it.get("clips", [])}
    for item in manifest["items"]:
        if a.only and item["id"] not in a.only:
            continue
        if time.time() > end:
            log("time budget reached: stopping the B-roll search with what it has")
            break
        rec = picks["items"].setdefault(item["id"], {"clips": [], "judged": {}})
        rec.update({"show": item["show"], "chapters": item["chapters"], "anchors": item["anchors"]})
        blocked = set(manifest.get("blocked") or {})
        rec["clips"] = [c for c in rec["clips"] if c["sourceId"] not in blocked]
        have = len({c["sourceId"] for c in rec["clips"] if (ROOT / c["file"]).exists()})
        log(f"== {item['id']}: {item['show']} ({have} of {a.want})")
        if have >= a.want:
            continue
        cands, seen = [], set()
        for q in item["queries"]:
            for fn, key in ((pixabay, pk), (coverr, ck)):
                if not key:
                    continue
                try:
                    for c in fn(q, key):
                        if c["id"] not in seen:
                            seen.add(c["id"])
                            cands.append(c)
                except requests.RequestException as e:
                    log(f"      {fn.__name__}: search failed ({type(e).__name__})")
                time.sleep(1.0)
            if len(cands) >= 12:
                break
        # only candidates whose own title or tags name the subject (search engines pad results with anything)
        keys = {w for q in item["queries"] for w in q.lower().split() if len(w) >= 4} | set(item.get("keywords", []))
        cands = [c for c in cands if any(k in c["title"].lower() for k in keys)]
        # alternate the two sources so neither dominates; shorter clips first (smaller downloads)
        px = sorted([c for c in cands if c["platform"] == "pixabay"], key=lambda c: c["duration"] or 99)
        cv = [c for c in cands if c["platform"] == "coverr"]
        order = [x for pair in zip(px, cv) for x in pair] + px[len(cv):] + cv[len(px):]
        tries = 0
        for c in order:
            if have >= a.want or tries >= a.max_tries or time.time() > end:
                break
            if c["id"] in rec["judged"] or c["id"] in seen_global or c["id"] in blocked:
                continue
            why = never.check(url=c["url"], handle=c["creator"], creator_name=c["creator"])
            if why:
                rec["judged"][c["id"]] = {"ok": False, "why": [why]}
                continue
            tries += 1
            raw = TMP / f"{c['id']}.mp4"
            log(f"   {c['platform']} {c['url']} ({c['duration']} s)")
            if not (raw.exists() or download(c["file"], raw)):
                rec["judged"][c["id"]] = {"ok": False, "why": ["download failed"]}
                continue
            if c["platform"] == "coverr":
                try:  # Coverr's API terms: report each download
                    requests.patch(f"https://api.coverr.co/videos/{c['coverr_id']}/stats/downloads",
                                   headers={"Authorization": f"Bearer {ck}", "User-Agent": UA}, timeout=20)
                except requests.RequestException:
                    pass
            starts = windows(raw)
            if not starts:
                rec["judged"][c["id"]] = {"ok": False, "why": ["no 5 s stretch without a cut"]}
                raw.unlink(missing_ok=True)
                continue
            segs = []
            for k, s in enumerate(starts):
                dest = lib / item["id"] / f"{c['id']}_{k}.mp4"
                if cut(raw, s, dest):
                    segs.append((s, dest))
            try:
                v = judge(gem, item, [d for _, d in segs])
            except GeminiQuota as e:
                log(f"      gemini: {e}; stopping the B-roll check for this run")
                save()
                return 0
            except GeminiError as e:
                log(f"      gemini: {e}")
                v = {"ok": False, "why": [f"gemini error: {e}"]}
            rec["judged"][c["id"]] = {"ok": v["ok"], "why": v["why"], "url": c["url"], "seen": (v.get("gemini") or {}).get("description")}
            raw.unlink(missing_ok=True)
            if not v["ok"]:
                log(f"      rejected: {'; '.join(v['why'])}")
                for _, d in segs:
                    d.unlink(missing_ok=True)
                continue
            log(f"      OK: {v['gemini']['description']}")
            for s, d in segs:
                rec["clips"].append({"file": d.relative_to(ROOT).as_posix(), "in": s, "seconds": SEG, "width": 1920, "height": 1080,
                                     "sourceId": c["id"], "gemini": v["gemini"],
                                     "source": {"source_id": c["id"], "platform": c["platform"], "url": c["url"],
                                                "creator_handle": c["creator"], "creator_name": c["creator"],
                                                "creator_url": c["creator_url"], "title": c["title"][:200],
                                                "date_found": today, "license": c["license"]}})
            seen_global.add(c["id"])
            have += 1
            save()
        rec["status"] = "found" if have else "missing"
        log(f"   -> {have} clip(s)")
        save()
    save()
    n = sum(1 for it in picks["items"].values() if it.get("clips"))
    log(f"done: {n} of {len(manifest['items'])} items have B-roll")
    return 0


if __name__ == "__main__":
    sys.exit(main())
