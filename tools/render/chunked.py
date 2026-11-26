"""Chunked render for a low-memory laptop (8 GB): the video in 1-minute pieces, then joined.

  tools/.venv/Scripts/python -I tools/render/chunked.py --props out/<p>/plan/props.json --out out/<p>/render/<name>.mp4
      [--comp BreedDocVideo] [--chunk 1800] [--concurrency 2] [--lufs -14]

1. Renders the picture in chunks of --chunk frames (no sound), each to its own file. A chunk that already exists
   with the right frame count is kept, so a render stopped by a shutdown resumes where it stopped.
2. Renders the whole soundtrack once (voice + sound effects, audio only: cheap).
3. Normalises the soundtrack to YouTube's loudness (-14 LUFS integrated, -1 dBTP; two-pass loudnorm).
4. Joins the chunks without re-encoding and muxes the sound: <name>.mp4. Then measures the result.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NPX = "npx.cmd" if sys.platform == "win32" else "npx"


def run(cmd: list[str]) -> None:
    print("  $ " + " ".join(cmd[:6]) + (" ..." if len(cmd) > 6 else ""), flush=True)
    r = subprocess.run(cmd, cwd=ROOT)
    if r.returncode != 0:
        raise SystemExit(f"step failed ({r.returncode}): {' '.join(cmd[:8])}")


def frames_of(path: Path) -> int:
    r = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries", "stream=nb_read_packets",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    try:
        return int(r.stdout.strip())
    except ValueError:
        return -1


def loudness(path: Path) -> dict:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    return json.loads(m.group(0)) if m else {}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--props", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--comp", default="BreedDocVideo")
    ap.add_argument("--chunk", type=int, default=1800)
    ap.add_argument("--concurrency", type=int, default=2)
    ap.add_argument("--lufs", type=float, default=-14.0)
    a = ap.parse_args()
    props = json.loads((ROOT / a.props).read_text(encoding="utf-8"))
    total = sum(b["durationInFrames"] for b in props["beats"])
    out = ROOT / a.out
    work = out.parent / (out.stem + "_chunks")
    work.mkdir(parents=True, exist_ok=True)
    common = ["remotion", "render", "src/index.ts", a.comp, f"--props={a.props}", "--log=error"]

    chunks = []
    for i, start in enumerate(range(0, total, a.chunk)):
        end = min(total, start + a.chunk) - 1
        f = work / f"chunk_{i:03d}.mp4"
        chunks.append(f)
        want = end - start + 1
        if f.exists() and frames_of(f) == want:
            print(f"chunk {i + 1}: frames {start}-{end} already rendered", flush=True)
            continue
        print(f"chunk {i + 1} of {(total + a.chunk - 1) // a.chunk}: frames {start}-{end}", flush=True)
        tmp = work / f"chunk_{i:03d}.part.mp4"
        run([NPX] + common[:4] + [str(tmp.relative_to(ROOT))] + common[4:] +
            [f"--frames={start}-{end}", "--muted", "--codec=h264", "--crf=18", f"--concurrency={a.concurrency}"])
        got = frames_of(tmp)
        if got != want:
            raise SystemExit(f"chunk {i + 1} has {got} frames, expected {want}")
        tmp.replace(f)

    print("soundtrack (voice + sound effects)", flush=True)
    wav = work / "soundtrack.wav"
    run([NPX] + common[:4] + [str(wav.relative_to(ROOT))] + common[4:] + ["--codec=wav"])
    m = loudness(wav)
    target = f"I={a.lufs}:TP=-1.0:LRA=11"
    af = (f"loudnorm={target}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
          f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    norm = work / "soundtrack_norm.wav"
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(wav), "-af", af, "-ar", "48000", str(norm)])

    lst = work / "chunks.txt"
    lst.write_text("".join(f"file '{c.as_posix()}'\n" for c in chunks), encoding="utf-8")
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(norm),
         "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-shortest", "-movflags", "+faststart", str(out)])
    n = frames_of(out)
    lo = loudness(out)
    info = {"file": str(out.relative_to(ROOT)), "frames": n, "expectedFrames": total, "loudnessLufs": lo.get("input_i"), "truePeakDb": lo.get("input_tp")}
    out.with_suffix(".render.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    print(f"done: {out} ({n} frames of {total}, loudness {lo.get('input_i')} LUFS, peak {lo.get('input_tp')} dBTP)")
    return 0 if n == total else 1


if __name__ == "__main__":
    sys.exit(main())
