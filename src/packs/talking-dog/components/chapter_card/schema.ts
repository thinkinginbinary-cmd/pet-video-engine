/**
 * chapter_card — 1-second comic chapter card.
 *
 * Purpose: marks a "# CHAPTER: title" break in the script. A yellow panel
 * wipes across the frame behind a trail of paw prints (about 150 ms, small
 * overshoot), the chapter title pops in big in Poppins Black, holds, then the
 * whole card wipes away in about 100 ms. The title is the script's chapter
 * title word for word; no other words are added.
 *
 * Intended length is 1 second (30 frames); the card fits whatever duration its
 * Sequence gives it.
 */
import { z } from "zod";

export const chapterCardSchema = z.object({
  /** Chapter title exactly as written after "# CHAPTER:" in the script. */
  title: z.string().min(1),
  /** comic = yellow card with paw prints (talking-dog); doc = dark cinematic card with an accent line (breed-doc). */
  style: z.enum(["comic", "doc"]).optional(),
  /** Accent colour for the doc style. */
  accent: z.string().optional(),
});

export type ChapterCardProps = z.infer<typeof chapterCardSchema>;
