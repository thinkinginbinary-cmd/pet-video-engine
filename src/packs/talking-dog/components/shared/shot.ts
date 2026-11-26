/**
 * Shared shot data and layout for every component that shows footage.
 *
 * A shot reference is filled in before rendering (tools/render/prepare.py) from the
 * library's metadata JSON: the media file under public/, its size, where in the
 * file the beat starts, and the precomputed tracking rows for exactly the frames
 * the beat uses. Components never read files or the network themselves.
 */
import { z } from "zod";

/** CLAUDE.md: every downloaded clip segment used in a video is at most 5 seconds. */
export const MAX_CLIP_SECONDS = 5;

/** One tracking row per output frame: head_x, head_y, box_x1, box_y1, box_x2, box_y2 (all 0..1 of the source frame). */
export const trackRowSchema = z.array(z.number()).length(6);

export const shotSchema = z.object({
  /** Path under public/, e.g. "media/test-30s/clips/instagram-Df136XbywZK_03.mp4". */
  src: z.string().min(1),
  /** Size of the source frame (track values are fractions of it). */
  width: z.number().int().positive(),
  height: z.number().int().positive(),
  /** Where in the media file the beat starts, in seconds. */
  startSec: z.number().nonnegative(),
  /** Tracking rows for the beat's frames, starting at startSec (30 per second). Empty = no tracking. */
  track: z.array(trackRowSchema),
  /** Who made it, shown nowhere on screen; kept so the beat report and credits can be checked. */
  sourceId: z.string().optional(),
  /** Sharpness score at a 1080 short side, and the native frame size (tools/clipfinder/quality.py). */
  quality: z.object({ sharpness: z.number().nonnegative(), width: z.number().int(), height: z.number().int() }).optional(),
});

export type Shot = z.infer<typeof shotSchema>;

/** A still image (a frame taken from a shot) for freeze frames and comic panels. */
export const stillSchema = z.object({
  src: z.string().min(1),
  width: z.number().int().positive(),
  height: z.number().int().positive(),
});
export type Still = z.infer<typeof stillSchema>;

export type Layout = {
  /** cover = fills the frame; contain-blur = sharp copy in the middle on a blurred, scaled copy of itself. */
  mode: "cover" | "contain-blur";
  x: number;
  y: number;
  w: number;
  h: number;
};

/** Horizontal footage fills the frame; vertical or square footage sits on a blurred copy of itself. */
export const layoutFor = (sw: number, sh: number, W: number, H: number): Layout => {
  if (sw / sh >= 1.3) {
    const s = Math.max(W / sw, H / sh);
    const w = sw * s;
    const h = sh * s;
    return { mode: "cover", x: (W - w) / 2, y: (H - h) / 2, w, h };
  }
  const s = H / sh;
  const w = sw * s;
  return { mode: "contain-blur", x: (W - w) / 2, y: 0, w, h: H };
};

/** The tracking row for a beat frame (holds the last row if the track is shorter). */
export const trackRow = (track: number[][], frame: number): number[] | null => {
  if (track.length === 0) return null;
  return track[Math.max(0, Math.min(track.length - 1, frame))];
};
