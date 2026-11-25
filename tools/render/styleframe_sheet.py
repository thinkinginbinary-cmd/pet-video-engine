"""Puts the rendered breed-doc style frames side by side in one image for review.

  tools/.venv/Scripts/python -I tools/render/styleframe_sheet.py out/style-frames-v3

Reads the frame order from src/packs/breed-doc/test/styleframes.json and writes <dir>/all-frames.png:
4 frames per row at half size, each with a numbered caption naming the frame and its mode.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[2]
FONT = ROOT / "public" / "fonts" / "IBMPlexMono-Medium.ttf"
TW, TH, CAP, GAP, COLS = 960, 540, 64, 24, 4
BG, FG, DIM = (15, 13, 10), (237, 230, 216), (166, 157, 141)


def main(argv: list[str]) -> int:
    folder = ROOT / (argv[0] if argv else "out/style-frames-v3")
    frames = json.loads((ROOT / "src/packs/breed-doc/test/styleframes.json").read_text(encoding="utf-8"))
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype(str(FONT), 24)
    small = ImageFont.truetype(str(FONT), 18)
    rows = (len(frames) + COLS - 1) // COLS
    W = COLS * TW + (COLS + 1) * GAP
    H = rows * (TH + CAP) + (rows + 1) * GAP
    sheet = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(sheet)
    for i, f in enumerate(frames):
        png = folder / f"{f['id']}.png"
        x = GAP + (i % COLS) * (TW + GAP)
        y = GAP + (i // COLS) * (TH + CAP + GAP)
        if png.exists():
            img = cv2.cvtColor(cv2.imread(str(png)), cv2.COLOR_BGR2RGB)
            sheet.paste(Image.fromarray(cv2.resize(img, (TW, TH), interpolation=cv2.INTER_AREA)), (x, y))
        else:
            draw.rectangle([x, y, x + TW, y + TH], outline=DIM)
            draw.text((x + 20, y + 20), "not rendered", font=small, fill=DIM)
        mode = f["visual"].get("mode") or ("power" if f["visual"]["component"] == "rank_reveal" else "archive")
        mode_txt = "POWER MODE" if mode == "power" else "FIELD ARCHIVE"
        draw.text((x, y + TH + 16), f"{i + 1}  {f['id']}", font=font, fill=FG)
        draw.text((x + TW, y + TH + 20), mode_txt, font=small, fill=(178, 58, 40) if mode == "power" else DIM, anchor="ra")
    out = folder / "all-frames.png"
    sheet.save(out)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
