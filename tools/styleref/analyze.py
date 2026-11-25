"""Style research: Gemini watches public YouTube videos by URL (no download) and describes them.

Usage:  tools/.venv/Scripts/python tools/styleref/analyze.py
Answers go to docs/style-research/<id>.md and are cached in cache/gemini/styleref/, so a
rerun only asks again for videos that have no answer yet. Only the first 8 minutes of each
video are sent (start/end offsets) to stay inside the free tier. The key is never printed.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "docs" / "style-research"
CACHE_DIR = ROOT / "cache" / "gemini" / "styleref"
API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MODELS = ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash", "gemini-2.5-flash", "gemini-3.5-flash-lite"]
USER_AGENT = "dog-video-engine-styleref/0.1 (personal documentary channel tool)"
END_SECONDS = 480
GAP_SECONDS = 70  # pause between videos so the per-minute token limit can refill

ART_DIRECTOR = """You are a senior documentary art director. Watch this YouTube video (only the part provided)
and write a precise production breakdown that an editor could copy. Use mm:ss timestamps for every example.
Cover each heading, with concrete observations, not praise:

1. Hook structure: what happens in the first 30 s, second by second; how the question/promise is set up.
2. Shot length: typical and shortest/longest shot durations; where pacing speeds up or slows down.
3. Footage types: archive photos, archive video, stock, maps, 3D, screen captures, text-only plates; share of each.
   How still photos are made to move (pan, zoom, parallax/2.5D, cut-outs, depth).
4. Typography: font style (serif/sans/condensed/mono), weight, case, letter spacing, size relative to frame,
   placement, colour, and exactly how text enters, holds and leaves (frames/timing, easing, mask, fade, type-on).
5. Numbers and data: how figures, dates, money, rankings or stats are shown and animated.
6. Transitions: cut types, match cuts, whip/blur, dip to black, paper/film textures; how chapters are marked.
7. Colour grade and texture: palette, contrast, saturation, grain, vignette, film burn, halation, paper, scan lines.
8. Music and sound design: music style and how it moves with the story, risers, hits, whooshes, room tone, silences.
9. Narration pacing: speed, pauses, how lines land on visuals.
10. What makes it feel premium (and what it avoids doing).
11. Five techniques an editor could steal, each in one line with a timestamp.
Be honest about anything you could not see or hear clearly."""

TECHNIQUES = """This video is a creator explaining their own editing / map-making workflow. Watch the part provided and
extract EVERY concrete technique they explain or show, as a numbered list. For each: the technique, how exactly it
is done (software, settings, steps, timings, assets), why they do it, and the mm:ss timestamp.
Then list any rules of thumb they state, tools/plugins/asset sources they name, and things they say to avoid.
Do not invent steps they did not show; say when something is unclear."""

VIDEOS = [
    ("1-magnatesmedia", "MagnatesMedia: storytelling + moving archive photos", "https://www.youtube.com/watch?v=x1_a20ZDBlU", ART_DIRECTOR),
    ("2-dodford", "Dodford: cinematic pacing + sound design", "https://www.youtube.com/watch?v=dujnjw_s8bY", ART_DIRECTOR),
    ("3-lemmino", "LEMMiNO: premium typography + restraint", "https://www.youtube.com/watch?v=kd2KEHvK-q8", ART_DIRECTOR),
    ("4-johnny-harris", "Johnny Harris: signature animated maps", "https://www.youtube.com/watch?v=LjieOlWXwTw", ART_DIRECTOR),
    ("5-dodford-breakdown", "Dodford's own editing breakdown", "https://www.youtube.com/watch?v=nUswBhWr7lY", TECHNIQUES),
    ("6-johnny-harris-maps", "Johnny Harris's own map workflow", "https://www.youtube.com/watch?v=GsojLuJpe_0", TECHNIQUES),
]


def ask(key: str, url: str, prompt: str) -> tuple[str, str]:
    body = {
        "contents": [{"parts": [
            {"file_data": {"file_uri": url}, "video_metadata": {"start_offset": "0s", "end_offset": f"{END_SECONDS}s"}},
            {"text": prompt},
        ]}],
        "generationConfig": {"temperature": 0.3},
    }
    errors = []
    for model in MODELS:
        for attempt in range(2):
            try:
                r = requests.post(API.format(model=model), json=body, timeout=600,
                                  headers={"x-goog-api-key": key, "User-Agent": USER_AGENT})
            except requests.RequestException as e:
                errors.append(f"{model}: network error {type(e).__name__}")
                time.sleep(10)
                continue
            if r.status_code == 200:
                data = r.json()
                try:
                    text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
                except (KeyError, IndexError):
                    errors.append(f"{model}: empty answer ({json.dumps(data)[:200]})")
                    break
                if text.strip():
                    return model, text
                errors.append(f"{model}: empty answer")
                break
            msg = r.text[:600]
            if r.status_code in (429, 503, 500):
                if re.search(r"per.?day|PerDay|daily", msg, re.I):
                    errors.append(f"{model}: daily quota used up")
                    break
                m = re.search(r'"retryDelay":\s*"(\d+(?:\.\d+)?)s"', msg)
                delay = float(m.group(1)) + 2 if m else 60
                print(f"    {model} busy (HTTP {r.status_code}), waiting {delay:.0f} s", flush=True)
                time.sleep(delay)
                errors.append(f"{model}: busy {r.status_code}")
                continue
            errors.append(f"{model}: HTTP {r.status_code}: {msg[:300]}")
            break
    raise RuntimeError("; ".join(errors))


def main() -> int:
    load_dotenv(ROOT / ".env")
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        print("GEMINI_API_KEY is missing from .env")
        return 1
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    failed = 0
    first = True
    for vid, title, url, prompt in VIDEOS:
        cache = CACHE_DIR / f"{vid}.json"
        if cache.exists():
            print(f"[cached] {title}")
            ans = json.loads(cache.read_text(encoding="utf-8"))
        else:
            if not first:
                time.sleep(GAP_SECONDS)
            first = False
            print(f"[asking] {title} ...", flush=True)
            try:
                model, text = ask(key, url, prompt)
            except RuntimeError as e:
                print(f"    FAILED: {e}")
                failed += 1
                continue
            ans = {"model": model, "text": text, "url": url, "title": title,
                   "range": f"0:00-{END_SECONDS // 60}:00", "date": time.strftime("%Y-%m-%d")}
            cache.write_text(json.dumps(ans, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"    done ({model}, {len(text)} chars)")
        md = (f"# {ans['title']}\n\nSource: {ans['url']}  \nWatched by: {ans['model']} (Gemini, by URL, no download), "
              f"range {ans['range']}, on {ans['date']}.  \nThis is Gemini's description, used only as style research.\n\n"
              f"{ans['text'].strip()}\n")
        (OUT_DIR / f"{vid}.md").write_text(md, encoding="utf-8")
    print("FAILED: %d" % failed if failed else "All 6 answered.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
