"""Makes the film-grain tiles the breed-doc finishing layer cycles through.

Own work, generated from a fixed seed (no third-party files), released as CC0.
Output: public/overlays/grain/grain_0.png ... grain_7.png (512x512, grey noise around mid-grey,
softened a little so it reads as film grain rather than digital noise).
Run: tools/.venv/Scripts/python.exe -I tools/render/make_grain.py
"""
from pathlib import Path

import cv2
import numpy as np

OUT = Path(__file__).resolve().parents[2] / "public" / "overlays" / "grain"
TILES, SIZE = 8, 512


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(20261125)
    for i in range(TILES):
        # Built on a 3x3 tiling and cropped to the middle, so each tile repeats without a seam.
        fine = np.tile(rng.normal(0, 1, (SIZE, SIZE)), (3, 3))
        coarse = cv2.resize(np.tile(rng.normal(0, 1, (SIZE // 2, SIZE // 2)), (3, 3)), (3 * SIZE, 3 * SIZE),
                            interpolation=cv2.INTER_CUBIC)
        g = cv2.GaussianBlur(0.75 * fine + 0.45 * coarse, (0, 0), 0.65)[SIZE:2 * SIZE, SIZE:2 * SIZE]
        g = g / g.std() * 38 + 128
        cv2.imwrite(str(OUT / f"grain_{i}.png"), np.clip(g, 0, 255).astype(np.uint8))
    print(f"wrote {TILES} tiles to {OUT}")


if __name__ == "__main__":
    main()
