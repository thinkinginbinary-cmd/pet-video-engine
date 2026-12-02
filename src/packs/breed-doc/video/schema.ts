/**
 * The breed documentary video as data: beats, the narration caption track and
 * sound cues. The planner's output contract for breed-doc (Prompt 7) and what the
 * renderer reads. Reuses talking-dog components where the guide says so.
 */
import { z } from "zod";
import { bigTypeSchema } from "../../talking-dog/components/big_type/schema";
import { chapterCardSchema } from "../../talking-dog/components/chapter_card/schema";
import { freezeFrameSchema } from "../../talking-dog/components/freeze_frame/schema";
import { popCaptionSchema } from "../../talking-dog/components/pop_caption/schema";
import { povCutawaySchema } from "../../talking-dog/components/pov_cutaway/schema";
import { redCircleSchema } from "../../talking-dog/components/red_circle/schema";
import { MAX_CLIP_SECONDS } from "../../talking-dog/components/shared/shot";
import { breedCardSchema } from "../components/breed_card/schema";
import { breedClipSchema, photoMotionSchema } from "../components/breed_clip/BreedClip";
import { checklistCardSchema } from "../components/checklist_card/schema";
import { finalBoardSchema } from "../components/final_board/schema";
import { originMapSchema } from "../components/origin_map/schema";
import { rankRevealSchema } from "../components/rank_reveal/schema";
import { sizeCompareSchema } from "../components/size_compare/schema";
import { statBarsSchema } from "../components/stat_bars/schema";
import { tierBoardSchema } from "../components/tier_board/schema";
import { typePlateSchema } from "../components/type_plate/schema";
import { breedMediaSchema } from "../components/shared/media";
import { versusSplitSchema } from "../components/versus_split/schema";
import { archivePhotoSchema } from "../components/archive_photo/ArchivePhoto";
import { newspaperClipSchema } from "../components/newspaper_clip/NewspaperClip";
import { timelineSchema } from "../components/timeline/Timeline";
import { brollSchema, compareDiagramSchema, quoteCardSchema } from "../components/inserts/Inserts";

export const VIDEO_FPS = 30;

export const docVisualSchema = z.discriminatedUnion("component", [
  breedClipSchema.extend({ component: z.literal("breed_clip") }),
  photoMotionSchema.extend({ component: z.literal("photo_motion") }),
  breedCardSchema.extend({ component: z.literal("breed_card") }),
  statBarsSchema.extend({ component: z.literal("stat_bars") }),
  versusSplitSchema.extend({ component: z.literal("versus_split") }),
  rankRevealSchema.extend({ component: z.literal("rank_reveal") }),
  tierBoardSchema.extend({ component: z.literal("tier_board") }),
  originMapSchema.extend({ component: z.literal("origin_map") }),
  sizeCompareSchema.extend({ component: z.literal("size_compare") }),
  checklistCardSchema.extend({ component: z.literal("checklist_card") }),
  finalBoardSchema.extend({ component: z.literal("final_board") }),
  // Cinematic fallback: bold type over blurred footage of the breed.
  typePlateSchema.extend({ component: z.literal("type_plate") }),
  // Archive layer (BUILD_GUIDE section 14): archive stills (whole flat photo, clean camera move), press clippings, dated timelines.
  archivePhotoSchema.extend({ component: z.literal("archive_photo") }),
  newspaperClipSchema.extend({ component: z.literal("newspaper_clip") }),
  timelineSchema.extend({ component: z.literal("timeline") }),
  // Inserts between archive images: location/object stock footage, script pull quotes, two-image diagrams.
  brollSchema.extend({ component: z.literal("broll") }),
  quoteCardSchema.extend({ component: z.literal("quote_card") }),
  compareDiagramSchema.extend({ component: z.literal("compare_diagram") }),
  // Reused from talking-dog (BUILD_GUIDE section 13). cartoon_dog and icon_scene are not used in
  // breed-doc: fallbacks are photo_motion (flat photo, clean camera move) or type_plate (type over blurred footage).
  // media: darkened slow-motion footage behind the doc-style card (a breed the video is about).
  chapterCardSchema.extend({ component: z.literal("chapter_card"), media: breedMediaSchema.optional() }),
  bigTypeSchema.extend({ component: z.literal("big_type") }),
  freezeFrameSchema.extend({ component: z.literal("freeze_frame") }),
  povCutawaySchema.extend({ component: z.literal("pov_cutaway") }),
]);

export const docOverlaySchema = z.discriminatedUnion("component", [
  redCircleSchema.extend({ component: z.literal("red_circle") }),
]);

export const docSfxCueSchema = z.object({
  name: z.string().min(1),
  atFrame: z.number().int().nonnegative(),
  volumeDb: z.number().max(0).optional(),
});

/** True if anything in the visual plays a downloaded clip (a "shot"). */
const showsClip = (v: unknown): boolean => {
  if (Array.isArray(v)) return v.some(showsClip);
  if (v && typeof v === "object") {
    const o = v as Record<string, unknown>;
    if (o.shot && typeof o.shot === "object") return true;
    return Object.keys(o).some((k) => showsClip(o[k]));
  }
  return false;
};

export const docBeatSchema = z
  .object({
    id: z.string().min(1),
    durationInFrames: z.number().int().positive(),
    visual: docVisualSchema,
    overlays: z.array(docOverlaySchema).optional(),
    sfx: z.array(docSfxCueSchema).optional(),
    note: z.string().optional(),
    /** An intentional slow moment (the script asks for it): may hold up to 8 s instead of 6 (validator). */
    slow: z.boolean().optional(),
  })
  .refine((b) => !showsClip(b.visual) || b.durationInFrames <= MAX_CLIP_SECONDS * VIDEO_FPS, {
    message: `A beat that shows a clip may be at most ${MAX_CLIP_SECONDS} s (CLAUDE.md)`,
  });

export const breedDocVideoSchema = z.object({
  fixtureLabel: z.boolean(),
  beats: z.array(docBeatSchema),
  captions: popCaptionSchema,
  sfxFiles: z.record(z.string(), z.string()),
  popSfx: z.enum(["all", "emphasis", "hook_only"]).optional(),
  /** The narration (loudness-normalized voiceover), path under public/. Plays from frame 0. */
  voiceover: z.string().optional(),
});

export type DocBeat = z.infer<typeof docBeatSchema>;
export type BreedDocVideoProps = z.infer<typeof breedDocVideoSchema>;
