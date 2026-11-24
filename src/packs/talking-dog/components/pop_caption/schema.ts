/**
 * pop_caption — word-by-word caption track.
 *
 * Purpose: shows the voiceover as big comic captions, 1 to 3 words at a time,
 * each word popping in (80% -> 105% -> 100% over 3 frames) on the exact frame
 * it is spoken (word start times come from alignment). The colour tells the
 * viewer who is talking: the dog is white, humans are light blue or soft pink.
 * Emphasis words (*word*) are yellow; big emphasis words (**word**) are neon
 * green and always get their own group so they land alone. [TILT] lines tilt
 * -3 / +3 degrees, alternating sign. Every word must come from the script.
 *
 * This schema is both the component's props and the planner's output contract.
 */
import { z } from "zod";

export const captionWordSchema = z.object({
  /** The word exactly as written in the script (punctuation attached). */
  text: z.string().min(1),
  startMs: z.number().nonnegative(),
  endMs: z.number().nonnegative(),
  /** none = white/speaker colour, emphasis = *word* yellow, big = **word** neon green. */
  emphasis: z.enum(["none", "emphasis", "big"]).optional(),
});

export const captionLineSchema = z.object({
  /** "DOG" or the human's tag from the script (HUMAN, MOM, ...). */
  speaker: z.string().min(1),
  /** True when the script line carries [TILT]. */
  tilt: z.boolean().optional(),
  /**
   * Where the caption sits, as fractions of the frame (0..1). Later this comes
   * from the tracking box so it sits beside the head and never covers the eyes
   * or mouth. Defaults to the upper-middle third.
   */
  anchor: z
    .object({ x: z.number().min(0).max(1), y: z.number().min(0).max(1) })
    .optional(),
  /** Widest the caption may be, as a fraction of the frame width (narrow when it sits beside a vertical clip). */
  maxWidth: z.number().min(0.1).max(1).optional(),
  words: z.array(captionWordSchema).min(1),
});

export const popCaptionSchema = z.object({
  lines: z.array(captionLineSchema),
  /** 1 to 3 words on screen at once. Default 3. */
  maxWordsPerGroup: z.number().int().min(1).max(3).optional(),
});

export type CaptionWord = z.infer<typeof captionWordSchema>;
export type CaptionLine = z.infer<typeof captionLineSchema>;
export type PopCaptionProps = z.infer<typeof popCaptionSchema>;
