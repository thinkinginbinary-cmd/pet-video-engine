import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { doc, labelStyle, titleStyle } from "../../theme";
import { CoverMedia, DocGrade } from "../shared/media";
import type { FinalBoardProps } from "./schema";

const Crown: React.FC<{ size: number; color: string }> = ({ size, color }) => (
  <svg width={size} height={size * 0.7} viewBox="0 0 100 70">
    <path d="M 6 62 L 12 18 L 32 40 L 50 8 L 68 40 L 88 18 L 94 62 Z" fill={color} stroke="#0B0C10" strokeWidth={5} strokeLinejoin="round" />
    <circle cx={12} cy={16} r={6} fill={color} stroke="#0B0C10" strokeWidth={4} />
    <circle cx={50} cy={7} r={6} fill={color} stroke="#0B0C10" strokeWidth={4} />
    <circle cx={88} cy={16} r={6} fill={color} stroke="#0B0C10" strokeWidth={4} />
  </svg>
);

export const FinalBoard: React.FC<FinalBoardProps & { durationInFrames: number }> = ({ title, entries, durationInFrames }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const winner = entries[0];
  const rest = entries.slice(1);
  const n = rest.length;
  // Rows land from the bottom up; the winner last.
  const winAt = 4 + n * 5;
  const winK = interpolate(frame, [winAt, winAt + 6], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  return (
    <AbsoluteFill style={{ backgroundColor: doc.bg }}>
      {/* Winner's footage on the right half. */}
      <div style={{ position: "absolute", right: 0, top: 0, width: width * 0.5, height, opacity: winK }}>
        <CoverMedia media={winner.breed.media} w={width * 0.5} h={height} accent={winner.breed.accent} durationInFrames={durationInFrames} />
        <DocGrade />
        <AbsoluteFill style={{ background: `linear-gradient(90deg, ${doc.bg} 0%, rgba(14,15,19,0) 35%)` }} />
      </div>
      {title ? <div style={{ position: "absolute", left: 110, top: 70, ...titleStyle(80) }}>{title}</div> : null}
      <div style={{ position: "absolute", left: 110, top: title ? 200 : 120, width: width * 0.52, display: "flex", flexDirection: "column", gap: 18 }}>
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 30,
            padding: "26px 34px",
            backgroundColor: doc.panel,
            border: `5px solid ${winner.breed.accent}`,
            borderRadius: 16,
            boxShadow: `0 0 ${60 * winK}px ${winner.breed.accent}88`,
            opacity: winK,
            scale: String(interpolate(winK, [0, 0.6, 1], [0.8, 1.05, 1])),
          }}
        >
          <Crown size={110} color={doc.gold} />
          <div style={titleStyle(110, winner.breed.accent)}>{winner.display}</div>
          <div style={titleStyle(winner.breed.name.length > 10 ? 70 : 84)}>{winner.breed.name}</div>
        </div>
        {rest.map((e, i) => {
          const at = 4 + (n - 1 - i) * 5;
          const k = interpolate(frame, [at, at + 5], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
          return (
            <div
              key={i}
              style={{
                display: "flex",
                alignItems: "center",
                gap: 30,
                padding: "16px 34px",
                backgroundColor: doc.panel,
                borderLeft: `10px solid ${e.breed.accent}`,
                borderRadius: 12,
                opacity: k,
                translate: `${(1 - k) * -60}px 0`,
              }}
            >
              <div style={{ ...titleStyle(70, e.breed.accent), width: 150 }}>{e.display}</div>
              <div style={{ ...labelStyle(54, doc.text), textTransform: "uppercase" }}>{e.breed.name}</div>
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
