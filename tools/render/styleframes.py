"""Fills the breed-doc style frames with real, checked footage from the library.

  tools/.venv/Scripts/python -I tools/render/styleframes.py

Reads src/packs/breed-doc/test/styleframes.template.json and writes styleframes.json next to it.
Media slots in the template are references, resolved the same way as a video plan (prepare.py):
  {"$shot_media": {"id": SHOT, "in": SECONDS}} -> {"kind": "video", "shot": ...} (a pinned shot)
  {"$groupMedia": {"group": BREED, "prefer": "video"}} -> the best shot that passed that breed's check
A breed with no checked shot keeps no media, so its frame shows the name plate (never another breed),
and the slot is listed. Media is copied to public/media/style-frames/ (gitignored).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "render"))
from prepare import Prep  # noqa: E402

TEST = ROOT / "src" / "packs" / "breed-doc" / "test"


def main() -> int:
    frames = json.loads((TEST / "styleframes.template.json").read_text(encoding="utf-8"))
    p = Prep("style-frames", "final")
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

    for f in frames:
        p.current_beat = f["id"]
        f["visual"] = walk(f["visual"], min(f["durationInFrames"], 150))
    (TEST / "styleframes.json").write_text(json.dumps(frames, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {len(frames)} style frames")
    for m in p.missing:
        print("MISSING:", m)
    for sid, src in p.used_sources.items():
        print(f"credit: {sid}: {src.get('creator_handle') or src.get('creator_name')} ({src['platform']}) {src['url']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
