/**
 * red_circle — hand-drawn red ring that draws itself.
 *
 * Purpose: the [CIRCLE] cue. Points at the thing the dog is upset about (the
 * empty bowl, the treat jar). A slightly wobbly, marker-style red loop draws
 * itself around a point in about 300 ms, overshooting its start a little like a
 * real pen stroke, then holds. The wobble comes from the seed, so it is the same
 * on every render.
 *
 * Example payload: { component: "red_circle", x: 0.5, y: 0.6, radius: 0.18, fromFrame: 6 }
 */
import { z } from "zod";

export const redCircleSchema = z.object({
  /** Centre, as fractions of the frame. */
  x: z.number().min(0).max(1),
  y: z.number().min(0).max(1),
  /** Radius as a fraction of the frame height. */
  radius: z.number().min(0.03).max(0.5),
  /** Beat frame the stroke starts on. */
  fromFrame: z.number().int().nonnegative().optional(),
  seed: z.string().optional(),
});

export type RedCircleProps = z.infer<typeof redCircleSchema>;
