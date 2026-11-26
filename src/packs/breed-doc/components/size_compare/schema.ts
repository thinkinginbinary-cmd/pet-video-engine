/**
 * size_compare — silhouettes to scale.
 *
 * Purpose: shows how big each breed really is, next to each other and next to an
 * adult human, all drawn to the same scale from the heights in the script (dogs are
 * measured at the shoulder, people at the top of the head, as breed standards do).
 * Generic silhouettes drawn in code (no real person's likeness). Each figure rises
 * from the floor in turn; a dashed line marks its height with the value as written
 * in the script.
 *
 * Example payload:
 *   { component: "size_compare", figures: [
 *       { kind: "dog", name: "Rottweiler", heightCm: 64, display: "64 cm", accent: "#E8A33D" },
 *       { kind: "human", heightCm: 175, display: "175 cm", accent: "#9AA0AE" } ] }
 */
import { z } from "zod";

export const sizeCompareSchema = z.object({
  figures: z
    .array(
      z.object({
        kind: z.enum(["dog", "human", "bear"]),
        name: z.string().optional(),
        /** Height in cm: shoulder height for dogs, standing height for people. Sets the drawing scale. */
        heightCm: z.number().positive().optional(),
        /** Weight in kg (middle of the script's range); sets the scale when scaleBy is "weight". */
        weightKg: z.number().positive().optional(),
        /** The height (or weight) as written in the script, e.g. "64 cm", "4.5-8 kg". */
        display: z.string().min(1),
        accent: z.string(),
      }),
    )
    .min(2)
    .max(5),
  title: z.string().optional(),
  /**
   * "height" (default): drawn to the heights. "weight": for huge weight gaps, each silhouette's size grows with
   * the cube root of its weight (same build, so the bulk on screen is in proportion to the weight).
   */
  scaleBy: z.enum(["height", "weight"]).optional(),
  /** Where the numbers come from (the script's [SOURCE:] note). */
  source: z.string().optional(),
});
// Every figure needs heightCm (scaleBy height) or weightKg (scaleBy weight): checked by the validator
// (tools/plan/validate.py), not here, so the schema can still be extended into the video's union.

export type SizeCompareProps = z.infer<typeof sizeCompareSchema>;
