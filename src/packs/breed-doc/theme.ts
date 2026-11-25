/**
 * Breed Documentary pack theme (BUILD_GUIDE section 13).
 *
 * Confident documentary look: dark or neutral grade, bold type, one accent colour
 * per breed, fast and punchy motion. Fonts are the talking-dog pack's (both SIL
 * Open Font License, files in public/fonts); importing that theme loads them.
 */
import type React from "react";
import { fonts as tdFonts, palette as tdPalette } from "../talking-dog/theme";

export const fonts = tdFonts;

export const doc = {
  bg: "#0E0F13",
  panel: "#16181F",
  panelLine: "#2A2D38",
  text: "#F4F4F6",
  muted: "#9AA0AE",
  good: "#3DDC84",
  bad: "#FF4D4F",
  gold: "#FFC93C",
  outline: tdPalette.outline,
} as const;

/** Suggested accent colours; the plan sets one per breed per video. */
export const ACCENTS = ["#E8A33D", "#4C8DFF", "#3DDC84", "#FF5D73", "#B07CFF", "#2ED3C6"] as const;

/** Snappy documentary motion: in fast with a little overshoot, never floaty. */
export const docMotion = {
  inFrames: 6,
  staggerFrames: 4,
  overshoot: [0.34, 1.4, 0.64, 1] as const,
  outQuick: [0.5, 0, 0.75, 0] as const,
};

/** Big title text: Poppins Black, uppercase, tight tracking. */
export const titleStyle = (size: number, color: string = doc.text): React.CSSProperties => ({
  fontFamily: fonts.display.family,
  fontWeight: fonts.display.weight,
  fontSize: size,
  lineHeight: 1,
  letterSpacing: "-0.01em",
  textTransform: "uppercase",
  color,
});

/** Label text: Montserrat ExtraBold. */
export const labelStyle = (size: number, color: string = doc.muted): React.CSSProperties => ({
  fontFamily: fonts.caption.family,
  fontWeight: fonts.caption.weight,
  fontSize: size,
  lineHeight: 1.1,
  color,
});
