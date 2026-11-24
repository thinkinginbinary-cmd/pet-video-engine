/**
 * comic_panel — 2 or 3 panel comic split.
 *
 * Purpose: back-and-forth lines (dog vs human) and beats with no single clip.
 * The frame splits into 2 or 3 slanted comic panels with thick black borders on
 * a halftone page. Each panel holds a still from a clip, the cartoon dog or an
 * icon, and can carry a speech bubble with a line from the script (word for
 * word). Panels pop in one after another.
 *
 * Example payload:
 *   { component: "comic_panel", panels: [
 *       { content: { kind: "icon", icon: "food_bowl", state: "empty" }, bubble: { text: "You already ate, buddy.", speaker: "MOM" } },
 *       { content: { kind: "cartoon", pose: "sit", expression: "shocked" }, fromFrame: 20 } ] }
 */
import { z } from "zod";
import { cartoonDogSchema } from "../cartoon_dog/schema";
import { iconSceneSchema } from "../icon_scene/schema";
import { stillSchema } from "../shared/shot";

export const panelContentSchema = z.discriminatedUnion("kind", [
  z.object({ kind: z.literal("still"), still: stillSchema, /** focus point (fractions) kept in view */ focus: z.tuple([z.number(), z.number()]).optional() }),
  cartoonDogSchema.extend({ kind: z.literal("cartoon") }),
  iconSceneSchema.extend({ kind: z.literal("icon") }),
]);

export const comicPanelSchema = z.object({
  panels: z
    .array(
      z.object({
        content: panelContentSchema,
        bubble: z.object({ text: z.string().min(1), speaker: z.string().min(1) }).optional(),
        /** Beat frame the panel pops in (default: one after another, 8 frames apart). */
        fromFrame: z.number().int().nonnegative().optional(),
        background: z.string().optional(),
      }),
    )
    .min(2)
    .max(3),
});

export type ComicPanelProps = z.infer<typeof comicPanelSchema>;
