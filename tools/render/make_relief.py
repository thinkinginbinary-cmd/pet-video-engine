"""Terrain texture for origin_map: Natural Earth 1:50m Shaded Relief (public domain, naturalearthdata.com).

  tools/.venv/Scripts/python -I tools/render/make_relief.py cache/naturalearth/sr50m/SR_50M.tif

Download SR_50M.zip from https://naciscdn.org/naturalearth/50m/raster/SR_50M.zip into cache/naturalearth/
and unzip it there (D: drive, gitignored). The raster is equirectangular, -180..180 by 90..-90, the same
projection origin_map draws in, so it lines up with the country outlines as is.

Writes public/overlays/map/relief_world.jpg: greyscale, flat ground white, so the map multiplies it over
the land (mountains darken the paper, plains leave it as it is).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "public" / "overlays" / "map" / "relief_world.jpg"


def main(src: str) -> int:
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(src).convert("L")
    a = np.asarray(im, dtype=np.float32)
    # Natural Earth's flat land sits near the top of the range; set the common value to white and
    # stretch the shading below it, so plains print as clean paper and only relief darkens it.
    flat = float(np.percentile(a, 92))
    out = np.clip(255 - (flat - a) * 1.35, 0, 255).astype(np.uint8)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(out, "L").save(OUT, quality=82, optimize=True)
    print(f"wrote {OUT} ({im.width}x{im.height}, {OUT.stat().st_size / 1e6:.1f} MB), flat level {flat:.0f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
