/**
 * Talking Dog pack theme (BUILD_GUIDE section 7).
 *
 * Bright, clean, comic look. No grain, no sepia.
 * Fonts are SIL Open Font License; the license files sit next to the fonts in
 * public/fonts (Montserrat-OFL.txt, Poppins-OFL.txt).
 */
import { loadFont } from "@remotion/fonts";
import { staticFile } from "remotion";

export const palette = {
  captionWhite: "#FFFFFF",
  emphasisYellow: "#FFD60A",
  bigEmphasisGreen: "#39FF14",
  humanBlue: "#8FD3FF",
  humanPink: "#FFB3D1",
  alertRed: "#E5262B",
  villainBlack: "#0B0B0F",
  outline: "#000000",
} as const;

export type PaletteKey = keyof typeof palette;

export const fonts = {
  /** Captions: Montserrat ExtraBold. */
  caption: { family: "Montserrat", weight: 800 },
  /** Chapter cards and big hits: Poppins Black. */
  display: { family: "Poppins", weight: 900 },
} as const;

// Loaded once when the bundle starts. loadFont holds the render until the font is ready.
loadFont({
  family: fonts.caption.family,
  url: staticFile("fonts/Montserrat-Variable.ttf"),
  weight: "100 900",
});
loadFont({
  family: fonts.display.family,
  url: staticFile("fonts/Poppins-Black.ttf"),
  weight: "900",
});

/** Comic, snappy, never floaty. */
export const motion = {
  /** Caption pop: 80% -> 105% -> 100% over 3 frames. */
  popScaleKeyframes: [0.8, 1.05, 1] as const,
  /** Overlays come in over about 150 ms with a small overshoot... */
  overlayInMs: 150,
  overlayOvershootScale: 1.08,
  /** ...and leave in about 100 ms. */
  exitMs: 100,
} as const;

export const captionStyle = {
  fontSizePx: 110,
  /** Big emphasis words are drawn a little larger. */
  bigEmphasisSizeMultiplier: 1.15,
  outlinePx: 6,
  /** Heavy drop shadow (a hard offset plus a soft spread), drawn as a filter so it never streaks through the outline. */
  dropShadow: "drop-shadow(0 8px 0 rgba(0,0,0,0.9)) drop-shadow(0 14px 16px rgba(0,0,0,0.7))",
  maxWidthPx: 1500,
  /** How long the last words stay up after they are spoken, if nothing follows. */
  holdAfterLastWordMs: 200,
  /** [TILT] lines: -3 to +3 degrees, alternating sign. */
  tiltDegrees: 3,
  /** Default spot for 16:9: upper-middle third (fractions of the frame). */
  defaultAnchor: { x: 0.5, y: 0.28 },
} as const;

/**
 * Speaker colors. The dog is always white. Each named human gets one fixed
 * colour for the whole channel; add new names here, never per video.
 * A name not in this list falls back to blue.
 */
export const dogSpeaker = "DOG";
/** Documentary narration (breed-doc pack) is white too. */
export const narratorSpeaker = "NARRATOR";
export const humanSpeakerColors: Record<string, "humanBlue" | "humanPink"> = {
  HUMAN: "humanBlue",
  DAD: "humanBlue",
  MOM: "humanPink",
};

export const speakerColor = (speaker: string): string => {
  const key = speaker.trim().toUpperCase();
  if (key === dogSpeaker || key === narratorSpeaker) return palette.captionWhite;
  return palette[humanSpeakerColors[key] ?? "humanBlue"];
};

export const msToFrame = (ms: number, fps: number): number =>
  Math.round((ms / 1000) * fps);
