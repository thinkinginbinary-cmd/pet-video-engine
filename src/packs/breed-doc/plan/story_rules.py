"""Story blueprint rules (BUILD_GUIDE section 14), shared by the script check (before voicing) and the story check
(after voicing). Plain text heuristics, no network, nothing tied to one video: they report, they never rewrite.
"""
from __future__ import annotations

import re

FILLER = ["without further ado", "let's dive in", "let's get into it", "in this video", "before we begin", "make sure to subscribe",
          "smash that like", "let's get started", "stay tuned", "don't forget to subscribe", "hit the bell"]
TEASE = re.compile(r"\?|\b(but|until|next|wait|one more|still|yet|what happened|why|the real|turns out|we'll get to|later|"
                   r"except|unless|nobody|no one|never|something else|the worst|the strangest)\b", re.I)
LOOP = re.compile(r"\b(we'll get to|later|i promised|by the end|stay with me|one of them|you'll see|i'll show you|"
                  r"at the end|before this video ends|more on that)\b", re.I)
TWIST = re.compile(r"\b(but|actually|turns out|in fact|the truth|here's the thing|it wasn't|except|surprisingly|"
                   r"the real reason|what nobody|not what|the opposite|instead)\b", re.I)
NUM_RE = re.compile(r"\b\d[\d,.]*\b")
WORDNUM = re.compile(r"\b(thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion)\b", re.I)
STOP = {"there", "their", "about", "where", "which", "would", "people", "these", "those", "other", "every", "being", "after",
        "before", "still", "could", "should", "thing", "things", "something", "anyone", "really", "right", "first", "years",
        "almost", "nobody", "somebody", "always", "never", "while", "because", "through", "around", "little", "maybe"}

# Spellings a text-to-speech voice tends to misread: write them as they should sound.
TTS_TRAPS = [
    (re.compile(r"\bc\.\s?\d{3,4}\b"), "c. before a year"),
    (re.compile(r"~\s?\d"), "~ before a number"),
    (re.compile(r"\b\d+(\.\d+)?\s?%"), "% sign"),
    (re.compile(r"\b\d+(\.\d+)?\s?[-–]\s?\d+(\.\d+)?\s?(kg|cm|lb|lbs|in|m|km)\b", re.I), "a range with a unit"),
    (re.compile(r"\b(kg|cm|lbs?|psi)\b", re.I), "an abbreviated unit"),
    (re.compile(r"\b([A-Z]\.){2,}"), "initials with dots"),
    (re.compile(r"\b\d{1,2}(st|nd|rd|th)\s?-\s?century\b", re.I), "a hyphenated century"),
    (re.compile(r"&"), "&"),
    (re.compile(r"\bvs\.?\b", re.I), "vs"),
]


def fmt(t: float) -> str:
    return f"{int(t // 60)}:{int(t % 60):02d}"


ABBREV = re.compile(r"\b(St|Mr|Mrs|Dr|Mt|vs|c|ca|No)\.$", re.I)


def sentences(text: str) -> list[str]:
    """Sentences, without breaking after abbreviations like "St." or "c."."""
    out: list[str] = []
    for part in re.split(r"(?<=[.!?])\s+", text):
        part = part.strip()
        if not part:
            continue
        if out and ABBREV.search(out[-1]):
            out[-1] += " " + part
        else:
            out.append(part)
    return out


def words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z]{5,}", text.lower()) if w not in STOP]


def open_loops(cold_text: str) -> list[str]:
    """Teaser sentences in the cold open ("We'll get to that." joins the sentence it points back to)."""
    merged: list[str] = []
    for x in sentences(cold_text):
        if merged and len(x.split()) <= 5 and LOOP.search(x):
            merged[-1] += " " + x
        else:
            merged.append(x)
    return [s for s in merged if LOOP.search(s)]


def payoff_words(loop: str, later_text: str) -> list[str]:
    later = later_text.lower()
    return [k for k in dict.fromkeys(words(loop)) if k in later]


def is_tease(sentence: str) -> bool:
    return bool(TEASE.search(sentence))


def find_twist(lines: list[dict], total: float, window: float = 60.0) -> str:
    """A reversal near the 70% mark: a line with reversal words, or a reveal (a line that follows a [PAUSE] and
    carries *emphasis* in the script). Lines carry start/text, and gapBefore/script when they come from voice.py."""
    t70 = total * 0.7
    near = sorted((ln for ln in lines if abs(ln["start"] - t70) < window), key=lambda ln: abs(ln["start"] - t70))
    for ln in near:
        if ln.get("gapBefore") == "pause" and "*" in ln.get("script", ""):
            return ln["text"]
    for ln in near:
        if TWIST.search(ln["text"]):
            return ln["text"]
    return ""


def returns_to_open(cold_text: str, finale_text: str) -> list[str]:
    """Distinctive words of the cold open that come back in the finale (the opening image returns)."""
    fin = finale_text.lower()
    counts: dict[str, int] = {}
    for w in words(cold_text):
        counts[w] = counts.get(w, 0) + 1
    return [w for w in counts if w in fin]


def filler(text: str) -> list[str]:
    low = text.lower()
    return [f for f in FILLER if f in low]


YEAR = re.compile(r"^(1[0-9]{3}|20[0-9]{2})s?$")


def has_number(sentence: str) -> bool:
    """A figure that needs a source. Plain years ("in 1900", "the 1850s") and "hundred years" don't count."""
    nums = [n for n in NUM_RE.findall(sentence) if not YEAR.match(n.rstrip(".,"))]
    wn = [w for w in WORDNUM.findall(sentence) if not re.search(rf"\b{w}\s+years\b", sentence, re.I) or w.lower() not in ("hundred", "thousand")]
    return bool(nums or wn)


def tts_traps(sentence: str) -> list[str]:
    hits = []
    for rx, _why in TTS_TRAPS:
        m = rx.search(sentence)
        if m:
            hits.append(m.group(0).strip())
    return hits
