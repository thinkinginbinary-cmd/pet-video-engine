"""Thumbnail maker: 3-6 YouTube thumbnail options for a finished project, in the video's own look.

  tools/.venv/Scripts/python -I tools/render/thumbnails.py --project extinct-breeds
  tools/.venv/Scripts/python -I tools/render/thumbnails.py --fixture          (a labelled test sheet, no project needed)

What it does, with no AI model and no network:
  1. Pictures: every archive photo, photo and clip the video already uses (out/<p>/plan/props.json; clips give a
     frame from the middle of the beat). Each gets a sharpness score (same measure as the clip finder) and is kept
     only if it is big enough for the space it fills (full frame 1280x720, or the smaller print in the case layout,
     at most 1.25x blown up). Ranked by sharpness, the subject's interest score (projects/<p>/regions.json) and
     whether it is a hero moment (hook, first chapter, breed card). The subject box comes from regions.json or the
     clip's tracking rows, so the red pen ring lands on the dog.
  2. Words: options come from the script itself (CLAUDE.md: words come from the script): short punchy sentences
     (<= 4 words, the hook first), chapter titles of <= 4 words, and *emphasis* phrases of 2-4 words. The emphasis
     inside an option becomes its highlight. The owner can set his own in projects/<p>/project.json:
        "thumbnail": {"title": ["Line one", "line two"], "highlight": "word", "label": "1885", "image": "media/.../x.jpg"}
  3. Renders each option (tools/render/thumbs.mjs, the "Thumbnail" composition), saves JPGs under 2 MB, and a
     contact sheet that also shows every option at sidebar size (168x94) and phone size (360x202).

Output: out/<p>/thumbnails/option-N-<layout>.jpg, contact-sheet.jpg, thumbnails.md (which words came from where).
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
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "script"))
import parse  # noqa: E402
sys.path.insert(0, str(ROOT / "src" / "packs" / "breed-doc" / "plan"))
import story_rules as sr  # noqa: E402

W, H = 1280, 720
PRINT = (616, 516)  # the photo inside the case-layout print
MAX_UPSCALE = 1.25
MAX_BYTES = 2_000_000
LAYOUTS = ["archive", "power", "case"]
EMPH_RE = re.compile(r"\*{1,2}([^*]+?)\*{1,2}")


# ------------------------------------------------------------------ sharpness (same measure as tools/clipfinder/quality.py)

def sharpness(rgb: np.ndarray) -> float:
    try:
        from clipfinder.quality import frame_sharpness
        return frame_sharpness(rgb)
    except Exception:  # the clip finder's imports are heavy; the measure is small enough to repeat
        g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        h, w = g.shape
        k = 1080 / min(h, w)
        g = cv2.resize(g, (round(w * k), round(h * k)), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
        h, w = g.shape
        lap = cv2.Laplacian(g, cv2.CV_64F)
        tiles = sorted((lap[i * h // 6:(i + 1) * h // 6, j * w // 6:(j + 1) * w // 6].var() for i in range(6) for j in range(6)), reverse=True)
        return float(np.mean(tiles[:9]))


def fits(width: int, height: int, box: tuple[int, int]) -> bool:
    """Cover-scaling the image into the box blows it up at most MAX_UPSCALE times."""
    return max(box[0] / width, box[1] / height) <= MAX_UPSCALE


# ------------------------------------------------------------------ words from the script

def words_of(s: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9'’]+", s)


WEAK_START = {"and", "but", "so", "or", "i", "we", "we'll", "we're", "you", "it", "it's", "that", "this", "there", "then",
              "mostly", "start", "let's", "now", "here", "well", "just"}
STRUCTURE = re.compile(r"^(cold open|intro|introduction|outro|conclusion|recap|back to\b|the end)", re.I)


def title_options(doc: dict) -> list[dict]:
    """Candidate thumbnail words, best first. Each: {'lines', 'highlight', 'from'}.

    Best: a short punchline the script already stresses (all or most of it in *emphasis*), then breed names from
    chapter titles, then other short sentences. Sentences that open on a weak word ("And", "We'll") rank low."""
    found: list[tuple[float, dict]] = []
    for ci, ch in enumerate(doc["chapters"]):
        early = 0.6 if ci == 0 else 0.0
        where = ch["title"] or "opening"
        for part in [p.strip() for p in re.split(r"\s+[-–—]\s+", ch["title"] or "") if p.strip()]:
            if STRUCTURE.match(part):
                continue
            short = re.sub(r"^the\s+", "", part, flags=re.I)
            if 1 <= len(words_of(short)) <= 4 and len(words_of(part)) > 1:
                found.append((2.4 - ci * 0.02, {"text": short, "highlight": None, "from": f"chapter title '{ch['title']}'"}))
        for par in ch["paragraphs"]:
            raw = " ".join(it["text"] for it in par["items"] if it["kind"] == "text")
            raw = re.sub(r"([.!?])(\*+)", r"\2\1", raw)  # "*Fired twice.*" ends a sentence too
            for sent in sr.sentences(raw):
                plain = parse.spoken(sent).strip().strip('"“”').rstrip(".,;:")
                ws = words_of(plain)
                if not 2 <= len(ws) <= 4:
                    continue
                em = [e.strip(' .,"“”') for e in EMPH_RE.findall(sent)]
                cover = min(1.0, sum(len(words_of(e)) for e in em) / len(ws))
                score = 2.0 + early + 1.5 * cover - (1.0 if ws[0].lower() in WEAK_START else 0) - ci * 0.02
                hl = em[0] if em and cover < 1 else None
                found.append((score, {"text": plain, "highlight": hl, "from": f"sentence in '{where}'"}))
    found.sort(key=lambda t: -t[0])
    out, seen = [], set()
    for _, o in found:
        k = o["text"].lower()
        if k in seen:
            continue
        seen.add(k)
        out.append({"lines": split_lines(o["text"]), "highlight": o["highlight"], "from": o["from"]})
    return out


def split_lines(text: str) -> list[str]:
    """1-2 words on one line; 3-4 words over two balanced lines."""
    w = text.split()
    if len(w) <= 2:
        return [text]
    best = min(range(1, len(w)), key=lambda i: abs(len(" ".join(w[:i])) - len(" ".join(w[i:]))))
    return [" ".join(w[:best]), " ".join(w[best:])]


# ------------------------------------------------------------------ pictures the video already uses

def regions_by_stem(pdir: Path) -> dict[str, list[dict]]:
    f = pdir / "regions.json"
    if not f.exists():
        return {}
    out = {}
    for k, v in json.loads(f.read_text(encoding="utf-8")).items():
        out[Path(k).stem.replace("_x2", "")] = v.get("regions", [])
    return out


def grab_frame(video: Path, at: float, dst: Path) -> bool:
    dst.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{at:.2f}", "-i", str(video), "-frames:v", "1", "-q:v", "2", str(dst)],
                       capture_output=True)
    return r.returncode == 0 and dst.exists()


def candidates(project: str, pdir: Path, odir: Path) -> list[dict]:
    props_file = ROOT / "out" / project / "plan" / "props.json"
    if not props_file.exists():
        sys.exit(f"No render props at {props_file.relative_to(ROOT)}: plan and prepare the video first.")
    props = json.loads(props_file.read_text(encoding="utf-8"))
    regs = regions_by_stem(pdir)
    beats = props["beats"]
    total = sum(b["durationInFrames"] for b in beats) or 1
    t = 0
    found: dict[str, dict] = {}
    for bi, b in enumerate(beats):
        v, start = b.get("visual") or {}, t
        t += b["durationInFrames"]
        comp = v.get("component")
        hero = start / total < 0.1 or comp in {"breed_card", "rank_reveal"}
        c = None
        if comp == "archive_photo":
            im = v["image"]
            stem = Path(im["src"]).stem.replace("_x2", "")
            rs = sorted(regs.get(stem, []), key=lambda r: -r.get("interest", 0))
            box = rs[0]["box"] if rs else None
            c = {"src": im["src"], "w": im["width"], "h": im["height"], "focus": v["focus"], "box": box,
                 "interest": rs[0].get("interest", 3) if rs else 3, "kind": "archive photo"}
        elif comp == "photo_motion":
            st = v["still"]
            c = {"src": st["src"], "w": st["width"], "h": st["height"], "focus": v["head"], "box": None, "interest": 3, "kind": "photo"}
        elif comp in {"breed_clip", "breed_card"} and (v.get("shot") or (v.get("media") or {}).get("shot")):
            shot = v.get("shot") or v["media"]["shot"]
            mid = len(shot["track"]) // 2
            row = shot["track"][mid] if shot["track"] else None
            at = shot["startSec"] + min(b["durationInFrames"], 150) / 60
            name = f"{Path(shot['src']).stem}_{at:.1f}.jpg"
            dst = ROOT / "public" / "media" / project / "thumbs" / name
            if not dst.exists() and not grab_frame(ROOT / "public" / shot["src"], at, dst):
                continue
            c = {"src": f"media/{project}/thumbs/{name}", "w": shot["width"], "h": shot["height"],
                 "focus": [row[0], row[1]] if row else [0.5, 0.45],
                 "box": [row[2], row[3], row[4], row[5]] if row and row[4] > row[2] else None, "interest": 4, "kind": "clip frame",
                 "credit": shot.get("credit")}
        if not c or c["src"] in found:
            continue
        c["hero"] = hero
        c["at"] = start / 30
        found[c["src"]] = c
    out = []
    for c in found.values():
        path = ROOT / "public" / c["src"]
        bgr = cv2.imread(str(path))
        if bgr is None:
            continue
        c["h"], c["w"] = bgr.shape[:2]
        c["sharp"] = sharpness(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
        c["full"] = fits(c["w"], c["h"], (W, H))
        if not (c["full"] or fits(c["w"], c["h"], PRINT)):
            continue
        c["score"] = min(c["sharp"], 600) / 600 * 2 + c["interest"] * 0.3 + (0.8 if c["hero"] else 0) + (0.4 if c["full"] else 0)
        out.append(c)
    out.sort(key=lambda c: -c["score"])
    return out


# ------------------------------------------------------------------ render, size check, contact sheet

def props_for(c: dict, layout: str, title: dict, label: str | None, fixture: bool) -> dict:
    p = {"layout": layout, "image": {"src": c["src"], "width": c["w"], "height": c["h"]},
         "focus": [round(c["focus"][0], 4), round(c["focus"][1], 4)], "title": title["lines"]}
    if c.get("box"):
        x1, y1, x2, y2 = c["box"]
        p["subject"] = [round(x1, 4), round(y1, 4), round(x2 - x1, 4), round(y2 - y1, 4)]
    if title.get("highlight"):
        p["highlight"] = title["highlight"]
    if label:
        p["label"] = label
    if fixture:
        p["fixtureLabel"] = True
    return p


def save_jpg(png: Path, jpg: Path) -> int:
    im = Image.open(png).convert("RGB")
    for q in (92, 88, 84, 80, 74):
        im.save(jpg, "JPEG", quality=q, optimize=True, progressive=True)
        if jpg.stat().st_size < MAX_BYTES:
            break
    png.unlink(missing_ok=True)
    return jpg.stat().st_size


def contact_sheet(files: list[Path], dst: Path) -> None:
    """Every option at half size, plus how it reads at sidebar (168x94) and phone (360x202) size."""
    cols, tw, th = 2, 640, 360
    small = (168, 94)
    phone = (360, 202)
    row_h = th + 40
    sheet = Image.new("RGB", (cols * (tw + phone[0] + 60) + 40, 40 + ((len(files) + cols - 1) // cols) * (row_h + 20)), (24, 24, 24))
    d = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype(str(ROOT / "public" / "fonts" / "IBMPlexMono-Medium.ttf"), 16)
    except Exception:
        font = ImageFont.load_default()
    for i, f in enumerate(files):
        im = Image.open(f).convert("RGB")
        x = 20 + (i % cols) * (tw + phone[0] + 60)
        y = 20 + (i // cols) * (row_h + 20)
        sheet.paste(im.resize((tw, th), Image.LANCZOS), (x, y + 24))
        d.text((x, y), f.stem, fill=(220, 220, 220), font=font)
        sheet.paste(im.resize(phone, Image.LANCZOS), (x + tw + 20, y + 24))
        d.text((x + tw + 20, y + 24 + phone[1] + 6), "phone", fill=(150, 150, 150), font=font)
        sheet.paste(im.resize(small, Image.LANCZOS), (x + tw + 20, y + 24 + phone[1] + 34))
        d.text((x + tw + 20 + small[0] + 10, y + 24 + phone[1] + 34), "sidebar", fill=(150, 150, 150), font=font)
    sheet.save(dst, "JPEG", quality=88)


def make_fixture_image() -> dict:
    """A plain test picture (no dog, no real photo) so the layouts can be checked anywhere."""
    dst = ROOT / "public" / "media" / "fixture" / "thumb_fixture.jpg"
    dst.parent.mkdir(parents=True, exist_ok=True)
    y, x = np.mgrid[0:1080, 0:1620].astype(np.float32)
    img = np.stack([90 + 60 * (x / 1620), 80 + 50 * (y / 1080), 60 + 30 * (1 - y / 1080)], -1)
    cv2.ellipse(img, (1080, 600), (300, 230), 0, 0, 360, (200, 190, 170), -1)
    cv2.circle(img, (1240, 420), 130, (215, 205, 185), -1)
    noise = np.random.default_rng(1).normal(0, 6, img.shape)
    cv2.imwrite(str(dst), np.clip(img + noise, 0, 255).astype(np.uint8)[:, :, ::-1])
    return {"src": "media/fixture/thumb_fixture.jpg", "w": 1620, "h": 1080, "focus": [0.7, 0.48],
            "box": [0.47, 0.27, 0.87, 0.78], "full": True, "kind": "fixture", "sharp": 0, "hero": False}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project")
    ap.add_argument("--fixture", action="store_true", help="render a labelled test sheet with a plain test picture")
    ap.add_argument("--count", type=int, default=6, help="how many options (3-6)")
    a = ap.parse_args()
    count = max(3, min(6, a.count))

    if a.fixture:
        project, pdir = "fixture", None
        pics = [make_fixture_image()]
        titles = [{"lines": ["Test fixture"], "highlight": "fixture", "from": "fixture"},
                  {"lines": ["Test", "fixture"], "highlight": "Test", "from": "fixture"},
                  {"lines": ["Test fixture"], "highlight": None, "from": "fixture"}]
        label, owner = "Test fixture", {}
    else:
        if not a.project:
            ap.error("--project is needed (or --fixture)")
        project = a.project
        pdir = ROOT / "projects" / project
        pj = json.loads((pdir / "project.json").read_text(encoding="utf-8"))
        owner = pj.get("thumbnail") or {}
        _, doc = parse.load(pdir / pj["script"])
        titles = title_options(doc)
        if owner.get("title"):
            titles.insert(0, {"lines": owner["title"], "highlight": owner.get("highlight"), "from": "owner (project.json)"})
        label = owner.get("label")
        pics = candidates(project, pdir, ROOT / "out" / project)
        if owner.get("image"):
            pics = [p for p in pics if p["src"] == owner["image"]] + [p for p in pics if p["src"] != owner["image"]]
        if not pics:
            sys.exit("No picture in the video is sharp and big enough for a thumbnail. Save a large photo of the breed "
                     "into the project's assets and set \"thumbnail\": {\"image\": ...} in project.json.")
        if not titles:
            sys.exit("No short line (2-4 words) in the script for a thumbnail. Set \"thumbnail\": {\"title\": [...]} in project.json.")

    out_dir = ROOT / "out" / project / "thumbnails"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    jobs, notes = [], []
    for i in range(count):
        layout = LAYOUTS[i % 3]
        pic = pics[(i // 3) % len(pics)] if len(pics) > 1 else pics[0]
        if layout != "case" and not pic.get("full", True):
            layout = "case"
        title = titles[i % len(titles)]
        name = f"option-{i + 1}-{layout}"
        jobs.append({"props": props_for(pic, layout, title, label, a.fixture), "out": str(out_dir / f"{name}.png")})
        notes.append((name, pic, title))
    jobs_file = ROOT / "cache" / "tmp" / f"thumbs_{project}.json"
    jobs_file.parent.mkdir(parents=True, exist_ok=True)
    jobs_file.write_text(json.dumps(jobs), encoding="utf-8")
    node = shutil.which("node") or "node"
    r = subprocess.run([node, str(ROOT / "tools" / "render" / "thumbs.mjs"), str(jobs_file)], cwd=ROOT)
    if r.returncode:
        print("Thumbnail render failed (see above).")
        return 1
    files = []
    for j in jobs:
        png = Path(j["out"])
        jpg = png.with_suffix(".jpg")
        size = save_jpg(png, jpg)
        files.append(jpg)
        print(f"{jpg.relative_to(ROOT)}  {size / 1e6:.2f} MB")
    contact_sheet(files, out_dir / "contact-sheet.jpg")

    md = [f"# Thumbnails: {project}", "", "Open contact-sheet.jpg: every option at full size, phone size and sidebar size.",
          "Pick the one you can still read at sidebar size. To change words or picture, set \"thumbnail\" in "
          "projects/<project>/project.json and run this again.", ""]
    for name, pic, title in notes:
        md.append(f"- **{name}**: \"{' / '.join(title['lines'])}\" ({title['from']}); picture: {pic['kind']} "
                  f"`{pic['src']}` at {pic.get('at', 0):.0f} s, sharpness {pic.get('sharp', 0):.0f}"
                  + (f", clip by {pic['credit']}" if pic.get("credit") else ""))
    (out_dir / "thumbnails.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"Contact sheet: {(out_dir / 'contact-sheet.jpg').relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
