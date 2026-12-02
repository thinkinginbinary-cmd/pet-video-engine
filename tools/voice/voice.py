"""Voiceover from the script with the pack's locked text-to-speech voice.

  tools/.venv/Scripts/python -I tools/voice/voice.py --project extinct-breeds
  tools/.venv/Scripts/python -I tools/voice/voice.py --project extinct-breeds --sample 0:1 --expressivity 0,1,2

Script text (cues removed, emphasis marks removed) -> one request per line, chapter by chapter -> cached
by (voice, settings, text), so editing one line regenerates only that line -> each line's own leading and
trailing silence trimmed -> joined with real silence ([PAUSE], paragraph and chapter gaps from the pack's
voice.json) -> loudness-normalized (two-pass ffmpeg loudnorm) -> out/<project>/voice/voiceover.wav plus
lines.json (each line's text, cues, start and end in the joined file). Word timings come after (align step).

A "line" is a paragraph, or the part of it between two [PAUSE] marks. Keys come from .env and are never
printed or logged.

  tools/.venv/Scripts/python -I tools/voice/voice.py --project <p> --reuse-only

--reuse-only rebuilds the voiceover after lines or whole sentences were deleted from the script, without new
voice: every line comes from the cache, and a line that lost sentences is cut out of its old take at the old
word timings (voiceover.words.json), each cut in the middle of the pause between sentences. Nothing is sent to
Deepgram; if any line would need new voice (new or reworded text), it stops and changes nothing.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "script"))
import parse  # noqa: E402

CACHE = ROOT / "cache" / "voice"
KEY_NAMES = {"deepgram": "DEEPGRAM_API_KEY"}


def env_key(name: str) -> str:
    v = os.environ.get(name)
    if v:
        return v.strip()
    envf = ROOT / ".env"
    if envf.exists():
        for line in envf.read_text(encoding="utf-8").splitlines():
            if line.startswith(name + "="):
                return line.split("=", 1)[1].strip()
    raise SystemExit(f"{name} is missing from .env")


def project_cfg(project: str) -> tuple[Path, dict]:
    pdir = ROOT / "projects" / project
    cfg = json.loads((pdir / "project.json").read_text(encoding="utf-8"))
    return pdir, cfg


def voice_cfg(pack: str) -> dict:
    return json.loads((ROOT / "src" / "packs" / pack / "voice.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- lines


def script_lines(doc: dict) -> list[dict]:
    """Every spoken line in order, with the gap that comes before it and the cues that sit inside it."""
    lines: list[dict] = []
    for ci, ch in enumerate(doc["chapters"]):
        for pi, par in enumerate(ch["paragraphs"]):
            started = bool(lines) and lines[-1]["chapter"] == ci
            gap = "paragraph" if started else ("chapter" if lines else "start")
            text, cues = "", []

            def close(next_gap: str):
                nonlocal text, cues, gap
                t = parse.spoken(text)
                if t:
                    lines.append({"chapter": ci, "chapterTitle": ch["title"], "paragraph": pi, "gapBefore": gap,
                                  "text": t, "script": re.sub(r"\s+", " ", text).strip(), "cues": cues,
                                  "speaker": par.get("speaker")})
                    gap = next_gap
                else:
                    if cues and lines:
                        lines[-1]["cuesAfter"] = lines[-1].get("cuesAfter", []) + cues
                    if next_gap == "pause":
                        gap = "pause"
                text, cues = "", []

            for it in par["items"]:
                if it["kind"] == "text":
                    text += it["text"]
                elif it["kind"] == "cue":
                    words_before = len(parse.spoken(text).split())
                    cues.append({"name": it["name"], "args": it["args"], "atWord": words_before})
                else:  # pause
                    close("pause")
            close("paragraph")
    return lines


# ---------------------------------------------------------------- synthesis


def _params(vc: dict, overrides: dict) -> dict:
    p = {k: v for k, v in {**vc.get("params", {}), **overrides}.items() if v is not None}
    return {"model": vc["model"], **p, **vc["audio"]}


def cache_path(vc: dict, params: dict, text: str) -> Path:
    key = json.dumps({"provider": vc["provider"], "endpoint": vc["endpoint"], "params": params, "text": text}, sort_keys=True)
    return CACHE / f"{hashlib.sha1(key.encode('utf-8')).hexdigest()}.wav"


def synth(vc: dict, params: dict, text: str, key: str) -> tuple[Path, bool]:
    """(cached wav, was it generated now)."""
    out = cache_path(vc, params, text)
    if out.exists() and out.stat().st_size > 1000:
        return out, False
    url = vc["endpoint"] + "?" + urllib.parse.urlencode(params)
    body = json.dumps({"text": text}).encode("utf-8")
    for attempt in range(6):
        req = urllib.request.Request(url, data=body, headers={"Authorization": "Token " + key, "Content-Type": "application/json"})
        try:
            data = urllib.request.urlopen(req, timeout=120).read()
            break
        except urllib.error.HTTPError as e:
            msg = e.read()[:300].decode("utf-8", "replace")
            if e.code in (429, 500, 502, 503, 504) and attempt < 5:
                time.sleep(2 ** attempt * 2)
                continue
            raise SystemExit(f"Deepgram refused a line (HTTP {e.code}): {msg}")
        except (urllib.error.URLError, TimeoutError):
            if attempt < 5:
                time.sleep(2 ** attempt * 2)
                continue
            raise
    if data[:4] != b"RIFF":
        raise SystemExit("Deepgram did not return a WAV file")
    CACHE.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".part")
    tmp.write_bytes(data)
    tmp.replace(out)
    return out, True


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as w:
        sr, ch, sw = w.getframerate(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(w.getnframes())
    if sw != 2:
        raise SystemExit(f"unexpected sample width {sw} in {path.name}")
    a = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    return a, sr


def trim(a: np.ndarray, sr: int, db: float, keep: float = 0.03) -> np.ndarray:
    """Cut the line's own leading/trailing silence (gaps are then set exactly by the config)."""
    win = max(1, int(0.01 * sr))
    n = len(a) // win
    if n == 0:
        return a
    rms = np.sqrt((a[: n * win].reshape(n, win) ** 2).mean(axis=1) + 1e-12)
    loud = np.where(20 * np.log10(rms) > db)[0]
    if len(loud) == 0:
        return a
    s = max(0, loud[0] * win - int(keep * sr))
    e = min(len(a), (loud[-1] + 1) * win + int(keep * sr))
    return a[s:e]


def write_wav(path: Path, a: np.ndarray, sr: int):
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(a, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def loudnorm(src: Path, dst: Path, L: dict, sr: int):
    """Two-pass EBU R128 normalization (the first pass measures, the second applies linearly)."""
    target = f"I={L['integratedLufs']}:TP={L['truePeakDb']}:LRA={L['lra']}"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(src), "-af", f"loudnorm={target}:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    if not m:
        raise SystemExit("loudness measurement failed")
    s = json.loads(m.group(0))
    af = (f"loudnorm={target}:measured_I={s['input_i']}:measured_TP={s['input_tp']}:measured_LRA={s['input_lra']}"
          f":measured_thresh={s['input_thresh']}:offset={s['target_offset']}:linear=true:print_format=json")
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-y", "-i", str(src), "-af", af, "-ar", str(sr), "-ac", "1", "-c:a", "pcm_s16le", str(dst)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("loudness normalization failed:\n" + r.stderr[-800:])
    m = re.search(r"\{[^{}]*\"output_i\"[^{}]*\}", r.stderr, re.S)
    return json.loads(m.group(0)) if m else {}


SENT = re.compile(r"(?<=[.?!])\s+")


def cut_take(text: str, params: dict, vc: dict, old: dict, sr: int) -> tuple[np.ndarray, str] | None:
    """A line whose text is an old line with whole sentences deleted: its old take with those sentences cut out.

    old = {"lines": old lines.json lines, "words": old words.json lines}. Cuts fall in the middle of the pause
    between the last kept word and the first removed one (and back), so the kept speech is untouched."""
    want = SENT.split(text.strip())
    for ol, ow in zip(old["lines"], old["words"]):
        sents = SENT.split(ol["text"].strip())
        if len(sents) <= len(want):
            continue
        keep, j = [], 0
        for i, snt in enumerate(sents):
            if j < len(want) and snt == want[j]:
                keep.append(i)
                j += 1
        if j != len(want):
            continue
        wav = cache_path(vc, params, ol["text"])
        if not wav.exists():
            continue
        a, wsr = read_wav(wav)
        a = trim(a, sr, vc["trimSilenceDb"])  # the same samples the old voiceover used for this line
        words = ow["words"]
        bounds, w0 = [], 0  # (first word, last word) per sentence
        for snt in sents:
            n = len(snt.split())
            bounds.append((w0, w0 + n - 1))
            w0 += n
        if w0 != len(words):
            continue
        rel = lambda t: int(round((t - ol["start"]) * sr))
        cut = lambda end_w, start_w: (rel(words[end_w]["end"]) + rel(words[start_w]["start"])) // 2  # mid-pause
        pieces = []
        for run_start, run in _runs(keep):
            first, last = bounds[run_start][0], bounds[run][1]
            s0 = 0 if first == 0 else cut(first - 1, first)
            s1 = len(a) if last == len(words) - 1 else cut(last, last + 1)
            pieces.append(a[max(0, s0):min(len(a), s1)])
        out = trim(np.concatenate(pieces), sr, vc["trimSilenceDb"])
        dropped = [sents[i] for i in range(len(sents)) if i not in keep]
        return out, f"cut from old line {ol['index'] + 1}, removed: {' '.join(dropped)[:120]}"
    return None


def _runs(idx: list[int]):
    """Consecutive runs in a sorted index list, as (first, last)."""
    out = []
    for i in idx:
        if out and out[-1][1] == i - 1:
            out[-1] = (out[-1][0], i)
        else:
            out.append((i, i))
    return out


def build(lines: list[dict], vc: dict, overrides: dict, out_dir: Path, name: str, log=print, old: dict | None = None) -> dict:
    """old: reuse only (see --reuse-only); no request is ever sent."""
    key = None if old is not None else env_key(KEY_NAMES[vc["provider"]])
    params = _params(vc, overrides)
    sr = vc["audio"]["sample_rate"]
    gaps = {"start": 0.3, "pause": vc["pauseSeconds"], "paragraph": vc["paragraphGapSeconds"], "chapter": vc["chapterGapSeconds"]}
    parts: list[np.ndarray] = []
    t = 0.0
    made = reused = 0
    timeline = []
    if old is not None:
        missing = [ln["text"][:80] for ln in lines
                   if not cache_path(vc, params, ln["text"]).exists() and cut_take(ln["text"], params, vc, old, sr) is None]
        if missing:
            raise SystemExit("--reuse-only: these lines would need new voice, nothing was changed:\n  " + "\n  ".join(missing))
    for i, ln in enumerate(lines):
        how = None
        if old is not None and not cache_path(vc, params, ln["text"]).exists():
            a, how = cut_take(ln["text"], params, vc, old, sr)
            wav, new = cache_path(vc, params, "(cut)"), False
            log(f"  line {i + 1}/{len(lines)} {how}")
        else:
            wav, new = synth(vc, params, ln["text"], key)
            a, wsr = read_wav(wav)
            if wsr != sr:
                raise SystemExit(f"Deepgram returned {wsr} Hz, expected {sr}")
            a = trim(a, sr, vc["trimSilenceDb"])
        made += new
        reused += not new
        g = gaps[ln["gapBefore"]]
        parts.append(np.zeros(int(round(g * sr)), dtype=np.float32))
        t += g
        start = t
        parts.append(a)
        t += len(a) / sr
        timeline.append({**ln, "index": i, "start": round(start, 3), "end": round(t, 3), "cacheFile": wav.name if not how else None,
                         **({"cutFromOldTake": how} if how else {})})
        if new:
            log(f"  line {i + 1}/{len(lines)} generated ({len(a) / sr:.1f} s): {ln['text'][:60]}")
    parts.append(np.zeros(int(0.5 * sr), dtype=np.float32))
    joined = np.concatenate(parts)
    raw = out_dir / f"{name}.raw.wav"
    write_wav(raw, joined, sr)
    final = out_dir / f"{name}.wav"
    stats = loudnorm(raw, final, vc["loudness"], sr)
    raw.unlink(missing_ok=True)
    dur = len(joined) / sr
    chapters = []
    for ln in timeline:
        if not chapters or chapters[-1]["index"] != ln["chapter"]:
            chapters.append({"index": ln["chapter"], "title": ln["chapterTitle"], "start": ln["start"], "end": ln["end"]})
        chapters[-1]["end"] = ln["end"]
    meta = {"file": final.name, "durationSeconds": round(dur, 3), "voice": {"provider": vc["provider"], "endpoint": vc["endpoint"], **params},
            "loudness": {"integratedLufs": stats.get("output_i"), "truePeakDb": stats.get("output_tp")},
            "linesGenerated": made, "linesFromCache": reused, "chapters": chapters, "lines": timeline}
    (out_dir / f"{name}.lines.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return meta


def fmt(sec: float) -> str:
    sec = round(sec, 1)  # 299.97 s is 5:00.0, not 4:60.0
    return f"{int(sec // 60)}:{sec % 60:04.1f}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--sample", help="chapter:paragraphs, e.g. 0:1 = the first paragraph of the first chapter")
    ap.add_argument("--expressivity", help="sample only: comma-separated values to compare")
    ap.add_argument("--reuse-only", action="store_true", help="no new voice: cached lines, and old takes with deleted sentences cut out")
    a = ap.parse_args()
    pdir, pc = project_cfg(a.project)
    vc = voice_cfg(pc["pack"])
    _, doc = parse.load(pdir / pc["script"])
    lines = script_lines(doc)
    out = ROOT / "out" / a.project / "voice"
    if a.sample:
        ch, n = (int(x) for x in a.sample.split(":"))
        pick = [ln for ln in lines if ln["chapter"] == ch and ln["paragraph"] < n]
        pick[0] = {**pick[0], "gapBefore": "start"}
        outs = []
        for e in (a.expressivity or "").split(",") if a.expressivity else [None]:
            ov = {} if e is None else {"expressivity": int(float(e)) if float(e).is_integer() else float(e)}  # same cache key as voice.json
            nm = "sample" + ("" if e is None else f"_expressivity_{e}")
            m = build(pick, vc, ov, out / "samples", nm)
            outs.append(out / "samples" / m["file"])
            print(f"{nm}: {fmt(m['durationSeconds'])}")
        for o in outs:
            print(o)
        return 0
    if pc.get("voiceLocked"):
        raise SystemExit(f"The voiceover is locked (approved {pc['voiceLocked']['approved']}). Remove 'voiceLocked' from project.json to rebuild it.")
    if vc.get("params", {}).get("expressivity", 0) is None:
        raise SystemExit("Pick the expressivity first (voice.json params.expressivity is null).")
    print(f"Voiceover: {len(lines)} lines in {len(doc['chapters'])} chapters, voice {vc['model']}")
    old = None
    if a.reuse_only:
        lj, wj = out / "voiceover.lines.json", out / "voiceover.words.json"
        if not (lj.exists() and wj.exists()):
            raise SystemExit("--reuse-only needs the old voiceover.lines.json and voiceover.words.json")
        ol = json.loads(lj.read_text(encoding="utf-8"))["lines"]
        ow = json.loads(wj.read_text(encoding="utf-8"))["lines"]
        if [x["text"] for x in ol] != [x["text"] for x in ow]:
            raise SystemExit("--reuse-only: the old word timings don't belong to the old voiceover")
        old = {"lines": ol, "words": ow}
    m = build(lines, vc, {}, out, "voiceover", old=old)
    print(f"done: {fmt(m['durationSeconds'])} ({m['linesGenerated']} lines generated, {m['linesFromCache']} from cache), "
          f"loudness {m['loudness']['integratedLufs']} LUFS")
    for c in m["chapters"]:
        print(f"  {fmt(c['start'])}  {c['title']}  ({fmt(c['end'] - c['start'])})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
