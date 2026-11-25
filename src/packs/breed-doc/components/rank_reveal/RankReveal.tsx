import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { doc, titleStyle } from "../../theme";
import { CoverMedia, DocGrade } from "../shared/media";
import type { RankRevealProps } from "./schema";

const ease = Easing.bezier(0.16, 1, 0.3, 1);

export const RankReveal: React.FC<RankRevealProps & { durationInFrames: number }> = ({
  display, breed, revealAtFrame, durationInFrames,
}) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const rv = revealAtFrame ?? 14;
  const k = interpolate(frame, [rv, rv + 8], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease });
  // Number: slams in (300% -> 95% -> 100%), then moves to the top-left corner and shrinks.
  const slam = interpolate(frame, [0, 3, 5], [3, 0.95, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const numSize = 520;
  const cx = interpolate(k, [0, 1], [width / 2, 210]);
  const cy = interpolate(k, [0, 1], [height / 2, 190]);
  const sc = slam * interpolate(k, [0, 1], [1, 0.42]);
  const shake = frame < 6 ? Math.sin(frame * 2.7) * (6 - frame) * 3 : 0;

  return (
    <AbsoluteFill style={{ backgroundColor: doc.bg }}>
      {/* The breed wipes in from the right, behind the number. */}
      <AbsoluteFill style={{ clipPath: `inset(0 0 0 ${(1 - k) * 100}%)` }}>
        <CoverMedia media={breed.media} w={width} h={height} accent={breed.accent} durationInFrames={durationInFrames} push={[1.12, 1.02]} />
        <DocGrade />
        <AbsoluteFill style={{ background: "linear-gradient(0deg, rgba(10,11,15,0.85) 0%, rgba(10,11,15,0) 40%)" }} />
      </AbsoluteFill>
      <div
        style={{
          position: "absolute",
          left: cx,
          top: cy,
          translate: `calc(-50% + ${shake}px) -50%`,
          scale: String(sc),
          ...titleStyle(numSize, breed.accent),
          WebkitTextStroke: "14px #0B0C10",
          paintOrder: "stroke fill",
          filter: `drop-shadow(0 0 50px ${breed.accent}88)`,
          whiteSpace: "nowrap",
        }}
      >
        {display}
      </div>
      <div
        style={{
          position: "absolute",
          left: 110,
          bottom: 250,
          ...titleStyle(150),
          opacity: k,
          translate: `${interpolate(k, [0, 1], [-80, 0])}px 0`,
          textShadow: "0 8px 0 rgba(0,0,0,0.6)",
        }}
      >
        {breed.name}
      </div>
    </AbsoluteFill>
  );
};
