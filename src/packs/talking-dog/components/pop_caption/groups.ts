/**
 * Turns caption lines into on-screen groups of 1 to 3 words.
 * Pure function: same input, same groups, same video.
 *
 * Grouping rules (within one line; groups never cross lines):
 * - at most maxWordsPerGroup words;
 * - a group ends after a word ending a sentence (. ? !), so jokes read cleanly;
 * - big-emphasis words never share a group with normal words (they land alone).
 *
 * Timing: a group appears on its first word's start frame and stays until the
 * next group starts, or until shortly after its last word if there is a gap.
 * [TILT] groups alternate -tilt / +tilt across the whole track.
 */
import { captionStyle, msToFrame } from "../../theme";
import type { CaptionLine, CaptionWord } from "./schema";

export type CaptionGroup = {
  speaker: string;
  anchor: { x: number; y: number };
  /** Fraction of the frame width, or undefined for the theme default. */
  maxWidth?: number;
  tiltDeg: number;
  startFrame: number;
  endFrame: number;
  words: (CaptionWord & { startFrame: number })[];
};

const endsSentence = (text: string) => /[.?!…]["')\]]*$/.test(text);
const isBig = (w: CaptionWord) => w.emphasis === "big";

export const buildCaptionGroups = (
  lines: CaptionLine[],
  fps: number,
  maxWordsPerGroup = 3,
): CaptionGroup[] => {
  const raw: Omit<CaptionGroup, "endFrame" | "tiltDeg">[] = [];
  const tilted: boolean[] = [];

  for (const line of lines) {
    let current: CaptionWord[] = [];
    const flush = () => {
      if (current.length === 0) return;
      raw.push({
        speaker: line.speaker,
        anchor: line.anchor ?? captionStyle.defaultAnchor,
        maxWidth: line.maxWidth,
        startFrame: msToFrame(current[0].startMs, fps),
        words: current.map((w) => ({
          ...w,
          startFrame: msToFrame(w.startMs, fps),
        })),
      });
      tilted.push(line.tilt === true);
      current = [];
    };

    for (const word of line.words) {
      if (current.length > 0 && isBig(current[0]) !== isBig(word)) flush();
      current.push(word);
      if (current.length >= maxWordsPerGroup || endsSentence(word.text)) {
        flush();
      }
    }
    flush();
  }

  // Order by time so "until the next group" works across lines.
  const order = raw.map((_, i) => i).sort((a, b) => raw[a].startFrame - raw[b].startFrame);
  const holdFrames = msToFrame(captionStyle.holdAfterLastWordMs, fps);
  let tiltCount = 0;

  return order.map((idx, k) => {
    const g = raw[idx];
    const next = order[k + 1] !== undefined ? raw[order[k + 1]] : undefined;
    const lastWord = g.words[g.words.length - 1];
    const naturalEnd = msToFrame(lastWord.endMs, fps) + holdFrames;
    const minEnd = g.words[g.words.length - 1].startFrame + 3; // let the last pop finish
    let endFrame = Math.max(naturalEnd, minEnd);
    if (next) endFrame = Math.min(endFrame, next.startFrame);
    endFrame = Math.max(endFrame, g.startFrame + 1);

    let tiltDeg = 0;
    if (tilted[idx]) {
      tiltDeg = (tiltCount % 2 === 0 ? -1 : 1) * captionStyle.tiltDegrees;
      tiltCount++;
    }
    return { ...g, tiltDeg, endFrame };
  });
};
