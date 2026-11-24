/**
 * icon_scene — fallback for POV beats: a bold flat icon on a colour background.
 *
 * Purpose: when there is no clip of the thing the dog is looking at, show it as
 * a big, bold, original flat icon (drawn in code, no third-party art or logos):
 * food bowl (full or empty), bone, treat jar, door, leash, couch, squirrel,
 * bath tub, vet bag, mail carrier silhouette. It can bounce or shake, and
 * [CIRCLE] puts a red_circle around it. Also used inside comic_panel.
 *
 * Example payload: { component: "icon_scene", icon: "food_bowl", state: "empty", motion: "shake", circle: true }
 */
import { z } from "zod";

export const ICONS = [
  "food_bowl", "bone", "treat_jar", "door", "leash", "couch", "squirrel", "bathtub", "vet_bag", "mail_carrier",
] as const;

export const iconSceneSchema = z.object({
  icon: z.enum(ICONS),
  /** Food bowl only: full or empty (must match the line). */
  state: z.enum(["full", "empty"]).optional(),
  motion: z.enum(["bounce", "shake", "none"]).optional(),
  /** Draw a red circle around the icon (the [CIRCLE] cue). */
  circle: z.boolean().optional(),
  background: z.string().optional(),
});

export type IconSceneProps = z.infer<typeof iconSceneSchema>;
export type IconName = (typeof ICONS)[number];
