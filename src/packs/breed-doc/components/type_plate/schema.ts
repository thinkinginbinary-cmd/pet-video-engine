/**
 * type_plate — bold typography over blurred footage.
 *
 * Purpose: the cinematic fallback when a line has no fitting clip, and a way to
 * land a key line. The line's words (exactly as in the script) rise line by line
 * in big condensed type over a heavily blurred, darkened clip or photo of the breed
 * the line is about (or a dark graded plate if that breed has no media yet; never
 * a different breed).
 *
 * Example payload:
 *   { component: "type_plate", text: "Bred to guard farms", breed: { name: "Cane Corso", accent: "#7C9CB8" } }
 */
import { z } from "zod";
import { breedRefSchema } from "../shared/media";

export const typePlateSchema = z.object({
  text: z.string().min(1),
  breed: breedRefSchema.optional(),
  /** Colour of the rule under the line (default: the breed's accent). */
  accent: z.string().optional(),
});

export type TypePlateProps = z.infer<typeof typePlateSchema>;
