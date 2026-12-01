/**
 * versus_split — breed A vs breed B.
 *
 * Purpose: the backbone of versus videos. The frame splits on a slanted line into
 * two halves, each with a real clip or photo of its breed, its name in its accent
 * colour and a "VS" badge in the middle. Optionally a round title at the top and a
 * round result: a big tick lands on the winner's half, the other half dims, and the
 * winner's row of score ticks gains one. Scores are drawn as ticks, not digits, so
 * no number appears that the script doesn't say. A comparison of traits, never a fight.
 *
 * Example payload:
 *   { component: "versus_split", left: {...}, right: {...}, title: "Round 1: Size",
 *     result: { winner: "right", atFrame: 20 }, scoreBefore: [0, 0] }
 */
import { z } from "zod";
import { breedRefSchema } from "../shared/media";

export const versusSplitSchema = z.object({
  /** "archive" (default: intros, calm comparisons) or "power" (rounds and verdicts: condensed type, hard cuts, punch-in, bass hit). */
  mode: z.enum(["archive", "power"]).optional(),
  left: breedRefSchema,
  right: breedRefSchema,
  /** The script's "vs" word (shown in the badge); "" hides the badge (the script never says "vs" or "versus"). */
  vsText: z.string().optional(),
  title: z.string().optional(),
  result: z.object({ winner: z.enum(["left", "right"]), atFrame: z.number().int().nonnegative() }).optional(),
  /** Rounds won before this beat, drawn as ticks under each name. */
  scoreBefore: z.tuple([z.number().int().min(0).max(9), z.number().int().min(0).max(9)]).optional(),
});

export type VersusSplitProps = z.infer<typeof versusSplitSchema>;
