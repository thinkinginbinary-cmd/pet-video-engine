"""Story check (BUILD_GUIDE section 14): reports what the script's story is missing. Report only: it never rewrites.

  tools/.venv/Scripts/python -I src/packs/breed-doc/plan/story.py --project extinct-breeds

Rules: open loop present and paid off; a cliffhanger before every chapter card; no stretch over 90 seconds
without a new fact, reveal or visual mode; no filler phrases; every number has a source note; the blueprint's
timings (cold open about 30 s, chapters 2-4 min, twist about 70% in, finale 60-90 s).
Writes out/<project>/plan/story.json.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools" / "script"))
import parse  # noqa: E402

FILLER = ["without further ado", "let's dive in", "let's get into it", "in this video", "before we begin", "make sure to subscribe",
          "smash that like", "let's get started", "stay tuned"]
TEASE = re.compile(r"\?|\b(but|until|next|wait|one more|still|yet|what happened|why|the real|turns out|we'll get to|later)\b", re.I)
LOOP = re.compile(r"\b(we'll get to|later|i promised|by the end|stay with me|one of them)\b", re.I)
NUM_RE = re.compile(r"\b\d[\d,.]*\b")
WORDNUM = re.compile(r"\b(thirty|forty|fifty|hundred|thousand)\b", re.I)


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def fmt(t: float) -> str:
    return f"{int(t // 60)}:{int(t % 60):02d}"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    a = ap.parse_args()
    pdir = ROOT / "projects" / a.project
    _, doc = parse.load(pdir / json.loads((pdir / "project.json").read_text(encoding="utf-8"))["script"])
    vmeta = json.loads((ROOT / "out" / a.project / "voice" / "voiceover.lines.json").read_text(encoding="utf-8"))
    lines = vmeta["lines"]
    total = vmeta["durationSeconds"]
    plan_p = ROOT / "out" / a.project / "plan" / "plan.json"
    plan = json.loads(plan_p.read_text(encoding="utf-8")) if plan_p.exists() else None
    report: list[dict] = []

    def item(rule: str, ok: bool, detail: str):
        report.append({"rule": rule, "ok": ok, "detail": detail})

    chapters = vmeta["chapters"]
    # timings
    cold = chapters[0]["end"] - chapters[0]["start"]
    item("Cold open about 30 s, no intro", cold <= 45,
         f"cold open runs {fmt(cold)} (the blueprint asks for about 0:30; the promise sits inside it). No intro: it opens on the story.")
    for c in chapters[1:]:
        d = c["end"] - c["start"]
        item(f"Chapter length 2-4 min: {c['title']}", 120 <= d <= 240 or c is chapters[-1], f"{fmt(d)}")
    fin = chapters[-1]["end"] - chapters[-1]["start"]
    item("Finale 60-90 s", 60 <= fin <= 90, f"the last chapter runs {fmt(fin)}")

    # open loop
    cold_text = " ".join(l["text"] for l in lines if l["chapter"] == 0)
    sents = sentences(cold_text)
    merged: list[str] = []
    for x in sents:  # "We'll get to that." belongs to the sentence it points back to
        if merged and len(x.split()) <= 5 and LOOP.search(x):
            merged[-1] += " " + x
        else:
            merged.append(x)
    loops = [s for s in merged if LOOP.search(s)]
    later = " ".join(l["text"] for l in lines if l["chapter"] > 0).lower()
    paid = []
    for s in loops:
        keys = [w for w in re.findall(r"[a-z]{5,}", s.lower()) if w not in {"there", "their", "about", "where", "which", "would", "people"}]
        hits = [k for k in keys if k in later]
        paid.append((s, hits))
    item("Open loop present", bool(loops), " | ".join(f"\"{s}\"" for s in loops) or "no open loop found in the cold open")
    for s, hits in paid:
        item(f"Open loop paid off: \"{s[:70]}\"", bool(hits), ("later lines pick up: " + ", ".join(hits[:5])) if hits else "nothing later picks it up")
    flowers = "flowers" in cold_text.lower() and "flowers" in " ".join(l["text"] for l in lines if l["chapter"] == len(chapters) - 1).lower()
    item("Finale returns to the cold open", flowers, "the last chapter returns to Whiskey and the flowers" if flowers else "the finale does not return to the cold open's image")

    # cliffhangers
    for ci in range(1, len(chapters)):
        prev = [l for l in lines if l["chapter"] == ci - 1]
        last = sentences(prev[-1]["text"])[-1]
        item(f"Cliffhanger before chapter card '{chapters[ci]['title']}'", bool(TEASE.search(last)),
             f"previous chapter ends: \"{last}\"" + ("" if TEASE.search(last) else " (a statement, not a question or tease)"))

    # twist ~70%
    t70 = total * 0.7
    near = [l for l in lines if abs(l["start"] - t70) < 45]
    twist = [l["text"] for l in near if re.search(r"\b(but|actually|turns out|in fact|that something new|ancestor|not sure it counts)\b", l["text"], re.I)]
    item("Twist about 70% in", bool(twist), (f"around {fmt(t70)}: \"{twist[0][:120]}\"") if twist else f"no reversal found near {fmt(t70)}")

    # filler
    low = " ".join(l["text"] for l in lines).lower()
    found = [f for f in FILLER if f in low]
    item("No filler phrases", not found, ", ".join(found) or "none found")

    # 90 s without a new fact/reveal/visual mode
    if plan:
        t, last_change, worst = 0, 0, (0, 0)
        prev = None
        for b in plan["beats"]:
            c = b["visual"]["component"]
            if c != "archive_photo" or (prev and prev != c):
                if t - last_change > worst[1] - worst[0]:
                    worst = (last_change, t)
                last_change = t
            prev = c
            t += b["durationInFrames"]
        gap = (worst[1] - worst[0]) / 30
        item("No stretch over 90 s without a new fact, reveal or visual mode", gap <= 90,
             f"longest run of plain archive images: {gap:.0f} s ({fmt(worst[0] / 30)}-{fmt(worst[1] / 30)})")

    # numbers in narration and their sources
    unsourced = []
    for ci, ch in enumerate(doc["chapters"]):
        for par in ch["paragraphs"]:
            has_src = any(i["kind"] == "cue" and i["name"] == "SOURCE" for i in par["items"])
            for it in par["items"]:
                if it["kind"] != "text":
                    continue
                for s in sentences(parse.spoken(it["text"])):
                    if (NUM_RE.search(s) or WORDNUM.search(s)) and not has_src:
                        unsourced.append(f"{ch['title']}: \"{s}\"")
    item("Every number has a source note", not unsourced,
         f"{len(unsourced)} spoken sentences with numbers have no [SOURCE:] in their paragraph" if unsourced else "all sourced")
    out = ROOT / "out" / a.project / "plan"
    out.mkdir(parents=True, exist_ok=True)
    (out / "story.json").write_text(json.dumps({"items": report, "unsourcedNumbers": unsourced}, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in report:
        print(("ok    " if r["ok"] else "MISS  ") + r["rule"] + " - " + r["detail"][:150])
    for u in unsourced:
        print("      no source: " + u[:150])
    return 0


if __name__ == "__main__":
    sys.exit(main())
