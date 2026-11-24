/**
 * villain_look — the villain-arc look.
 *
 * Purpose: the lines between [VILLAIN] and [/VILLAIN]. A heavy black vignette
 * with a red edge closes in, and the picture shifts cooler (scheming) or warmer
 * (rage), eased in over 10 frames. Pure overlay: works on clips, stills and the
 * cartoon dog. (dog_clip's "villain" grade can be used with it for extra punch.)
 * Villain jokes only: never pair it with anything that shows a dog hurt or scared.
 *
 * Example payload: { component: "villain_look", tone: "cool" }
 */
import { z } from "zod";

export const villainLookSchema = z.object({
  tone: z.enum(["cool", "warm"]).optional(),
  fromFrame: z.number().int().nonnegative().optional(),
});

export type VillainLookProps = z.infer<typeof villainLookSchema>;
