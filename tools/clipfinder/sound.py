"""SFX library (library/sfx/) with the pack's fixed names, and music import.

Where each sound comes from, best first:
  1. a file the owner put in assets-inbox/sfx/ (listed in sounds.txt with source and license)
  2. Freesound, CC0 only (only if FREESOUND_API_KEY is in .env)
  3. the engine's own synthesized sound (original, no third-party rights)
Every sound gets a record in library/sfx/sfx.json. Music comes only from the inbox.
"""
from __future__ import annotations

import shutil
import wave

import numpy as np

from . import web
from .config import ASSETS_INBOX, MUSIC_DIR, SFX_DIR, load_env, load_pack, read_json, write_json
from .records import today

SR = 48000


def _env(n, attack=0.002, decay=0.1):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(attack, 1e-4)) * np.exp(-t / decay)


def _sweep(f0, f1, dur, curve="exp"):
    n = int(dur * SR)
    f = np.geomspace(f0, f1, n) if curve == "exp" else np.linspace(f0, f1, n)
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def _lowpass(x, cutoff):
    """One-pole low-pass; cutoff can be an array (moving filter)."""
    cutoff = np.broadcast_to(cutoff, x.shape)
    a = np.exp(-2 * np.pi * cutoff / SR)
    y = np.zeros_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc = (1 - a[i]) * x[i] + a[i] * acc
        y[i] = acc
    return y


def synth(kind: str, rng=np.random.default_rng(7)) -> np.ndarray:
    if kind == "pop":
        s = _sweep(1400, 380, 0.07) * _env(int(0.07 * SR), 0.001, 0.018)
        click = rng.normal(0, 1, int(0.004 * SR)) * 0.4
        s[: len(click)] += click
    elif kind == "whoosh":
        n = int(0.5 * SR)
        noise = rng.normal(0, 1, n)
        cut = 300 + 3500 * np.sin(np.linspace(0, np.pi, n)) ** 2
        s = _lowpass(noise, cut) - _lowpass(noise, cut * 0.25)
        s *= np.sin(np.linspace(0, np.pi, n)) ** 1.5
    elif kind == "drop":
        s = _sweep(140, 32, 1.4) * _env(int(1.4 * SR), 0.005, 0.6)
        s = np.tanh(2.5 * s)
    elif kind == "scratch":
        n = int(0.42 * SR)
        t = np.arange(n) / SR
        rate = 1 + 0.9 * np.sin(2 * np.pi * 4.5 * t)  # platter back and forth
        phase = np.cumsum(220 * rate) / SR
        saw = 2 * (phase % 1) - 1
        noise = _lowpass(rng.normal(0, 1, n), 2500)
        s = (0.6 * saw + 0.8 * noise * rate) * np.sin(np.linspace(0, np.pi, n)) ** 0.5
    elif kind == "boom":
        n = int(1.8 * SR)
        body = _sweep(62, 38, 1.8) * _env(n, 0.003, 0.55)
        hit = _lowpass(rng.normal(0, 1, n), 900) * _env(n, 0.001, 0.04)
        s = np.tanh(3 * (body + 0.8 * hit))
    elif kind == "ding":
        n = int(1.4 * SR)
        t = np.arange(n) / SR
        s = sum(a * np.sin(2 * np.pi * 1320 * r * t) * np.exp(-t / d)
                for r, a, d in ((1, 1, 0.6), (2.76, 0.45, 0.25), (5.4, 0.25, 0.1)))
        s *= np.minimum(1, t / 0.002)
    elif kind == "boing":
        n = int(0.65 * SR)
        t = np.arange(n) / SR
        f = 180 + 260 * (t / t[-1]) + 90 * np.sin(2 * np.pi * 14 * t) * np.exp(-t / 0.25)
        s = np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(n, 0.004, 0.3)
    elif kind == "heartbeat":
        def thump(f, d):
            m = int(d * SR)
            return _sweep(f, f * 0.6, d) * _env(m, 0.004, d / 3)
        s = np.zeros(int(1.7 * SR))
        for start, f in ((0.0, 70), (0.22, 58), (0.85, 70), (1.07, 58)):
            th = thump(f, 0.18)
            i = int(start * SR)
            s[i:i + len(th)] += th
        s = np.tanh(1.8 * s)
    # ---- Field Archive moves (breed-doc): paper, pen, marker, type, and the power-mode hit.
    elif kind == "slide":
        # A sheet pushed across a table: broadband friction, bright at first and darkening as it slows.
        n = int(0.5 * SR)
        t = np.arange(n) / SR
        noise = rng.normal(0, 1, n)
        cut = 3800 * np.exp(-t / 0.22) + 700
        band = _lp3(noise, cut) - _lp3(noise, 300)
        grain = 1 + 0.35 * _lowpass(rng.normal(0, 1, n), 40) * 6  # uneven paper fibres
        s = band * grain * np.minimum(1, t / 0.012) * np.exp(-t / 0.16)
    elif kind == "pen":
        # Felt-tip / pen nib on paper: high, scratchy, with the stroke's own stutter, slowing at the end.
        n = int(0.55 * SR)
        t = np.arange(n) / SR
        noise = rng.normal(0, 1, n)
        hi = noise - _lp3(noise, 2200)
        hi = _lp3(hi, 6500)
        stutter = 0.55 + 0.45 * np.abs(np.sin(2 * np.pi * (28 - 14 * t / t[-1]) * t + rng.uniform(0, 3)))
        s = hi * stutter * np.minimum(1, t / 0.02) * np.minimum(1, (t[-1] - t) / 0.08)
    elif kind == "marker":
        # Highlighter squeak: a narrow, slightly pitched band that rises as the marker drags.
        n = int(0.42 * SR)
        t = np.arange(n) / SR
        noise = rng.normal(0, 1, n)
        band = _lp3(noise, 3000) - _lp3(noise, 1900)
        f = 1900 + 500 * t / t[-1]
        tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * (0.25 + 0.15 * np.sin(2 * np.pi * 9 * t))
        s = (band + tone) * np.minimum(1, t / 0.03) * np.minimum(1, (t[-1] - t) / 0.06)
    elif kind == "thud":
        # A figure locking into place: a soft, short low knock (felt, not a click).
        n = int(0.2 * SR)
        body = _sweep(125, 70, 0.2) * _env(n, 0.001, 0.045)
        tap = _lp3(rng.normal(0, 1, n), 700) * _env(n, 0.0005, 0.006)
        s = _lp3(np.tanh(1.4 * (body + 0.6 * tap)), 900)
    elif kind == "hit":
        # Power-mode bass hit: a tight sub punch with a short transient; shorter and tighter than "drop".
        n = int(0.9 * SR)
        body = _sweep(58, 38, 0.9) * _env(n, 0.002, 0.28)
        sub = _sweep(36, 30, 0.9) * _env(n, 0.004, 0.4) * 0.6
        snap = _lp3(rng.normal(0, 1, n), 1000) * _env(n, 0.0005, 0.012)
        s = _lp3(np.tanh(2.2 * (body + sub + 0.7 * snap)), 450)
    else:
        raise ValueError(kind)
    s = s / (np.max(np.abs(s)) + 1e-9) * 0.89  # about -1 dBFS peak
    return s.astype(np.float32)


def _lp3(x, cutoff):
    """Three one-pole low-passes in a row: a steeper cut (18 dB/octave) for the Field Archive sounds."""
    return _lowpass(_lowpass(_lowpass(x, cutoff), cutoff), cutoff)


def write_wav(path, x: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def _inbox_list(path) -> dict[str, list[str]]:
    out = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#"):
                parts = [p.strip() for p in line.split("|")]
                out[parts[0]] = parts[1:]
    return out


def build_sfx(pack_name: str, log=print) -> dict:
    pack = load_pack(pack_name)
    env = load_env()
    inbox = _inbox_list(ASSETS_INBOX / "sfx" / "sounds.txt")
    records = {}
    for name, cfg in pack["sfx"].items():
        if name.startswith("_"):
            continue
        rec = None
        # 1. owner's file
        f = next((p for p in (ASSETS_INBOX / "sfx").glob(f"{name}.*") if p.suffix.lower() in (".wav", ".mp3", ".ogg")), None)
        if f and name in inbox:
            url, creator, lic = (inbox[name] + ["", "", ""])[:3]
            dest = SFX_DIR / f"{name}{f.suffix.lower()}"
            shutil.copy2(f, dest)
            rec = {"file": dest.name, "source": "owner inbox", "url": url, "creator": creator, "license": lic}
        elif f:
            log(f"  {name}: file in inbox but no line in sounds.txt (source + license); not used")
        # 2. Freesound CC0
        if not rec and env.get("FREESOUND_API_KEY"):
            try:
                q = {"query": cfg["freesound"], "filter": 'license:"Creative Commons 0" duration:[0 TO 4]',
                     "fields": "id,name,username,url,license,previews,duration", "page_size": 5, "sort": "rating_desc"}
                data, _ = web.cached_call("freesound", q, lambda: web.get_json(
                    "https://freesound.org/apiv2/search/text/", params={**q, "token": env["FREESOUND_API_KEY"]}))
                hit = next(iter(data.get("results", [])), None)
                if hit and "creativecommons.org/publicdomain/zero" in hit["license"]:
                    dest = SFX_DIR / f"{name}.mp3"
                    web.download_file(hit["previews"]["preview-hq-mp3"], dest)
                    rec = {"file": dest.name, "source": "freesound", "url": hit["url"], "creator": hit["username"],
                           "license": "CC0 1.0", "title": hit["name"]}
            except Exception as e:
                log(f"  {name}: freesound failed ({e}), using built-in sound")
        # 3. built-in
        if not rec:
            dest = SFX_DIR / f"{name}.wav"
            write_wav(dest, synth(cfg["synth"]))
            rec = {"file": dest.name, "source": "built-in synth", "url": None, "creator": "dog-video-engine",
                   "license": "original sound made by this engine (no third-party rights)", "recipe": cfg["synth"]}
        for other in SFX_DIR.glob(f"{name}.*"):
            if other.name != rec["file"]:
                other.unlink()
        rec["date"] = today()
        records[name] = rec
        log(f"  {name}: {rec['source']} -> library/sfx/{rec['file']}")
    # library/sfx is shared by every pack: keep the other packs' sounds in the index.
    merged = {**(read_json(SFX_DIR / "sfx.json", {}) or {}), **records}
    write_json(SFX_DIR / "sfx.json", merged)
    return records


def import_music(pack_name: str, log=print) -> dict:
    moods = load_pack(pack_name).get("musicMoods", [])
    lst = _inbox_list(ASSETS_INBOX / "music" / "tracks.txt")
    lib = read_json(MUSIC_DIR / "music.json", {})
    for fname, parts in lst.items():
        url, mood, artist, lic = (parts + ["", "", "", ""])[:4]
        src = ASSETS_INBOX / "music" / fname
        if not src.exists():
            log(f"  {fname}: listed in tracks.txt but the file is not in assets-inbox/music/")
            continue
        if mood not in moods:
            log(f"  {fname}: mood '{mood}' is not one of {moods}; skipped")
            continue
        if not url:
            log(f"  {fname}: no track page URL (needed for the license record); skipped")
            continue
        dest = MUSIC_DIR / fname
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        lib[fname] = {"file": fname, "mood": mood, "url": url, "artist": artist, "license": lic, "date": today()}
        log(f"  {fname}: imported ({mood})")
    write_json(MUSIC_DIR / "music.json", lib)
    return lib
