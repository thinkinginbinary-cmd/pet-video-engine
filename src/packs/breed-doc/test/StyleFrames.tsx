/**
 * Style frames: one composition per key breed-doc graphic, rendered as stills for the
 * owner to approve the look before the motion pass. Data from the Rottweiler vs Cane
 * Corso test fixture (made-up numbers), so each frame carries the "Test fixture" label.
 * Render all six: style-frames.bat or `npx remotion still src/index.ts <id> out/style-frames/<id>.png --frame=<stillFrame>`.
 */
import React from "react";
import { AbsoluteFill } from "remotion";
import { TestFixtureLabel } from "../../talking-dog/test/ThemeTest";
import { Finish } from "../components/shared/finish";
import { BeatView } from "../video/BreedDocVideo";
import type { DocBeat } from "../video/schema";
import frames from "./styleframes.json";

export type StyleFrameDef = { id: string; stillFrame: number; durationInFrames: number; visual: DocBeat["visual"] };
export const STYLE_FRAMES = frames as unknown as StyleFrameDef[];

export const StyleFrame: React.FC<{ index: number }> = ({ index }) => {
  const f = STYLE_FRAMES[index];
  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      <BeatView beat={{ id: f.id, durationInFrames: f.durationInFrames, visual: f.visual }} />
      <Finish />
      <TestFixtureLabel />
    </AbsoluteFill>
  );
};
