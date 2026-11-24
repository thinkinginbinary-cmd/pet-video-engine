/**
 * freeze_frame — 0.5 s reaction freeze.
 *
 * Purpose: the [FREEZE] cue. One frame of the dog holds for half a second: the
 * background turns black and white while the dog stays in full colour (cut out
 * with the mask precomputed at import), and the picture zooms 5 to 8% into the
 * dog's face. The video adds a bass drop on its first frame.
 *
 * The still and the cut-out are made before rendering by tools/render/prepare.py
 * from the shot's mask frame; the component only draws them.
 *
 * Example payload:
 *   { component: "freeze_frame", still: {...}, cutout: "media/x/freeze/shot_cut.png", head: [0.52, 0.31] }
 */
import { z } from "zod";
import { stillSchema } from "../shared/shot";

export const freezeFrameSchema = z.object({
  /** The full frame (colour). */
  still: stillSchema,
  /** Same size as the still: the dog in colour, everything else transparent. */
  cutout: z.string().min(1),
  /** Head point as fractions of the still. */
  head: z.tuple([z.number().min(0).max(1), z.number().min(0).max(1)]),
  /** Zoom into the face by the end of the freeze: 1.05 to 1.08. */
  zoom: z.number().min(1.05).max(1.08).optional(),
});

export type FreezeFrameProps = z.infer<typeof freezeFrameSchema>;
