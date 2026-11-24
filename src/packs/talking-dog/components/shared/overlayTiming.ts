/**
 * Overlay in/out motion from the theme: in over about 150 ms with a small
 * overshoot, out over about 100 ms. Frames are beat frames.
 */
import { interpolate } from "remotion";
import { motion, msToFrame } from "../../theme";

export type OverlayWindow = { fromFrame?: number; toFrame?: number };

export const overlayPop = (frame: number, fps: number, beatFrames: number, w: OverlayWindow) => {
  const from = w.fromFrame ?? 0;
  const to = Math.min(w.toFrame ?? beatFrames, beatFrames);
  const inF = Math.max(2, msToFrame(motion.overlayInMs, fps));
  const outF = Math.max(2, msToFrame(motion.exitMs, fps));
  if (frame < from || frame >= to) return { visible: false, scale: 0, local: frame - from };
  const scaleIn = interpolate(frame, [from, from + inF * 0.6, from + inF], [0.4, motion.overlayOvershootScale, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  // Only exit early if the overlay ends before the beat does; otherwise the cut is the exit.
  const scaleOut = to < beatFrames
    ? interpolate(frame, [to - outF, to], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })
    : 1;
  return { visible: true, scale: scaleIn * scaleOut, local: frame - from };
};
