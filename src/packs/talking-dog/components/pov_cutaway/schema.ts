/**
 * pov_cutaway — what the dog is looking at.
 *
 * Purpose: the [POV: thing] cue. A short cut (1 to 2.5 s) to the object the dog
 * is talking about (owner clip or stock: the empty bowl, the front door), with a
 * slow push-in of about 6% and handheld drift, then back to the dog's stare.
 * [CIRCLE] adds a red_circle on the object. The shot must match the line (no full
 * bowl when the dog complains it is empty); the clip finder's POV check makes
 * sure of that before the clip reaches the library.
 *
 * Example payload:
 *   { component: "pov_cutaway", shot: {...}, circle: { x: 0.5, y: 0.6, radius: 0.2, fromFrame: 8 } }
 */
import { z } from "zod";
import { redCircleSchema } from "../red_circle/schema";
import { shotSchema } from "../shared/shot";

export const povCutawaySchema = z.object({
  shot: shotSchema,
  /** Push-in over the beat: 1.03 to 1.1 (default 1.06). */
  pushIn: z.number().min(1).max(1.1).optional(),
  circle: redCircleSchema.optional(),
});

export type PovCutawayProps = z.infer<typeof povCutawaySchema>;
