"""Script check: reads a breed-doc script BEFORE it is voiced and reports, in plain words, what to fix.

  tools/.venv/Scripts/python -I src/packs/breed-doc/plan/script_check.py "C:/Users/.../Downloads/script.pdf"
  tools/.venv/Scripts/python -I src/packs/breed-doc/plan/script_check.py projects/<name>/script.pdf --project <name>

Report only: it never rewrites the script (the owner writes every word). Runs in seconds, costs nothing, and
needs no voiceover: lengths are estimated from the channel voice's measured speaking rate (the average over
past projects' voiceovers, else a default) plus the pack's real pause and gap lengths (voice.json).

Three groups:
  FIX      would break or be silently lost later (unknown or malformed tags, a tag the planner can't use yet)
  IMPROVE  the story blueprint (BUILD_GUIDE section 14): hook length, open loop and payoff, cliffhangers, twist,
           finale, sources for numbers, stretches with no visual tag, lines the voice may misread
  INFO     length per chapter, breeds and places, what the run will need

Writes out/script-checks/<script name>.md (and .json) and prints a short summary.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools" / "script"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import parse  # noqa: E402
import story_rules as sr  # noqa: E402

PACK = ROOT / "src" / "packs" / "breed-doc"

# Tags the breed-doc planner turns into visuals today (plan.py), with the shape of their arguments.
PLANNED = {"MAP", "CARD", "NEWSPAPER", "STAT", "ARCHIVE", "BREED", "SOURCE", "VERSUS", "ROUND WINNER"}
# Tags the guide and the owner's cheat sheet name, whose components exist but whose planner hook doesn't yet.
NOT_WIRED = {
    "RANK": "rank_reveal",
    "TIER": "tier_board",
    "CHECKLIST": "checklist_card",
    "FINAL": "final_board",
    "SIZE": "size_compare",
}
VISUAL_TAGS = {"MAP", "CARD", "NEWSPAPER", "STAT", "ARCHIVE", "BREED", "VERSUS", "ROUND WINNER"} | set(NOT_WIRED)
DEFAULT_WPS = 2.7  # words per second when no past voiceover exists to measure (Miles, expressivity 1: extinct-breeds, 1,248 words in 8:05)


# ---------------------------------------------------------------- speaking rate and timing


def measured_wps() -> tuple[float, str]:
    """The locked voice's real speaking rate, averaged over every voiced project (out/*/voice/voiceover.lines.json)."""
    words, secs, n = 0, 0.0, 0
    for p in (ROOT / "out").glob("*/voice/voiceover.lines.json"):
        try:
            for ln in json.loads(p.read_text(encoding="utf-8"))["lines"]:
                d = ln["end"] - ln["start"]
                if d > 0:
                    words += len(ln["text"].split())
                    secs += d
            n += 1
        except (KeyError, ValueError, OSError):
            continue
    if words > 200 and secs > 0:
        return words / secs, f"measured from {n} past voiceover(s)"
    return DEFAULT_WPS, "default (no past voiceover to measure yet)"


def timed_lines(doc: dict, wps: float, vc: dict) -> list[dict]:
    """voice.py's own line split (so the estimate matches what Miles will read), with estimated start/end."""
    sys.path.insert(0, str(ROOT / "tools" / "voice"))
    from voice import script_lines  # noqa: E402  (same splitting rules as the real voiceover)

    gaps = {"start": 0.3, "pause": vc.get("pauseSeconds", 0.8), "paragraph": vc.get("paragraphGapSeconds", 0.45),
            "chapter": vc.get("chapterGapSeconds", 1.0)}
    t = 0.0
    out = []
    for ln in script_lines(doc):
        t += gaps.get(ln["gapBefore"], 0.45)
        d = len(ln["text"].split()) / wps
        out.append({**ln, "start": t, "end": t + d})
        t += d
    return out


# ---------------------------------------------------------------- checks


def check(script: Path) -> dict:
    _, doc = parse.load(script)
    vc = json.loads((PACK / "voice.json").read_text(encoding="utf-8"))
    wps, wps_note = measured_wps()
    lines = timed_lines(doc, wps, vc)
    if not lines:
        raise SystemExit("No spoken lines found: is this the right file?")
    total = lines[-1]["end"]
    nch = len(doc["chapters"])
    items: list[dict] = []

    def add(level: str, rule: str, detail: str, fix: str = ""):
        items.append({"level": level, "rule": rule, "detail": detail, "fix": fix})

    # ---- chapters and length
    chapters = []
    for ci, ch in enumerate(doc["chapters"]):
        ls = [l for l in lines if l["chapter"] == ci]
        if ls:
            chapters.append({"title": ch["title"] or "(before the first chapter)", "start": ls[0]["start"], "end": ls[-1]["end"],
                             "words": sum(len(l["text"].split()) for l in ls)})
    if total < 8 * 60:
        add("INFO", "Length", f"about {sr.fmt(total)} (estimated). Under 8:00 a video gets no mid-roll ads.",
            "If you want mid-rolls, add about " + str(int((8 * 60 - total) * wps) + 1) + " words.")
    else:
        add("INFO", "Length", f"about {sr.fmt(total)} (estimated). Over 8:00, so mid-roll ads are possible.")
    if not doc["chapters"][0]["title"]:
        add("FIX", "Chapters", "The script doesn't start with a `# CHAPTER:` line.", "Put `# CHAPTER: Cold Open` (or similar) on the first line.")
    if nch < 2:
        add("FIX", "Chapters", "Only one chapter found.", "Start each part with a line like `# CHAPTER: The Turnspit Dog`.")

    # ---- tags: unknown, not wired yet, malformed
    unknown, not_wired, bad = [], [], []
    tag_count = {}
    for ci, ch in enumerate(doc["chapters"]):
        for par in ch["paragraphs"]:
            for it in par["items"]:
                if it["kind"] == "text" and ("[" in it["text"] or "]" in it["text"]):
                    bad.append((ch["title"], "a `[` or `]` that isn't a complete tag", it["text"].strip()[:80],
                                "Check the brackets: every tag is `[NAME: ...]` on its own, in capitals."))
                if it["kind"] != "cue":
                    continue
                name, args = it["name"], it["args"]
                tag_count[name] = tag_count.get(name, 0) + 1
                where = ch["title"] or "start"
                if name in NOT_WIRED:
                    not_wired.append((where, name))
                elif name not in PLANNED:
                    unknown.append((where, name))
                for problem, fix in tag_problems(name, args):
                    bad.append((where, problem, f"[{name}: {' | '.join(args)}]", fix))
    for name in sorted({n for _, n in unknown}):
        wh = ", ".join(sorted({w for w, n in unknown if n == name}))[:120]
        add("FIX", f"Unknown tag [{name}]", f"The planner doesn't know this tag, so it would be ignored ({wh}).",
            "Check the spelling against the tag list in the guide, or remove it.")
    for name in sorted({n for _, n in not_wired}):
        cnt = sum(1 for _, n in not_wired if n == name)
        add("FIX", f"Tag [{name}] isn't wired up yet", f"Used {cnt} time(s). The {NOT_WIRED[name]} component exists, but the planner "
            "can't place it from the script yet, so these moments would be skipped.",
            "Ask Claude to wire this tag into the planner before rendering this script (it's a known gap).")
    for where, problem, tag, fix in bad:
        add("FIX", f"Tag format ({where})", f"{problem}: {tag}", fix)

    # ---- story blueprint
    cold = chapters[0]
    cold_len = cold["end"] - cold["start"]
    add("IMPROVE" if cold_len > 60 else "OK", "Cold open length",
        f"the cold open runs about {sr.fmt(cold_len)}. The blueprint aims for ~0:30 (up to ~0:45) before the first chapter card.",
        "Move background facts into chapter 1 and keep only the hook and the promise up front." if cold_len > 60 else "")
    cold_text = " ".join(l["text"] for l in lines if l["chapter"] == 0)
    rest_text = " ".join(l["text"] for l in lines if l["chapter"] > 0)
    loops = sr.open_loops(cold_text)
    if loops:
        for s in loops:
            hits = sr.payoff_words(s, rest_text)
            add("OK" if hits else "IMPROVE", "Open loop paid off",
                f"\"{s[:110]}\" " + (f"is picked up later ({', '.join(hits[:4])})." if hits else "is never picked up again."),
                "" if hits else "Answer this promise later in the video, or cut it.")
    else:
        add("IMPROVE", "Open loop", "No promise or teaser found in the cold open (\"we'll get to that\", \"one of them...\", a question).",
            "Tease the most surprising moment of the video in the first 30 seconds and pay it off near the end.")
    for ci in range(1, len(chapters)):
        prev = [l for l in lines if l["chapter"] == ci - 1]
        last = sr.sentences(prev[-1]["text"])[-1] if prev else ""
        ok = sr.is_tease(last)
        add("OK" if ok else "IMPROVE", f"Cliffhanger before \"{chapters[ci]['title']}\"",
            f"the chapter before ends on: \"{last[:120]}\"" + ("" if ok else " (a statement, not a tease)"),
            "" if ok else "End the chapter with one line that pulls into the next (a question, a 'but...', a hint of what's coming).")
    twist = sr.find_twist(lines, total)
    add("OK" if twist else "IMPROVE", "Twist about 70% in",
        f"around {sr.fmt(total * 0.7)}: \"{twist[:120]}\"" if twist else f"nothing near {sr.fmt(total * 0.7)} flips what the viewer expected",
        "" if twist else "Put a reveal or reversal around the 70% mark (something the viewer didn't see coming).")
    fin = chapters[-1]["end"] - chapters[-1]["start"]
    back = sr.returns_to_open(cold_text, " ".join(l["text"] for l in lines if l["chapter"] == nch - 1))
    add("OK" if back else "IMPROVE", "Finale returns to the cold open",
        (f"the finale picks up the opening image ({', '.join(back[:3])})" if back else "the finale doesn't return to the opening image or question")
        + f"; it runs about {sr.fmt(fin)}.",
        "" if back else "Bring the opening image or question back in the last chapter: it makes the ending land.")
    found = sr.filler(" ".join(l["text"] for l in lines))
    add("OK" if not found else "IMPROVE", "Filler phrases", ", ".join(found) or "none",
        "Cut these: they're where viewers click away." if found else "")

    # ---- numbers and sources
    unsourced = []
    for ch in doc["chapters"]:
        for par in ch["paragraphs"]:
            has_src = any(i["kind"] == "cue" and i["name"] == "SOURCE" for i in par["items"])
            if has_src:
                continue
            for it in par["items"]:
                if it["kind"] == "text":
                    for s in sr.sentences(parse.spoken(it["text"])):
                        if sr.has_number(s):
                            unsourced.append(f"{ch['title']}: \"{s[:140]}\"")
    if unsourced:
        add("IMPROVE", "Numbers without a [SOURCE:]", f"{len(unsourced)} spoken sentence(s) with a number have no source in their paragraph.",
            "Add `[SOURCE: where it's from]` to those paragraphs: viewers in this niche check numbers in the comments.")

    # ---- visual coverage: long stretches with no visual tag
    deserts = []
    last_t, last_title = 0.0, chapters[0]["title"]
    for l in lines:
        tags = [c for c in l["cues"] + l.get("cuesAfter", []) if c["name"] in VISUAL_TAGS]
        if l["start"] - last_t > 45:
            deserts.append(f"{sr.fmt(last_t)}-{sr.fmt(l['start'])} ({l['chapterTitle']})")
        if tags:
            last_t = l["end"] if any(c in l.get("cuesAfter", []) for c in tags) else l["start"]
    if total - last_t > 45:
        deserts.append(f"{sr.fmt(last_t)}-{sr.fmt(total)} (end)")
    if deserts:
        add("IMPROVE", "Stretches with no visual tag", "Over 45 s with no [ARCHIVE:], [MAP:], [BREED:], [STAT:], [CARD:], [NEWSPAPER:] or [VERSUS:]: "
            + "; ".join(deserts[:6]),
            "The engine fills these with B-roll and crops, but a named image or map makes them stronger.")

    # ---- voice readiness: lines the text-to-speech may read oddly, and very long sentences
    odd, long_s = [], []
    for l in lines:
        for s in sr.sentences(l["text"]):
            if len(s.split()) > 38:
                long_s.append(s[:120] + "...")
        for m in sr.tts_traps(l["text"]):
            odd.append(f"\"{m}\" in: {l['text'][:90]}")
    if odd:
        add("IMPROVE", "Words the voice may misread", "; ".join(odd[:8]) + (" ..." if len(odd) > 8 else ""),
            "Write them the way they should sound (\"around 1900\", \"85 percent\", \"Saint John's\").")
    if long_s:
        add("IMPROVE", "Very long sentences", f"{len(long_s)} sentence(s) over 38 words, hard to follow when heard: " + " | ".join(long_s[:3]),
            "Split them in two.")

    # ---- info: breeds, places, archive items
    breeds = sorted({c["args"][0].strip().lower() for ch in doc["chapters"] for p in ch["paragraphs"] for c in p["items"]
                     if c["kind"] == "cue" and c["name"] == "BREED" and c["args"]})
    known = clipfinder_breeds()
    new = [b for b in breeds if b not in known]
    if breeds:
        add("INFO", "Breeds", ", ".join(breeds) + (f". Not in the clip finder yet: {', '.join(new)} (fine for extinct breeds; "
            "living ones get added during the run)." if new else "."))
    places = [c["args"][0] for ch in doc["chapters"] for p in ch["paragraphs"] for c in p["items"] if c["kind"] == "cue" and c["name"] == "MAP" and c["args"]]
    if places:
        add("INFO", "Maps", "; ".join(places))
    n_arch = tag_count.get("ARCHIVE", 0)
    if n_arch:
        add("INFO", "Archive images", f"{n_arch} [ARCHIVE:] cue(s). Each one becomes 4-6 shots; images the tool can't download "
            "can be saved by hand into assets-inbox.")

    return {"script": str(script), "estimatedSeconds": round(total, 1), "wordsPerSecond": round(wps, 2), "wpsNote": wps_note,
            "chapters": [{**c, "start": round(c["start"], 1), "end": round(c["end"], 1)} for c in chapters], "items": items,
            "unsourced": unsourced}


def tag_problems(name: str, args: list[str]) -> list[tuple[str, str]]:
    """Format problems for the tags the planner reads (argument shapes from plan.py)."""
    out: list[tuple[str, str]] = []
    if name in VISUAL_TAGS and (not args or not args[0].strip()):
        out.append(("empty tag", f"Write what to show, e.g. `[{name}: ...]`."))
        return out
    if name == "STAT" and len(args) < 2:
        out.append(("a stat needs a name and at least one value", "Format: `[STAT: weight | breed one 30 kg | breed two 45 kg]`."))
    if name == "NEWSPAPER":
        if len(args) < 2:
            out.append(("a clipping needs the outlet and the headline", "Format: `[NEWSPAPER: Outlet, Date | \"Headline\" | HIGHLIGHT: \"exact quote\"]`."))
        hl = [a for a in args if a.upper().startswith("HIGHLIGHT")]
        if hl and not re.search(r"[\"“”]", hl[0]) and "headline" not in hl[0].lower():
            out.append(("the HIGHLIGHT should be the exact quote in quote marks", "Put the quote in \"...\" exactly as the article prints it."))
    if name == "CARD":
        fields = [a for a in args[1:] if ":" in a]
        if args[1:] and not fields:
            out.append(("card fields need `label: value`", "Format: `[CARD: breed | height: 60-70 cm | weight: 40-50 kg | origin: Italy]`."))
    if name == "STAT" and len(args) >= 2:
        for row in args[1:]:
            if not re.search(r"\d", row):
                out.append((f"stat row '{row.strip()}' has no number", "Each row is a name and a number: `Greyhound 45 mph`."))
    if name == "VERSUS" and len([a for a in args if a.strip()]) < 2:
        out.append(("a versus needs two breeds", "Format: `[VERSUS: Siberian Husky | Greyhound]`."))
    if name == "ROUND WINNER" and not args:
        out.append(("say who wins the round", "Format: `[ROUND WINNER: Greyhound | Apartment life]` (round name in words the script says)."))
    if name == "SOURCE" and not args:
        out.append(("empty source", "Say where the fact comes from: `[SOURCE: Canadian Encyclopedia]`."))
    return out


def clipfinder_breeds() -> set[str]:
    try:
        cfg = json.loads((PACK / "clipfinder.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    found: set[str] = set()

    def walk(v):
        if isinstance(v, dict):
            for k, x in v.items():
                if k in ("breeds", "breed_search") and isinstance(x, dict):
                    found.update(n.replace("_", " ").lower() for n in x)
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)

    walk(cfg)
    return found


# ---------------------------------------------------------------- report


def write_report(res: dict, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = Path(res["script"]).stem
    (out_dir / f"{stem}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    groups = {"FIX": "Must fix before voicing", "IMPROVE": "Would make it more addictive", "OK": "Already good", "INFO": "Good to know"}
    md = [f"# Script check: {stem}", "",
          f"Estimated length **{sr.fmt(res['estimatedSeconds'])}** (Miles at {res['wordsPerSecond']} words per second, {res['wpsNote']}).", "",
          "| Chapter | Starts | Length | Words |", "| --- | --- | --- | --- |"]
    for c in res["chapters"]:
        md.append(f"| {c['title']} | {sr.fmt(c['start'])} | {sr.fmt(c['end'] - c['start'])} | {c['words']} |")
    for lvl in ("FIX", "IMPROVE", "OK", "INFO"):
        its = [i for i in res["items"] if i["level"] == lvl]
        if not its:
            continue
        md += ["", f"## {groups[lvl]} ({len(its)})", ""]
        for i in its:
            md.append(f"- **{i['rule']}**: {i['detail']}" + (f"  \n  *Fix:* {i['fix']}" if i["fix"] else ""))
    if res["unsourced"]:
        md += ["", "## Sentences with numbers and no source", ""] + [f"- {u}" for u in res["unsourced"]]
    p = out_dir / f"{stem}.md"
    p.write_text("\n".join(md) + "\n", encoding="utf-8")
    return p


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Check a breed-doc script before voicing it.")
    ap.add_argument("script", help="the script PDF, .txt or .md")
    ap.add_argument("--project", help="also write the report to out/<project>/plan/")
    a = ap.parse_args()
    res = check(Path(a.script))
    p = write_report(res, ROOT / "out" / "script-checks")
    if a.project:
        write_report(res, ROOT / "out" / a.project / "plan")
    n = {lvl: sum(1 for i in res["items"] if i["level"] == lvl) for lvl in ("FIX", "IMPROVE", "OK")}
    print(f"Script check: about {sr.fmt(res['estimatedSeconds'])} long, {len(res['chapters'])} chapters.")
    print(f"  {n['FIX']} to fix before voicing, {n['IMPROVE']} to make it more addictive, {n['OK']} already good.")
    for i in res["items"]:
        if i["level"] in ("FIX", "IMPROVE"):
            print(f"  {i['level']:<8}{i['rule']}: {i['detail'][:140]}")
    print(f"Full report: {p}")
    return 1 if n["FIX"] else 0


if __name__ == "__main__":
    sys.exit(main())
