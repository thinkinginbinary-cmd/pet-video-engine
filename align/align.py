"""Word timings for a voiceover with WhisperX (align/.venv).

  align\\.venv\\Scripts\\python -I align\\align.py out\\<project>\\voice\\voiceover.wav

Reads <name>.lines.json next to the audio (written by tools/voice/voice.py: every line's exact script text and
where it sits in the file) and:
  1. forced-aligns each line's own words with WhisperX's wav2vec2 aligner, so every word keeps the script's
     spelling and gets a start and end time (words the aligner can't place, such as numbers, are spread
     evenly between their neighbours and marked "interpolated");
  2. transcribes the whole file with Whisper (small.en) as an independent check: each line's transcript is
     compared with the script, and lines that differ are listed, so a misread line is caught before render.
Writes <name>.words.json. Models download to TORCH_HOME / HF_HOME (on D:, CLAUDE.md).
"""
from __future__ import annotations

import json
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path


SR = 16000


def norm_words(text: str) -> list[str]:
    t = text.lower().replace("’", "'")
    t = re.sub(r"(\d),(\d)", r"\1\2", t)
    return re.findall(r"[a-z0-9']+(?:\.[0-9]+)?", t)


NUM = {"0": "zero", "1": "one", "2": "two", "3": "three", "4": "four", "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine"}


def similar(a: str, b: str) -> float:
    wa, wb = norm_words(a), norm_words(b)
    return SequenceMatcher(None, wa, wb).ratio() if wa and wb else 0.0


def main() -> int:
    wav = Path(sys.argv[1]).resolve()
    if "--check-only" in sys.argv:
        return check_only(wav)
    import whisperx
    meta_path = wav.with_name(wav.stem + ".lines.json")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    audio = whisperx.load_audio(str(wav))
    dur = len(audio) / SR

    # 1. forced alignment of the script's own words, line by line
    print("stage 1: forced alignment of the script words", flush=True)
    model_a, md = whisperx.load_align_model(language_code="en", device="cpu")
    out_lines = []
    for ln in meta["lines"]:
        # One line at a time: whisperx splits a segment into sentences, so its output is matched back by the
        # flat word list of this line only (never paired with a neighbouring line's words).
        seg = {"start": max(0.0, ln["start"] - 0.05), "end": min(dur, ln["end"] + 0.05), "text": ln["text"]}
        res = whisperx.align([seg], model_a, md, audio, "cpu", return_char_alignments=False)
        flat = [w for sg in res["segments"] for w in sg.get("words", [])]
        words = [{"word": w["word"], "start": w.get("start"), "end": w.get("end"), "score": w.get("score")} for w in flat]
        # spread unplaced words between their placed neighbours
        for i, w in enumerate(words):
            if w["start"] is None:
                prev_end = next((words[j]["end"] for j in range(i - 1, -1, -1) if words[j]["end"] is not None), ln["start"])
                k = i
                while k < len(words) and words[k]["start"] is None:
                    k += 1
                next_start = words[k]["start"] if k < len(words) else ln["end"]
                n = k - i
                step = max(0.0, next_start - prev_end) / n
                for j in range(n):
                    words[i + j].update(start=round(prev_end + j * step, 3), end=round(prev_end + (j + 1) * step, 3), interpolated=True)
        if len(words) != len(ln["text"].split()):
            print(f"WARNING line {ln['index']}: {len(words)} aligned words for {len(ln['text'].split())} script words")
        out_lines.append({"index": ln["index"], "chapter": ln["chapter"], "start": ln["start"], "end": ln["end"], "text": ln["text"], "words": words})
    del model_a
    out_path = wav.with_name(wav.stem + ".words.json")
    # saved now, so word timings survive even if the transcript check below fails
    out_path.write_text(json.dumps({"audio": wav.name, "durationSeconds": round(dur, 3), "aligner": "whisperx wav2vec2 (forced, script words)",
                                    "lines": out_lines, "transcriptCheck": None, "linesThatDiffer": []}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"stage 1 done: {sum(len(l['words']) for l in out_lines)} words timed, saved {out_path.name}", flush=True)
    if "--no-check" in sys.argv:
        return 0
    print("stage 2: Whisper small.en transcript check (separate process)", flush=True)
    # faster-whisper crashes when torch is loaded in the same process on this PC, so it runs on its own.
    import subprocess
    return subprocess.run([sys.executable, "-I", __file__, str(wav), "--check-only"]).returncode


def check_only(wav: Path) -> int:
    """Stage 2 alone: Whisper small.en (faster-whisper, no torch) hears the file; each line is compared with the script."""
    import wave
    import numpy as np
    from faster_whisper import WhisperModel
    with wave.open(str(wav), "rb") as w:
        sr, ch = w.getframerate(), w.getnchannels()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    if sr != SR:
        x = np.interp(np.arange(0, len(x) * SR / sr) * sr / SR, np.arange(len(x)), x).astype(np.float32)
    out_path = wav.with_name(wav.stem + ".words.json")
    data = json.loads(out_path.read_text(encoding="utf-8"))
    out_lines = data["lines"]
    model = WhisperModel("small.en", device="cpu", compute_type="int8")
    segs, _ = model.transcribe(x, language="en", beam_size=1)
    heard = [(s.start, s.end, s.text) for s in segs]
    checks = []
    for ln in out_lines:
        said = " ".join(t for a, b, t in heard if b > ln["start"] + 0.1 and a < ln["end"] - 0.1)
        score = similar(ln["text"], said)
        checks.append({"index": ln["index"], "similarity": round(score, 3), "heard": said.strip()})
    bad = [c for c in checks if c["similarity"] < 0.85]
    data.update(transcriber="whisper small.en (faster-whisper)", transcriptCheck=checks, linesThatDiffer=[c["index"] for c in bad])
    out_path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    n_words = sum(len(l["words"]) for l in out_lines)
    n_interp = sum(1 for l in out_lines for w in l["words"] if w.get("interpolated"))
    print(f"aligned {n_words} words in {len(out_lines)} lines ({n_interp} placed between neighbours)")
    print(f"transcript check: {len(out_lines) - len(bad)}/{len(out_lines)} lines match the script")
    for c in bad:
        print(f"  line {c['index']} differs ({c['similarity']}): heard '{c['heard'][:120]}'")
    return 0


if __name__ == "__main__":
    sys.exit(main())
