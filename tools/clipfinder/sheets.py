"""Contact sheets: a grid of thumbnails with labels, for the owner to eyeball."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .config import CLIPS, ROOT

FONT = ROOT / "public" / "fonts" / "Montserrat-Variable.ttf"


def _font(size: int):
    try:
        f = ImageFont.truetype(str(FONT), size)
        try:
            f.set_variation_by_axes([700])  # bold
        except Exception:
            pass
        return f
    except Exception:
        return ImageFont.load_default()


def contact_sheet(shots: list[dict], title: str, dest: Path, cols: int = 6, cell_w: int = 300,
                  label=lambda m: m["shot_id"]) -> Path:
    cell_h = int(cell_w * 9 / 16)
    pad, cap_h, head = 8, 44, 60
    rows = max(1, (len(shots) + cols - 1) // cols)
    W = cols * (cell_w + pad) + pad
    H = head + rows * (cell_h + cap_h + pad) + pad
    sheet = Image.new("RGB", (W, H), (24, 24, 28))
    d = ImageDraw.Draw(sheet)
    d.text((pad + 4, 14), title, fill=(255, 214, 10), font=_font(26))
    f = _font(13)
    for i, m in enumerate(shots):
        r, c = divmod(i, cols)
        x = pad + c * (cell_w + pad)
        y = head + r * (cell_h + cap_h + pad)
        d.rectangle([x, y, x + cell_w, y + cell_h], fill=(0, 0, 0))
        tp = CLIPS / m["source_id"] / "shots" / m["files"]["thumb"]
        if tp.exists():
            im = Image.open(tp).convert("RGB")
            im.thumbnail((cell_w, cell_h))
            sheet.paste(im, (x + (cell_w - im.width) // 2, y + (cell_h - im.height) // 2))
        if m.get("track") and m["track"].get("frames"):
            # show the estimated head point (helps check the tracker)
            row = m["track"]["frames"][len(m["track"]["frames"]) // 2]
            im_w, im_h = (min(cell_w, cell_h * m["width"] / m["height"]), min(cell_h, cell_w * m["height"] / m["width"]))
            ox, oy = x + (cell_w - im_w) / 2, y + (cell_h - im_h) / 2
            hx, hy = ox + row[0] * im_w, oy + row[1] * im_h
            d.ellipse([hx - 5, hy - 5, hx + 5, hy + 5], outline=(57, 255, 20), width=2)
            d.rectangle([ox + row[2] * im_w, oy + row[3] * im_h, ox + row[4] * im_w, oy + row[5] * im_h],
                        outline=(255, 214, 10), width=1)
        lines = label(m).split("\n")[:2]
        for j, ln in enumerate(lines):
            d.text((x + 2, y + cell_h + 4 + j * 18), ln[:46], fill=(230, 230, 230), font=f)
    dest.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(dest, quality=88)
    return dest
