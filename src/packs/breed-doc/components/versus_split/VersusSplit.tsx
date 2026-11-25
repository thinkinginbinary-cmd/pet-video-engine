import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { doc, labelStyle, textShadow, titleStyle } from "../../theme";
import { type BreedRef, CoverMedia, DocGrade } from "../shared/media";
import { drift, EASE, LineReveal, MoBlur, prog, Rule, splitLines, TrackIn, WipeIn } from "../shared/motion";
import type { VersusSplitProps } from "./schema";

const SLANT = 120;
const ENTER = 16;

/**
 * Choreography: the two halves travel in from their own sides out of depth (0-16, motion-blurred
 * while fast) -> the seam draws top to bottom (6) -> "vs" closes in from wide tracking (9)
 * -> names rise, left then right (12 / 15) -> round title wipes on with its hairlines (18).
 * Round result at result.atFrame: the other half drains to grey and dims, the winner's
 * accent rule extends and its new score mark draws in.
 */
const Half: React.FC<{
  side: "left" | "right"; breed: BreedRef; ticks: number; won: boolean; lost: boolean; resultK: number; durationInFrames: number;
}> = ({ side, breed, ticks, won, lost, resultK, durationInFrames }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const half = width / 2;
  const L = side === "left";
  const clip = L
    ? `polygon(0 0, ${half + SLANT / 2}px 0, ${half - SLANT / 2}px ${height}px, 0 ${height}px)`
    : `polygon(${half + SLANT / 2}px 0, ${width}px 0, ${width}px ${height}px, ${half - SLANT / 2}px ${height}px)`;
  const x = (f: number) => (1 - prog(f, 0, ENTER, EASE.depth)) * (L ? -1 : 1) * width * 0.16;
  const boxLeft = L ? 0 : half - SLANT / 2;
  const boxW = half + SLANT / 2;
  const [tx, ty] = drift(breed.name, frame, fps, 1);
  const nameAt = L ? 12 : 15;
  const ruleW = 120 + (won ? 140 * resultK : 0);
  return (
    <AbsoluteFill style={{ clipPath: clip }}>
      <MoBlur vx={x(frame) - x(frame - 1)} style={{ position: "absolute", left: boxLeft, top: 0, width: boxW, height, translate: `${x(frame)}px 0` }}>
        <div style={{ position: "absolute", inset: 0 }}>
          <CoverMedia
            media={breed.media}
            name={breed.name}
            w={boxW}
            h={height}
            accent={breed.accent}
            durationInFrames={durationInFrames}
            aim={[L ? 0.46 : 0.56, 0.4]}
            filter={lost ? `grayscale(${0.85 * resultK}) brightness(${1 - 0.4 * resultK})` : undefined}
          />
          <DocGrade top={0.55} bottom={0.75} />
        </div>
      </MoBlur>
      <div
        style={{
          position: "absolute",
          bottom: 104 + ty,
          [L ? "left" : "right"]: 100 - (L ? -tx : tx),
          display: "flex",
          flexDirection: "column",
          alignItems: L ? "flex-start" : "flex-end",
          gap: 22,
          opacity: lost ? 1 - 0.35 * resultK : 1,
        }}
      >
        <LineReveal
          lines={splitLines(breed.name, 11)}
          at={nameAt}
          align={L ? "left" : "right"}
          style={{ ...titleStyle(breed.name.length > 9 ? 118 : 132), textShadow }}
        />
        <div style={{ display: "flex", flexDirection: L ? "row" : "row-reverse", alignItems: "center", gap: 18 }}>
          <Rule at={nameAt + 6} width={ruleW} height={6} color={breed.accent} style={{ transformOrigin: L ? "0 50%" : "100% 50%" }} />
          {/* Rounds won, as marks (no digits, so no number appears that the script doesn't say). */}
          {Array.from({ length: ticks + (won ? 1 : 0) }).map((_, i) => (
            <Rule
              key={i}
              at={i === ticks ? 999999 : nameAt + 10 + i * 3}
              width={34}
              height={6}
              color={doc.text}
              style={i === ticks ? { scale: `${resultK} 1`, transformOrigin: L ? "0 50%" : "100% 50%" } : { transformOrigin: L ? "0 50%" : "100% 50%" }}
            />
          ))}
        </div>
      </div>
    </AbsoluteFill>
  );
};

export const VersusSplit: React.FC<VersusSplitProps & { durationInFrames: number }> = ({
  left, right, vsText, title, result, scoreBefore, durationInFrames,
}) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const [sl, sr] = scoreBefore ?? [0, 0];
  const resultK = result ? prog(frame, result.atFrame, 12, EASE.reveal) : 0;
  const winL = result?.winner === "left" && resultK > 0;
  const winR = result?.winner === "right" && resultK > 0;
  const seam = prog(frame, 6, 14, EASE.reveal);
  const x1 = width / 2 + SLANT / 2;
  const x2 = width / 2 - SLANT / 2;

  return (
    <AbsoluteFill style={{ backgroundColor: doc.ink }}>
      <Half side="left" breed={left} ticks={sl} won={winL} lost={winR} resultK={resultK} durationInFrames={durationInFrames} />
      <Half side="right" breed={right} ticks={sr} won={winR} lost={winL} resultK={resultK} durationInFrames={durationInFrames} />
      {/* The seam: a dark gap with a fine light edge, drawn top to bottom. */}
      <svg width={width} height={height} style={{ position: "absolute", filter: "drop-shadow(0 0 14px rgba(0,0,0,0.6))" }}>
        <line x1={x1} y1={0} x2={interpolate(seam, [0, 1], [x1, x2])} y2={height * seam} stroke={doc.ink} strokeWidth={14} />
        <line x1={x1} y1={0} x2={interpolate(seam, [0, 1], [x1, x2])} y2={height * seam} stroke={doc.text} strokeOpacity={0.85} strokeWidth={2} />
      </svg>
      <div style={{ position: "absolute", left: width / 2, top: height / 2, translate: "-50% -50%" }}>
        <TrackIn at={9} style={{ ...titleStyle(124), textShadow }}>{vsText ?? "vs"}</TrackIn>
      </div>
      {title ? (
        <div style={{ position: "absolute", top: 84, left: 0, width, display: "flex", justifyContent: "center", alignItems: "center", gap: 26 }}>
          <Rule at={20} width={90} height={1} color={doc.text} style={{ transformOrigin: "100% 50%", opacity: 0.6 }} />
          <WipeIn at={18}>
            <div style={{ ...labelStyle(28, doc.text), textShadow }}>{title}</div>
          </WipeIn>
          <Rule at={20} width={90} height={1} color={doc.text} style={{ opacity: 0.6 }} />
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
