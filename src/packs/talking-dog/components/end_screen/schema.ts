/**
 * end_screen — the last 20 seconds.
 *
 * Purpose: leaves clean space where YouTube places its end-screen elements (two
 * video boxes on the left and right, a subscribe circle in the middle), with the
 * dog clips playing behind (several clips in turn, each at most 5 s), softened so
 * the elements stand out. Comic frames mark the spaces; no words are added (every
 * on-screen word must come from the script). showGuides tints the spaces (drafts).
 *
 * Example payload: { component: "end_screen", shots: [{...}, {...}, {...}, {...}], showGuides: true }
 */
import { z } from "zod";
import { shotSchema } from "../shared/shot";

export const endScreenSchema = z.object({
  /** Clips shown in turn behind the end screen, each for at most 5 s. */
  shots: z.array(shotSchema).min(1),
  /** Frames each clip is shown (at most 150 = 5 s at 30 fps). */
  framesPerShot: z.number().int().positive().max(150).optional(),
  showGuides: z.boolean().optional(),
});

export type EndScreenProps = z.infer<typeof endScreenSchema>;

/**
 * Safe zones as fractions of the frame. YouTube's end-screen elements must sit
 * inside the frame; these match the common two-videos-plus-subscribe layout.
 */
export const END_SCREEN_ZONES = [
  { kind: "video", x: 0.06, y: 0.3, w: 0.36, h: 0.36 },
  { kind: "video", x: 0.58, y: 0.3, w: 0.36, h: 0.36 },
  { kind: "subscribe", x: 0.44, y: 0.72, w: 0.12, h: 0.213 },
] as const;
