/**
 * The talking-dog video as data: a list of beats plus the caption track and
 * sound cues. This is the planner's output contract (Prompt 7) and what the
 * renderer reads. The same props always render the same video.
 */
import { z } from "zod";
import { bigTypeSchema } from "../components/big_type/schema";
import { cartoonDogSchema } from "../components/cartoon_dog/schema";
import { chapterCardSchema } from "../components/chapter_card/schema";
import { comicPanelSchema } from "../components/comic_panel/schema";
import { dogClipSchema } from "../components/dog_clip/schema";
import { emotionAccentSchema } from "../components/emotion_accent/schema";
import { endScreenSchema } from "../components/end_screen/schema";
import { freezeFrameSchema } from "../components/freeze_frame/schema";
import { hookTitleSchema } from "../components/hook_title/schema";
import { iconSceneSchema } from "../components/icon_scene/schema";
import { popCaptionSchema } from "../components/pop_caption/schema";
import { povCutawaySchema } from "../components/pov_cutaway/schema";
import { redCircleSchema } from "../components/red_circle/schema";
import { MAX_CLIP_SECONDS } from "../components/shared/shot";
import { thoughtBubbleSchema } from "../components/thought_bubble/schema";
import { villainLookSchema } from "../components/villain_look/schema";

export const VIDEO_FPS = 30;

export const visualSchema = z.discriminatedUnion("component", [
  dogClipSchema.extend({ component: z.literal("dog_clip") }),
  freezeFrameSchema.extend({ component: z.literal("freeze_frame") }),
  povCutawaySchema.extend({ component: z.literal("pov_cutaway") }),
  hookTitleSchema.extend({ component: z.literal("hook_title") }),
  chapterCardSchema.extend({ component: z.literal("chapter_card") }),
  cartoonDogSchema.extend({ component: z.literal("cartoon_dog") }),
  iconSceneSchema.extend({ component: z.literal("icon_scene") }),
  comicPanelSchema.extend({ component: z.literal("comic_panel") }),
  bigTypeSchema.extend({ component: z.literal("big_type") }),
  endScreenSchema.extend({ component: z.literal("end_screen") }),
]);

export const overlaySchema = z.discriminatedUnion("component", [
  thoughtBubbleSchema.extend({ component: z.literal("thought_bubble") }),
  emotionAccentSchema.extend({ component: z.literal("emotion_accent") }),
  villainLookSchema.extend({ component: z.literal("villain_look") }),
  redCircleSchema.extend({ component: z.literal("red_circle") }),
]);

export const sfxCueSchema = z.object({
  /** One of the pack's fixed sound names (pop_tick, whoosh_soft, bass_drop, ...). */
  name: z.string().min(1),
  /** Beat frame. */
  atFrame: z.number().int().nonnegative(),
  volumeDb: z.number().max(0).optional(),
});

/** Visuals that show a downloaded clip segment: these are capped at 5 seconds. */
const CLIP_VISUALS = new Set(["dog_clip", "pov_cutaway", "hook_title"]);

export const beatSchema = z
  .object({
    id: z.string().min(1),
    durationInFrames: z.number().int().positive(),
    visual: visualSchema,
    overlays: z.array(overlaySchema).optional(),
    sfx: z.array(sfxCueSchema).optional(),
    /** Script line(s) this beat covers, for the beat report. Never drawn. */
    note: z.string().optional(),
  })
  .refine(
    (b) => !CLIP_VISUALS.has(b.visual.component) || b.durationInFrames <= MAX_CLIP_SECONDS * VIDEO_FPS,
    { message: `A clip segment may be at most ${MAX_CLIP_SECONDS} s (CLAUDE.md)` },
  );

export const dogVideoSchema = z.object({
  /** Shows the red "Test fixture" label (required for made-up test content). */
  fixtureLabel: z.boolean(),
  beats: z.array(beatSchema),
  captions: popCaptionSchema,
  /** Sound name -> file under public/. */
  sfxFiles: z.record(z.string(), z.string()),
  /** Caption pop ticks: on every pop, only on emphasis pops, or only in the hook. */
  popSfx: z.enum(["all", "emphasis", "hook_only"]).optional(),
});

export type Beat = z.infer<typeof beatSchema>;
export type DogVideoProps = z.infer<typeof dogVideoSchema>;
