"""Makes the paper texture the breed-doc "Field Archive" look prints its graphics on.

Own work, generated from a fixed seed (no third-party files), released as CC0.
Output: public/overlays/paper/paper_0.png (1920x1080, near-white, meant for mix-blend-mode: multiply
over the paper colour): soft blotches (uneven ink absorption), fine fibres, and a few specks.
Run: tools/.venv/Scripts/python.exe -I tools/render/make_paper.py
"""
from pathlib import Path

import cv2
import numpy as np

OUT = Path(__file__).resolve().parents[2] / "public" / "overlays" / "paper"
W, H = 1920, 1080


def noise(rng: np.random.Generator, scale: int) -> np.ndarray:
    small = rng.normal(0, 1, (H // scale + 2, W // scale + 2))
    return cv2.resize(small, (W, H), interpolation=cv2.INTER_CUBIC)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(20261125)
    # Blotches: several octaves of smooth noise.
    blot = 0.55 * noise(rng, 240) + 0.3 * noise(rng, 90) + 0.15 * noise(rng, 30)
    blot = blot / blot.std()
    # Fibres: short streaks, mostly horizontal (the paper's grain direction).
    fib = rng.normal(0, 1, (H, W)).astype(np.float32)
    k = np.zeros((1, 23), np.float32)
    k[0, :] = 1 / 23
    fib = cv2.filter2D(fib, -1, k)
    fib = cv2.GaussianBlur(fib, (0, 0), 0.6)
    fib = fib / fib.std()
    # Fine tooth.
    tooth = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 0.7)
    tooth = tooth / tooth.std()
    img = 238 - 3.2 * blot - 3.5 * fib - 3 * tooth
    # Specks: a few small dark flecks.
    for _ in range(140):
        x, y = int(rng.integers(0, W)), int(rng.integers(0, H))
        r = float(rng.uniform(0.6, 1.8))
        cv2.circle(img, (x, y), int(round(r)), float(rng.uniform(170, 215)), -1, lineType=cv2.LINE_AA)
    img = cv2.GaussianBlur(img, (0, 0), 0.5)
    cv2.imwrite(str(OUT / "paper_0.png"), np.clip(img, 0, 255).astype(np.uint8))
    print(f"wrote {OUT / 'paper_0.png'}")


if __name__ == "__main__":
    main()
