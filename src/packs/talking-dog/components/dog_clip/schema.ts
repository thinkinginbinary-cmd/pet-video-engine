/**
 * dog_clip — plays a library clip of the dog.
 *
 * Purpose: the main shot of the video. Every frame has handheld drift (a slow,
 * smooth wobble of about 1% scale and a few px, the same every render) so the
 * picture is never fully static. An optional punch-in is a hard cut to 130% on
 * the dog's head (focus point from the tracking data) on an exact frame, usually
 * the frame of a **big emphasis** word or a [PUNCH] cue. Optional grade: normal,
 * or villain (darker, punchier colour for villain-arc lines).
 *
 * Vertical clips sit on a blurred, scaled copy of themselves to fill 16:9.
 * The clip provides the tracking pin that overlays follow.
 * A beat may show at most 5 seconds of a clip (CLAUDE.md).
 *
 * Example payload:
 *   { component: "dog_clip", shot: {...from prepare.py...}, punchAtFrame: 36, grade: "normal" }
 */
import { z } from "zod";
import { shotSchema } from "../shared/shot";

export const dogClipSchema = z.object({
  shot: shotSchema,
  /** Beat frame of the hard cut to 130%. Omit for no punch-in. */
  punchAtFrame: z.number().int().nonnegative().optional(),
  grade: z.enum(["normal", "villain"]).optional(),
});

export type DogClipProps = z.infer<typeof dogClipSchema>;

export const PUNCH_SCALE = 1.3;
