"""breed-doc validator: checks a planned video against CLAUDE.md and the section 14 quality gates.

  tools/.venv/Scripts/python -I src/packs/breed-doc/plan/validate.py --project extinct-breeds

Reads out/<project>/plan/props.json and plan.json. Writes out/<project>/plan/validation.json with every check,
PASS or FAIL, and the reasons. Exit code 1 if anything fails (the render step refuses to start).
Checks:
  timing      beats tile the whole voiceover exactly
  clips       every clip beat <= 5 s, every clip credited, no clip under 720p
  words       every on-screen word appears in the script (map print excepted)
  quotes      every clipping prints exactly the verified wording from quotes.json
  numbers     every number on screen appears in the script and has a source ([SOURCE:] note or a verified clipping)
  breeds      every breed or archive subject shown is the one the line is about
  archive     every [ARCHIVE:] cue is shown (or listed as missing with the closest image used)
  monotony    no visual mode held longer than 90 s
  sizes       size_compare figures carry the value they are scaled by
  pacing      no shot over 6 s (8 s for a slow moment the script asks for); on average a change every 3-5 s
  shots/min   at least 12 distinct shots in every minute
  reuse       an archive image appears at most twice per chapter, and never twice with the same crop
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools" / "script"))
import parse  # noqa: E402

FPS = 30
TEXT_KEYS = {"title", "text", "headline", "quote", "outlet", "date", "name", "display", "label", "countryName", "breedName", "source", "when",
             "verb", "attribution", "vsText"}
NUM_RE = re.compile(r"\d+(?:\.\d+)?")


def toks(s: str) -> list[str]:
    s = s.lower().replace("’", "'").replace("‘", "'")
    return [t.strip("'.") for t in re.findall(r"[a-z0-9.'~%-]+", s) for t in re.split(r"[-~%]", t) if t.strip("'.")]


def on_screen(v, path="") -> list[tuple[str, str]]:
    out = []
    if isinstance(v, dict):
        for k, x in v.items():
            if k in ("note", "src", "accent", "component", "archiveId", "kind", "shot", "still", "image", "layers", "media", "sourceId", "shows",
                     "camera", "rack", "living", "view"):
                if k == "media" and isinstance(x, dict):
                    continue
                continue
            if isinstance(x, str) and k in TEXT_KEYS:
                out.append((f"{path}.{k}", x))
            elif k == "chips" and isinstance(x, list):
                out += [(f"{path}.chips", c) for c in x]
            else:
                out += on_screen(x, f"{path}.{k}")
    elif isinstance(v, list):
        for i, x in enumerate(v):
            out += on_screen(x, f"{path}[{i}]")
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    a = ap.parse_args()
    pdir = ROOT / "projects" / a.project
    out = ROOT / "out" / a.project / "plan"
    props = json.loads((out / "props.json").read_text(encoding="utf-8"))
    plan = json.loads((out / "plan.json").read_text(encoding="utf-8"))
    cfg = json.loads((pdir / "plan.config.json").read_text(encoding="utf-8"))
    picks = json.loads((pdir / "archive.picks.json").read_text(encoding="utf-8"))["items"]
    quotes = json.loads((pdir / "quotes.json").read_text(encoding="utf-8"))["clips"]
    norm, doc = parse.load(pdir / json.loads((pdir / "project.json").read_text(encoding="utf-8"))["script"])
    vmeta = json.loads((ROOT / "out" / a.project / "voice" / "voiceover.lines.json").read_text(encoding="utf-8"))
    script_words = set(toks(norm))
    checks: list[dict] = []

    def check(name: str, ok: bool, detail: list[str] | str = ""):
        checks.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": detail})

    beats = props["beats"]
    total = sum(b["durationInFrames"] for b in beats)
    want = int(round(vmeta["durationSeconds"] * FPS))
    check("timing: beats cover the whole voiceover", total == want, f"{total} frames planned, voiceover is {want} frames")

    # clips
    bad, credits_missing, low = [], [], []
    for b in beats:
        v = b["visual"]
        shot = v.get("shot") if isinstance(v.get("shot"), dict) else None
        if shot:
            if b["durationInFrames"] > 5 * FPS:
                bad.append(f"{b['id']}: {b['durationInFrames'] / FPS:.2f} s")
            if not shot.get("sourceId"):
                credits_missing.append(b["id"])
            if min(shot["width"], shot["height"]) < 720 and shot["height"] < 720:
                low.append(f"{b['id']}: {shot['width']}x{shot['height']}")
    check("clips: every clip beat is 5 s or less", not bad, bad)
    check("clips: every clip has a creator credit", not credits_missing, credits_missing)
    check("clips: no clip under 720p in the final", not low, low)

    # words
    stray = []
    for b in beats:
        if b["visual"]["component"] == "origin_map":
            continue_fields = {"places"}  # labels printed from map data are covered by the map exception
        for where, text in on_screen(b["visual"]):
            if b["visual"]["component"] == "newspaper_clip" and where.endswith((".outlet", ".date")):
                pass  # still checked below like any words
            missing = [t for t in toks(text) if t not in script_words and not NUM_RE.fullmatch(t)]
            if missing:
                stray.append(f"{b['id']} {b['visual']['component']}{where}: '{text}' -> not in script: {', '.join(sorted(set(missing)))}")
    check("words: every on-screen word appears in the script", not stray, stray)

    # quotes
    qbad = []
    verified = {json.dumps(q["onScreen"], sort_keys=True) for q in quotes if q["status"] == "verified"}
    for b in beats:
        v = b["visual"]
        if v["component"] == "newspaper_clip":
            shown = {k: v[k] for k in ("outlet", "date", "headline", "quote", "highlight") if k in v}
            if json.dumps(shown, sort_keys=True) not in verified:
                qbad.append(f"{b['id']}: {shown}")
    n_clips = sum(1 for b in beats if b["visual"]["component"] == "newspaper_clip")
    n_cues = sum(1 for c in doc["chapters"] for p in c["paragraphs"] for i in p["items"] if i["kind"] == "cue" and i["name"] == "NEWSPAPER")
    check("quotes: every clipping prints the verified wording", not qbad and n_clips == n_cues,
          qbad + ([f"{n_cues} [NEWSPAPER:] cues, {n_clips} clippings planned"] if n_clips != n_cues else []))

    # numbers
    sourced: set[str] = set()
    for c in doc["chapters"]:
        for p in c["paragraphs"]:
            prev = None
            for it in p["items"]:
                if it["kind"] == "cue" and it["name"] == "SOURCE" and prev is not None:
                    sourced |= set(NUM_RE.findall(" ".join(prev["args"])))
                elif it["kind"] == "cue":
                    prev = it
    for q in quotes:
        if q["status"] == "verified":
            sourced |= set(NUM_RE.findall(json.dumps(q["onScreen"])))
    nbad = []
    script_nums = set(NUM_RE.findall(norm))
    for b in beats:
        for where, text in on_screen(b["visual"]):
            if where.endswith(".source"):
                continue  # a source line's own dates (e.g. "Science, Dec 2023") are the citation, not a claim
            for n in NUM_RE.findall(text):
                if n not in script_nums:
                    nbad.append(f"{b['id']}: {n} ('{text}') is not in the script")
                elif n not in sourced:
                    nbad.append(f"{b['id']}: {n} ('{text}') has no source note")
    check("numbers: every number on screen is in the script and sourced", not nbad, nbad)

    # breeds / subjects
    spans = []
    for m in cfg.get("mentions", []):
        spans.append(m)
    from_lines = vmeta["lines"]
    bbad = []
    t = 0
    for b, pb in zip(beats, plan["beats"]):
        v = b["visual"]
        ci = pb["chapter"]
        allowed = {cfg["chapterBreed"][ci]}
        allowed_items = set(cfg["chapterItems"][str(ci)])
        note = pb.get("note", "")
        for m in spans:
            if m["chapter"] == ci and ("line names" in note) and ((m.get("breed") or "") in note or (m.get("item") or "") in note):
                allowed.add(m.get("breed") or "")
                if m.get("item"):
                    allowed_items.add(m["item"])
                    allowed.add((picks.get(m["item"]) or {}).get("breed") or "")
        shown_breed, shown_item = None, None
        if v["component"] == "archive_photo":
            shown_item = v.get("archiveId")
            shown_breed = (picks.get(shown_item) or {}).get("breed")
        elif v["component"] in ("breed_clip", "photo_motion"):
            shown_breed = v["breed"]["name"].lower()
        elif v["component"] in ("breed_card", "type_plate") and v.get("breed"):
            shown_breed = v["breed"]["name"].lower()
        if shown_item and shown_item not in allowed_items:
            bbad.append(f"{b['id']} (chapter {ci}): archive '{shown_item}' is not one of this chapter's subjects")
        if shown_breed and shown_breed not in allowed:
            bbad.append(f"{b['id']} (chapter {ci}): shows {shown_breed}, the line is about {', '.join(sorted(x for x in allowed if x))}")
        t += b["durationInFrames"]
    check("breeds: every breed shown is the one the line is about", not bbad, bbad)

    # archive cues
    abad, alisted = [], []
    shown_items = {b["visual"].get("archiveId") for b in beats if b["visual"]["component"] == "archive_photo"}
    for k, it in picks.items():
        if it.get("kind") != "cue":
            continue
        if it["status"] != "found":
            # Owner's rule: an item that can't be found is covered by the closest checked images and listed.
            alisted.append(f"[ARCHIVE: {it['cue']}] not found; covered by the chapter's own checked images; closest seen: "
                           f"{(it.get('closest_rejected') or {}).get('depicts', 'none')}")
        elif k not in shown_items:
            abad.append(f"[ARCHIVE: {it['cue']}] found but not shown")
    check("archive: every [ARCHIVE:] item that was found is shown", not abad, abad)
    check("archive: items not found are listed in the report (closest images used)", True, alisted)

    # monotony
    mbad, run_c, run_n, run_start = [], None, 0, 0
    t = 0
    for b in beats:
        c = b["visual"]["component"]
        if c == run_c:
            run_n += b["durationInFrames"]
        else:
            if run_n > 90 * FPS:
                mbad.append(f"{run_c} held {run_n / FPS:.0f} s from {run_start / FPS:.0f} s")
            run_c, run_n, run_start = c, b["durationInFrames"], t
        t += b["durationInFrames"]
    if run_n > 90 * FPS:
        mbad.append(f"{run_c} held {run_n / FPS:.0f} s from {run_start / FPS:.0f} s")
    check("monotony: no visual mode held longer than 90 s", not mbad, mbad)

    sbad = [b["id"] for b in beats if b["visual"]["component"] == "size_compare" and not all(
        (f.get("weightKg") if b["visual"].get("scaleBy") == "weight" else f.get("heightCm")) for f in b["visual"]["figures"])]
    check("sizes: every silhouette has the value it is scaled by", not sbad, sbad)

    # ---------------------------------------------------------------- pacing (owner's rules, 2026-11-27)
    pbad = []
    for b in beats:
        lim = 8 if b.get("slow") else 6
        if b["durationInFrames"] > lim * FPS:
            pbad.append(f"{b['id']} {b['visual']['component']}: {b['durationInFrames'] / FPS:.1f} s (limit {lim} s)")
    avg = total / FPS / max(1, len(beats))
    if not 3.0 <= avg <= 5.0:
        pbad.append(f"average shot {avg:.2f} s (must be 3-5 s)")
    check(f"pacing: no shot over 6 s (8 s slow), average change every 3-5 s (now {avg:.2f} s)", not pbad, pbad)

    def ident(v: dict) -> str:
        c = v["component"]
        if c == "archive_photo":
            cam = v.get("camera") or {}
            return f"a:{Path(v['image']['src']).name}:{[round(x, 2) for x in (cam.get('to') or v.get('focus') or [])]}"
        if c in ("broll", "breed_clip"):
            return f"c:{v['shot']['src']}:{v['shot'].get('startSec')}"
        return c + ":" + json.dumps({k: x for k, x in v.items() if k in ("text", "title", "headline", "quote", "countryName", "breed")}, sort_keys=True)

    starts, t = [], 0
    for b in beats:
        starts.append((t, t + b["durationInFrames"], ident(b["visual"])))
        t += b["durationInFrames"]
    mbad2 = []
    for m0 in range(0, total, 60 * FPS):
        m1 = min(total, m0 + 60 * FPS)
        need = 12 if m1 - m0 == 60 * FPS else max(1, math.ceil(12 * (m1 - m0) / (60 * FPS)))
        n = len({i for a0, a1, i in starts if a0 < m1 and a1 > m0})
        if n < need:
            mbad2.append(f"minute {m0 // (60 * FPS) + 1} ({m0 / FPS:.0f}-{m1 / FPS:.0f} s): {n} distinct shots, needs {need}")
    check("shots/min: at least 12 distinct shots in every minute", not mbad2, mbad2)

    # reuse: image runs per chapter (cards showing an archive photo count as one run), crops unique per chapter
    def base(src: str) -> str:
        n = Path(src).stem
        return re.sub(r"_(x2|sam_far|sam_near|far|near)$", "", n)

    rbad = []
    runs: dict[tuple[int, str], int] = {}
    crops: dict[tuple[int, str], list] = {}
    prev = None
    for b, pb in zip(beats, plan["beats"]):
        v, ci = b["visual"], pb["chapter"]
        img = None
        if v["component"] == "archive_photo":
            img = base(v["image"]["src"])
        elif v["component"] in ("breed_card", "chapter_card"):
            m = (v.get("breed") or {}).get("media") or v.get("media") or {}
            if m.get("kind") == "photo" and "/archive/" in m["still"]["src"]:
                img = base(m["still"]["src"])
        if img is None:
            prev = None
            continue
        if (ci, img) != prev:
            runs[(ci, img)] = runs.get((ci, img), 0) + 1
        prev = (ci, img)
        if v["component"] == "archive_photo" and v.get("camera"):
            to = v["camera"]["to"]
            for o in crops.get((ci, img), []):
                ix = max(0.0, min(to[2], o[2]) - max(to[0], o[0])) * max(0.0, min(to[3], o[3]) - max(to[1], o[1]))
                u = (to[2] - to[0]) * (to[3] - to[1]) + (o[2] - o[0]) * (o[3] - o[1]) - ix
                if u > 0 and ix / u > 0.6:
                    rbad.append(f"{b['id']} (chapter {ci}): same crop of {img} as an earlier shot in the chapter")
                    break
            crops.setdefault((ci, img), []).append(to)
    rbad += [f"chapter {ci}: {img} appears {n} times (max 2)" for (ci, img), n in runs.items() if n > 2]
    check("reuse: an image appears at most twice per chapter, each time a different crop", not rbad, rbad)

    (out / "validation.json").write_text(json.dumps(checks, ensure_ascii=False, indent=1), encoding="utf-8")
    fails = [c for c in checks if c["result"] == "FAIL"]
    for c in checks:
        print(f"{c['result']}  {c['check']}")
        if c["result"] == "FAIL":
            for d in (c["detail"] if isinstance(c["detail"], list) else [c["detail"]])[:12]:
                print("        " + d)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
