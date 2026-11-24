import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from "remotion";
import { palette } from "../../theme";
import type { VillainLookProps } from "./schema";

const EASE_FRAMES = 10;

export const VillainLook: React.FC<VillainLookProps> = ({ tone, fromFrame }) => {
  const frame = useCurrentFrame();
  const from = fromFrame ?? 0;
  if (frame < from) return null;
  const k = interpolate(frame, [from, from + EASE_FRAMES], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });
  const tint = tone === "warm" ? "rgba(255,70,20,0.28)" : "rgba(40,70,160,0.32)";
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      {/* Colour shift. */}
      <AbsoluteFill style={{ backgroundColor: tint, mixBlendMode: "color", opacity: k * 0.8 }} />
      <AbsoluteFill style={{ backgroundColor: "rgba(0,0,0,0.25)", mixBlendMode: "multiply", opacity: k }} />
      {/* Heavy vignette: near-black closing in, with a red rim at the very edge. */}
      <AbsoluteFill
        style={{
          opacity: k,
          background: `radial-gradient(ellipse 62% 62% at 50% 46%, rgba(0,0,0,0) 45%, ${palette.villainBlack}CC 78%, ${palette.villainBlack} 92%)`,
        }}
      />
      <AbsoluteFill
        style={{
          opacity: k,
          boxShadow: `inset 0 0 90px 24px ${palette.alertRed}AA`,
        }}
      />
    </AbsoluteFill>
  );
};
