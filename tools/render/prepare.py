"""Turns a video plan into render props: copies media, makes stills and cut-outs,
slices tracking data, places captions, checks the rules. No AI models, no network.

  tools/.venv/Scripts/python tools/render/prepare.py PLAN.json --project test-30s [--profile draft|final]

The plan is ordinary render props plus references that only this step resolves:
  {"$shot":   {"id": SHOT, "in": SECONDS}}    -> shot (media file, size, start, tracking rows for the beat)
  {"$still":  {"id": SHOT, "at": SECONDS|"mask"}} -> still image taken from the shot
  {"$cutout": {"id": SHOT}}                   -> the subject in colour on transparency, at the mask frame
  {"$head":   {"id": SHOT}}                   -> [x, y] head point at the mask frame (0..1)
  {"$pov":    {"key": POV}}                   -> best checked stock shot for that POV; if there is none, the
                                                 beat's "fallback" visual is used and listed under "Missing shots"
Rules checked here (CLAUDE.md): every on-screen word appears in the script; every clip segment is at most
5 s; every used clip has a creator credit (export blocked otherwise); taken-down sources are never used.
The engine knows nothing about the niche: words, components and file names come from the plan.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from clipfinder.config import CLIPS, PROXIES, SFX_DIR  # noqa: E402
from clipfinder.credits import build_credits  # noqa: E402
from clipfinder.library import load_catalog  # noqa: E402
from clipfinder.records import NeverUse  # noqa: E402

FPS = 30
MAX_CLIP_SECONDS = 5.0
W, H = 1920, 1080
# Visuals that show a clip segment (5-second rule).
CLIP_VISUALS = {"dog_clip", "pov_cutaway", "hook_title"}
# Visuals that show the subject (captions go beside its head).
SUBJECT_VISUALS = {"dog_clip", "hook_title", "freeze_frame"}


class PlanError(Exception):
    pass


class Prep:
    def __init__(self, project: str, profile: str):
        self.project = project
        self.profile = profile
        self.pub = ROOT / "public" / "media" / project
        self.rel = f"media/{project}"
        self.catalog = {m["shot_id"]: m for m in load_catalog()}
        self.never = NeverUse()
        self.used_sources: dict[str, dict] = {}
        self.missing: list[str] = []
        self.notes: list[str] = []

    # ------------------------------------------------------------ library
    def meta(self, shot_id: str) -> dict:
        m = self.catalog.get(shot_id)
        if not m:
            raise PlanError(f"shot {shot_id} is not in the library (missing, rejected or its source was removed)")
        src = m["source"]
        why = self.never.check(url=src["url"], handle=src.get("creator_handle"), creator_name=src.get("creator_name"))
        if why:
            raise PlanError(f"shot {shot_id} cannot be used: {why}")
        self.used_sources[src["source_id"]] = src
        return m

    def clip_file(self, m: dict) -> Path:
        shot_dir = CLIPS / m["source_id"] / "shots"
        if self.profile == "draft" and (PROXIES / f"{m['shot_id']}.mp4").exists():
            return PROXIES / f"{m['shot_id']}.mp4"
        return shot_dir / m["files"]["clip"]

    def copy(self, src: Path, sub: str, name: str) -> str:
        dest = self.pub / sub / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists() or dest.stat().st_mtime < src.stat().st_mtime:
            shutil.copy2(src, dest)
        return f"{self.rel}/{sub}/{name}"

    # ------------------------------------------------------------ resolvers
    def shot(self, ref: dict, beat_frames: int) -> dict:
        m = self.meta(ref["id"])
        start = float(ref.get("in", 0.0))
        if beat_frames / FPS > MAX_CLIP_SECONDS + 1e-6:
            raise PlanError(f"{ref['id']}: a clip segment may be at most {MAX_CLIP_SECONDS:.0f} s, beat is {beat_frames / FPS:.2f} s")
        if start + beat_frames / FPS > m["duration"] + 0.05:
            raise PlanError(f"{ref['id']}: beat runs past the end of the shot ({start} + {beat_frames / FPS:.2f} s > {m['duration']} s)")
        rows = (m.get("track") or {}).get("frames") or []
        a = int(round(start * FPS))
        track = rows[a:a + beat_frames]
        return {"src": self.copy(self.clip_file(m), "clips", f"{m['shot_id']}.mp4"), "width": m["width"],
                "height": m["height"], "startSec": start, "track": track, "sourceId": m["source_id"]}

    def _frame_at(self, m: dict, t: float) -> np.ndarray:
        path = CLIPS / m["source_id"] / "shots" / m["files"]["clip"]
        cap = cv2.VideoCapture(str(path))
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, f = cap.read()
        cap.release()
        if not ok:
            raise PlanError(f"{m['shot_id']}: could not read the frame at {t:.2f} s")
        return f

    def still(self, ref: dict) -> dict:
        m = self.meta(ref["id"])
        t = m["mask"]["time"] if ref.get("at", "mask") == "mask" else float(ref["at"])
        name = f"{m['shot_id']}_{int(t * 1000)}.jpg"
        dest = self.pub / "stills" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        f = self._frame_at(m, t)
        cv2.imwrite(str(dest), f, [cv2.IMWRITE_JPEG_QUALITY, 92])
        return {"src": f"{self.rel}/stills/{name}", "width": int(f.shape[1]), "height": int(f.shape[0])}

    def cutout(self, ref: dict) -> str:
        """The subject in colour on transparency, from the mask computed at import."""
        m = self.meta(ref["id"])
        f = self._frame_at(m, m["mask"]["time"])
        mask = cv2.imread(str(CLIPS / m["source_id"] / "shots" / m["mask"]["file"]), cv2.IMREAD_GRAYSCALE)
        mask = cv2.resize(mask, (f.shape[1], f.shape[0]), interpolation=cv2.INTER_LINEAR)
        # Soft edge so the cut-out does not look like a sticker.
        mask = cv2.GaussianBlur(cv2.dilate(mask, np.ones((5, 5), np.uint8)), (0, 0), 2.0)
        rgba = np.dstack([f, mask])
        name = f"{m['shot_id']}_cut.png"
        dest = self.pub / "freeze" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(dest), rgba)
        return f"{self.rel}/freeze/{name}"

    def head(self, ref: dict) -> list[float]:
        m = self.meta(ref["id"])
        rows = (m.get("track") or {}).get("frames") or []
        if not rows:
            return [0.5, 0.35]
        i = min(len(rows) - 1, int(round(m["mask"]["time"] * FPS)))
        return [round(rows[i][0], 4), round(rows[i][1], 4)]

    def pov(self, ref: dict, beat_frames: int) -> dict | None:
        key = ref["key"]
        cands = [m for m in self.catalog.values() if m["kind"] == "pov" and m.get("pov_key") == key
                 and m["duration"] + 0.05 >= min(beat_frames / FPS, MAX_CLIP_SECONDS)]
        if not cands:
            return None
        best = max(cands, key=lambda m: m.get("pov_scores", {}).get(key, 0))
        return self.shot({"id": best["shot_id"], "in": ref.get("in", 0.0)}, min(beat_frames, int(best["duration"] * FPS)))

    # ------------------------------------------------------------ walking the plan
    def resolve(self, v, beat_frames: int):
        if isinstance(v, list):
            return [self.resolve(x, beat_frames) for x in v]
        if not isinstance(v, dict):
            return v
        if "$shot" in v:
            return self.shot(v["$shot"], beat_frames)
        if "$still" in v:
            return self.still(v["$still"])
        if "$cutout" in v:
            return self.cutout(v["$cutout"])
        if "$head" in v:
            return self.head(v["$head"])
        return {k: self.resolve(x, beat_frames) for k, x in v.items()}

    def beat(self, b: dict) -> dict:
        b = dict(b)
        n = b["durationInFrames"]
        v = b["visual"]
        if v["component"] in CLIP_VISUALS and n > MAX_CLIP_SECONDS * FPS:
            raise PlanError(f"{b['id']}: {v['component']} beat is {n / FPS:.2f} s; clip segments are at most 5 s")
        shot = v.get("shot")
        if isinstance(shot, dict) and "$pov" in shot:
            got = self.pov(shot["$pov"], n)
            if got:
                v = {k: x for k, x in v.items() if k not in ("shot", "fallback")} | {"shot": got}
                self.notes.append(f"{b['id']}: POV '{shot['$pov']['key']}' -> stock shot from {got['sourceId']}")
            else:
                fb = v.get("fallback")
                if not fb:
                    raise PlanError(f"{b['id']}: no checked clip for POV '{shot['$pov']['key']}' and no fallback")
                self.missing.append(f"{b['id']}: no clip for POV '{shot['$pov']['key']}', used {fb['component']} instead")
                v = fb
        else:
            v = {k: x for k, x in v.items() if k != "fallback"}
        b["visual"] = self.resolve(v, n)
        if "overlays" in b:
            b["overlays"] = self.resolve(b["overlays"], n)
        return b


# ---------------------------------------------------------------- caption placement
def _layout(sw: int, sh: int):
    if sw / sh >= 1.3:
        s = max(W / sw, H / sh)
        return "cover", (W - sw * s) / 2, (H - sh * s) / 2, sw * s, sh * s
    s = H / sh
    return "contain", (W - sw * s) / 2, 0.0, sw * s, float(H)


def _head_on_screen(visual: dict, frame: int):
    """(x, y, mode) of the subject's head as fractions of the frame, or None."""
    c = visual["component"]
    if c in ("dog_clip", "hook_title"):
        s = visual["shot"]
        mode, x, y, w, h = _layout(s["width"], s["height"])
        if not s["track"]:
            return 0.5, 0.4, mode
        r = s["track"][max(0, min(len(s["track"]) - 1, frame))]
        return (x + r[0] * w) / W, (y + r[1] * h) / H, mode
    if c == "freeze_frame":
        st = visual["still"]
        mode, x, y, w, h = _layout(st["width"], st["height"])
        return (x + visual["head"][0] * w) / W, (y + visual["head"][1] * h) / H, mode
    return None


def place_captions(beats: list[dict], captions: dict) -> None:
    """Puts each caption line beside the head (never over the eyes or mouth), unless the plan placed it."""
    starts, f = [], 0
    for b in beats:
        starts.append(f)
        f += b["durationInFrames"]
    for line in captions["lines"]:
        if line.get("anchor"):
            continue
        fr = int(round(line["words"][0]["startMs"] / 1000 * FPS))
        i = max(k for k, s in enumerate(starts) if s <= fr) if fr >= 0 else 0
        b = beats[i]
        v = b["visual"]
        head = _head_on_screen(v, fr - starts[i])
        if head:
            hx, hy, mode = head
            if mode == "contain":  # vertical clip in the middle: caption in the side space away from the head
                line["anchor"] = {"x": 0.18 if hx >= 0.5 else 0.82, "y": round(min(0.7, max(0.25, hy)), 3)}
                line["maxWidth"] = 0.31
            else:  # wide clip: above or below the head
                line["anchor"] = {"x": round(min(0.7, max(0.3, hx)), 3), "y": 0.2 if hy > 0.45 else 0.8}
        elif v["component"] == "cartoon_dog":
            line["anchor"] = {"x": round(1 - v.get("x", 0.5), 3) if v.get("x", 0.5) != 0.5 else 0.5,
                              "y": 0.3 if v.get("x", 0.5) != 0.5 else 0.1}
            line["maxWidth"] = 0.4
        else:
            line["anchor"] = {"x": 0.5, "y": 0.13}


# ---------------------------------------------------------------- the words rule
def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower())


def script_words(script: str) -> set[str]:
    out = set()
    for line in script.splitlines():
        if line.lstrip().startswith("# ") and "CHAPTER:" not in line:
            continue  # comments
        line = re.sub(r"\[[^\]]*\]", " ", line)  # cues are never shown
        line = re.sub(r"^\s*(#\s*CHAPTER:|[A-Z][A-Z ]*:)", " ", line)  # speaker tags
        out.update(_tokens(line))
    return out


def on_screen_text(props: dict) -> list[str]:
    texts = [w["text"] for line in props["captions"]["lines"] for w in line["words"]]

    def walk(v):
        if isinstance(v, dict):
            c = v.get("component")
            if c == "hook_title":
                texts.extend(v["words"])
            if c == "chapter_card":
                texts.append(v["title"])
            if c == "thought_bubble":
                texts.append(v["text"])
            if c == "big_type":
                texts.extend(w["text"] for w in v["words"])
            if "bubble" in v and isinstance(v["bubble"], dict):
                texts.append(v["bubble"]["text"])
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)

    walk(props["beats"])
    return texts


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("--project", required=True)
    ap.add_argument("--profile", choices=["draft", "final"], default="draft")
    a = ap.parse_args(argv)

    plan_path = Path(a.plan).resolve()
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    script = (plan_path.parent / plan["script"]).read_text(encoding="utf-8")
    out_dir = ROOT / "out" / "projects" / a.project
    out_dir.mkdir(parents=True, exist_ok=True)

    prep = Prep(a.project, a.profile)
    try:
        beats = [prep.beat(b) for b in plan["beats"]]
    except PlanError as e:
        print("PLAN ERROR:", e)
        return 1

    sfx_meta = json.loads((SFX_DIR / "sfx.json").read_text(encoding="utf-8"))
    sfx_files = {}
    for name in plan.get("sfx", []):
        if name in sfx_meta:
            sfx_files[name] = prep.copy(SFX_DIR / sfx_meta[name]["file"], "sfx", sfx_meta[name]["file"])
        else:
            print(f"warning: sound '{name}' is not in library/sfx; it will be silent")

    captions = json.loads(json.dumps(plan["captions"]))
    place_captions(beats, captions)
    props = {"fixtureLabel": bool(plan.get("fixtureLabel")), "popSfx": plan.get("popSfx", "all"),
             "beats": beats, "captions": captions, "sfxFiles": sfx_files}

    allowed = script_words(script)
    bad = sorted({t for text in on_screen_text(props) for t in _tokens(text) if t not in allowed})
    if bad:
        print("RULE BROKEN: these on-screen words are not in the script:", ", ".join(bad))
        return 1

    try:
        credits = build_credits(list(prep.used_sources.values()), f"{a.project} ({'test fixture' if props['fixtureLabel'] else 'video'})")
    except Exception as e:  # MissingCredit blocks export
        print(str(e))
        return 1

    (out_dir / "props.json").write_text(json.dumps(props, indent=1, ensure_ascii=False), encoding="utf-8")
    (out_dir / "credits.txt").write_text(credits, encoding="utf-8")
    total = sum(b["durationInFrames"] for b in beats)
    report = [f"# Beat report: {a.project}", "", f"Profile: {a.profile}. Length: {total / FPS:.1f} s, {len(beats)} beats.", "",
              "| Beat | Component | Seconds | Overlays | Script |", "|---|---|---|---|---|"]
    for b in beats:
        ov = ", ".join(o["component"] + (f" ({o['kind']})" if "kind" in o else "") for o in b.get("overlays", []))
        report.append(f"| {b['id']} | {b['visual']['component']} | {b['durationInFrames'] / FPS:.2f} | {ov} | {b.get('note', '')} |")
    report += ["", "## Missing shots (fallbacks used)", ""] + ([f"- {m}" for m in prep.missing] or ["- none"])
    report += ["", "## Notes", ""] + ([f"- {n}" for n in prep.notes] or ["- none"])
    report += ["", "## Credits", "", "```", credits, "```"]
    (out_dir / "report.md").write_text("\n".join(report), encoding="utf-8")
    print(f"Props:   {out_dir / 'props.json'}")
    print(f"Report:  {out_dir / 'report.md'}")
    for m in prep.missing:
        print("Fallback:", m)
    return 0


if __name__ == "__main__":
    sys.exit(main())
