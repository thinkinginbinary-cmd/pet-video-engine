/**
 * big_type — fallback: full-screen kinetic typography.
 *
 * Purpose: punchlines, countdowns and lists, and any beat with nothing better to
 * show. The words slam onto the screen on the voice (word times from alignment,
 * relative to the beat), in the caption colours (white, *emphasis* yellow,
 * **big** neon green). Big words shake the screen. Each new sentence clears the
 * screen and pops a new background colour. Words are the script's, word for word.
 *
 * Example payload:
 *   { component: "big_type", words: [{ text: "Step", startMs: 0 }, { text: "TREATS.", startMs: 2100, emphasis: "big" }] }
 */
import { z } from "zod";

export const bigTypeSchema = z.object({
  words: z
    .array(
      z.object({
        text: z.string().min(1),
        startMs: z.number().nonnegative(),
        emphasis: z.enum(["none", "emphasis", "big"]).optional(),
      }),
    )
    .min(1),
  /** Background colours, used in turn per sentence. */
  backgrounds: z.array(z.string()).min(1).optional(),
});

export type BigTypeProps = z.infer<typeof bigTypeSchema>;
