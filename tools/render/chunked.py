"""Chunked render for a low-memory laptop (8 GB): the video in 30-second pieces, then joined.

  tools/.venv/Scripts/python -I tools/render/chunked.py --props out/<p>/plan/props.json --out out/<p>/render/<name>.mp4
      [--chunk 900] [--lufs -14] [--parallel 1]

On the laptop everything runs one job at a time (the defaults). On a big cloud machine (colab/render_on_colab.ipynb)
--parallel renders several pieces and archive moves at once, and RENDER_CONCURRENCY gives each job more browser tabs.

Every browser job runs in its own process (tools/render/render.mjs) with one tab (concurrency 1) and a fresh
browser that is closed when the job ends, so memory is given back between jobs. A job that fails is retried up to
3 times, each time in a new process with a new browser, before the render gives up. Browser start and frame
timeouts are 120 s.

1. Bundles the video code once for this run (cache/render-bundle).
2. Shrinks any image or photo that is more than 2x the size it is shown at (copies in public/media/<p>/slim/;
   the props are not changed, a render copy is: out/<p>/plan/props.render.json).
3. Pre-renders every archive photo's 2.5D move once to its own clip (public/media/<p>/moves/, kept between runs):
   the main render then plays the clip instead of computing depth layers, grade, blur and shadows every frame.
   Beats that lie wholly inside already-rendered pieces are skipped.
4. Renders the picture in pieces of --chunk frames (no sound). A piece already on disk with the right frame count
   is kept (seg_<start>_<end>.mp4; the older 1-minute chunk_000.mp4 is taken over as frames 0-1799), so a render
   stopped by a crash or shutdown resumes where it stopped.
5. Renders the soundtrack once (voice + sound effects), normalises it to YouTube's loudness (-14 LUFS, -1 dBTP),
   joins the pieces without re-encoding, muxes the sound and measures the result.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
NODE = "node"
RENDER = str(ROOT / "tools" / "render" / "render.mjs")
RETRIES = 3
PARALLEL = 1  # set from --parallel
W, H = 1920, 1080
CLIP_VERSION = "archive-move-v1"


def run_all(tasks: list) -> None:
    """Runs the jobs one after another (laptop) or PARALLEL at a time (cloud). The first failure stops the render."""
    if PARALLEL == 1:
        for t in tasks:
            t()
        return
    with ThreadPoolExecutor(max_workers=PARALLEL) as ex:
        for f in [ex.submit(t) for t in tasks]:
            f.result()


def log(msg: str) -> None:
    print(msg, flush=True)


def frames_of(path: Path) -> int:
    if not path.exists():
        return -1
    r = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries", "stream=nb_read_packets",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    m = re.search(r"\d+", r.stdout)  # some ffprobe versions print "90," instead of "90"
    return int(m.group(0)) if m else -1


def loudness(path: Path) -> dict:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    return json.loads(m.group(0)) if m else {}


def job(label: str, args: list[str], ok) -> None:
    """Runs one render.mjs job in its own process; a failure is retried up to RETRIES times, each with a fresh browser."""
    for attempt in range(1 + RETRIES):
        if attempt:
            log(f"  {label}: attempt {attempt + 1} of {1 + RETRIES} (fresh browser) ...")
        r = subprocess.run([NODE, RENDER] + args, cwd=ROOT)
        if r.returncode == 0 and ok():
            return
        log(f"  {label}: failed (exit {r.returncode}){'; retrying in 20 s' if attempt < RETRIES else ''}")
        # a browser left behind by a crashed job would hold memory: close it before the next try (laptop only: with
        # several jobs at once it would also close the healthy ones)
        if os.name == "nt" and PARALLEL == 1:
            subprocess.run(["taskkill", "/F", "/IM", "chrome-headless-shell.exe"], capture_output=True)
        time.sleep(20)
    raise SystemExit(f"{label}: failed {1 + RETRIES} times; the render stops here (finished pieces are kept)")


# ------------------------------------------------------------------ 2. images at most 2x their size on screen
def slim_images(props: dict, project: str) -> int:
    """Every still is shown at most full-frame (cover 1920x1080) and pushed in to about 1.3x, so it never needs more
    than 2x that. Larger files get a resized copy; the render props point at the copy."""
    pub = ROOT / "public"
    out_rel = f"media/{project}/slim"
    n = 0

    def limit(w: int, h: int) -> float:
        return 2 * max(W / w, H / h) * 1.3  # largest useful scale factor of the source

    def shrink(src: str, w: int, h: int) -> tuple[str, int, int] | None:
        f = limit(w, h)
        if f >= 1.0:
            return None
        dst = pub / out_rel / Path(src).name
        nw, nh = max(1, round(w * f)), max(1, round(h * f))
        if not dst.exists() or dst.stat().st_mtime < (pub / src).stat().st_mtime:
            dst.parent.mkdir(parents=True, exist_ok=True)
            im = Image.open(pub / src)
            im.resize((nw, nh), Image.LANCZOS).save(dst, quality=93) if dst.suffix.lower() != ".png" else im.resize((nw, nh), Image.LANCZOS).save(dst)
        return f"{out_rel}/{dst.name}", nw, nh

    def walk(v):
        nonlocal n
        if isinstance(v, dict):
            if isinstance(v.get("src"), str) and v.get("width") and v.get("height") and v["src"].lower().endswith((".jpg", ".jpeg", ".png")):
                got = shrink(v["src"], v["width"], v["height"])
                if got:
                    w0, h0 = v["width"], v["height"]
                    v["src"], v["width"], v["height"] = got
                    n += 1
                    log(f"  shrank {Path(got[0]).name}: {w0}x{h0} -> {got[1]}x{got[2]}")
            if isinstance(v.get("layers"), dict) and isinstance(v.get("image"), dict):
                # depth layers are the same size as the original image
                pass
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)

    for b in props["beats"]:
        vis = b["visual"]
        if vis.get("component") == "archive_photo" and vis.get("layers"):
            im = vis["image"]
            f = limit(im["width"], im["height"])
            if f < 1.0:
                for k, src in list(vis["layers"].items()):
                    got = shrink(src, im["width"], im["height"])
                    if got:
                        vis["layers"][k] = got[0]
        walk(vis)
    return n


# ------------------------------------------------------------------ 3. archive moves rendered once
def prerender_moves(props: dict, project: str, bundle: str, done_until: int, until: int | None = None) -> None:
    pub = ROOT / "public"
    rel = f"media/{project}/moves"
    (pub / rel).mkdir(parents=True, exist_ok=True)
    todo, start = [], 0
    for b in props["beats"]:
        d = b["durationInFrames"]
        if b["visual"].get("component") == "archive_photo" and start + d > done_until and (until is None or start < until):
            todo.append(b)
        start += d
    log(f"archive moves: {len(todo)} to pre-render (once; kept for later runs)")
    tasks, done = [], []
    for i, b in enumerate(todo, 1):
        vis = {k: v for k, v in b["visual"].items() if k != "prerendered"}
        clip_props = {"visual": vis, "durationInFrames": b["durationInFrames"]}
        key = hashlib.sha1((CLIP_VERSION + json.dumps(clip_props, sort_keys=True)).encode()).hexdigest()[:16]
        out = pub / rel / f"{key}.mp4"
        done.append((b, out))
        if frames_of(out) != b["durationInFrames"]:
            pf = ROOT / "cache" / "tmp" / f"clip_{key}.json"
            pf.parent.mkdir(parents=True, exist_ok=True)
            pf.write_text(json.dumps(clip_props), encoding="utf-8")

            def task(b=b, out=out, pf=pf, i=i, vis=vis):
                part = out.with_suffix(".part.mp4")
                log(f"  move {i}/{len(todo)}: {b['id']} ({vis.get('archiveId')}, {b['durationInFrames']} frames)")
                job(f"move {b['id']}", ["clip", bundle, str(pf), str(part)], lambda: frames_of(part) == b["durationInFrames"])
                part.replace(out)
            tasks.append(task)
    run_all(tasks)
    for b, out in done:
        # the bundle serves a copy of public/ made when it was built: newer clips are copied into it
        served = Path(bundle) / "public" / rel / out.name
        if not served.exists() or served.stat().st_size != out.stat().st_size:
            served.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(out, served)
        b["visual"]["prerendered"] = f"{rel}/{out.name}"


# ------------------------------------------------------------------ main
def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--props", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--chunk", type=int, default=900, help="frames per piece (900 = 30 s)")
    ap.add_argument("--lufs", type=float, default=-14.0)
    ap.add_argument("--until", type=int, default=None, help="preview: render only frames before this one")
    ap.add_argument("--preview-out", default=None, help="preview: where the short video goes (pieces stay with --out for the full render)")
    ap.add_argument("--parallel", type=int, default=1, help="pieces rendered at once (1 on the laptop; more on a cloud machine)")
    a = ap.parse_args()
    global PARALLEL
    PARALLEL = max(1, a.parallel)
    props_path = ROOT / a.props
    props = json.loads(props_path.read_text(encoding="utf-8"))
    project = props_path.parent.parent.name
    total = sum(b["durationInFrames"] for b in props["beats"])
    out = ROOT / a.out
    work = out.parent / (out.stem + "_chunks")
    work.mkdir(parents=True, exist_ok=True)
    # pieces belong to one plan: if the plan changed since they were rendered, they are thrown away
    pstamp = work / "props.sha1"
    pkey = hashlib.sha1(props_path.read_bytes()).hexdigest()
    if pstamp.exists() and pstamp.read_text() != pkey:
        old = list(work.glob("seg_*.mp4")) + list(work.glob("chunk_*.mp4"))
        for f in old:
            f.unlink()
        log(f"the plan changed since the last render: {len(old)} old piece(s) removed")
    pstamp.write_text(pkey)
    full_total = total
    if a.until:
        total = min(total, a.until)
        out = ROOT / (a.preview_out or (a.out.replace(".mp4", "_preview.mp4")))
        log(f"preview: frames 0-{total - 1} ({total / 30:.0f} s) only")

    # pieces already on disk (the old 1-minute chunk 1 is taken over as frames 0-1799)
    legacy = work / "chunk_000.mp4"
    if legacy.exists() and frames_of(legacy) == min(1800, total):
        legacy.replace(work / f"seg_{0:06d}_{min(1800, total) - 1:06d}.mp4")
        log("kept the finished first minute (frames 0-1799)")
    done_until = 0
    while True:
        segs = [s for s in work.glob(f"seg_{done_until:06d}_*.mp4")]
        good = [s for s in segs if frames_of(s) == int(s.stem.split("_")[2]) - done_until + 1]
        if not good:
            break
        done_until = int(good[0].stem.split("_")[2]) + 1

    log("1. bundling the video code (once for this run)")
    bundle = str(ROOT / "cache" / "render-bundle")
    job("bundle", ["bundle", bundle], lambda: (Path(bundle) / "index.html").exists())

    log("2. images: shrinking any still larger than 2x its size on screen")
    n = slim_images(props, project)
    log(f"  {n} image(s) shrunk" if n else "  none needed: every still is already within 2x of its size on screen")

    log("3. archive photo moves")
    prerender_moves(props, project, bundle, done_until, total if a.until else None)
    render_props = props_path.with_name("props.render.json")
    render_props.write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")

    log(f"4. picture: {total} frames in pieces of {a.chunk} (30 s), a fresh browser for each piece")
    if a.until and total % a.chunk:
        raise SystemExit("--until must be a whole number of pieces")
    pieces, cursor, tasks = [], 0, []
    while cursor < total:
        found = [s for s in work.glob(f"seg_{cursor:06d}_*.mp4") if frames_of(s) == int(s.stem.split("_")[2]) - cursor + 1]
        if found:
            pieces.append(found[0])
            end = int(found[0].stem.split("_")[2])
            log(f"  frames {cursor}-{end}: already rendered")
            cursor = end + 1
            continue
        end = min(total, cursor + a.chunk) - 1
        f = work / f"seg_{cursor:06d}_{end:06d}.mp4"

        def task(cursor=cursor, end=end, f=f):
            part = work / f"seg_{cursor:06d}_{end:06d}.part.mp4"
            log(f"  frames {cursor}-{end} ({cursor / 30:.0f}-{(end + 1) / 30:.0f} s of {total / 30:.0f} s)")
            want = end - cursor + 1
            job(f"piece {cursor}-{end}", ["chunk", bundle, str(render_props), str(part), str(cursor), str(end)], lambda: frames_of(part) == want)
            part.replace(f)
            log(f"  frames {cursor}-{end}: done")
        tasks.append(task)
        pieces.append(f)
        cursor = end + 1
    if PARALLEL > 1 and tasks:
        log(f"  {len(tasks)} piece(s) to render, {PARALLEL} at a time")
    run_all(tasks)

    log("5. soundtrack (voice + sound effects), loudness, joining")
    wav = work / ("soundtrack.wav" if not a.until else f"soundtrack_0_{total}.wav")
    stamp = wav.with_suffix(".props.sha1")
    sound_key = hashlib.sha1(props_path.read_bytes()).hexdigest()  # the plan as written: same plan, same sound
    if wav.exists() and stamp.exists() and stamp.read_text() == sound_key:
        log("  soundtrack already rendered for these props: kept")
    else:
        job("soundtrack", ["audio", bundle, str(render_props), str(wav)] + (["0", str(total - 1)] if a.until else []),
            lambda: wav.exists() and wav.stat().st_size > 1000)
        stamp.write_text(sound_key)
    m = loudness(wav)
    target = f"I={a.lufs}:TP=-1.0:LRA=11"
    af = (f"loudnorm={target}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
          f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    norm = work / ("soundtrack_norm.wav" if not a.until else "preview_norm.wav")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(wav), "-af", af, "-ar", "48000", str(norm)], check=True)
    lst = work / "chunks.txt"
    lst.write_text("".join(f"file '{c.as_posix()}'\n" for c in pieces), encoding="utf-8")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(norm),
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-shortest", "-movflags", "+faststart", str(out)],
                   check=True)
    got = frames_of(out)
    lo = loudness(out)
    info = {"file": str(out.relative_to(ROOT)), "frames": got, "expectedFrames": total, "loudnessLufs": lo.get("input_i"), "truePeakDb": lo.get("input_tp")}
    out.with_suffix(".render.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    log(f"done: {out} ({got} frames of {total}, loudness {lo.get('input_i')} LUFS, peak {lo.get('input_tp')} dBTP)")
    return 0 if got == total else 1


if __name__ == "__main__":
    sys.exit(main())
