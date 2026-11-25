import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { doc, textShadow, titleStyle } from "../../theme";
import { CoverMedia, DocGrade } from "../shared/media";
import { drift, LineReveal, Rule, splitLines } from "../shared/motion";
import type { TypePlateProps } from "./schema";

/** Choreography: blurred footage is there from the cut -> lines rise one after another (4, +4 each) -> accent rule draws. */
export const TypePlate: React.FC<TypePlateProps & { durationInFrames: number }> = ({ text, breed, accent, durationInFrames }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const color = accent ?? breed?.accent ?? doc.gold;
  const lines = splitLines(text, 16);
  const size = lines.length <= 2 ? 190 : lines.length === 3 ? 150 : 120;
  const [tx, ty] = drift(text, frame, fps, 1);
  return (
    <AbsoluteFill style={{ backgroundColor: doc.bg }}>
      {breed ? (
        <CoverMedia media={breed.media} w={width} h={height} accent={breed.accent} durationInFrames={durationInFrames} push={[1.12, 1.2]} filter="blur(22px) brightness(0.55)" />
      ) : null}
      <DocGrade top={0.4} bottom={0.5} />
      <AbsoluteFill style={{ justifyContent: "center", paddingLeft: 140, translate: `${tx}px ${ty}px` }}>
        <LineReveal
          lines={lines}
          at={4}
          style={{ ...titleStyle(size), textShadow }}
        />
        <div style={{ marginTop: 40 }}>
          <Rule at={6 + lines.length * 4} width={170} height={6} color={color} />
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
