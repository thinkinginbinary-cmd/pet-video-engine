"""Builds the breed-doc showreel: the 8 approved style frames as one animated 30-second video, with sound.

  tools/.venv/Scripts/python -I tools/render/showreel.py
  npx remotion render src/index.ts BreedDocVideo out/showreel/showreel.mp4 --props=out/showreel/props.json

Reads src/packs/breed-doc/test/showreel.template.json (the style frames' visuals with showreel lengths)
and writes out/showreel/props.json for the BreedDocVideo composition, so the showreel runs through the
same video, sound cues and checks as a real video. Media references are resolved like a video plan
(prepare.py): {"$shot_media": {"id", "in"}} pins a shot; {"$groupMedia": {"group", "hero"}} takes the best
checked shot of that breed (sharpest first for hero slots), never another breed.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "render"))
from prepare import FPS, SFX_DIR, Prep  # noqa: E402

TEMPLATE = ROOT / "src" / "packs" / "breed-doc" / "test" / "showreel.template.json"
OUT = ROOT / "out" / "showreel"
# Every sound a Field Archive / power move can cue (BreedDocVideo collectDocCues).
SOUNDS = ["whoosh_soft", "paper_slide", "pen_scratch", "marker_squeak", "type_thud", "bass_hit"]


def main() -> int:
    beats_in = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    p = Prep("showreel", "final")
    p.group_field = "breed"

    def walk(v, n: int):
        if isinstance(v, list):
            return [walk(x, n) for x in v]
        if not isinstance(v, dict):
            return v
        if "$shot_media" in v:
            return {"kind": "video", "shot": p.shot(v["$shot_media"], n)}
        if "$groupMedia" in v:
            return p.resolve(v, n)
        out = {k: walk(x, n) for k, x in v.items()}
        return {k: x for k, x in out.items() if x is not None}

    beats = []
    for b in beats_in:
        p.current_beat = b["id"]
        beats.append({"id": b["id"], "durationInFrames": b["durationInFrames"], "visual": walk(b["visual"], b["durationInFrames"])})
    total = sum(b["durationInFrames"] for b in beats)

    meta = json.loads((SFX_DIR / "sfx.json").read_text(encoding="utf-8"))
    sfx = {}
    for name in SOUNDS:
        if name in meta:
            sfx[name] = p.copy(SFX_DIR / meta[name]["file"], "sfx", meta[name]["file"])
        else:
            print(f"MISSING SOUND: {name} (run: clipfinder --pack breed-doc sfx)")

    props = {"fixtureLabel": True, "popSfx": "emphasis", "beats": beats, "captions": {"lines": []}, "sfxFiles": sfx}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "props.json").write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")
    credits = [f"{(s.get('creator_name') or s.get('creator_handle'))} ({s['platform']}) {s['url']}" for s in p.used_sources.values()]
    (OUT / "credits.txt").write_text("Clips in the showreel (test fixture):\n" + "\n".join(credits) + "\n", encoding="utf-8")
    print(f"wrote {OUT / 'props.json'}: {len(beats)} beats, {total} frames ({total / FPS:.1f} s), {len(sfx)} sounds")
    for m in p.missing:
        print("MISSING:", m)
    return 0


if __name__ == "__main__":
    sys.exit(main())
