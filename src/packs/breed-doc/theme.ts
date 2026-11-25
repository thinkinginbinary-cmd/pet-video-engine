/**
 * Breed Documentary pack theme (BUILD_GUIDE section 13): the cinematic look.
 *
 * Restrained documentary palette: warm off-white on deep ink, one muted accent per
 * breed, neutral shadows, no neon, no glow, no emoji-style graphics. Type is a
 * condensed grotesk for titles and numbers (Barlow Condensed) and a neutral sans
 * for labels (Inter). Both are SIL Open Font License; the files and licence texts
 * are in public/fonts. The licences of every overlay are in public/overlays/LICENSES.md.
 */
import { loadFont } from "@remotion/fonts";
import type React from "react";
import { staticFile } from "remotion";

export const fonts = {
  title: { family: "Barlow Condensed", weight: 800 },
  number: { family: "Barlow Condensed", weight: 700 },
  label: { family: "Inter", weight: 600 },
} as const;

for (const [file, weight] of [
  ["BarlowCondensed-SemiBold.ttf", "600"],
  ["BarlowCondensed-Bold.ttf", "700"],
  ["BarlowCondensed-ExtraBold.ttf", "800"],
] as const) {
  loadFont({ family: "Barlow Condensed", url: staticFile(`fonts/${file}`), weight });
}
loadFont({ family: "Inter", url: staticFile("fonts/Inter-Variable.ttf"), weight: "100 900" });

export const doc = {
  ink: "#0A0B0D",
  bg: "#0D0E11",
  land: "#1A1C20",
  landLine: "#2E3137",
  line: "rgba(236,231,222,0.16)",
  text: "#ECE7DE",
  muted: "#A39E94",
  dim: "#6E6A63",
  good: "#9DB88E",
  bad: "#C77462",
  gold: "#D4B06A",
  /** Panels and their lines (tier board, checklist, final board, size compare; restyled after the look is approved). */
  panel: "#16181C",
  panelLine: "#2C2F35",
  /** Neutral, layered shadow for things that sit above the footage. */
  shadow: "0 2px 4px rgba(0,0,0,0.35), 0 18px 40px rgba(0,0,0,0.45)",
  shadowFar: "0 1px 2px rgba(0,0,0,0.3), 0 8px 18px rgba(0,0,0,0.3)",
} as const;

/** Suggested accent colours (muted, film-friendly); the plan sets one per breed per video. */
export const ACCENTS = ["#C98A3E", "#7C9CB8", "#9DB58A", "#C46A5A", "#A397C4", "#6FAEA6"] as const;

/** The one colour grade used on all footage and photos, so every source looks like the same film. */
export const GRADE_FILTER = "contrast(1.08) saturate(0.84) brightness(0.96) sepia(0.06)";

/** Text that sits on footage gets a soft, neutral shadow (never a coloured glow). */
export const textShadow = "0 2px 2px rgba(0,0,0,0.35), 0 8px 28px rgba(0,0,0,0.45)";

/** Titles: Barlow Condensed ExtraBold, uppercase, tight. */
export const titleStyle = (size: number, color: string = doc.text): React.CSSProperties => ({
  fontFamily: fonts.title.family,
  fontWeight: fonts.title.weight,
  fontSize: size,
  lineHeight: 0.9,
  letterSpacing: "0.005em",
  textTransform: "uppercase",
  color,
});

/** Numbers: Barlow Condensed Bold with tabular figures, so digits never jitter. */
export const numberStyle = (size: number, color: string = doc.text): React.CSSProperties => ({
  fontFamily: fonts.number.family,
  fontWeight: fonts.number.weight,
  fontSize: size,
  lineHeight: 0.9,
  fontVariantNumeric: "tabular-nums lining-nums",
  letterSpacing: "0.01em",
  color,
});

/** Small labels: Inter SemiBold, spaced capitals. */
export const labelStyle = (size: number, color: string = doc.muted): React.CSSProperties => ({
  fontFamily: fonts.label.family,
  fontWeight: fonts.label.weight,
  fontSize: size,
  lineHeight: 1.15,
  letterSpacing: "0.18em",
  textTransform: "uppercase",
  color,
});
