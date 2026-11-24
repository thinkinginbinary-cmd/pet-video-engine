/**
 * thought_bubble — what the dog is thinking.
 *
 * Purpose: THINK: lines. A white comic thought cloud (or a dashed callout box)
 * beside the dog's head, joined to it by a trail of little puffs, with the
 * thought popping in word by word. It follows the tracking pin, so it moves with
 * the head. The text is the THINK: line from the script, word for word. The
 * planner pairs it with a clip where the dog holds still.
 *
 * Example payload: { component: "thought_bubble", text: "She thinks I forgot.", fromFrame: 4 }
 */
import { z } from "zod";

export const thoughtBubbleSchema = z.object({
  text: z.string().min(1),
  style: z.enum(["cloud", "callout"]).optional(),
  fromFrame: z.number().int().nonnegative().optional(),
  toFrame: z.number().int().positive().optional(),
  /** Frames between words appearing (default 3). */
  wordGapFrames: z.number().int().min(0).max(15).optional(),
});

export type ThoughtBubbleProps = z.infer<typeof thoughtBubbleSchema>;
