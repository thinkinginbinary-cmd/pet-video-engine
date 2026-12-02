"""Shot breakdown for archive stills: the 4-6 regions worth cutting to in each image, and what the script calls them.

  tools/.venv/Scripts/python -I tools/archive/regions.py --project extinct-breeds

For every checked image in projects/<p>/archive.picks.json, Gemini (Flash-Lite, cached) is shown the image and the
narration of the chapters that use it, and returns 4-6 regions (eyes, faces, hands, the wheel, the flowers, a tag,
a detail) as boxes, each with:
  - what: a short description (for the plan notes; never shown on screen);
  - phrase: the exact words of the narration that name what is in the region (e.g. "the flowers"), or nothing.
    Kept only if those words really are in the script, so annotation labels are always script words;
  - motion: "rotate" (a wheel that turns), "flicker" (a fire), "smoke" (smoke or steam rising), or "none".
Boxes are tightened to at least 12% of the image side and kept inside it. Images under 2000 px also get a 2x
Lanczos copy with a light unsharp mask (<name>_x2.jpg) so detail shots are not soft browser upscales.
Writes projects/<p>/regions.json, keyed by image file.
"""
from __future__ import annotations

import argparse
import io
import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "archive"))
sys.path.insert(0, str(ROOT / "tools" / "script"))
import parse  # noqa: E402
import sources as S  # noqa: E402
from clipfinder.gemini import Gemini, GeminiError, GeminiQuota  # noqa: E402


def simple_regions(im: dict, w: int, h: int) -> list[dict]:
    """Crops made without Gemini (used when its daily limit is reached): the subject, and a closer look at it,
    centred on the subject point the archive check recorded (else the image centre). No phrases (no on-screen
    words), so the planner only uses them as wide/detail framings. Replaced by Gemini's regions on the next run."""
    g = im.get("gemini") or {}
    cx, cy = g.get("subject_x", 0.5), g.get("subject_y", 0.45)
    out = []
    for what, k in (("the subject (simple crop)", 0.6), ("closer on the subject (simple crop)", 0.38)):
        bw, bh = k, k * (w / h) * (9 / 16) if w and h else k
        bw, bh = min(bw, 1.0), min(max(bh, 0.12), 1.0)
        x0 = min(max(0.0, cx - bw / 2), 1 - bw)
        y0 = min(max(0.0, cy - bh / 2), 1 - bh)
        out.append({"what": what, "box": [round(x0, 4), round(y0, 4), round(x0 + bw, 4), round(y0 + bh, 4)],
                    "phrase": "", "motion": "none", "interest": 2, "simple": True})
    return out

PROMPT_VERSION = "regions-3"
SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "regions": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "what": {"type": "STRING"},
                    "box_2d": {"type": "ARRAY", "items": {"type": "INTEGER"}},
                    "phrase": {"type": "STRING"},
                    "motion": {"type": "STRING", "enum": ["none", "rotate", "flicker", "smoke"]},
                    "interest": {"type": "INTEGER"},
                },
                "required": ["what", "box_2d", "phrase", "motion", "interest"],
            },
        }
    },
    "required": ["regions"],
}


def words(s: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", s.lower().replace("’", "'"))


def in_script(phrase: str, script_words: list[str]) -> bool:
    p = words(phrase)
    if not p:
        return False
    n = len(p)
    return any(script_words[i:i + n] == p for i in range(len(script_words) - n + 1))


def prompt(narration: str, what: str) -> str:
    return (
        "You are a documentary editor planning camera moves over an archive image. The image shows: "
        f"'{what}'.\nThe narration over it is:\n<<<\n{narration}\n>>>\n"
        "List the 4 to 6 most interesting regions to cut to or push in on: faces, eyes, hands, the animal, "
        "and objects or details the narration talks about. Each region:\n"
        "- what: short description of what is in the box.\n"
        "- box_2d: [ymin, xmin, ymax, xmax] on a 0-1000 scale, tight around it.\n"
        "- phrase: if the narration names exactly what is in the box, copy those words EXACTLY as written in the "
        "narration (2-5 words, e.g. 'the flowers' or 'a wooden wheel'); otherwise an empty string. Never invent words.\n"
        "- motion: 'rotate' only for a wheel that would turn, 'flicker' only for flames, 'smoke' only for smoke or "
        "steam, otherwise 'none'.\n"
        "- interest: 1-5, how strong a shot this region makes.\n"
        "Do not include regions that are mostly empty background, text, captions, borders or watermarks.")


DETAIL_VERSION = "regions-detail-1"


def detail_prompt(narration: str, what: str) -> str:
    return (
        "You are a documentary editor picking close-up details in an archive image for insert shots. The image shows: "
        f"'{what}'.\nThe narration over it is:\n<<<\n{narration}\n>>>\n"
        "List 4 close details (each about a quarter of the image or smaller): eyes or face, paws, tail, coat texture, "
        "hands, small objects, interesting textures or corners of the scene. Same fields as before:\n"
        "- what; box_2d [ymin, xmin, ymax, xmax] on 0-1000; phrase (exact narration words naming exactly this thing in "
        "THIS image, else empty; never invent); motion ('rotate' wheel, 'flicker' flames, 'smoke', else 'none'); "
        "interest 1-5.\nNo text, captions, borders or watermarks.")


def iou(a: list[float], b: list[float]) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter + 1e-9)


def hires(path: Path) -> Path | None:
    im = Image.open(path)
    if max(im.size) >= 2000:
        return None
    out = path.with_name(path.stem + "_x2.jpg")
    if not out.exists() or out.stat().st_mtime < path.stat().st_mtime:
        big = im.convert("RGB").resize((im.width * 2, im.height * 2), Image.LANCZOS)
        big = big.filter(ImageFilter.UnsharpMask(radius=1.6, percent=60, threshold=2))
        big.save(out, "JPEG", quality=93)
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    a = ap.parse_args()
    pdir = ROOT / "projects" / a.project
    picks = json.loads((pdir / "archive.picks.json").read_text(encoding="utf-8"))["items"]
    cfg = json.loads((pdir / "plan.config.json").read_text(encoding="utf-8"))
    norm_text, doc = parse.load(pdir / json.loads((pdir / "project.json").read_text(encoding="utf-8"))["script"])
    script_words = words(norm_text)
    chapters_of: dict[str, set[int]] = {}
    for ci, items in cfg["chapterItems"].items():
        for it in items:
            chapters_of.setdefault(it, set()).add(int(ci))
    for m in cfg.get("mentions", []):
        if m.get("item"):
            chapters_of.setdefault(m["item"], set()).add(m["chapter"])
    narr = {}
    for ci, ch in enumerate(doc["chapters"]):
        narr[ci] = " ".join(it["text"] for p in ch["paragraphs"] for it in p["items"] if it["kind"] == "text")
    gcfg = json.loads((ROOT / "src/packs/breed-doc/clipfinder.json").read_text(encoding="utf-8"))["breedCheck"]["gemini"]
    gem = Gemini(S.env("GEMINI_API_KEY"), gcfg.get("models"), gcfg.get("requestsPerMinute", 8), daily_cap=400)
    out_file = pdir / "regions.json"
    out = json.loads(out_file.read_text(encoding="utf-8")) if out_file.exists() else {}
    stopped = None  # set when Gemini's limit is reached: the rest get simple crops, the job carries on
    n_simple = 0
    for item, it in picks.items():
        for im in it.get("images", []):
            f = ROOT / im["file"]
            if not f.exists():
                continue
            chs = sorted(chapters_of.get(item, set()))
            text = "\n".join(narr[c] for c in chs) or narr[0]
            pil = Image.open(f).convert("RGB")
            w, h = pil.size
            small = pil.copy()
            small.thumbnail((1024, 1024))
            buf = io.BytesIO()
            small.save(buf, "JPEG", quality=88)
            what = (im.get("gemini") or {}).get("depicts") or it.get("cue") or item
            regs = []
            prev = out.get(im["file"]) or {}
            for salt, ptxt in ((PROMPT_VERSION, prompt(text, what)), (DETAIL_VERSION, detail_prompt(text, what))):
                if stopped and not stopped.startswith("daily cap"):
                    break  # Gemini failing: don't wait on it again (past the daily cap, answers already cached still come back)
                try:
                    ans = gem.ask([buf.getvalue()], ptxt, SCHEMA, cache_salt=salt)
                except (GeminiQuota, GeminiError) as e:
                    regs = []
                    if stopped:
                        break
                    stopped = str(e)
                    print(f"STOPPED asking Gemini: {e}. Images left get simple crops; the job carries on "
                          f"(run regions.py again after the limit resets for full breakdowns).", flush=True)
                    break
                for r in ans.get("regions", [])[:6]:
                    b = r.get("box_2d") or []
                    if len(b) != 4:
                        continue
                    y0, x0, y1, x1 = [min(1000, max(0, v)) / 1000 for v in b]
                    if x1 <= x0 or y1 <= y0:
                        continue
                    # at least 12% of each side, centred on the region, inside the image
                    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                    bw, bh = max(x1 - x0, 0.12), max(y1 - y0, 0.12)
                    x0 = min(max(0, cx - bw / 2), 1 - bw)
                    x1 = x0 + bw
                    y0 = min(max(0, cy - bh / 2), 1 - bh)
                    y1 = y0 + bh
                    box = [round(x0, 4), round(y0, 4), round(x1, 4), round(y1, 4)]
                    if any(iou(box, q["box"]) > 0.55 for q in regs):
                        continue  # the same framing as a region already listed
                    phrase = (r.get("phrase") or "").strip().strip(".,'\"")
                    if phrase and not in_script(phrase, script_words):
                        phrase = ""
                    regs.append({"what": r["what"], "box": box, "phrase": phrase, "motion": r.get("motion", "none"),
                                 "interest": int(r.get("interest", 3))})
            if stopped and not regs:
                # keep a full breakdown made on an earlier run; otherwise simple crops
                regs = prev.get("regions") if prev.get("regions") and not prev.get("simple") else simple_regions(im, w, h)
                if regs and regs[0].get("simple"):
                    n_simple += 1
            hr = hires(f)
            out[im["file"]] = {"item": item, "width": w, "height": h, "hires": hr.relative_to(ROOT).as_posix() if hr else None,
                               "regions": regs, **({"simple": True} if regs and regs[0].get("simple") else {})}
            print(f"{im['file']}: {len(regs)} regions: " + "; ".join(f"{r['what'][:30]}" + (f" ['{r['phrase']}']" if r["phrase"] else "")
                                                                   + (f" <{r['motion']}>" if r["motion"] != "none" else "") for r in regs), flush=True)
            out_file.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    if stopped:
        print(f"Done: {n_simple} image(s) got simple crops because Gemini stopped ({stopped}).", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
