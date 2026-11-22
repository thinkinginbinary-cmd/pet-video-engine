/**
 * TEST FIXTURE — made-up script and made-up word timings (no real voiceover).
 * Every on-screen word below comes from FIXTURE_SCRIPT.
 */
import type { ChapterCardProps } from "../components/chapter_card/schema";
import type { PopCaptionProps } from "../components/pop_caption/schema";

export const FIXTURE_SCRIPT = `# CHAPTER: The Great Treat Heist
DOG: Excuse me? Where is my *dinner*?
MOM: You already ate, buddy.
DOG: **EXCUSE ME?!**
DOG: [TILT] Oh, great. Another walk.
HUMAN: Who wants a *bath*?`;

export const fixtureChapterCard: ChapterCardProps = {
  title: "The Great Treat Heist",
};

export const fixtureCaptions: PopCaptionProps = {
  maxWordsPerGroup: 3,
  lines: [
    {
      speaker: "DOG",
      words: [
        { text: "Excuse", startMs: 1200, endMs: 1450 },
        { text: "me?", startMs: 1450, endMs: 1800 },
        { text: "Where", startMs: 2100, endMs: 2300 },
        { text: "is", startMs: 2300, endMs: 2400 },
        { text: "my", startMs: 2400, endMs: 2550 },
        { text: "dinner?", startMs: 2550, endMs: 3100, emphasis: "emphasis" },
      ],
    },
    {
      speaker: "MOM",
      words: [
        { text: "You", startMs: 3500, endMs: 3650 },
        { text: "already", startMs: 3650, endMs: 3950 },
        { text: "ate,", startMs: 3950, endMs: 4250 },
        { text: "buddy.", startMs: 4400, endMs: 4900 },
      ],
    },
    {
      speaker: "DOG",
      words: [
        { text: "EXCUSE", startMs: 5200, endMs: 5600, emphasis: "big" },
        { text: "ME?!", startMs: 5600, endMs: 6100, emphasis: "big" },
      ],
    },
    {
      speaker: "DOG",
      tilt: true,
      words: [
        { text: "Oh,", startMs: 6500, endMs: 6700 },
        { text: "great.", startMs: 6700, endMs: 7100 },
        { text: "Another", startMs: 7400, endMs: 7750 },
        { text: "walk.", startMs: 7750, endMs: 8200 },
      ],
    },
    {
      speaker: "HUMAN",
      words: [
        { text: "Who", startMs: 8500, endMs: 8650 },
        { text: "wants", startMs: 8650, endMs: 8900 },
        { text: "a", startMs: 8900, endMs: 8980 },
        { text: "bath?", startMs: 8980, endMs: 9500, emphasis: "emphasis" },
      ],
    },
  ],
};
