"""Archive layer: find, check and download the archive images a project's script asks for.

  tools/.venv/Scripts/python -I tools/archive/find.py --project extinct-breeds [--only id ...] [--pack breed-doc]

For each item in projects/<project>/archive.json:
  1. search the open-access collections named in its queries (Wikimedia Commons, Library of Congress, Internet
     Archive, Smithsonian Open Access, the Met, Art Institute of Chicago, Cleveland Museum of Art) and, last,
     Serper web image search;
  2. rank candidates (open licence first, then how well the title fits, then resolution) and ask Gemini about
     the best ones: does the image show what the cue describes, what kind of image is it, is it AI-made, is
     there a watermark, is there readable text, where is the subject;
  3. keep the best match (cue items) or every distinct match (extra items), download the full image to
     library/archive/<project>/ (D:), and record its source, creator, licence and the Gemini answer.
Writes projects/<project>/archive.picks.json, out/<project>/archive/sheets/<id>.jpg (contact sheets for the
owner) and lists every cue with no match, with the closest image used instead.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import io
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "archive"))
import sources as S  # noqa: E402
from clipfinder.gemini import Gemini, GeminiQuota  # noqa: E402

CACHE = ROOT / "cache" / "archive"
LIB = ROOT / "library" / "archive"
OPEN = {"wikimedia_commons", "library_of_congress", "internet_archive", "smithsonian_open_access", "met_museum_open_access",
        "art_institute_chicago_open_access", "cleveland_museum_open_access"}
PROMPT_VERSION = "archive-1"

SCHEMA = {
    "type": "object",
    "properties": {
        "matches": {"type": "boolean"},
        "confidence": {"type": "number"},
        "depicts": {"type": "string"},
        "image_kind": {"type": "string", "enum": ["photograph", "painting", "engraving_or_print", "drawing", "museum_object_photo",
                                                  "modern_illustration", "screenshot_or_webpage", "other"]},
        "ai_generated": {"type": "boolean"},
        "watermark_or_logo": {"type": "boolean"},
        "readable_text": {"type": "string"},
        "text_in_margin_only": {"type": "boolean"},
        "subject_x": {"type": "number"},
        "subject_y": {"type": "number"},
        "distressing": {"type": "boolean"},
    },
    "required": ["matches", "confidence", "depicts", "image_kind", "ai_generated", "watermark_or_logo", "readable_text",
                 "text_in_margin_only", "subject_x", "subject_y", "distressing"],
}


def prompt(item: dict) -> str:
    return (
        "You check archive images for a history documentary. Be strict and literal.\n"
        f"The script asks for: \"{item['cue']}\".\n"
        f"The image must show: {item['show']}.\n"
        "Answer about the image:\n"
        "- matches: true only if the image clearly shows what is required (not a different object, animal, scene or a modern photo when an old one is asked for).\n"
        "- confidence: 0 to 1.\n- depicts: one short sentence saying what the image actually shows.\n"
        "- image_kind.\n- ai_generated: true if it looks AI-generated or a modern digital fake.\n"
        "- watermark_or_logo: true if a stock-photo watermark, website logo, channel logo or overlaid credit is visible.\n"
        "- readable_text: any readable words in the image, verbatim, or empty.\n"
        "- text_in_margin_only: true if all readable text sits in a margin or caption strip that could be left out of frame.\n"
        "- subject_x, subject_y: where the main subject's centre is, as fractions of width and height (0..1).\n"
        "- distressing: true if an animal is shown hurt, bleeding, frightened or in danger (a museum specimen or old artwork is not distressing by itself)."
    )


PAUSED: dict[str, int] = {}  # host -> rate-limit failures; one URL refused after both waits pauses the host for this run
UPLOAD_GAP = float(os.environ.get("WIKIMEDIA_GAP_SECONDS") or 4.0)  # seconds between upload.wikimedia.org requests
PAUSE_AFTER = 1  # time budget (owner rule 2026-11-27): stop asking a refusing host early, use other sources


def polite_get(url: str, timeout: int = 60) -> requests.Response | None:
    """GET that honours rate limits: on 429/503 it waits (Retry-After, growing) and tries again; waiting is the
    only response to a limit (CLAUDE.md). A host that keeps refusing is paused for the rest of the run and its
    files are skipped (the next checked candidate from another source is used)."""
    host = url.split("/")[2]
    if PAUSED.get(host, 0) >= PAUSE_AFTER:
        return None
    waits = [60, 180]
    for attempt in range(len(waits) + 1):
        if "wikimedia.org" in host:
            gap = S._last.get("upload", 0) + UPLOAD_GAP - time.time()
            if gap > 0:
                time.sleep(gap)
            S._last["upload"] = time.time()
        try:
            r = requests.get(url, timeout=timeout, headers={"User-Agent": S.UA})
        except requests.RequestException:
            r = None
        if r is not None and r.status_code not in (429, 503):
            return r
        if attempt < len(waits):
            ra = r.headers.get("Retry-After") if r is not None else None
            w = max(waits[attempt], int(ra) if ra and ra.isdigit() else 0)
            print(f"      (rate limited by {host}, waiting {w} s)", flush=True)
            time.sleep(w)
    PAUSED[host] = PAUSED.get(host, 0) + 1
    if PAUSED[host] >= PAUSE_AFTER:
        print(f"      {host} keeps refusing (rate limit): paused for the rest of this run", flush=True)
    return None


def thumb_bytes(url: str) -> bytes | None:
    if not url:
        return None
    f = CACHE / "thumbs" / (hashlib.sha1(url.encode()).hexdigest() + ".jpg")
    if f.exists():
        return f.read_bytes()
    r = polite_get(url, 40)
    if r is None:
        return None
    if r.status_code != 200 or not r.headers.get("Content-Type", "").startswith("image"):
        return None
    try:
        im = Image.open(io.BytesIO(r.content)).convert("RGB")
    except Exception:
        return None
    im.thumbnail((900, 900))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(buf.getvalue())
    return buf.getvalue()


def dhash(b: bytes) -> int:
    im = Image.open(io.BytesIO(b)).convert("L").resize((9, 8))
    a = np.asarray(im, dtype=np.int16)
    bits = (a[:, 1:] > a[:, :-1]).flatten()
    return int("".join("1" if x else "0" for x in bits), 2)


def same(h1: int, h2: int) -> bool:
    return bin(h1 ^ h2).count("1") <= 10


def words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{4,}", (s or "").lower())}


def rank(item: dict, cands: list[dict]) -> list[dict]:
    want = words(item["cue"] + " " + item["show"])

    def score(c):
        text = (c["title"] + " " + c.get("description", "")).lower()
        fit = len(want & words(text)) / max(1, len(want)) + sum(2.0 for p in item.get("prefer", []) if p.lower() in text) + (
            1.5 if c.get("query", "").startswith("incategory:") else 0.0)  # a curated category beats a word match
        px = (c.get("width") or 800) * (c.get("height") or 600)
        return (1.0 if c["source"] in OPEN else 0.0) + 2.0 * fit + 0.15 * min(1.0, px / 2.0e6)

    return sorted(cands, key=score, reverse=True)


def download_full(c: dict, dest_dir: Path, stem: str) -> dict | None:
    url = S.ia_full(c) if c["source"] == "internet_archive" else c.get("full")
    if c["source"] == "wikimedia_commons" and c.get("thumb") and re.search(r"/\d+px-", c["thumb"]):
        # Wikimedia rate-limits original files hard (HTTP 429 since 2026) but serves its standard thumbnail sizes
        # from the cache: ask for the largest standard width up to 1920 px (enough for a 1080p frame with a push-in).
        w = c.get("width") or 0
        step = next((s for s in (1920, 1280, 960) if w > s), None)
        if step:
            url = re.sub(r"/\d+px-", f"/{step}px-", c["thumb"].split("?")[0], count=1)
    if not url:
        return None
    f = CACHE / "full" / (hashlib.sha1(url.encode()).hexdigest() + ".bin")
    if f.exists():
        content = f.read_bytes()
    else:
        r = polite_get(url, 120)
        if r is None or r.status_code != 200:
            print(f"      download refused: {url.split('/')[2]} -> {'paused or no answer' if r is None else 'HTTP ' + str(r.status_code)}", flush=True)
            return None
        content = r.content
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(content)
    try:
        im = Image.open(io.BytesIO(content))
        im.load()
    except Exception as e:
        print(f"      not an image file: {url.split('/')[2]} ({content[:40]!r}, {type(e).__name__})", flush=True)
        return None
    im = im.convert("RGB")
    if max(im.size) > 3000:
        im.thumbnail((3000, 3000), Image.LANCZOS)
    dest_dir.mkdir(parents=True, exist_ok=True)
    path = dest_dir / f"{stem}.jpg"
    im.save(path, "JPEG", quality=93)
    return {"file": str(path.relative_to(ROOT)).replace("\\", "/"), "width": im.size[0], "height": im.size[1], "downloaded_from": url}


def sheet(item: dict, rows: list[tuple[bytes, str, bool]], out: Path):
    if not rows:
        return
    W, H, cols = 360, 300, 4
    n = len(rows)
    img = Image.new("RGB", (cols * W, ((n + cols - 1) // cols) * (H + 70) + 50), (24, 22, 20))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 15)
    except OSError:
        font = ImageFont.load_default()
    d.text((10, 12), f"{item['id']}: {item['cue'][:150]}", fill=(240, 230, 210), font=font)
    for i, (b, label, ok) in enumerate(rows):
        x, y = (i % cols) * W, 50 + (i // cols) * (H + 70)
        im = Image.open(io.BytesIO(b)).convert("RGB")
        im.thumbnail((W - 10, H - 10))
        img.paste(im, (x + 5, y + 5))
        d.rectangle([x + 2, y + 2, x + W - 3, y + H - 3], outline=(90, 200, 90) if ok else (200, 70, 60), width=3)
        for j, line in enumerate([label[k:k + 46] for k in range(0, min(len(label), 184), 46)]):
            d.text((x + 6, y + H + 2 + j * 16), line, fill=(230, 220, 200), font=font)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "JPEG", quality=85)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--pack", default="breed-doc")
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--check", type=int, default=8, help="candidates Gemini looks at per item")
    a = ap.parse_args()
    pdir = ROOT / "projects" / a.project
    manifest = json.loads((pdir / "archive.json").read_text(encoding="utf-8"))
    gcfg = json.loads((ROOT / "src" / "packs" / a.pack / "clipfinder.json").read_text(encoding="utf-8"))["breedCheck"]["gemini"]
    key = S.env("GEMINI_API_KEY")
    if not key:
        raise SystemExit("GEMINI_API_KEY is missing from .env: archive images can't be checked")
    gem = Gemini(key, gcfg["models"], gcfg.get("requestsPerMinute", 8), daily_cap=max(400, gcfg.get("dailyCap", 200)))
    picks_path = pdir / "archive.picks.json"
    picks = json.loads(picks_path.read_text(encoding="utf-8")) if picks_path.exists() else {"items": {}}
    def taken_by_others(me: str) -> list[int]:
        return [p["dhash"] for k, it in picks["items"].items() if k != me for p in it.get("images", [])]

    for item in manifest["items"]:
        if a.only and item["id"] not in a.only:
            continue
        print(f"\n== {item['id']}: {item['cue']}")
        cands, seen = [], set()
        for src, qs in item["queries"].items():
            for q in qs:
                got = S.SOURCES[src](q)
                print(f"   {src}: '{q}' -> {len(got)}")
                for c in got:
                    k = c.get("full") or c.get("page") or c.get("thumb")
                    if k and k not in seen:
                        seen.add(k)
                        cands.append(c)
        ordered = rank(item, cands)
        checked, rows = [], []
        limit = a.check if item["kind"] == "cue" else a.check + 4
        for c in ordered:
            if len(checked) >= limit:
                break
            b = thumb_bytes(c.get("thumb") or c.get("full"))
            if not b:
                continue
            h = dhash(b)
            try:
                ans = gem.ask([b], prompt(item), SCHEMA, cache_salt=PROMPT_VERSION)
            except GeminiQuota as e:
                print("   STOPPED: " + str(e))
                break
            ok = (ans["matches"] and ans["confidence"] >= 0.7 and not ans["ai_generated"] and not ans["watermark_or_logo"]
                  and not ans["distressing"] and ans["image_kind"] != "screenshot_or_webpage"
                  # No words on the image (title cards, captions, catalogue numbers): on-screen words and numbers
                  # come from the script only (CLAUDE.md). Items that are documents set "allowText".
                  and (item.get("allowText") or not (ans.get("readable_text") or "").strip()))
            checked.append({"cand": c, "ans": ans, "ok": ok, "dhash": h, "thumb": b})
            rows.append((b, f"{'OK' if ok else 'NO'} {ans['confidence']:.2f} [{c['source'][:12]}] {ans['depicts']}", ok))
            print(f"   {'OK' if ok else 'no'} {ans['confidence']:.2f} {c['source']}: {c['title'][:60]} -> {ans['depicts'][:90]}")
        sheet(item, rows, ROOT / "out" / a.project / "archive" / "sheets" / f"{item['id']}.jpg")

        good = [x for x in checked if x["ok"]]
        # open licence first, then confidence, then size
        good.sort(key=lambda x: ((x["cand"]["source"] in OPEN), x["ans"]["confidence"], (x["cand"].get("width") or 0)), reverse=True)
        # A re-run keeps every earlier image whose file is still there and whose Gemini answer passes today's rule.
        images = []
        for old in (picks["items"].get(item["id"]) or {}).get("images", []):
            g = old.get("gemini") or {}
            still_ok = (g.get("matches") and g.get("confidence", 0) >= 0.7 and not g.get("ai_generated") and not g.get("watermark_or_logo")
                        and not g.get("distressing") and g.get("image_kind") != "screenshot_or_webpage"
                        and (item.get("allowText") or not (g.get("readable_text") or "").strip()))
            if still_ok and (ROOT / old["file"]).exists():
                images.append(old)
        if images:
            print(f"   kept {len(images)} earlier image(s)")
        want = 2 if item["kind"] == "cue" else 6
        for x in good:
            if len(images) >= want:
                break
            if any(same(x["dhash"], t) for t in taken_by_others(item["id"]) + [i["dhash"] for i in images]):
                continue
            used_names = {Path(i["file"]).stem for i in images}
            stem = next(f"{item['id']}_{n}" for n in range(100) if f"{item['id']}_{n}" not in used_names)
            got = download_full(x["cand"], LIB / a.project / item["id"], stem)
            if not got:
                print(f"   (could not download {x['cand']['title'][:50]}; trying the next checked image)")
                continue
            c = x["cand"]
            images.append({**got, "dhash": x["dhash"], "gemini": {k: v for k, v in x["ans"].items() if k != "cached"},
                           "source": {k: c.get(k) for k in ("source", "title", "page", "creator", "date", "license", "license_url", "query")},
                           "found": time.strftime("%Y-%m-%d")})
        status = "found" if images else "missing"
        closest = None
        if not images and checked:
            best = max(checked, key=lambda x: x["ans"]["confidence"] * (0 if x["ans"]["watermark_or_logo"] or x["ans"]["distressing"] else 1))
            closest = {"title": best["cand"]["title"], "page": best["cand"].get("page"), "depicts": best["ans"]["depicts"]}
        picks["items"][item["id"]] = {"kind": item["kind"], "cue": item["cue"], "breed": item["breed"], "status": status,
                                      "images": images, "checked": len(checked), "closest_rejected": closest}
        print(f"   -> {status}: {len(images)} image(s)")
        picks_path.write_text(json.dumps(picks, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
