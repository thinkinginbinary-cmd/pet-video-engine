import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { doc, labelStyle, titleStyle } from "../../theme";
import { type BreedRef, CoverMedia, DocGrade } from "../shared/media";
import type { VersusSplitProps } from "./schema";

const SLANT = 140;
const ease = Easing.bezier(0.16, 1, 0.3, 1);

const Tick: React.FC<{ size: number; color: string }> = ({ size, color }) => (
  <svg width={size} height={size} viewBox="0 0 100 100">
    <circle cx={50} cy={50} r={46} fill={color} stroke="#0B0C10" strokeWidth={6} />
    <path d="M 28 52 L 44 68 L 74 34" fill="none" stroke="#0B0C10" strokeWidth={12} strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

const Half: React.FC<{
  side: "left" | "right"; breed: BreedRef; ticks: number; won: boolean; lost: boolean; resultK: number; durationInFrames: number;
}> = ({ side, breed, ticks, won, lost, resultK, durationInFrames }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const half = width / 2;
  const clip = side === "left"
    ? `polygon(0 0, ${half + SLANT / 2}px 0, ${half - SLANT / 2}px ${height}px, 0 ${height}px)`
    : `polygon(${half + SLANT / 2}px 0, ${width}px 0, ${width}px ${height}px, ${half - SLANT / 2}px ${height}px)`;
  const enter = interpolate(frame, [0, 8], [side === "left" ? -width * 0.15 : width * 0.15, 0], {
    extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease,
  });
  const boxLeft = side === "left" ? 0 : half - SLANT / 2;
  const boxW = half + SLANT / 2;
  return (
    <AbsoluteFill style={{ clipPath: clip, translate: `${enter}px 0` }}>
      <div style={{ position: "absolute", left: boxLeft, top: 0, width: boxW, height }}>
        <CoverMedia
          media={breed.media}
          w={boxW}
          h={height}
          accent={breed.accent}
          durationInFrames={durationInFrames}
          filter={lost ? `grayscale(${resultK}) brightness(${1 - 0.45 * resultK})` : undefined}
        />
        <DocGrade />
        <AbsoluteFill style={{ background: `linear-gradient(180deg, rgba(10,11,15,0.85) 0%, rgba(10,11,15,0) 32%)` }} />
      </div>
      <div
        style={{
          position: "absolute",
          top: 160,
          [side === "left" ? "left" : "right"]: 90,
          display: "flex",
          flexDirection: "column",
          alignItems: side === "left" ? "flex-start" : "flex-end",
          gap: 14,
        }}
      >
        <div style={{ width: 110, height: 10, backgroundColor: breed.accent }} />
        <div style={titleStyle(breed.name.length > 10 ? 84 : 100)}>{breed.name}</div>
        <div style={{ display: "flex", gap: 10 }}>
          {Array.from({ length: ticks + (won ? 1 : 0) }).map((_, i) => (
            <div
              key={i}
              style={{
                width: 30,
                height: 30,
                borderRadius: "50%",
                backgroundColor: breed.accent,
                scale: String(won && i === ticks ? interpolate(resultK, [0, 0.6, 1], [0, 1.4, 1]) : 1),
              }}
            />
          ))}
        </div>
      </div>
      {won ? (
        <div
          style={{
            position: "absolute",
            left: side === "left" ? half / 2 - 110 : half + half / 2 - 110,
            top: height / 2 - 80,
            scale: String(interpolate(resultK, [0, 0.6, 1], [0.2, 1.25, 1])),
            opacity: resultK > 0 ? 1 : 0,
            filter: `drop-shadow(0 0 40px ${breed.accent})`,
          }}
        >
          <Tick size={220} color={breed.accent} />
        </div>
      ) : null}
    </AbsoluteFill>
  );
};

export const VersusSplit: React.FC<VersusSplitProps & { durationInFrames: number }> = ({
  left, right, vsText, title, result, scoreBefore, durationInFrames,
}) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const [sl, sr] = scoreBefore ?? [0, 0];
  const resultK = result
    ? interpolate(frame, [result.atFrame, result.atFrame + 8], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })
    : 0;
  const winL = result?.winner === "left" && resultK > 0;
  const winR = result?.winner === "right" && resultK > 0;

  return (
    <AbsoluteFill style={{ backgroundColor: doc.bg }}>
      <Half side="left" breed={left} ticks={sl} won={winL} lost={winR} resultK={resultK} durationInFrames={durationInFrames} />
      <Half side="right" breed={right} ticks={sr} won={winR} lost={winL} resultK={resultK} durationInFrames={durationInFrames} />
      {/* The dividing line. */}
      <svg width={width} height={height} style={{ position: "absolute" }}>
        <line x1={width / 2 + SLANT / 2} y1={0} x2={width / 2 - SLANT / 2} y2={height} stroke="#0B0C10" strokeWidth={22} />
        <line x1={width / 2 + SLANT / 2} y1={0} x2={width / 2 - SLANT / 2} y2={height} stroke={doc.text} strokeWidth={6} />
      </svg>
      {/* VS badge. */}
      <div
        style={{
          position: "absolute",
          left: width / 2 - 95,
          top: height / 2 - 95,
          width: 190,
          height: 190,
          borderRadius: "50%",
          backgroundColor: "#0B0C10",
          border: `8px solid ${doc.text}`,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          ...titleStyle(84),
          scale: String(interpolate(frame, [4, 8, 10], [0, 1.2, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })),
          rotate: `${interpolate(frame, [4, 10], [-30, -6], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })}deg`,
        }}
      >
        {vsText ?? "vs"}
      </div>
      {title ? (
        <div
          style={{
            position: "absolute",
            top: 40,
            left: "50%",
            translate: "-50% 0",
            padding: "14px 40px",
            backgroundColor: "rgba(10,11,15,0.88)",
            border: `3px solid ${doc.panelLine}`,
            borderRadius: 10,
            ...labelStyle(44, doc.text),
            textTransform: "uppercase",
            whiteSpace: "nowrap",
          }}
        >
          {title}
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
