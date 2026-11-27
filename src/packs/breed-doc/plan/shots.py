"""Shot sequencer for breed-doc: fills the time between anchored cues with short, varied shots.

Rules it plans to (the validator checks them, CLAUDE.md / owner's pacing rules):
  - something changes every 3-5 s on average; no shot over 6 s (8 s only where the script asks for a slow moment);
  - at least 12 distinct shots per minute;
  - an archive image appears at most twice per chapter (a "run" = consecutive shots of it), never twice with the
    same framing in a chapter.
Material, in this order of preference within a stretch:
  1. a region the narration names, with an annotation (ring + the script's words) drawn as the words are spoken
     (labels only from plan.config.json shots.labels, checked by hand);
  2. B-roll of a place or object the narration names (projects/<p>/broll.picks.json, anchors), cut on the word;
  3. an archive run: the wide, then details (regions from projects/<p>/regions.json), sometimes a focus pull;
  4. other B-roll of the chapter, a pull-quote card of a short emphasised script line, or (no images at all) a type
     plate of the spoken clause.
Every view is computed here (image fractions, 16:9 on screen, never magnified past the image's limit).
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

FPS = 30
W, H = 1920, 1080
ASPECT = W / H
MIN_SHOT = 2.3  # s
TARGET = 3.7  # s
MAX_FREE = 4.6  # s, a free shot is split above this
CLUSTER_GAP = 9.0  # s: label events of one image this close share a run


def iou(a, b) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / u if u > 0 else 0.0


def words(s: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", s.lower().replace("’", "'").replace("*", ""))


class Still:
    """One archive image with its views."""

    def __init__(self, item: str, im: dict, reg: dict | None, root: Path, mono: bool):
        self.item = item
        self.im = im
        self.file = im["file"]
        self.name = Path(im["file"]).name
        self.iw, self.ih = im["width"], im["height"]
        self.reg = reg or {}
        self.mono = mono
        cover = max(W / self.iw, H / self.ih)
        self.framing = "full" if cover <= 1.6 else "print"
        self.max_mag = 5.0 if min(self.iw, self.ih) < 700 else 3.5
        g = im.get("gemini") or {}
        self.subject = [min(0.85, max(0.15, g.get("subject_x", 0.5))), min(0.85, max(0.15, g.get("subject_y", 0.45)))]

    # views are [x0, y0, x1, y1] in image fractions; on screen they are 16:9
    def _fit(self, cx: float, cy: float, wpx: float) -> list[float]:
        hpx = wpx / ASPECT
        x0, y0 = cx * self.iw - wpx / 2, cy * self.ih - hpx / 2
        if self.framing == "full":
            wpx = min(wpx, self.iw, self.ih * ASPECT)
            hpx = wpx / ASPECT
            x0 = min(max(0, cx * self.iw - wpx / 2), self.iw - wpx)
            y0 = min(max(0, cy * self.ih - hpx / 2), self.ih - hpx)
        else:
            # a print on the table: a view smaller than the print stays on the print
            if wpx <= self.iw:
                x0 = min(max(0, x0), self.iw - wpx)
            else:
                x0 = self.iw / 2 - wpx / 2
            if hpx <= self.ih:
                y0 = min(max(0, y0), self.ih - hpx)
            else:
                y0 = self.ih / 2 - hpx / 2
        return [round(x0 / self.iw, 4), round(y0 / self.ih, 4), round((x0 + wpx) / self.iw, 4), round((y0 + hpx) / self.ih, 4)]

    def wide(self) -> list[float]:
        if self.framing == "full":
            return self._fit(self.subject[0], self.subject[1], min(self.iw, self.ih * ASPECT))
        # the whole print with table around it (print ~80% of the frame height, or 85% of the width)
        wpx = max(self.ih / 0.8 * ASPECT, self.iw / 0.85)
        return self._fit(0.5, 0.5, wpx)

    def min_wpx(self) -> float:
        return W / self.max_mag

    def detail(self, box: list[float]) -> list[float]:
        bx0, by0, bx1, by1 = box[0] * self.iw, box[1] * self.ih, box[2] * self.iw, box[3] * self.ih
        bw, bh = (bx1 - bx0) * 1.35, (by1 - by0) * 1.35
        wpx = max(bw, bh * ASPECT, self.min_wpx())
        return self._fit((box[0] + box[2]) / 2, (box[1] + box[3]) / 2, wpx)

    def px(self, v: list[float]) -> list[float]:
        return [v[0] * self.iw, v[1] * self.ih, v[2] * self.iw, v[3] * self.ih]

    def same_view(self, a: list[float], b: list[float]) -> bool:
        return iou(self.px(a), self.px(b)) > 0.6

    @staticmethod
    def shrink(v: list[float], k: float, toward: tuple[float, float] | None = None) -> list[float]:
        cx, cy = ((v[0] + v[2]) / 2, (v[1] + v[3]) / 2) if toward is None else toward
        cx = min(max(cx, v[0] + (v[2] - v[0]) * k / 2), v[2] - (v[2] - v[0]) * k / 2)
        cy = min(max(cy, v[1] + (v[3] - v[1]) * k / 2), v[3] - (v[3] - v[1]) * k / 2)
        hw, hh = (v[2] - v[0]) * k / 2, (v[3] - v[1]) * k / 2
        return [round(cx - hw, 4), round(cy - hh, 4), round(cx + hw, 4), round(cy + hh, 4)]

    def regions(self, drop: list[int]) -> list[tuple[int, dict]]:
        return [(i, r) for i, r in enumerate(self.reg.get("regions", [])) if i not in drop]


class Sequencer:
    def __init__(self, planner, root: Path):
        self.pl = planner
        self.root = root
        cfg = planner.cfg.get("shots", {})
        self.drop = cfg.get("dropRegions", {})
        self.labels = cfg.get("labels", {})
        self.living_cfg = cfg.get("living", {})
        self.regions = json.loads((planner.pdir / "regions.json").read_text(encoding="utf-8")) if (planner.pdir / "regions.json").exists() else {}
        bp = planner.pdir / "broll.picks.json"
        self.broll = json.loads(bp.read_text(encoding="utf-8"))["items"] if bp.exists() else {}
        bm = planner.pdir / "broll.json"
        self.blocked = set((json.loads(bm.read_text(encoding="utf-8")).get("blocked") or {}) if bm.exists() else {}) - {"_about"}
        self.stills: dict[str, Still] = {}
        # per chapter: image file -> list of runs (each a list of views); b-roll files used
        self.runs: dict[int, dict[str, list[list]]] = {}
        self.broll_used: dict[int, set] = {}
        self.broll_used_all: dict[str, int] = {}
        self.quotes_used: dict[int, int] = {}
        self.anchor_events: dict[int, list] = {}
        self.label_events: dict[int, list] = {}
        self.last_image: str | None = None
        self.reserved: dict[int, set[str]] = {}  # chapter -> archive items a cue or mention will need
        self.notes: list[str] = []
        self.last_broll: str | None = None
        self.prev_was_broll = False

    # ------------------------------------------------------------ material
    def still(self, item: str, idx: int) -> Still | None:
        ims = self.pl.images(item)
        if not ims:
            return None
        im = ims[idx % len(ims)]
        if im["file"] not in self.stills:
            self.stills[im["file"]] = Still(item, im, self.regions.get(im["file"]), self.root, self.pl._is_mono(self.root / im["file"]))
        return self.stills[im["file"]]

    def chapter_stills(self, items: list[str]) -> list[Still]:
        out = []
        for it in items:
            for k in range(len(self.pl.images(it))):
                s = self.still(it, k)
                if s:
                    out.append(s)
        return out

    def run_count(self, ci: int, f: str) -> int:
        return len(self.runs.get(ci, {}).get(f, []))

    def views_used(self, ci: int, f: str) -> list[list]:
        return [v for run in self.runs.get(ci, {}).get(f, []) for v in run]

    def register_card_image(self, ci: int, f: str):
        """A card or chapter card showing an archive image counts as one run of it in the chapter."""
        self.runs.setdefault(ci, {}).setdefault(f, []).append([[0, 0, 1, 1]])

    # ------------------------------------------------------------ timing helpers
    def occurrences(self, ci: int, phrase: str) -> list[tuple[float, float]]:
        target = words(phrase)
        out = []
        if not target:
            return out
        for ln in self.pl.lines:
            if ln["chapter"] != ci:
                continue
            ws = [words(w) for w in ln["text"].split()]
            flat, idx = [], []
            for i, w in enumerate(ws):
                for x in w:
                    flat.append(x)
                    idx.append(i)
            n = len(target)
            for j in range(len(flat) - n + 1):
                if flat[j:j + n] == target:
                    i0, i1 = idx[j], idx[j + n - 1]
                    t0 = ln["wordStarts"][i0]
                    t1 = ln["wordStarts"][i1 + 1] if i1 + 1 < len(ln["wordStarts"]) else ln["end"]
                    out.append((t0, t1))
        return out

    def label_events_for(self, ci: int, items: list[str]) -> list[dict]:
        """(time, still, region, label) for every approved label spoken in the chapter, on the chapter's images."""
        ev = []
        for s in self.chapter_stills(items):
            for ri, phrases in (self.labels.get(s.name) or {}).items():
                ri = int(ri)
                regs = s.reg.get("regions", [])
                if ri >= len(regs) or ri in self.drop.get(s.name, []):
                    continue
                for ph in phrases:
                    for t0, t1 in self.occurrences(ci, ph):
                        ev.append({"t": t0, "t1": t1, "still": s, "region": regs[ri], "ri": ri, "label": ph})
        ev.sort(key=lambda e: e["t"])
        # one label per spoken moment (the first image that has it), one annotation per phrase occurrence
        out, seen = [], set()
        for e in ev:
            key = (round(e["t"], 2), e["label"].lower())
            if key in seen:
                continue
            seen.add(key)
            out.append(e)
        return out

    def broll_events_for(self, ci: int) -> list[dict]:
        ev = []
        for bid, it in self.broll.items():
            if ci not in it.get("chapters", []) or not self.broll_clips(bid):
                continue
            for a in it.get("anchors", []):
                for t0, t1 in self.occurrences(ci, a):
                    ev.append({"t": t0, "t1": t1, "broll": bid, "anchor": a})
        ev.sort(key=lambda e: (e["t"], -len(e["anchor"])))
        out = []
        for e in ev:
            if out and abs(out[-1]["t"] - e["t"]) < 0.8:
                continue
            out.append(e)
        return out

    def broll_clips(self, bid: str) -> list[dict]:
        return [c for c in (self.broll.get(bid) or {}).get("clips", []) if (self.root / c["file"]).exists() and c["sourceId"] not in self.blocked]

    # ------------------------------------------------------------ visuals
    def archive_visual(self, s: Still, camera: dict, annotations=None, rack=None) -> dict:
        reg = s.reg
        living = reg.get("living") or {}
        src = self.root / (reg.get("hires") or s.file)
        from PIL import Image

        with Image.open(src) as pim:
            iw, ih = pim.size
        image = {"src": self.pl.p.copy(src, "archive", src.name), "width": iw, "height": ih}
        v = {"component": "archive_photo", "image": image, "focus": [round(s.subject[0], 3), round(s.subject[1], 3)],
             "framing": s.framing, "archiveId": s.item, "mono": s.mono, "camera": camera}
        lay = living.get("layers")
        if lay and not rack:
            v["layers"] = {"far": self.pl.p.copy(self.root / lay["far"], "archive", Path(lay["far"]).name),
                           "near": self.pl.p.copy(self.root / lay["near"], "archive", Path(lay["near"]).name)}
        elif s.im.get("layers") and s.framing == "full" and not rack:
            v["layers"] = {k: self.pl.p.copy(self.root / p, "archive", Path(p).name) for k, p in s.im["layers"].items()}
        liv = {}
        if living.get("fireMask"):
            liv["fireMask"] = self.fire_mask_rgba(living["fireMask"])
        if living.get("smoke") and living.get("smokeFrom"):
            liv["smokeFrom"] = living["smokeFrom"]
        if liv:
            v["living"] = liv
        if annotations:
            v["annotations"] = annotations
        if rack:
            v["rack"] = rack
        return v

    def fire_mask_rgba(self, rel: str) -> str:
        from PIL import Image

        src = self.root / rel
        out = self.root / "cache" / "tmp" / (src.stem + "_rgba.png")
        out.parent.mkdir(parents=True, exist_ok=True)
        if not out.exists():
            m = Image.open(src).convert("L")
            rgba = Image.new("RGBA", m.size, (255, 255, 255, 0))
            rgba.putalpha(m)
            rgba.save(out)
        return self.pl.p.copy(out, "archive", out.name)

    def broll_visual(self, bid: str, ci: int, frames: int, k: int) -> dict | None:
        clips = self.broll_clips(bid)
        if not clips:
            return None
        used = self.broll_used.setdefault(ci, set())
        free = [c for c in clips if c["file"] not in used]
        if not free:
            return None
        c = min(free, key=lambda c: self.broll_used_all.get(c["file"], 0))
        self.last_broll = bid
        used.add(c["file"])
        self.broll_used_all[c["file"]] = self.broll_used_all.get(c["file"], 0) + 1
        self.pl.broll_sources[c["source"]["source_id"]] = c["source"]
        secs = frames / FPS
        start = round(max(0.0, min(c["seconds"] - secs - 0.02, (c["seconds"] - secs) / 2)), 2)
        drift = [[0.012, -0.006], [-0.012, 0.004], [0.0, -0.012], [0.008, 0.008]][k % 4]
        push = [[1.03, 1.1], [1.1, 1.03], [1.04, 1.09]][k % 3]
        return {"component": "broll", "shot": {"src": self.pl.p.copy(self.root / c["file"], "broll", Path(c["file"]).name),
                                               "width": 1920, "height": 1080, "startSec": start, "track": [], "sourceId": c["sourceId"]},
                "push": push, "drift": drift, "shows": (c.get("gemini") or {}).get("description", self.broll[bid]["show"])[:160]}

    # ------------------------------------------------------------ the fill
    def fill(self, a: int, b: int, ci: int, items: list[str], why: str, first_item: str | None = None,
             slow_region: str | None = None) -> list[tuple[dict, int, str, bool]]:
        """Shots for frames [a, b) of chapter ci. Returns (visual, frames, note, slow)."""
        out: list[tuple[dict, int, str, bool]] = []
        if b - a <= 0:
            return out
        stills = [s for s in self.chapter_stills(items)]
        if ci not in self.label_events:
            self.label_events[ci] = self.label_events_for(ci, self.pl.cfg["chapterItems"][str(ci)])
            self.anchor_events[ci] = self.broll_events_for(ci)
        t_a, t_b = a / FPS, b / FPS
        allowed = {s.file for s in stills}
        # events in the window
        evs = []
        for e in self.label_events[ci]:
            if t_a - 0.2 <= e["t"] - 0.5 and e["t"] < t_b - 1.6 and e["still"].file in allowed and not e.get("done"):
                evs.append({"t": max(t_a, e["t"] - 0.5), "kind": "label", "e": e})
        for e in self.anchor_events[ci]:
            if t_a - 0.2 <= e["t"] - 0.15 and e["t"] < t_b - 1.6 and not e.get("done"):
                evs.append({"t": max(t_a, e["t"] - 0.15), "kind": "broll", "e": e})
        if self.quotes_used.get(ci, 0) < 1:
            q = self.quotable(ci, t_a + 0.3, t_b - 2.2)
            if q and q[2] - q[1] <= 4.9 and not any(x["kind"] == "label" and q[1] - 0.6 <= x["e"]["t"] <= q[2] for x in evs):
                evs.append({"t": max(t_a, q[1] - 0.1), "kind": "quote", "q": q})
        evs.sort(key=lambda x: (x["t"], {"label": 0, "quote": 1}.get(x["kind"], 2)))
        # label clusters of one image share a run: b-roll events inside a cluster are dropped
        spans = []
        for x in evs:
            if x["kind"] != "label":
                continue
            f = x["e"]["still"].file
            if spans and spans[-1][0] == f and x["t"] - spans[-1][2] < CLUSTER_GAP:
                spans[-1][2] = x["t"]
            else:
                spans.append([f, x["t"], x["t"]])
        def in_other_cluster(x):
            return x["kind"] == "broll" and any(s0 - 0.3 <= x["t"] <= s1 + 2.0 for _, s0, s1 in spans)
        evs = [x for x in evs if not in_other_cluster(x)]
        # accept events with room for a shot before each
        starts: list[dict] = [{"t": t_a, "kind": "first" if first_item else "free"}]
        for x in evs:
            if x["t"] - starts[-1]["t"] < MIN_SHOT:
                if starts[-1]["kind"] == "free" and x["t"] - t_a < MIN_SHOT and len(starts) == 1:
                    starts[-1] = x  # an event right at the start takes the first shot
                continue
            if t_b - x["t"] < MIN_SHOT:
                continue
            starts.append(x)
        # split long stretches into free shots
        segs = []
        for i, s in enumerate(starts):
            end = starts[i + 1]["t"] if i + 1 < len(starts) else t_b
            L = end - s["t"]
            limit = 8.0 if (slow_region and s["kind"] == "first") else 4.9
            if L <= limit:
                segs.append((s, s["t"], end))
                continue
            n = max(2, math.ceil(L / TARGET))
            first_len = min(L / n * 1.15, 4.9) if s["kind"] in ("label", "broll") else L / n
            if slow_region and s["kind"] == "first":
                first_len = min(7.5, L - MIN_SHOT)
                n = 1 + max(1, math.ceil((L - first_len) / TARGET))
            segs.append((s, s["t"], s["t"] + first_len))
            rest = L - first_len
            m = max(1, round(rest / TARGET), math.ceil(rest / 4.9))
            for j in range(m):
                segs.append(({"t": s["t"] + first_len + rest * j / m, "kind": "free"}, s["t"] + first_len + rest * j / m,
                             s["t"] + first_len + rest * (j + 1) / m))
        # frames, exact
        bounds = [a] + [int(round(t1 * FPS)) for (_, _, t1) in segs[:-1]] + [b]
        run: dict | None = None  # current archive run: {"still", "views"}
        shown: list[tuple[int, int, Still | None]] = []
        k_broll = 0
        for i, (s, _, _) in enumerate(segs):
            fa, fb = bounds[i], bounds[i + 1]
            n = fb - fa
            if n <= 0:
                continue
            vis, note, slow = None, why, False
            kind = s["kind"]
            if kind == "label":
                e = s["e"]
                st: Still = e["still"]
                cont = run is not None and run["still"].file == st.file
                vf = None
                if cont or self.run_count(ci, st.file) < 2:
                    vf = self.fresh_view(ci, st, [st.detail(e["region"]["box"])], run["views"] if cont else [])
                if vf is not None and (cont or self.run_count(ci, st.file) < 2):
                    cam = {"from": self._grow(st, vf, 1.07), "to": vf}
                    at = max(0, int(round(e["t"] * FPS)) - fa)
                    box = e["region"]["box"]
                    area = (box[2] - box[0]) * (box[3] - box[1]) / max(1e-6, (vf[2] - vf[0]) * (vf[3] - vf[1]))
                    ann = [{"kind": "tag" if area > 0.45 else "arrow" if area < 0.03 else "circle", "box": box, "label": e["label"], "at": min(at, max(0, n - 20))}]
                    vis = self.archive_visual(st, cam, ann)
                    note = f"names '{e['label']}': {st.item} detail ({e['region']['what'][:40]}) with annotation"
                    e["done"] = True
                    if not cont:
                        self._new_run(ci, st)
                        run = {"still": st, "views": []}
                    run["views"].append(vf)
                    self._add_view(ci, st, vf)
            elif kind == "broll" and not (self.prev_was_broll and self.last_broll == s["e"]["broll"]):
                e = s["e"]
                vis = self.broll_visual(e["broll"], ci, n, k_broll)
                if vis:
                    k_broll += 1
                    note = f"says '{e['anchor']}': B-roll {e['broll']}"
                    e["done"] = True
                    run = None
            elif kind == "quote" and self.quotes_used.get(ci, 0) < 1:
                q = s["q"]
                self.quotes_used[ci] = 1
                acc = self.pl.cfg["breeds"].get(self.pl.cfg["chapterBreed"][ci], {}).get("accent")
                vis = {"component": "quote_card", "quote": q[0], **({"accent": acc} if acc else {})}
                note = f"pull line: '{q[0]}'"
                run = None
            elif kind == "first" and first_item:
                st = self.pick_still(ci, [x for x in stills if x.item == first_item], None) or None
                if st:
                    if slow_region:
                        reg = next((r for _, r in st.regions(self.drop.get(st.name, [])) if slow_region in r["what"].lower()), None)
                        view = self.fresh_view(ci, st, [st.detail(reg["box"]) if reg else st.wide()], [])
                        cam = {"from": self._grow(st, view, 1.35), "to": view} if view else None
                        slow = n > 6 * FPS
                    else:
                        view = self.fresh_view(ci, st, [st.wide()] + [st.detail(r["box"]) for _, r in st.regions(self.drop.get(st.name, []))], [])
                        cam = ({"from": self._grow(st, view, 1.08), "to": view} if self.views_used(ci, st.file) else
                               {"from": view, "to": Still.shrink(view, 0.9, tuple(st.subject))}) if view else None
                if st and cam:
                    vis = self.archive_visual(st, cam)
                    note = why
                    self._new_run(ci, st)
                    run = {"still": st, "views": [cam["to"]]}
                    self._add_view(ci, st, cam["to"])
            if vis is None:
                vis, note, run, k_broll = self.free_shot(ci, n, fa, stills, run, k_broll, why)
            out.append((vis, n, note, slow))
            self.prev_was_broll = vis.get("component") == "broll"
            shown.append((fa, fb, run["still"] if (run and vis.get("component") == "archive_photo") else None))
        # a label spoken while a shot of that image is up, with the region in view: the ring draws on that shot
        for x in evs:
            if x["kind"] != "label" or x["e"].get("done"):
                continue
            e = x["e"]
            tf = int(round(e["t"] * FPS))
            for j, (fa, fb, st) in enumerate(shown):
                if st is None or st.file != e["still"].file or not (fa <= tf < fb - 20):
                    continue
                vis = out[j][0]
                to, bx = vis["camera"]["to"], e["region"]["box"]
                inside = max(0.0, min(to[2], bx[2]) - max(to[0], bx[0])) * max(0.0, min(to[3], bx[3]) - max(to[1], bx[1]))
                if inside / ((bx[2] - bx[0]) * (bx[3] - bx[1])) < 0.8 or vis.get("annotations"):
                    continue
                area = (bx[2] - bx[0]) * (bx[3] - bx[1]) / max(1e-6, (to[2] - to[0]) * (to[3] - to[1]))
                vis["annotations"] = [{"kind": "tag" if area > 0.45 else "arrow" if area < 0.03 else "circle", "box": bx, "label": e["label"], "at": tf - fa}]
                out[j] = (vis, out[j][1], out[j][2] + f"; names '{e['label']}' (annotation)", out[j][3])
                e["done"] = True
                break
        return out

    def _grow(self, st: Still, v: list[float], k: float) -> list[float]:
        g = Still.shrink(v, k)
        if st.framing == "full":
            # keep inside the image
            wv, hv = g[2] - g[0], g[3] - g[1]
            if wv > 1 or hv > 1:
                return v
            x0 = min(max(0, g[0]), 1 - wv)
            y0 = min(max(0, g[1]), 1 - hv)
            return [round(x0, 4), round(y0, 4), round(x0 + wv, 4), round(y0 + hv, 4)]
        return g

    def _new_run(self, ci: int, st: Still):
        self.runs.setdefault(ci, {}).setdefault(st.file, []).append([])
        self.last_image = st.file

    def _add_view(self, ci: int, st: Still, v: list[float]):
        self.runs[ci][st.file][-1].append(v)

    def fresh_view(self, ci: int, st: Still, prefs: list[list[float]], run_views: list) -> list[float] | None:
        """The first of the preferred views (or a variant: panned left/right, tighter, wider) not used in the chapter."""
        used = self.views_used(ci, st.file) + run_views
        for v in prefs:
            cx, cy = (v[0] + v[2]) / 2, (v[1] + v[3]) / 2
            wpx = (v[2] - v[0]) * st.iw
            cands = [v, st._fit(cx - (v[2] - v[0]) * 0.3, cy, wpx), st._fit(cx + (v[2] - v[0]) * 0.3, cy, wpx)]
            for k in (0.72, 0.55):
                if wpx * k >= st.min_wpx():
                    dx = (v[2] - v[0]) * 0.22
                    cands += [st._fit(cx, cy, wpx * k), st._fit(cx - dx, cy, wpx * k), st._fit(cx + dx, cy, wpx * k)]
            cands.append(st._fit(cx, cy, wpx * 1.35))
            for c in cands:
                if not any(st.same_view(c, u) for u in used):
                    return c
        return None

    def is_reserved(self, ci: int, s: Still) -> bool:
        if s.item in self.reserved.get(ci, set()):
            return True
        return any(e["still"].file == s.file and not e.get("done") for e in self.label_events.get(ci, []))

    def pick_still(self, ci: int, cands: list[Still], avoid: str | None, free: bool = False) -> Still | None:
        ok = [s for s in cands if self.run_count(ci, s.file) < 2 and s.file != avoid]
        if free:
            # free shots leave images a cue or a spoken label still needs (one run kept for them)
            ok = [s for s in ok if not self.is_reserved(ci, s) or self.run_count(ci, s.file) == 0 and
                  not any(not self.is_reserved(ci, o) for o in ok)]
            ok = [s for s in ok if not (self.is_reserved(ci, s) and self.run_count(ci, s.file) >= 1)]
        if not ok:
            return None
        return min(ok, key=lambda s: (self.run_count(ci, s.file), sum(self.run_count(c, s.file) for c in self.runs), s.file))

    def card_image(self, ci: int, images: list[tuple[str, dict]]) -> dict | None:
        """The image a card shows: the breed's least-used image in this chapter, not one a cue needs."""
        if not images:
            return None
        def key(x):
            item, im = x
            return (item in self.reserved.get(ci, set()), self.run_count(ci, im["file"]), sum(self.run_count(c, im["file"]) for c in self.runs))
        return min(images, key=key)[1]

    def next_view(self, ci: int, st: Still, run_views: list) -> tuple[list, dict | None] | None:
        """A view of st not used in this chapter: a region detail by interest, or a focus pull, else None."""
        used = self.views_used(ci, st.file) + run_views
        regs = sorted(st.regions(self.drop.get(st.name, [])), key=lambda x: -x[1].get("interest", 3))
        for _, r in regs:
            v = st.detail(r["box"])
            if not any(st.same_view(v, u) for u in used):
                return v, None
        # a focus pull across two distant regions on a medium view
        if st.framing == "full" and len(regs) >= 2:
            a, b = regs[0][1]["box"], regs[1][1]["box"]
            cx = (a[0] + a[2] + b[0] + b[2]) / 4
            cy = (a[1] + a[3] + b[1] + b[3]) / 4
            v = st._fit(cx, cy, min(st.iw, st.ih * ASPECT) * 0.78)
            if not any(st.same_view(v, u) for u in used):
                return v, {"from": a, "to": b}
        return None

    def quotable(self, ci: int, t0: float, t1: float) -> tuple[str, float, float] | None:
        """A short emphasised script sentence that starts in [t0, t1)."""
        for ln in self.pl.lines:
            if ln["chapter"] != ci:
                continue
            ws, st = ln["text"].split(), ln["wordStarts"]
            # emphasised words come from the script markup (*word*); the spoken text has none
            emph = {w for m in re.findall(r"\*{1,2}([^*]+)\*{1,2}", ln.get("script") or "") for w in words(m)}
            sent, s0 = [], None
            for i, w in enumerate(ws):
                if s0 is None:
                    s0 = i
                sent.append(w)
                if re.search(r"[.?!]\*?$", w) or i == len(ws) - 1:
                    text = " ".join(sent)
                    ta = st[s0]
                    tb = st[i + 1] if i + 1 < len(st) else ln["end"]
                    n = len(sent)
                    names_breed = any(b.get("clipKey") and words(b["name"])[0] in words(text) for b in self.pl.cfg["breeds"].values())
                    if any(x in emph for x in words(text)) and n <= 9 and t0 - 0.3 <= ta < t1 and tb - ta >= 1.0 and not names_breed:
                        return text.replace("*", ""), ta, tb
                    sent, s0 = [], None
        return None

    def spoken(self, ci: int, t0: float, t1: float, max_words: int = 12) -> str | None:
        """The script words spoken during [t0, t1), exactly as written (at most max_words, from the first)."""
        out = []
        for ln in self.pl.lines:
            if ln["chapter"] != ci:
                continue
            for w, st in zip(ln["text"].split(), ln["wordStarts"]):
                if t0 - 0.1 <= st < t1 - 0.3:
                    out.append(w)
        if len(out) < 2:
            return None
        # start after a clause break in the first few words, and end on one, where the words allow
        for i in range(min(4, len(out) - 4)):
            if re.search(r"[,.;:?!]\*?$", out[i]):
                out = out[i + 1:]
                break
        out = out[:max_words]
        ends = [i for i, w in enumerate(out) if re.search(r"[,.;:?!]\*?$", w) and i >= 3]
        if ends:
            out = out[:ends[-1] + 1]
        if len(out) < 4:
            return None
        text = " ".join(out).replace("*", "").rstrip(",;:")
        if out[0][:1].islower():
            text = "…" + text  # starts mid-sentence
        if not re.search(r"[.?!]\*?$", out[-1]):
            text = text + "…"  # the sentence goes on into the next shot
        return None if re.search(r"\d", text) else text

    def free_shot(self, ci, n, fa, stills, run, k_broll, why):
        t = fa / FPS
        # continue an archive run (wide -> details), at most 3 shots per run
        if run is not None and len(run["views"]) < 3:
            nv = self.next_view(ci, run["still"], run["views"])
            if nv:
                v, rack = nv
                st = run["still"]
                cam = {"from": self._grow(st, v, 1.06), "to": v} if not rack else {"from": v, "to": Still.shrink(v, 0.96)}
                run["views"].append(cam["to"])
                self._add_view(ci, st, cam["to"])
                return self.archive_visual(st, cam, rack=rack), f"{st.item}: {'focus pull' if rack else 'detail'} ({why[:50]})", run, k_broll
        # a pull quote, once per chapter, when a short emphasised line starts now
        if self.quotes_used.get(ci, 0) < 1:
            q = self.quotable(ci, t, t + n / FPS)
            if q:
                self.quotes_used[ci] = self.quotes_used.get(ci, 0) + 1
                acc = self.pl.cfg["breeds"].get(self.pl.cfg["chapterBreed"][ci], {}).get("accent")
                return {"component": "quote_card", "quote": q[0], **({"accent": acc} if acc else {})}, f"pull quote: '{q[0]}'", None, k_broll
        # alternate: after archive -> B-roll of the chapter; after B-roll -> a new archive run
        want_broll = run is not None or self.last_image is None or k_broll == 0 or (fa // 97) % 3 == 0
        order = ["broll", "archive"] if want_broll else ["archive", "broll"]
        for kind in order:
            if kind == "archive":
                st = self.pick_still(ci, stills, run["still"].file if run else None, free=True)
                if st:
                    used = self.views_used(ci, st.file)
                    view = self.fresh_view(ci, st, [st.wide()] + [st.detail(r["box"]) for _, r in st.regions(self.drop.get(st.name, []))], [])
                    if view is None:
                        continue
                    to = Still.shrink(view, 0.9, tuple(st.subject)) if len(used) == 0 else self._grow(st, view, 1.0)
                    cam = {"from": view, "to": to} if len(used) == 0 else {"from": self._grow(st, view, 1.06), "to": view}
                    self._new_run(ci, st)
                    run = {"still": st, "views": [cam["to"]]}
                    self._add_view(ci, st, cam["to"])
                    return self.archive_visual(st, cam), f"{st.item}: wide ({why[:50]})", run, k_broll
            else:
                bids = [bid for bid, it in self.broll.items() if ci in it.get("chapters", [])]
                # the item whose words are spoken nearest to now goes first (B-roll follows the narration)
                def near(b):
                    ts = [e["t"] for e in self.anchor_events.get(ci, []) if e["broll"] == b]
                    return min([abs(x - t) for x in ts] or [999.0])
                bids.sort(key=lambda b: (sum(1 for c in self.broll_clips(b) if c["file"] in self.broll_used.get(ci, set())),
                                         round(near(b) / 10), sum(self.broll_used_all.get(c["file"], 0) for c in self.broll_clips(b))))
                if self.last_broll in bids and self.prev_was_broll:
                    bids.remove(self.last_broll)  # never the same subject twice in a row (two segments read as one long shot)
                for bid in bids:
                    vis = self.broll_visual(bid, ci, n, k_broll)
                    if vis:
                        return vis, f"B-roll {bid} ({why[:50]})", None, k_broll + 1
        # nothing left: the spoken clause on a type plate (script words)
        text = self.spoken(ci, t, t + n / FPS) or self.pl.clause_at(ci, t)[0]
        b = self.pl.cfg["breeds"].get(self.pl.cfg["chapterBreed"][ci], {})
        if re.search(r"\d", text):
            text = b.get("name") or text  # a number on screen needs a source note: the breed's name instead
        return {"component": "type_plate", "text": text, **({"accent": b["accent"]} if b.get("accent") else {})}, \
            f"type plate (no unused image or B-roll left; {why[:40]})", None, k_broll
