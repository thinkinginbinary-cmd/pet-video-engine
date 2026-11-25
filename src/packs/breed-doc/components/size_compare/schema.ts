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
        kind: z.enum(["dog", "human"]),
        name: z.string().optional(),
        /** Height in cm: shoulder height for dogs, standing height for people. Sets the drawing scale. */
        heightCm: z.number().positive(),
        /** The height as written in the script, e.g. "64 cm". */
        display: z.string().min(1),
        accent: z.string(),
      }),
    )
    .min(2)
    .max(5),
  title: z.string().optional(),
});

export type SizeCompareProps = z.infer<typeof sizeCompareSchema>;
