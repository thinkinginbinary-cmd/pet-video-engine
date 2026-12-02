"""breed-doc planner: script cues + word timings -> the video's beats (BreedDocVideo props).

  tools/.venv/Scripts/python -I src/packs/breed-doc/plan/plan.py --project extinct-breeds [--profile final|draft]

The model plans, code draws: this reads only data (the parsed script, the voiceover's word timings, the
checked archive picks, the verified quotes, the clip library and the project's plan.config.json) and writes
out/<project>/plan/props.json plus plan.json (every beat with why it is there) and judgement.json (every
decision the planner made on its own, for the report's "Judgement calls").

Each script cue becomes a visual anchored to the word where the cue sits:
  # CHAPTER -> chapter card in the chapter's silence (not on the cold open: no intro)
  [MAP: place] -> origin_map with the place (coordinates from plan.config.json)
  [CARD: ...] -> breed_card over the breed's archive photo; fields marked "no reliable record" are dropped, and a
                 number is shown only if a [SOURCE:] in the same chapter backs the same number
  [NEWSPAPER: ...] -> newspaper_clip with the verified wording (projects/<p>/quotes.json)
  [STAT: ...] -> timeline (dates and words), stat_bars (shares), or size_compare by weight (huge gaps)
  [ARCHIVE: ...] -> archive_photo (2.5D, depth layers), held until the next cue
  [BREED: living breed] -> that breed's checked clips, only while the line names it (plan.config mentions)
  [VERSUS: breed A | breed B] (optional 3rd part: a title in the script's words) -> versus_split, archive mode:
                 the two breeds side by side on their own checked footage (phone clips fit a half frame well)
  [ROUND WINNER: breed | round name] -> versus_split, power mode, for the chapter's latest VERSUS pair: the hit
                 (winner punches in, loser drains to grey, tally stroke) lands on the word where the tag sits
Time between cues is filled with more archive images of the chapter's own breed (never another breed).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools" / "render"))
sys.path.insert(0, str(ROOT / "tools" / "script"))
import parse  # noqa: E402
from prepare import FPS, SFX_DIR, Prep  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from shots import Sequencer  # noqa: E402

MAX_CLIP = 5.0
PER_SOURCE = 3  # owner (2026-12-02): at most 3 shots from any one source video, so a breed never comes from one video
NUM_RE = re.compile(r"\d+(?:\.\d+)?")


def load(p: Path, default=None):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


# ---------------------------------------------------------------- timing


def word_times(project: str) -> tuple[list[dict], float, str]:
    """Every spoken line with its words' start times. WhisperX timings when present, else spread by length."""
    vdir = ROOT / "out" / project / "voice"
    meta = load(vdir / "voiceover.lines.json")
    if meta is None:
        raise SystemExit("no voiceover yet (tools/voice/voice.py)")
    words = load(vdir / "voiceover.words.json")
    lines = []
    if words:
        for ln, wl in zip(meta["lines"], words["lines"]):
            ws = [w["start"] for w in wl["words"]]
            if len(ws) != len(ln["text"].split()):
                ws = _spread(ln)
            lines.append({**ln, "wordStarts": ws})
        src = "whisperx"
    else:
        lines = [{**ln, "wordStarts": _spread(ln)} for ln in meta["lines"]]
        src = "estimated from line timings (no WhisperX timings yet)"
    return lines, meta["durationSeconds"], src


def _spread(ln: dict) -> list[float]:
    ws = ln["text"].split()
    total = sum(len(w) + 1 for w in ws)
    t, out = ln["start"], []
    for w in ws:
        out.append(round(t, 3))
        t += (ln["end"] - ln["start"]) * (len(w) + 1) / total
    return out


def find_phrase(lines: list[dict], chapter: int, phrase: str, end: bool) -> float | None:
    """Time of a phrase's first word (or the end of its last word) in a chapter."""
    norm = lambda s: re.sub(r"[^a-z0-9' ]", "", s.lower().replace("’", "'"))
    target = norm(phrase).split()
    for ln in lines:
        if ln["chapter"] != chapter:
            continue
        ws = [norm(w) for w in ln["text"].split()]
        for i in range(len(ws) - len(target) + 1):
            if ws[i:i + len(target)] == target:
                if not end:
                    return ln["wordStarts"][i]
                j = i + len(target)
                return ln["wordStarts"][j] if j < len(ws) else ln["end"]
    return None


# ---------------------------------------------------------------- cue helpers


def sources_in_chapter(doc: dict, ci: int) -> list[tuple[list[str], str]]:
    """(numbers in the cue a [SOURCE:] follows, source text) for a chapter."""
    out = []
    for par in doc["chapters"][ci]["paragraphs"]:
        prev = None
        for it in par["items"]:
            if it["kind"] == "cue" and it["name"] == "SOURCE":
                if prev is not None:
                    out.append((NUM_RE.findall(" ".join(prev["args"])), " | ".join(it["args"])))
            elif it["kind"] == "cue":
                prev = it
    return out


def source_after(par_items: list[dict], cue: dict) -> str | None:
    seen = False
    for it in par_items:
        if it is cue:
            seen = True
            continue
        if seen and it["kind"] == "cue":
            return " | ".join(it["args"]) if it["name"] == "SOURCE" else None
    return None


def kv(arg: str) -> tuple[str, str]:
    k, _, v = arg.partition(":")
    return k.strip(), v.strip()


class Planner:
    def __init__(self, project: str, profile: str):
        self.project = project
        self.pdir = ROOT / "projects" / project
        self.cfg = load(self.pdir / "plan.config.json")
        self.picks = load(self.pdir / "archive.picks.json", {"items": {}})["items"]
        self.quotes = load(self.pdir / "quotes.json", {"clips": []})["clips"]
        self.p = Prep(project, profile)
        self.p.group_field = "breed"
        # Quality gate (section 14): no shot under 720p in the final, so smaller clips never enter the pool.
        low = [sid for sid, m in self.p.catalog.items() if m.get("media", "video") == "video" and min(m.get("width", 0), m.get("height", 0)) < 720]
        self.p.used_shots.update(low)
        self.low_shots = set(low)
        self.plate_sources: set[str] = set()  # usable only blurred behind type (type_plate fallback), never shown sharp
        self.judgement: list[str] = []
        self.missing: list[str] = []
        self.used_images: dict[str, int] = {}
        self.focus_cache = load(self.pdir / "focus.json", {}) or {}
        self.broll_sources: dict[str, dict] = {}
        self.seq = Sequencer(self, ROOT)
        self.card_chapter = 0
        self.pairs: dict[int, dict] = {}  # chapter -> the latest [VERSUS:] pair and its round score

    # ------------------------------------------------------------ archive images
    def images(self, item_id: str) -> list[dict]:
        it = self.picks.get(item_id) or {}
        return [im for im in it.get("images", []) if (ROOT / im["file"]).exists()]

    def archive_visual(self, item_id: str, variant: int = 0, focus=None, push=None) -> dict | None:
        ims = self.images(item_id)
        if not ims:
            return None
        im = ims[variant % len(ims)]
        name = Path(im["file"]).name
        image = {"src": self.p.copy(ROOT / im["file"], "archive", name), "width": im["width"], "height": im["height"]}
        layers = None
        if im.get("layers"):
            layers = {k: self.p.copy(ROOT / v, "archive", Path(v).name) for k, v in im["layers"].items()}
        g = im.get("gemini") or {}
        f = focus or [min(0.9, max(0.1, g.get("subject_x", 0.5))), min(0.9, max(0.1, g.get("subject_y", 0.45)))]
        # Alternate moves on repeats: the subject push, then a wider drift across the other side.
        n = self.used_images.get(im["file"], 0)
        self.used_images[im["file"]] = n + 1
        if n % 2 == 1 and not focus:
            f = [1 - f[0] * 0.6 - 0.2, f[1]]
        cover_scale = max(1920 / im["width"], 1080 / im["height"])
        framing = "full" if cover_scale <= 1.6 else "print"
        mono = g.get("image_kind") in ("photograph", "engraving_or_print", "drawing") and self._is_mono(ROOT / im["file"])
        v = {"component": "archive_photo", "image": image, "focus": [round(f[0], 3), round(f[1], 3)],
             "push": push or ([1.0, 1.12] if n % 2 == 0 else [1.1, 1.02]), "framing": framing, "archiveId": item_id, "mono": mono}
        if layers and framing == "full":
            v["layers"] = layers
        return v

    @staticmethod
    def _is_mono(path: Path) -> bool:
        from PIL import Image, ImageStat

        im = Image.open(path).convert("RGB").resize((64, 64))
        r, g, b = ImageStat.Stat(im).mean
        hsv = Image.open(path).convert("HSV").resize((64, 64))
        return ImageStat.Stat(hsv).mean[1] < 40

    def breed_photo(self, breed: str) -> dict | None:
        """The breed's archive image for a card: its least-used image in the chapter, not one a cue needs."""
        ims = [(item, im) for item, it in self.picks.items() if it.get("breed") == breed for im in self.images(item)]
        im = self.seq.card_image(self.card_chapter, ims)
        if not im:
            return None
        self.seq.register_card_image(self.card_chapter, im["file"])
        g = im.get("gemini") or {}
        return {"kind": "photo", "still": {"src": self.p.copy(ROOT / im["file"], "archive", Path(im["file"]).name),
                                           "width": im["width"], "height": im["height"]},
                "head": [round(min(0.95, max(0.05, g.get("subject_x", 0.5))), 3), round(min(0.95, max(0.05, g.get("subject_y", 0.4))), 3)]}

    # ------------------------------------------------------------ cue -> visual
    def newspaper(self, cue: dict) -> dict | None:
        raw = " | ".join(cue["args"])
        for q in self.quotes:
            if _norm(q["cue"]) == _norm(raw):
                if q["status"] != "verified":
                    self.missing.append(f"newspaper quote not verified: {raw}")
                    return None
                return {"component": "newspaper_clip", **{k: v for k, v in q["onScreen"].items() if v}}
        self.missing.append(f"newspaper cue has no checked wording in quotes.json: {raw}")
        return None

    def card(self, cue: dict, ci: int) -> dict:
        name = cue["args"][0]
        b = self.cfg["breeds"].get(name.lower(), {"name": name.title(), "accent": "#8A5A2B"})
        sourced = sources_in_chapter(self.doc, ci)
        rows = []
        for arg in cue["args"][1:]:
            k, v = kv(arg)
            if "no reliable record" in v.lower():
                self.judgement.append(f"{b['name']} card: '{k}' left off (the script marks it 'no reliable record').")
                continue
            nums = NUM_RE.findall(v)
            if nums and not any(set(nums) <= set(sn) for sn, _ in sourced):
                self.judgement.append(f"{b['name']} card: '{k}: {v}' left off: no [SOURCE:] in this chapter backs that number "
                                      f"(add a [SOURCE:] after the [CARD:] to show it).")
                continue
            rows.append({"label": k[:1].upper() + k[1:], "display": v})
        if len(rows) > 4:
            self.judgement.append(f"{b['name']} card: {len(rows)} fields, showing the first 4 ({', '.join(r['label'] for r in rows[4:])} left off).")
            rows = rows[:4]
        self.card_chapter = ci
        media = self.breed_photo(name.lower())
        v = {"component": "breed_card", "breed": {"name": b["name"], "accent": b["accent"], **({"media": media} if media else {})}, "rows": rows}
        if media and media["still"]["width"] < 1300:
            v["blurBackground"] = True
        return v

    def stat(self, cue: dict, src: str | None, ci: int) -> dict:
        title, *rows = cue["args"]
        title = title[:1].upper() + title[1:]
        parsed = []
        for r in rows:
            m = re.match(r"^(.*?)\s*(~?\d[\d.,]*(?:\s*(?:-|–|to)\s*\d[\d.,]*)?\s*(?:%|[A-Za-z]+(?:\s[a-z]+)?)?)\s*(\(.*\))?$", r.strip())
            parsed.append((r, m))
        years = [re.match(r"^(\d{3,4})\s+(.+)$", r.strip()) for r in rows]
        if all(years):
            return {"component": "timeline", "title": title, "steps": [{"when": y.group(1), "text": y.group(2)} for y in years],
                    **({"source": src} if src else {})}
        if all(m and "%" in m.group(2) for _, m in parsed):
            for _, m in parsed:
                if m.group(3):
                    self.judgement.append(f"'{title}' bars: the note {m.group(3)} is left off the bar label (it would collide with the "
                                          "figure); the narration says it.")
            return {"component": "stat_bars", "title": title, "max": 100, **({"source": src} if src else {}),
                    "rows": [{"name": m.group(1).strip(), "value": float(NUM_RE.findall(m.group(2))[0]),
                              "display": m.group(2).strip(), "accent": "#B23A28" if i == 0 else "#6A6052"} for i, (_, m) in enumerate(parsed)]}
        if all(m and "kg" in m.group(2) for _, m in parsed):
            figs = []
            for _, m in parsed:
                nums = [float(x) for x in NUM_RE.findall(m.group(2))]
                kind = "bear" if "bear" in m.group(1).lower() and "dog" not in m.group(1).lower() else "dog"
                figs.append({"kind": kind, "name": m.group(1).strip(), "weightKg": sum(nums) / len(nums), "display": m.group(2).strip(),
                             "accent": "#3F6275" if kind == "dog" else "#5A4632"})
            ws = [f["weightKg"] for f in figs]
            if max(ws) / min(ws) >= 10:
                self.judgement.append(f"'{title}' stat: weights differ {max(ws) / min(ws):.0f}x, so shown as silhouettes sized by weight "
                                      "(each grows with the cube root of its mid-range weight) instead of bars.")
                return {"component": "size_compare", "scaleBy": "weight", "title": title, "figures": figs, **({"source": src} if src else {})}
        if all(m for _, m in parsed):
            # Any other figures (years, mph, pounds, hours): bars sized by the first number of each row, labelled
            # exactly as the script writes them (a range bar uses its middle).
            vals = []
            for _, m in parsed:
                nums = [float(x.replace(",", "")) for x in NUM_RE.findall(m.group(2).replace(",", ""))]
                vals.append(sum(nums) / len(nums))
            for _, m in parsed:
                if m.group(3):
                    self.judgement.append(f"'{title}' bars: the note {m.group(3)} is left off the bar label; the narration says it.")
            return {"component": "stat_bars", "title": title, "max": max(vals) * 1.15, **({"source": src} if src else {}),
                    "rows": [{"name": m.group(1).strip(), "value": v, "display": re.sub(r"(\d)\s*(?:to|–)\s*(\d)", r"\1-\2", m.group(2).strip()),
                              "accent": "#B23A28" if i == 0 else "#6A6052"} for i, ((_, m), v) in enumerate(zip(parsed, vals))]}
        raise SystemExit(f"STAT cue the planner can't draw: {cue['args']} (each row needs a name and a number, "
                         f"e.g. 'Greyhound 45 mph')")

    def diagram(self, d: dict) -> dict:
        def panel(side: dict) -> dict:
            im = self.images(side["item"])[side["image"]]
            reg = self.seq.regions.get(im["file"], {})
            box = reg["regions"][side["region"]]["box"]
            cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
            # a square-ish panel (640 x 560 on screen) around the region
            bw = max(box[2] - box[0], (box[3] - box[1]) * im["height"] / im["width"] * 560 / 500) * 1.25
            bh = bw * im["width"] / im["height"] * 500 / 560
            x0 = min(max(0, cx - bw / 2), max(0, 1 - bw))
            y0 = min(max(0, cy - bh / 2), max(0, 1 - bh))
            src = ROOT / (reg.get("hires") or im["file"])
            from PIL import Image as _I
            with _I.open(src) as pim:
                w, h = pim.size
            return {"image": {"src": self.p.copy(src, "archive", src.name), "width": w, "height": h},
                    "view": [round(x0, 4), round(y0, 4), round(x0 + bw, 4), round(y0 + bh, 4)], "label": side["label"],
                    "mono": self._is_mono(ROOT / im["file"]), "archiveId": side["item"]}
        return {"component": "compare_diagram", "left": panel(d["left"]), "right": panel(d["right"]), **({"verb": d["verb"]} if d.get("verb") else {})}

    def map(self, cue: dict) -> dict:
        place = cue["args"][0]
        m = self.cfg["maps"].get(place)
        if not m:
            raise SystemExit(f"no map settings for '{place}' in plan.config.json")
        return {"component": "origin_map", "accent": "#B23A28", **m}

    def breed_ref(self, name: str, frames: int, hero: bool = False) -> dict:
        """A breed as versus_split shows it: its own checked clip (or photo), else its archive photo, else its name
        on a plain plate. Never another breed."""
        key = name.strip().lower()
        b = self.cfg["breeds"].get(key)
        if not b:
            raise SystemExit(f"'{name}' in a VERSUS/ROUND WINNER tag is not in plan.config.json breeds")
        ref = {"name": b["name"], "accent": b["accent"]}
        media = None
        if b.get("clipKey"):
            media = self.p.group_media({"group": b["clipKey"], "prefer": "video", "perSource": PER_SOURCE, **({"hero": True} if hero else {})}, frames)
        if not media:
            media = self.breed_photo(key)
            if media:
                self.missing.append(f"versus: no checked clip of {b['name']} left, used its photo")
            else:
                self.missing.append(f"versus: no clip or photo of {b['name']}, its half shows the name only")
        if media:
            ref["media"] = media
        return ref

    def vs_word(self) -> str:
        """The badge word as the script writes it ("vs" or "versus", e.g. in a chapter title); none: no badge."""
        if not hasattr(self, "_vs"):
            text = " ".join([ch["title"] for ch in self.doc["chapters"]] +
                            [it["text"] for ch in self.doc["chapters"] for par in ch["paragraphs"] for it in par["items"] if it["kind"] == "text"])
            m = re.search(r"\b(vs\.?|versus)\b", text, re.I)
            self._vs = m.group(1).rstrip(".").lower() if m else ""
            if not m:
                self.judgement.append('The script never says "vs" or "versus", so the versus splits have no badge '
                                      '(a chapter title like "Husky vs Greyhound" brings it back).')
        return self._vs

    def versus(self, cue: dict, ci: int) -> dict:
        a, b = cue["args"][0], cue["args"][1]
        self.pairs[ci] = {"left": a.strip().lower(), "right": b.strip().lower(), "score": [0, 0]}
        v = {"component": "versus_split", "mode": "archive", "$left": a, "$right": b}
        if len(cue["args"]) > 2 and cue["args"][2].strip():
            v["title"] = cue["args"][2].strip()
        return v

    def round_winner(self, cue: dict, ci: int) -> dict:
        pair = self.pairs.get(ci) or next((self.pairs[c] for c in sorted(self.pairs, reverse=True) if c < ci), None)
        if not pair:
            raise SystemExit(f"[ROUND WINNER: {' | '.join(cue['args'])}] has no [VERSUS: A | B] before it")
        w = cue["args"][0].strip().lower()
        if w not in (pair["left"], pair["right"]):
            raise SystemExit(f"[ROUND WINNER: {cue['args'][0]}] is not one of the pair {pair['left']} / {pair['right']}")
        side = "left" if w == pair["left"] else "right"
        v = {"component": "versus_split", "mode": "power", "$left": pair["left"], "$right": pair["right"],
             "scoreBefore": list(pair["score"]), "$winner": side}
        pair["score"][0 if side == "left" else 1] += 1
        if len(cue["args"]) > 1 and cue["args"][1].strip():
            v["title"] = cue["args"][1].strip()
        return v

    def resolve_versus(self, v: dict, frames: int, hit_frame: int | None) -> dict:
        """Fill in both halves' footage at layout time (so each beat takes fresh, unused clips of its length)."""
        out = {k: x for k, x in v.items() if not k.startswith("$")}
        out["vsText"] = self.vs_word()
        win = v.get("$winner")
        out["left"] = self.breed_ref(v["$left"], frames, hero=win == "left")
        out["right"] = self.breed_ref(v["$right"], frames, hero=win == "right")
        if win:
            out["result"] = {"winner": win, "atFrame": max(6, min(frames - 24, hit_frame if hit_frame is not None else 24))}
        return out

    # ------------------------------------------------------------ the plan
    def build(self) -> dict:
        self.lines, total, self.timing_src = word_times(self.project)
        _, self.doc = parse.load(self.pdir / load(self.pdir / "project.json")["script"])
        self.judgement.append(f"Timings: {self.timing_src}.")
        total_f = int(round(total * FPS))
        reqs = []  # {t, dur (s) or None = hold, visual, why, chapter, kind}
        line_by_chapter = {}
        for ln in self.lines:
            line_by_chapter.setdefault(ln["chapter"], []).append(ln)

        # images that [ARCHIVE:] cues and named mentions will need: cards and free shots leave them alone
        for ln in self.lines:
            for c in ln["cues"] + ln.get("cuesAfter", []):
                if c["name"] == "ARCHIVE" and (it := self.item_for_cue(c["args"][0])):
                    self.seq.reserved.setdefault(ln["chapter"], set()).add(it)
        for m in self.cfg.get("mentions", []):
            if m.get("item"):
                self.seq.reserved.setdefault(m["chapter"], set()).add(m["item"])

        # chapter cards
        for ci, ch in enumerate(self.doc["chapters"]):
            first = line_by_chapter[ci][0]
            if ci == 0:
                self.judgement.append("No chapter card on the cold open (the guide: no intro; the video opens straight on the story).")
                continue
            t0 = max(0.0, first["start"] - 1.0)
            self.card_chapter = ci
            reqs.append({"t": t0, "dur": 2.0, "chapter": ci, "kind": "chapter", "why": f"# CHAPTER: {ch['title']}",
                         "visual": {"component": "chapter_card", "title": ch["title"], "accent": "#B23A28",
                                    **({"media": m} if (m := self.breed_photo(self.cfg["chapterBreed"][ci])) else {})}})

        # cues, anchored at their word
        for ln in self.lines:
            ci = ln["chapter"]
            par = self.doc["chapters"][ci]["paragraphs"][ln["paragraph"]]
            cues = [(c, False) for c in ln["cues"]] + [(c, True) for c in ln.get("cuesAfter", [])]
            for c, after in cues:
                at = ln["end"] if after or c["atWord"] >= len(ln["wordStarts"]) else ln["wordStarts"][c["atWord"]]
                item = next((it for it in par["items"] if it.get("kind") == "cue" and it["name"] == c["name"] and it["args"] == c["args"]), None)
                src = source_after(par["items"], item) if item else None
                name = c["name"]
                why = f"[{name}: {' | '.join(c['args'])}]"
                if name == "MAP":
                    reqs.append({"t": at, "dur": 4.2, "chapter": ci, "kind": "map", "why": why, "visual": self.map(c)})
                elif name == "CARD":
                    reqs.append({"t": at, "dur": 5.0, "chapter": ci, "kind": "card", "why": why, "visual": self.card(c, ci)})
                elif name == "NEWSPAPER":
                    v = self.newspaper(c)
                    if v:
                        nlines = len(v.get("quote", v["headline"])) // 40 + 1
                        reqs.append({"t": at, "dur": max(5.5, 2.4 + nlines * 0.6 + 1.6), "chapter": ci, "kind": "newspaper", "why": why, "visual": v})
                elif name == "STAT":
                    reqs.append({"t": at, "dur": 6.0, "chapter": ci, "kind": "stat", "why": why + (f" [SOURCE: {src}]" if src else ""), "visual": self.stat(c, src, ci)})
                elif name == "ARCHIVE":
                    reqs.append({"t": at, "dur": None, "chapter": ci, "kind": "archive", "why": why, "cue": c["args"][0]})
                elif name == "VERSUS":
                    if len(c["args"]) < 2:
                        raise SystemExit(f"{why}: a versus needs two breeds, e.g. [VERSUS: Siberian Husky | Greyhound]")
                    reqs.append({"t": at, "dur": 4.5, "chapter": ci, "kind": "versus", "why": why, "visual": self.versus(c, ci)})
                elif name == "ROUND WINNER":
                    # The beat starts ~1 s before the tag's word so the hit lands on it.
                    reqs.append({"t": max(0.0, at - 1.0), "hit": at, "dur": 3.6, "chapter": ci, "kind": "versus", "why": why,
                                 "visual": self.round_winner(c, ci)})
                elif name in ("BREED", "SOURCE"):
                    pass  # BREED: extinct breeds set the chapter's subject (plan.config chapterBreed); living ones go by mentions
                else:
                    self.judgement.append(f"Unknown cue [{name}] ignored.")

        # mentions: living-breed clips and named archive items, only while the line names them
        for m in self.cfg.get("mentions", []):
            t0 = find_phrase(self.lines, m["chapter"], m["from"], end=False)
            t1 = find_phrase(self.lines, m["chapter"], m["to"], end=True)
            if t0 is None or t1 is None:
                raise SystemExit(f"mention not found in chapter {m['chapter']}: {m['from']} .. {m['to']}")
            reqs.append({"t": t0, "dur": max(1.5, t1 - t0 + 0.25), "chapter": m["chapter"], "kind": "breed" if "breed" in m else "mention",
                         "why": f"line names {m.get('breed') or m.get('item')}: '{m['from']} ... {m['to']}'", "mention": m})

        # diagrams (two archive details compared), under the line that names the change
        for d in self.cfg.get("diagrams", []):
            t0 = find_phrase(self.lines, d["chapter"], d["from"], end=False)
            t1 = find_phrase(self.lines, d["chapter"], d["to"], end=True)
            if t0 is None or t1 is None:
                raise SystemExit(f"diagram line not found: {d['from']} .. {d['to']}")
            reqs.append({"t": t0, "dur": min(5.8, max(4.0, t1 - t0)), "chapter": d["chapter"], "kind": "diagram",
                         "why": f"diagram: {d['left']['label']} -> {d['right']['label']} ('{d['from']} ... {d['to']}')", "visual": self.diagram(d)})
        reqs.sort(key=lambda r: (r["t"], 0 if r["kind"] == "chapter" else 1))
        for r in reqs:
            it = self.item_for_cue(r["cue"]) if r["kind"] == "archive" else (r["mention"].get("item") if r["kind"] == "mention" else None)
            if it:
                self.seq.reserved.setdefault(r["chapter"], set()).add(it)
        return self.layout(reqs, total, total_f)

    def layout(self, reqs: list[dict], total: float, total_f: int) -> dict:
        beats: list[dict] = []
        cursor = 0  # frames
        chapter_of = lambda t: max([ln["chapter"] for ln in self.lines if ln["start"] - 1.05 <= t] or [0])
        pools: dict[int, int] = {}

        def add(visual: dict, frames: int, why: str, ci: int, slow: bool = False):
            nonlocal cursor
            if frames <= 0:
                return
            beats.append({"id": f"b{len(beats) + 1:03d}", "durationInFrames": frames, "visual": visual, "note": why, "chapter": ci,
                          **({"slow": True} if slow else {})})
            cursor += frames

        def shots(until: int, ci: int, why: str, items: list[str] | None = None, first_item: str | None = None,
                  slow_region: str | None = None):
            """Short varied shots (shots.py) for frames [cursor, until)."""
            left = until - cursor
            if left <= 0:
                return
            if left < int(1.2 * FPS) and beats:
                beats[-1]["durationInFrames"] += left  # too short to cut to: the previous shot holds
                cursor_add(left)
                return
            if items is None:
                # Between named lines only the chapter's own breed (or items of no breed) is shown: in a versus
                # chapter the second breed appears only while a line names it (right breed, never a stand-in).
                cb = self.cfg["chapterBreed"][ci]
                items = [it for it in self.cfg["chapterItems"][str(ci)]
                         if (self.picks.get(it) or {}).get("breed") in (None, "", cb) or it == first_item]
            for vis, n, note, slow in self.seq.fill(cursor, until, ci, items, why,
                                                    first_item=first_item, slow_region=slow_region):
                add(vis, n, note, ci, slow)

        def filler(until: int, ci: int, why: str):
            shots(until, ci, why)

        def cursor_add(n):
            nonlocal cursor
            cursor += n

        def cur():
            return cursor

        for i, r in enumerate(reqs):
            start = int(round(r["t"] * FPS))
            nxt = int(round(reqs[i + 1]["t"] * FPS)) if i + 1 < len(reqs) else total_f
            ci = r["chapter"]
            if start > cursor and start - cursor < int(1.2 * FPS) and not beats:
                start = cursor  # a sliver before the first visual: the first visual starts at 0 instead
            if start > cursor:
                filler(start, chapter_of(r["t"]) if r["kind"] != "chapter" else max(0, ci - 1), "before " + r["why"][:60])
            if cursor >= total_f:
                break
            if r["kind"] == "archive":
                end = max(nxt, cursor + int(3.0 * FPS))
                cue = r["cue"]
                item = self.item_for_cue(cue)
                hint = self.cfg.get("focusHints", {}).get(cue)
                if not item:
                    self.missing.append(f"[ARCHIVE: {cue}] no checked image; used the chapter's other archive images")
                    filler(min(end, total_f), ci, "missing " + cue[:40])
                    continue
                slow = re.search(r"slow push-in on the (\w+)", cue)
                shots(min(end, total_f), ci, r["why"], first_item=item, slow_region=slow.group(1).rstrip("s") if slow else None)
            elif r["kind"] == "breed":
                # A breed is shown only while its line names it: the clips end where the line ends, even when
                # an earlier visual started them late.
                frames = min(int(round((r["t"] + r["dur"]) * FPS)) - cursor, total_f - cursor)
                if frames < int(1.2 * FPS):
                    self.judgement.append(f"{r['why']}: under 1.2 s left after the previous visual, so no clip there.")
                    continue
                self.breed_clips(r, frames, ci, add, filler, cur, shots)
            elif r["kind"] == "mention":
                frames = min(int(round((r["t"] + r["dur"]) * FPS)) - cursor, total_f - cursor)
                if frames < int(1.2 * FPS):
                    continue
                if self.images(r["mention"]["item"]):
                    shots(cursor + frames, ci, r["why"], items=[r["mention"]["item"]], first_item=r["mention"]["item"])
            elif r["kind"] == "versus":
                frames = min(int(round(r["dur"] * FPS)), total_f - cursor, int(MAX_CLIP * FPS))
                if frames < int(1.5 * FPS):
                    self.judgement.append(f"{r['why']}: under 1.5 s left after the previous visual, so no versus there.")
                    continue
                hit = int(round(r["hit"] * FPS)) - cursor if r.get("hit") is not None else None
                if hit is not None and not 6 <= hit <= frames - 24:
                    self.judgement.append(f"{r['why']}: the previous visual ran long, so the round hit lands "
                                          f"{abs(hit - max(6, min(frames - 24, hit))) / FPS:.1f} s off its word.")
                add(self.resolve_versus(r["visual"], frames, hit), frames, r["why"], ci)
            else:
                frames = min(int(round(r["dur"] * FPS)), total_f - cursor)
                nk = reqs[i + 1]["kind"] if i + 1 < len(reqs) else None
                if nk in ("breed", "mention") and r["kind"] in ("map", "card"):
                    # make room for a line that names a breed: a card or map gives way (never under 3 s)
                    frames = min(frames, max(int(3.0 * FPS), nxt - cursor))
                add(r["visual"], frames, r["why"], ci)
        if cursor < total_f:
            filler(total_f, self.lines[-1]["chapter"], "end")
        # trim any overshoot
        while cursor > total_f and beats:
            over = cursor - total_f
            cut = min(over, beats[-1]["durationInFrames"] - 1)
            beats[-1]["durationInFrames"] -= cut
            cursor -= cut
            if cut == 0:
                break
        return {"beats": beats, "totalFrames": total_f}

    def breed_clips(self, r: dict, frames: int, ci: int, add, filler, cur, shots=None):
        name = r["mention"]["breed"]
        b = self.cfg["breeds"][name]
        left = frames
        k = 0
        while left > 0:
            n = min(left, int(MAX_CLIP * FPS))
            if left - n < int(1.2 * FPS) and left > n:
                n = left // 2
            got = self.p.group_media({"group": b["clipKey"], "prefer": "video", "perSource": PER_SOURCE}, n)
            if not got:
                # Fallback ladder (never another breed): an archive photo of this same breed with the 2.5D move,
                # else a breed card with the breed's name only (its name is in the line).
                same = [k2 for k2, it in self.picks.items() if (it.get("breed") or "") == name and self.images(k2)]
                plate = self.blurred_plate(b["clipKey"])
                if plate:
                    # CLAUDE.md fallback: type_plate, the breed's name over blurred footage of the same breed.
                    v = {"component": "type_plate", "text": b["name"], "breed": {"name": b["name"], "accent": b["accent"], "media": plate}}
                    self.missing.append(f"only {k} sharp 720p+ clip(s) of {b['name']} for '{r['mention']['from']}...': the rest is a "
                                        f"type plate (its name over a blurred frame of a lower-resolution {b['name']} clip)")
                elif same:
                    v = self.archive_visual(same[k % len(same)])
                    self.missing.append(f"only {k} checked clip(s) of {b['name']} for '{r['mention']['from']}...': the rest is an archive photo of {b['name']}")
                else:
                    media = self.breed_photo(name)
                    v = {"component": "breed_card", "breed": {"name": b["name"], "accent": b["accent"], **({"media": media} if media else {})}, "rows": []}
                    self.missing.append(f"only {k} checked clip(s) of {b['name']} for '{r['mention']['from']}...': the rest is a {b['name']} name card")
                # Pacing (never a slideshow): the fallback holds at most 4 s, then the rest of the line is cut as short
                # shots of this same breed's photos (crops, details), the chapter's B-roll (no animals) and type plates
                # in the script's words. Never another breed's image.
                if shots and same and not plate:
                    # photos of this breed exist: the shot sequencer cuts them into wides, details and focus pulls
                    # (at most two runs per image per chapter), with B-roll between
                    shots(cur() + left, ci, r["why"] + " (fallback: photos of this breed)", items=same)
                    return
                first = min(left, int(4.0 * FPS)) if shots else left
                if left - first < int(1.2 * FPS):
                    first = left
                add(v, first, r["why"] + " (fallback, not enough clips)", ci)
                if left > first:
                    shots(cur() + left - first, ci, r["why"] + " (fallback shots)", items=same)
                return
            if got["kind"] == "video":
                add({"component": "breed_clip", "shot": got["shot"], "breed": {"name": b["name"], "accent": b["accent"]}, "showTag": k == 0}, n, r["why"], ci)
            else:
                add({"component": "photo_motion", "still": got["still"], "head": got["head"], "breed": {"name": b["name"], "accent": b["accent"]},
                     "showTag": k == 0}, n, r["why"] + " (photo)", ci)
            left -= n
            k += 1

    def clause_at(self, ci: int, t: float, max_words: int = 14) -> tuple[str, float]:
        """The clause (split at , . ? ! ; :) being spoken at time t in chapter ci, exactly as in the script, and when it
        ends. A clause longer than max_words, or a gap between lines, falls back to the chapter breed's name."""
        clauses = []
        for ln in self.lines:
            if ln["chapter"] != ci:
                continue
            ws, st = ln["text"].split(), ln["wordStarts"]
            cur: list[str] = []
            c0 = None
            for i, w in enumerate(ws):
                if c0 is None:
                    c0 = st[i]
                cur.append(w)
                if re.search(r"[,.?!;:]$", w) or i == len(ws) - 1:
                    end = st[i + 1] if i + 1 < len(ws) else ln["end"]
                    clauses.append((" ".join(cur).rstrip(",;:"), c0, end))
                    cur, c0 = [], None
        name = self.cfg["breeds"].get(self.cfg["chapterBreed"][ci], {}).get("name", "")
        # the clause being spoken, or (in a pause) the one about to start
        idx = next((j for j, (_, a, e) in enumerate(clauses) if a - 0.15 <= t < e - 0.1), None)
        if idx is None:
            idx = next((j for j, c in enumerate(clauses) if c[1] > t - 0.15 and c[2] - 0.1 > t), None)
            if idx is None or clauses[idx][1] - t > 1.5:
                return name, (clauses[idx][1] if idx is not None else t + 3.0)
        text, a, e = clauses[idx]
        # short clauses join the next one (a plate should stay up for at least ~2.2 s)
        while e - max(a, t) < 2.2 and idx + 1 < len(clauses) and clauses[idx + 1][1] - e < 0.6                 and len((text + " " + clauses[idx + 1][0]).split()) <= max_words:
            idx += 1
            text = text + ", " + clauses[idx][0] if not re.search(r"[.?!]$", text) else text + " " + clauses[idx][0]
            e = clauses[idx][2]
        if len(text.split()) > max_words:
            return name, e
        return text.replace("*", ""), e

    def blurred_plate(self, group: str) -> dict | None:
        """A still from the sharpest sub-720p clip of this breed, for blurred backgrounds only (never another breed)."""
        import cv2
        pool = [m for sid, m in self.p.catalog.items() if sid in self.low_shots and m.get(self.p.group_field) == group
                and m["kind"] == "subject" and not m.get("duplicate_of")]
        if not pool:
            return None
        m = max(pool, key=lambda m: (m.get("quality") or {}).get("sharpness", 0))
        self.p.meta(m["shot_id"])  # takedown check + credited like any clip
        frame = self.p._frame_at(m, m["duration"] / 2)
        tmp = ROOT / "cache" / "tmp" / f"plate_{m['shot_id']}.jpg"
        tmp.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(tmp), frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
        self.plate_sources.add(m["source_id"])
        return {"kind": "photo", "still": {"src": self.p.copy(tmp, "photos", tmp.name), "width": m["width"], "height": m["height"]},
                "head": [0.5, 0.4]}

    def item_for_cue(self, cue: str) -> str | None:
        base = cue.split(" - slow push-in")[0].strip()
        for item, it in self.picks.items():
            if it.get("kind") == "cue" and _norm(it["cue"]) == _norm(base) and self.images(item):
                return item
        return None

    def focus_for(self, item: str, target: str) -> list[float] | None:
        """Where a named detail sits in the item's first image (asked once, cached in focus.json)."""
        key = f"{item}:{target}"
        if key in self.focus_cache:
            return self.focus_cache[key]
        im = self.images(item)[0]
        sys.path.insert(0, str(ROOT / "tools"))
        from clipfinder.gemini import Gemini, GeminiError, GeminiQuota
        import io
        from PIL import Image

        sys.path.insert(0, str(ROOT / "tools" / "archive"))
        import sources

        pil = Image.open(ROOT / im["file"]).convert("RGB")
        pil.thumbnail((900, 900))
        buf = io.BytesIO()
        pil.save(buf, "JPEG", quality=88)
        g = Gemini(sources.env("GEMINI_API_KEY"), ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"], 8, 400)
        try:
            ans = g.ask([buf.getvalue()], f"Where is the centre of the {target} in this image? Answer x and y as fractions of width and height (0..1).",
                        {"type": "object", "properties": {"x": {"type": "number"}, "y": {"type": "number"}}, "required": ["x", "y"]}, cache_salt="focus-1")
        except (GeminiQuota, GeminiError):
            return None  # Gemini's limit: the subject point from the archive check is used instead (not cached)
        f = [round(min(0.95, max(0.05, ans["x"])), 3), round(min(0.95, max(0.05, ans["y"])), 3)]
        self.focus_cache[key] = f
        (self.pdir / "focus.json").write_text(json.dumps(self.focus_cache, indent=1), encoding="utf-8")
        return f


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower().replace("’", "'")).strip()


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--profile", default="final")
    a = ap.parse_args()
    pl = Planner(a.project, a.profile)
    plan = pl.build()
    out = ROOT / "out" / a.project / "plan"
    out.mkdir(parents=True, exist_ok=True)
    # sounds the beats cue
    meta = load(SFX_DIR / "sfx.json", {})
    sfx = {n: pl.p.copy(SFX_DIR / meta[n]["file"], "sfx", meta[n]["file"]) for n in
           ["whoosh_soft", "paper_slide", "pen_scratch", "marker_squeak", "type_thud", "bass_hit"] if n in meta}
    vo = pl.p.copy(ROOT / "out" / a.project / "voice" / "voiceover.wav", "voice", "voiceover.wav")
    beats = [{k: v for k, v in b.items() if k not in ("chapter", "note")} | {"note": b["note"][:300]} for b in plan["beats"]]
    props = {"fixtureLabel": False, "popSfx": "emphasis", "beats": beats, "captions": {"lines": []}, "sfxFiles": sfx, "voiceover": vo}
    (out / "props.json").write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")
    (out / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    credits = {sid: s for sid, s in pl.p.used_sources.items()} | pl.broll_sources
    (out / "judgement.json").write_text(json.dumps({"judgement": pl.judgement, "missing": pl.missing + pl.p.missing,
                                                    "clipSources": credits}, ensure_ascii=False, indent=1), encoding="utf-8")
    kinds = {}
    for b in plan["beats"]:
        kinds[b["visual"]["component"]] = kinds.get(b["visual"]["component"], 0) + 1
    print(f"plan: {len(beats)} beats, {plan['totalFrames']} frames ({plan['totalFrames'] / FPS:.1f} s): {kinds}")
    for m in pl.missing + pl.p.missing:
        print("MISSING:", m)
    return 0


if __name__ == "__main__":
    sys.exit(main())
