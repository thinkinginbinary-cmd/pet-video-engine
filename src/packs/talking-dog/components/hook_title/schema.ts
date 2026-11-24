/**
 * hook_title — the first 2 seconds of every video.
 *
 * Purpose: grabs the viewer at 0:00. Opens already punched in to 130% on the
 * dog's face (with handheld drift), and slams in a giant 1- or 2-word yellow
 * caption taken word for word from the script's first line, away from the face.
 * The video adds a whoosh on its first frame. Then the video cuts to the problem
 * (a POV cutaway with a red circle).
 *
 * Example payload: { component: "hook_title", shot: {...}, words: ["Day", "forty."] }
 */
import { z } from "zod";
import { shotSchema } from "../shared/shot";

export const hookTitleSchema = z.object({
  shot: shotSchema,
  /** 1 or 2 words, exactly as in the script's first line. */
  words: z.array(z.string().min(1)).min(1).max(2),
  /** Beat frame each word slams in (default: first at 2, second 6 frames later). */
  wordFrames: z.array(z.number().int().nonnegative()).max(2).optional(),
});

export type HookTitleProps = z.infer<typeof hookTitleSchema>;
