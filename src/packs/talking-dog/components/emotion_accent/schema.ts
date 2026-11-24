/**
 * emotion_accent — comic emotion marks pinned to the dog's head.
 *
 * Purpose: the [ANGRY], [CONFUSED] and [SHOCK] cues. Drawn in an anime-comic
 * style and pinned to the head with the tracking pin, so they move with it:
 * - angry: a red cross-shaped "popping vein" at the top corner of the head, throbbing;
 * - confused: two or three ? marks floating above the head, bobbing and rotating;
 * - shock: white and yellow burst lines shooting out around the head, plus a "!".
 *
 * Example payload: { component: "emotion_accent", kind: "confused", fromFrame: 0 }
 */
import { z } from "zod";

export const emotionAccentSchema = z.object({
  kind: z.enum(["angry", "confused", "shock"]),
  fromFrame: z.number().int().nonnegative().optional(),
  toFrame: z.number().int().positive().optional(),
});

export type EmotionAccentProps = z.infer<typeof emotionAccentSchema>;
