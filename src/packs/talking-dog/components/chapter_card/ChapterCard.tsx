import React from "react";
import {
  AbsoluteFill,
  Easing,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { fonts, motion, msToFrame, palette } from "../../theme";
import type { ChapterCardProps } from "./schema";

/** The channel's own simple paw print: one main pad and four toe beans. */
const PawPrint: React.FC<{ size: number; color: string }> = ({ size, color }) => (
  <svg width={size} height={size} viewBox="0 0 100 100">
    <ellipse cx="50" cy="66" rx="24" ry="20" fill={color} />
    <ellipse cx="22" cy="40" rx="10" ry="13" fill={color} transform="rotate(-20 22 40)" />
    <ellipse cx="40" cy="24" rx="10" ry="13" fill={color} transform="rotate(-6 40 24)" />
    <ellipse cx="60" cy="24" rx="10" ry="13" fill={color} transform="rotate(6 60 24)" />
    <ellipse cx="78" cy="40" rx="10" ry="13" fill={color} transform="rotate(20 78 40)" />
  </svg>
);

// A walking trail of paws across the frame (fractions of width/height), left to right.
const PAW_TRAIL = [
  { x: 0.06, y: 0.78, r: 70 },
  { x: 0.17, y: 0.66, r: 100 },
  { x: 0.29, y: 0.8, r: 75 },
  { x: 0.41, y: 0.68, r: 105 },
  { x: 0.53, y: 0.82, r: 72 },
  { x: 0.65, y: 0.7, r: 102 },
  { x: 0.77, y: 0.84, r: 78 },
  { x: 0.89, y: 0.72, r: 98 },
];

const overshoot = Easing.bezier(0.34, 1.56, 0.64, 1);
const snapOut = Easing.bezier(0.5, 0, 0.75, 0);

/** Documentary style: dark card, an accent line wipes across, the title rises into place. */
const DocChapterCard: React.FC<{ title: string; accent: string }> = ({ title, accent }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const out = interpolate(frame, [durationInFrames - 4, durationInFrames], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  return (
    <AbsoluteFill style={{ backgroundColor: "#0B0C10", justifyContent: "center", alignItems: "center", opacity: out }}>
      <div
        style={{
          position: "absolute",
          top: "58%",
          left: "50%",
          height: 10,
          translate: "-50% 0",
          backgroundColor: accent,
          width: interpolate(frame, [0, 8], [0, 900], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
            easing: Easing.bezier(0.16, 1, 0.3, 1),
          }),
        }}
      />
      <div
        style={{
          fontFamily: fonts.display.family,
          fontWeight: fonts.display.weight,
          fontSize: 120,
          lineHeight: 1,
          color: "#F4F4F6",
          textTransform: "uppercase",
          textAlign: "center",
          padding: "0 120px",
          translate: interpolate(frame, [2, 9], ["0px 40px", "0px 0px"], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
            easing: Easing.bezier(0.16, 1, 0.3, 1),
          }),
          opacity: interpolate(frame, [2, 6], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
        }}
      >
        {title}
      </div>
    </AbsoluteFill>
  );
};

export const ChapterCard: React.FC<ChapterCardProps> = ({ title, style, accent }) => {
  if (style === "doc") return <DocChapterCard title={title} accent={accent ?? palette.emphasisYellow} />;
  return <ComicChapterCard title={title} />;
};

const ComicChapterCard: React.FC<{ title: string }> = ({ title }) => {
  const frame = useCurrentFrame();
  const { fps, width, height, durationInFrames } = useVideoConfig();

  const inFrames = Math.max(2, msToFrame(motion.overlayInMs, fps)); // ~150 ms
  const exitFrames = Math.max(2, msToFrame(motion.exitMs, fps)); // ~100 ms
  const exitStart = durationInFrames - exitFrames;
  const pawSize = 120;

  return (
    <AbsoluteFill
      style={{
        // Panel wipes in from the left, then out to the right.
        translate:
          frame < exitStart
            ? interpolate(frame, [0, inFrames], ["-100% 0%", "0% 0%"], {
                extrapolateLeft: "clamp",
                extrapolateRight: "clamp",
                easing: overshoot,
              })
            : interpolate(frame, [exitStart, durationInFrames], ["0% 0%", "100% 0%"], {
                extrapolateLeft: "clamp",
                extrapolateRight: "clamp",
                easing: snapOut,
              }),
        backgroundColor: palette.emphasisYellow,
        overflow: "hidden",
      }}
    >
      {/* Paw prints stamp down one after another while the panel arrives. */}
      {PAW_TRAIL.map((p, i) => {
        const stampAt = (i / PAW_TRAIL.length) * (inFrames + 2);
        return (
          <div
            key={i}
            style={{
              position: "absolute",
              left: p.x * width - pawSize / 2,
              top: p.y * height - pawSize / 2,
              rotate: `${p.r}deg`,
              opacity: frame >= stampAt ? 0.22 : 0,
              scale: interpolate(frame, [stampAt, stampAt + 1, stampAt + 2], [1.4, 0.92, 1], {
                extrapolateLeft: "clamp",
                extrapolateRight: "clamp",
              }),
            }}
          >
            <PawPrint size={pawSize} color={palette.villainBlack} />
          </div>
        );
      })}

      {/* Title pops in with a small overshoot. */}
      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", padding: "0 120px" }}>
        <div
          style={{
            fontFamily: fonts.display.family,
            fontWeight: fonts.display.weight,
            fontSize: 150,
            lineHeight: 1.05,
            textAlign: "center",
            color: palette.villainBlack,
            WebkitTextStroke: `16px ${palette.captionWhite}`,
            paintOrder: "stroke fill",
            filter: "drop-shadow(0 10px 0 rgba(0,0,0,0.85))",
            rotate: "-2deg",
            opacity: frame >= 2 ? 1 : 0,
            scale: interpolate(
              frame,
              [2, 2 + inFrames * 0.6, 2 + inFrames],
              [0.6, motion.overlayOvershootScale, 1],
              { extrapolateLeft: "clamp", extrapolateRight: "clamp" },
            ),
          }}
        >
          {title}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
