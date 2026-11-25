/**
 * Breed Documentary pack theme: the "Field Archive" look (docs/STYLE_BIBLE.md).
 *
 * The channel treats every breed like a case file in an archive: real footage graded
 * like one warm film stock, and the data printed in ink on paper. Footage scenes are
 * dark and quiet (LEMMiNO restraint); data scenes are paper sheets, maps and plates
 * (Johnny Harris / MagnatesMedia tactility). One signal colour, archive red.
 *
 * Type: Newsreader (editorial serif, sentence case) for names, titles and numbers;
 * IBM Plex Mono (spaced capitals) for labels, units and sources. Both SIL Open Font
 * License, files and licence texts in public/fonts, listed in public/overlays/LICENSES.md.
 * No neon, no glow, no bold condensed "YouTube" type, no generic scale pops.
 */
import { loadFont } from "@remotion/fonts";
import type React from "react";
import { staticFile } from "remotion";

export const fonts = {
  title: { family: "Newsreader", weight: 400 },
  number: { family: "Newsreader", weight: 300 },
  label: { family: "IBM Plex Mono", weight: 500 },
} as const;

loadFont({ family: "Newsreader", url: staticFile("fonts/Newsreader-Variable.ttf"), weight: "200 800" });
loadFont({ family: "Newsreader", url: staticFile("fonts/Newsreader-Italic-Variable.ttf"), weight: "200 800", style: "italic" });
for (const [file, weight] of [
  ["IBMPlexMono-Regular.ttf", "400"],
  ["IBMPlexMono-Medium.ttf", "500"],
  ["IBMPlexMono-SemiBold.ttf", "600"],
] as const) {
  loadFont({ family: "IBM Plex Mono", url: staticFile(`fonts/${file}`), weight });
}

export const doc = {
  /** Dark side: warm black, never blue-black. */
  ink: "#0F0D0A",
  bg: "#14110D",
  text: "#EDE6D8",
  muted: "#A69D8D",
  dim: "#6F675B",
  line: "rgba(237,230,216,0.22)",
  /** Paper side: everything printed. */
  paper: "#E4DAC6",
  paperDeep: "#CEC3AC",
  paperInk: "#1A1612",
  paperMuted: "#6A6052",
  paperLine: "rgba(26,22,18,0.22)",
  /** The one signal colour: archive red (marker on paper, rule on footage). */
  red: "#B23A28",
  /** Highlighter on paper (multiplied, so the paper shows through). */
  marker: "rgba(214,168,80,0.55)",
  good: "#6E7F4E",
  bad: "#B23A28",
  gold: "#B98A3C",
  /** Map: land is paper, sea is a deeper paper, borders in ink. */
  land: "#E7DECB",
  landLine: "rgba(26,22,18,0.38)",
  sea: "#C9C1AD",
  /** Panels (tier board, checklist, final board, size compare; restyled in a later step). */
  panel: "#1B1814",
  panelLine: "#34302A",
  shadow: "0 2px 4px rgba(0,0,0,0.35), 0 18px 40px rgba(0,0,0,0.45)",
  shadowFar: "0 1px 2px rgba(0,0,0,0.3), 0 8px 18px rgba(0,0,0,0.3)",
} as const;

/**
 * Breed inks for comparisons (the plan sets one per breed per video). Printing inks that
 * read on paper and as thin rules on footage. The first is always archive red.
 */
export const ACCENTS = ["#B23A28", "#3F6275", "#6E7F4E", "#8A5A2B", "#5B4E7A", "#2F6B63"] as const;

/** The one colour grade on all footage and photos: one warm, slightly faded film stock. */
export const GRADE_FILTER = "contrast(1.06) saturate(0.74) brightness(0.95) sepia(0.12)";

/** Text on footage gets a soft, neutral shadow (never a coloured glow). */
export const textShadow = "0 1px 2px rgba(0,0,0,0.35), 0 6px 24px rgba(0,0,0,0.4)";

/** Names and titles: Newsreader, sentence case as written in the script, display optical size. */
export const titleStyle = (size: number, color: string = doc.text): React.CSSProperties => ({
  fontFamily: fonts.title.family,
  fontWeight: fonts.title.weight,
  fontSize: size,
  lineHeight: 0.95,
  letterSpacing: "-0.025em",
  fontVariationSettings: '"opsz" 72',
  color,
});

/** Numbers: Newsreader Light, lining tabular figures, so digits never jitter. */
export const numberStyle = (size: number, color: string = doc.text): React.CSSProperties => ({
  fontFamily: fonts.number.family,
  fontWeight: fonts.number.weight,
  fontSize: size,
  lineHeight: 0.9,
  fontVariantNumeric: "tabular-nums lining-nums",
  fontVariationSettings: '"opsz" 72',
  letterSpacing: "-0.03em",
  color,
});

/** Labels, units, sources: IBM Plex Mono Medium, spaced capitals. */
export const labelStyle = (size: number, color: string = doc.muted): React.CSSProperties => ({
  fontFamily: fonts.label.family,
  fontWeight: fonts.label.weight,
  fontSize: size,
  lineHeight: 1.2,
  letterSpacing: "0.16em",
  textTransform: "uppercase",
  color,
});

/** Splits a display value like "64 cm" or "328 PSI" into the figure and its unit (same words, two styles). */
export const splitUnit = (display: string): [string, string] => {
  const m = display.match(/^([#~≈]?[\d.,]+(?:\s*[–-]\s*[\d.,]+)?)\s*(.*)$/);
  return m ? [m[1], m[2]] : [display, ""];
};

/*
 * POWER MODE (docs/STYLE_BIBLE.md section 6): versus rounds, rank reveals, final verdicts.
 * Same palette, grade, grain and mono labels as Field Archive; headlines and big figures switch to
 * Barlow Condensed ExtraBold capitals (OFL, already in public/fonts), and moves become hard cuts with
 * a punch-in on the footage and a bass hit on the hit frame (cue added in BreedDocVideo).
 */
for (const [file, weight] of [
  ["BarlowCondensed-Bold.ttf", "700"],
  ["BarlowCondensed-ExtraBold.ttf", "800"],
] as const) {
  loadFont({ family: "Barlow Condensed", url: staticFile(`fonts/${file}`), weight });
}

export type DocMode = "archive" | "power";

/** Power headlines and figures: Barlow Condensed ExtraBold, capitals, tight. */
export const powerStyle = (size: number, color: string = doc.text): React.CSSProperties => ({
  fontFamily: "Barlow Condensed",
  fontWeight: 800,
  fontSize: size,
  lineHeight: 0.86,
  letterSpacing: "-0.005em",
  textTransform: "uppercase",
  fontVariantNumeric: "lining-nums",
  color,
});

/** Power-mode footage punch-in: a hard cut to `to` on the hit frame, then a slow creep (no bounce). */
export const punchScale = (frame: number, hit: number, from = 1.0, to = 1.18, creep = 0.0016) =>
  frame < hit ? from + creep * frame * 0.5 : to + creep * (frame - hit);
