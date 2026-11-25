/**
 * final_board — the recap at the end.
 *
 * Purpose: every ranked breed stacked in order, the winner on top: bigger, with a
 * crown and a glow in its accent colour, over its clip or photo. Rows build from
 * the bottom up so the winner lands last. Ranks are written as in the script.
 *
 * Example payload:
 *   { component: "final_board", entries: [{ display: "#1", breed: {...} }, { display: "#2", breed: {...} }] }
 */
import { z } from "zod";
import { breedRefSchema } from "../shared/media";

export const finalBoardSchema = z.object({
  title: z.string().optional(),
  /** Best first. */
  entries: z.array(z.object({ display: z.string().min(1).max(4), breed: breedRefSchema })).min(2).max(10),
});

export type FinalBoardProps = z.infer<typeof finalBoardSchema>;
