/**
 * tier_board — S/A/B/C/D tier list that fills up as the video goes.
 *
 * Purpose: ranking videos keep one board for the whole video; each time a breed
 * is judged it drops into its tier, so viewers see the list grow. The tiers shown
 * are the ones the plan lists (each label must be in the script). Entries already
 * placed in earlier beats are there from the start; new ones pop in on their frame,
 * with a round photo of the breed when one exists.
 *
 * Example payload:
 *   { component: "tier_board", tiers: [{ label: "S", color: "#FF5D73" }, { label: "A", color: "#FFC93C" }],
 *     entries: [{ tier: "S", breed: {...}, atFrame: 10 }] }
 */
import { z } from "zod";
import { breedRefSchema } from "../shared/media";

export const tierBoardSchema = z.object({
  title: z.string().optional(),
  tiers: z.array(z.object({ label: z.string().min(1).max(3), color: z.string() })).min(1).max(6),
  entries: z.array(
    z.object({
      tier: z.string().min(1),
      breed: breedRefSchema,
      /** Beat frame it drops in; omit if it was placed in an earlier beat. */
      atFrame: z.number().int().nonnegative().optional(),
    }),
  ),
});

export type TierBoardProps = z.infer<typeof tierBoardSchema>;
