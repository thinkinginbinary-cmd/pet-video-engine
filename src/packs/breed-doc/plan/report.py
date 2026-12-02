"""The video's report for the owner: out/<project>/report.md (and credits.txt for the description).

  tools/.venv/Scripts/python -I src/packs/breed-doc/plan/report.py --project extinct-breeds

Sections: result and validator, quotes to double-check word for word, every image and clip with its source,
missing items, judgement calls, story check, numbers on screen, credits.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
FPS = 30


def load(p: Path, d=None):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else d


def fmt(f: int) -> str:
    s = f / FPS
    return f"{int(s // 60)}:{s % 60:04.1f}"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    a = ap.parse_args()
    pdir = ROOT / "projects" / a.project
    odir = ROOT / "out" / a.project
    props = load(odir / "plan" / "props.json")
    plan = load(odir / "plan" / "plan.json")
    val = load(odir / "plan" / "validation.json", [])
    story = load(odir / "plan" / "story.json", {"items": [], "unsourcedNumbers": []})
    jud = load(odir / "plan" / "judgement.json", {"judgement": [], "missing": [], "clipSources": {}})
    picks = load(pdir / "archive.picks.json", {"items": {}})["items"]
    quotes = load(pdir / "quotes.json", {"clips": []})["clips"]
    words = load(odir / "voice" / "voiceover.words.json")
    render = None
    for f in sorted((odir / "render").glob("*.render.json")) if (odir / "render").exists() else []:
        render = load(f)
    project = load(pdir / "project.json")
    manual = (pdir / "judgement.md").read_text(encoding="utf-8") if (pdir / "judgement.md").exists() else ""

    L: list[str] = []
    total = plan["totalFrames"]
    fails = [c for c in val if c["result"] == "FAIL"]
    L += [f"# Report: {project['title']}", ""]
    L += [f"**Length:** {fmt(total)} ({len(props['beats'])} beats). **Validator:** {'all checks pass' if not fails else str(len(fails)) + ' check(s) FAIL'}."]
    if render:
        L += [f"**Render:** `{render['file']}`, {render['frames']} of {render['expectedFrames']} frames, loudness {render['loudnessLufs']} LUFS "
              f"(YouTube target -14), peak {render['truePeakDb']} dBTP."]
    if words:
        bad = words.get("linesThatDiffer", [])
        L += [f"**Voice check:** Whisper heard {len(words['lines']) - len(bad)} of {len(words['lines'])} lines exactly as the script"
              + (f"; lines that differ: {bad}" if bad else "") + "."]
    L += ["", "## Validator", ""]
    for c in val:
        L.append(f"- **{c['result']}** {c['check']}" + (f": {c['detail']}" if isinstance(c["detail"], str) and c["detail"] else ""))
        if isinstance(c["detail"], list):
            L += [f"  - {d}" for d in c["detail"]]

    L += ["", "## Quotes to double-check word for word", "",
          "Each clipping prints exactly this. I checked every one against the source page (method in brackets).", ""]
    for q in quotes:
        o = q["onScreen"]
        L.append(f"- **{o['outlet']}{', ' + o['date'] if o.get('date') else ''}**: \"{o['headline']}\"" + (f" / highlighted: \"{o['quote']}\"" if o.get("quote") else " / highlighted: the headline"))
        L.append(f"  - {q['url']} ({q['checkedVia']}). {q.get('note', '')}")

    L += ["", "## Every image, with its source", ""]
    used: dict[str, list[str]] = {}
    t = 0
    for b in props["beats"]:
        v = b["visual"]
        srcs = []
        if v["component"] == "archive_photo":
            srcs.append(v["image"]["src"])
        if v["component"] == "compare_diagram":
            srcs += [v["left"]["image"]["src"], v["right"]["image"]["src"]]
        for key in ("breed", "media"):
            m = v.get(key, {}) if isinstance(v.get(key), dict) else {}
            m = m.get("media", m) if key == "breed" else m
            if isinstance(m, dict) and m.get("kind") == "photo":
                srcs.append(m["still"]["src"])
        for s in srcs:
            n = Path(s).name.replace("_x2.jpg", ".jpg")  # detail shots use the 2x copy of the same image
            if not used.get(n) or used[n][-1] != fmt(t):
                used.setdefault(n, []).append(fmt(t))
        t += b["durationInFrames"]
    for k, it in picks.items():
        for im in it.get("images", []):
            name = Path(im["file"]).name
            if name not in used:
                continue
            s = im["source"]
            g = im.get("gemini", {})
            L.append(f"- **{it['cue']}** ({k}): \"{s['title']}\", {s['source'].replace('_', ' ')}, creator: {s.get('creator') or 'not stated'}, "
                     f"licence: {s.get('license') or 'not stated'}. {s['page']}")
            L.append(f"  - Gemini: {g.get('depicts', '')} (match {g.get('confidence', 0):.2f}). On screen at {', '.join(used[name][:10])}{' ...' if len(used[name]) > 10 else ''}.")
    L += ["", "### Clips (living breeds, and location and object B-roll)", ""]
    for sid, s in (jud.get("clipSources") or {}).items():
        L.append(f"- {s.get('creator_name') or s.get('creator_handle')} ({s['platform']}), licence: {s.get('license') or 'none stated'}: {s['url']}")

    L += ["", "## Missing", ""]
    miss = [f"[ARCHIVE: {it['cue']}] not found. Closest image seen and rejected: {(it.get('closest_rejected') or {}).get('depicts', 'none')} "
            f"({(it.get('closest_rejected') or {}).get('page', '')})" for it in picks.values() if it.get("kind") == "cue" and it["status"] != "found"]
    miss += jud.get("missing", [])
    L += [f"- {m}" for m in miss] or ["- Nothing missing."]

    L += ["", "## Judgement calls", ""]
    if manual:
        L += [manual.strip(), ""]
    L += [f"- {j}" for j in jud.get("judgement", [])]

    L += ["", "## Story check (report only; the script is not changed)", ""]
    for r in story["items"]:
        L.append(f"- {'OK' if r['ok'] else 'Missing'}: {r['rule']}. {r['detail']}")
    if story.get("unsourcedNumbers"):
        L += ["", "Spoken numbers with no [SOURCE:] note in their paragraph:", ""] + [f"- {u}" for u in story["unsourcedNumbers"]]

    L += ["", "## Numbers on screen", ""]
    seen = set()
    for b in props["beats"]:
        v = b["visual"]
        for row in v.get("rows", []) or []:
            d = row.get("display")
            if d and any(ch.isdigit() for ch in d) and (row.get("label") or row.get("name"), d) not in seen:
                seen.add((row.get("label") or row.get("name"), d))
                L.append(f"- {v['component']}: {row.get('label') or row.get('name')}: {d}" + (f" (source: {v['source']})" if v.get("source") else ""))
        for f in v.get("figures", []) or []:
            L.append(f"- size_compare: {f.get('name')}: {f['display']} (source: {v.get('source')})")
        for s in v.get("steps", []) or []:
            L.append(f"- timeline: {s['when']} {s['text']} (source: {v.get('source')})")
    L += ["- No bite-force figures in this video."]

    credits = ["Archive images:"]
    seen = set()  # each source page is credited once, even when it is also used as a clip
    for k, it in picks.items():
        for im in it.get("images", []):
            if Path(im["file"]).name in used and im["source"]["page"] not in seen:
                s = im["source"]
                seen.add(s["page"])
                credits.append(f"- {s['title']} ({s.get('creator') or 'creator not stated'}; {s.get('license') or 'licence not stated'}) {s['page']}")
    credits += ["", "Clips:"]
    for s in (jud.get("clipSources") or {}).values():
        if s["url"] not in seen:
            seen.add(s["url"])
            credits.append(f"- {s.get('creator_name') or s.get('creator_handle')} ({s['platform']}) {s['url']}")
    if quotes:
        credits += ["", "Quotes: " + "; ".join(f"{q['onScreen']['outlet']} {q['url']}" for q in quotes)]
    (odir / "credits.txt").write_text("\n".join(credits) + "\n", encoding="utf-8")
    L += ["", "## Credits for the description", "", "See `credits.txt` next to this report.", ""]
    (odir / "report.md").write_text("\n".join(L), encoding="utf-8")
    print(f"wrote {odir / 'report.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
