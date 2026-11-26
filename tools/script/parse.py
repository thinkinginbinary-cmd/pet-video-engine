"""Script reader: turns the owner's script (PDF or text) into chapters, paragraphs, spoken text and cues.

  tools/.venv/Scripts/python -I tools/script/parse.py projects/<name>/script.pdf

Markup (CLAUDE.md "Script format"): `# CHAPTER: title` starts a chapter; `[NAME: args]` is a cue (never
spoken, args split on `|`); `[PAUSE]` is real silence; `*word*` / `**word**` mark emphasis; an optional
`SPEAKER:` prefix names the voice. The reader knows no niche: which cue names exist is the pack's business.
Unknown cues are kept as cues and listed as warnings by the caller, never dropped silently.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

CHAPTER_RE = re.compile(r"^#\s*CHAPTER:\s*(.+)$", re.I)
CUE_RE = re.compile(r"\[([A-Z][A-Z0-9 _/-]*)(?::\s*(.*?))?\]", re.S)
SPEAKER_RE = re.compile(r"^([A-Z][A-Z ]{1,20}):\s+")


def pdf_text(pdf: Path) -> str:
    """The PDF's text with its line layout kept (plain extraction puts one word per line)."""
    import pypdf

    reader = pypdf.PdfReader(str(pdf))
    return "\n".join(p.extract_text(extraction_mode="layout") for p in reader.pages)


def normalize(raw: str) -> str:
    """One paragraph per line: chapter headings alone, wrapped lines joined, blank line = paragraph break."""
    out: list[str] = []
    cur: list[str] = []

    def flush():
        if cur:
            out.append(re.sub(r"\s+", " ", " ".join(cur)).strip())
            cur.clear()

    for line in raw.replace("\r", "").split("\n"):
        s = line.strip()
        if not s:
            flush()
            continue
        if CHAPTER_RE.match(s):
            flush()
            out.append(s)
            continue
        if cur and cur[-1].endswith("-") and not cur[-1].endswith(" -") and s[:1].islower():
            cur[-1] = cur[-1][:-1] + "-" + s  # a hyphenated word broken over two lines: keep the hyphen, no space
            cur[-1] = cur[-1].replace("- ", "-")
            continue
        cur.append(s)
    flush()
    # A cue that only opens on one paragraph and closes on the next would be a PDF break inside it: rejoin.
    fixed: list[str] = []
    for p in out:
        if fixed and fixed[-1].count("[") > fixed[-1].count("]"):
            fixed[-1] += " " + p
        else:
            fixed.append(p)
    return "\n\n".join(fixed) + "\n"


def _items(par: str) -> list[dict]:
    """A paragraph as an ordered list of text runs, cues and pauses."""
    items: list[dict] = []
    pos = 0
    for m in CUE_RE.finditer(par):
        if m.start() > pos:
            items.append({"kind": "text", "text": par[pos : m.start()]})
        name = m.group(1).strip().upper()
        if name == "PAUSE":
            items.append({"kind": "pause"})
        else:
            args = [a.strip() for a in (m.group(2) or "").split("|")] if m.group(2) else []
            items.append({"kind": "cue", "name": name, "args": args})
        pos = m.end()
    if pos < len(par):
        items.append({"kind": "text", "text": par[pos:]})
    cleaned = []
    for it in items:
        if it["kind"] == "text":
            t = re.sub(r"\s+", " ", it["text"])
            if not t.strip():
                continue
            it["text"] = t
        cleaned.append(it)
    return cleaned


def spoken(text: str) -> str:
    """What the narrator says: emphasis marks removed, spacing tidied."""
    t = re.sub(r"\*{1,2}([^*]+?)\*{1,2}", r"\1", text)
    t = t.replace("*", "")
    return re.sub(r"\s+", " ", t).strip()


def parse(norm: str) -> dict:
    chapters: list[dict] = []
    for par in [p.strip() for p in norm.split("\n\n") if p.strip()]:
        m = CHAPTER_RE.match(par)
        if m:
            chapters.append({"title": m.group(1).strip(), "paragraphs": []})
            continue
        if not chapters:
            chapters.append({"title": "", "paragraphs": []})
        speaker = None
        sm = SPEAKER_RE.match(par)
        if sm and sm.group(1).strip() not in {"HIGHLIGHT"}:
            speaker, par = sm.group(1).strip(), par[sm.end() :]
        chapters[-1]["paragraphs"].append({"speaker": speaker, "items": _items(par)})
    return {"chapters": chapters}


def load(path: Path) -> tuple[str, dict]:
    """(normalized text, parsed script). A PDF is normalized; a .txt/.md is taken as already one paragraph per block."""
    raw = pdf_text(path) if path.suffix.lower() == ".pdf" else path.read_text(encoding="utf-8")
    norm = normalize(raw)
    return norm, parse(norm)


if __name__ == "__main__":
    norm, doc = load(Path(sys.argv[1]))
    print(json.dumps(doc, ensure_ascii=False, indent=1))
