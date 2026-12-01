"""Shot targets from the script (owner rule, 2026-11-27): only what the video needs, plus 50%.

  tools/.venv/Scripts/python -I src/packs/breed-doc/plan/shot_targets.py --project extinct-breeds

For every living breed, adds up the seconds its clips are on screen (each plan.config mention, from its first word
to its last, as the planner lays it out, plus one shot per breed for every versus beat), turns that into shots (clips are at most 5 s and each shot is used once;
4 s per shot is assumed, since shots are often shorter), adds 50% and rounds up. Writes
out/<project>/plan/shot_targets.json, which `clipfinder find-breeds --targets-file` reads.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan import ROOT, find_phrase, load, word_times  # noqa: E402

SECONDS_PER_SHOT = 4.0
EXTRA = 0.5


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    a = ap.parse_args()
    cfg = load(ROOT / "projects" / a.project / "plan.config.json")
    lines, _, src = word_times(a.project)
    secs: dict[str, float] = {}
    for m in cfg.get("mentions", []):
        b = cfg["breeds"].get(m.get("breed") or "")
        if not b or not b.get("clipKey"):
            continue
        t0 = find_phrase(lines, m["chapter"], m["from"], end=False)
        t1 = find_phrase(lines, m["chapter"], m["to"], end=True)
        if t0 is None or t1 is None:
            raise SystemExit(f"mention not found in chapter {m['chapter']}: {m['from']} .. {m['to']}")
        secs[b["clipKey"]] = secs.get(b["clipKey"], 0.0) + max(1.5, t1 - t0 + 0.25)
    # Versus beats show both breeds at once, each on its own clip: every [VERSUS:] (4.5 s) and [ROUND WINNER:] (3.6 s)
    # needs one fresh shot per breed of the pair.
    pair: list[str] = []
    for ln in lines:
        for c in ln.get("cues", []) + ln.get("cuesAfter", []):
            if c["name"] == "VERSUS" and len(c["args"]) >= 2:
                pair = [x.strip().lower() for x in c["args"][:2]]
            elif not (c["name"] == "ROUND WINNER" and pair):
                continue
            for name in pair:
                b = cfg["breeds"].get(name)
                if b and b.get("clipKey"):
                    secs[b["clipKey"]] = secs.get(b["clipKey"], 0.0) + SECONDS_PER_SHOT
    targets = {k: math.ceil(math.ceil(s / SECONDS_PER_SHOT) * (1 + EXTRA)) for k, s in secs.items()}
    out = ROOT / "out" / a.project / "plan"
    out.mkdir(parents=True, exist_ok=True)
    (out / "shot_targets.json").write_text(json.dumps({
        "rule": "seconds on screen / 4 s per shot, rounded up, plus 50%", "timings": src,
        "secondsOnScreen": {k: round(v, 1) for k, v in secs.items()}, "targets": targets}, indent=1), encoding="utf-8")
    for k in targets:
        print(f"{k}: {secs[k]:.1f} s on screen -> {targets[k]} shots")
    return 0


if __name__ == "__main__":
    sys.exit(main())
