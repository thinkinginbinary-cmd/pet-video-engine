/**
 * rank_reveal — "#7", then the breed.
 *
 * Purpose: the countdown beat of ranking videos. On a dark screen the rank number
 * slams in huge in the breed's accent colour; on revealAtFrame the breed's clip or
 * photo wipes in behind it, the number shrinks to the corner and the breed's name
 * lands. The rank is written as in the script (e.g. "#7").
 *
 * Example payload: { component: "rank_reveal", display: "#2", breed: {...}, revealAtFrame: 14 }
 */
import { z } from "zod";
import { breedRefSchema } from "../shared/media";

export const rankRevealSchema = z.object({
  /** "power" (default for rank reveals: condensed type, hard cut to punched-in footage, bass hit) or "archive" (catalogue page). */
  mode: z.enum(["archive", "power"]).optional(),
  display: z.string().min(1).max(4),
  breed: breedRefSchema,
  revealAtFrame: z.number().int().nonnegative().optional(),
});

export type RankRevealProps = z.infer<typeof rankRevealSchema>;
