/**
 * stat_bars — one stat across breeds, as animated bars.
 *
 * Purpose: compares a single number (bite force, weight, height, trainability,
 * shedding) between breeds. Bars grow one after another in each breed's accent
 * colour; when a bar lands, its value appears exactly as written in the script
 * (no counting up: a count-up would flash numbers the script never says). The
 * source from the script's [SOURCE: ...] note is shown small in the corner.
 * `value` only sets the bar length; `display` is what is written on screen.
 *
 * Example payload:
 *   { component: "stat_bars", title: "Bite force", source: "made-up test number",
 *     rows: [{ name: "Rottweiler", value: 328, display: "328 PSI", accent: "#E8A33D" }] }
 */
import { z } from "zod";
import { breedMediaSchema } from "../shared/media";

export const statBarsSchema = z.object({
  title: z.string().min(1),
  rows: z
    .array(z.object({ name: z.string().min(1), value: z.number().nonnegative(), display: z.string().min(1), accent: z.string() }))
    .min(1)
    .max(6),
  /** Value of a full-length bar (default: the largest value, plus 15%). */
  max: z.number().positive().optional(),
  /** Shown small in the corner, from the script's [SOURCE: ...] note. */
  source: z.string().optional(),
  /** Footage behind the paper card, blurred and darkened: a clip of a breed in the chart (never another breed). */
  backdrop: breedMediaSchema.optional(),
});

export type StatBarsProps = z.infer<typeof statBarsSchema>;
