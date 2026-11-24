/**
 * The "camera" on footage: handheld drift plus an optional hard punch-in.
 *
 * Drift (BUILD_GUIDE section 5): about 0.5 to 1.5% scale wobble and 2 to 6 px of
 * movement, from smooth noise seeded by the shot, so the same project always
 * renders the same video (never random per render).
 *
 * Punch-in: a hard cut (no zoom animation) to 130% on the focus point, landing on
 * an exact frame.
 */
import type React from "react";

/** Stable 0..1 number from a string. */
export const hash01 = (s: string, salt = 0): number => {
  let h = 2166136261 ^ salt;
  for (let i = 0; i < s.length; i++) {
    h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  }
  return (h >>> 0) / 2 ** 32;
};

/** Smooth noise in -1..1: three slow sine waves with phases taken from the seed. */
export const smoothNoise = (seed: string, channel: number, t: number): number => {
  const freqs = [0.31, 0.53, 0.97];
  const amps = [0.55, 0.3, 0.15];
  let v = 0;
  for (let k = 0; k < 3; k++) {
    v += amps[k] * Math.sin(2 * Math.PI * (freqs[k] * t + hash01(seed, channel * 7 + k)));
  }
  return v;
};

export type Camera = {
  /** Total scale and the screen point it scales around. */
  scale: number;
  originX: number;
  originY: number;
  /** Extra movement in screen px. */
  dx: number;
  dy: number;
};

/** Handheld drift for a frame. Sizes are given for 1080p and scale with the frame height. */
export const driftAt = (seed: string, frame: number, fps: number, W: number, H: number): Camera => {
  const t = frame / fps;
  const px = 5 * (H / 1080);
  return {
    scale: 1.01 + 0.005 * smoothNoise(seed, 3, t),
    originX: W / 2,
    originY: H / 2,
    dx: px * smoothNoise(seed, 1, t),
    dy: px * smoothNoise(seed, 2, t),
  };
};

/** Where a screen point lands after a camera move. */
export const applyCamera = (c: Camera, x: number, y: number) => ({
  x: c.originX + c.dx + c.scale * (x - c.originX),
  y: c.originY + c.dy + c.scale * (y - c.originY),
});

/** CSS for an element whose content should move with the camera. */
export const cameraStyle = (c: Camera): React.CSSProperties => ({
  transformOrigin: `${c.originX}px ${c.originY}px`,
  translate: `${c.dx}px ${c.dy}px`,
  scale: String(c.scale),
});
