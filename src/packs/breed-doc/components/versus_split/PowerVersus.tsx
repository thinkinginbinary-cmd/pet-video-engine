import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { doc, labelStyle, powerStyle, punchScale, textShadow } from "../../theme";
import { type BreedRef, CoverMedia, DocGrade, Scrim } from "../shared/media";
import { splitLines } from "../shared/motion";
import type { VersusSplitProps } from "./schema";

const GUTTER = 12;

/**
 * Power-mode versus round (docs/STYLE_BIBLE.md section 6). Same palette, grade and mono labels as
 * Field Archive, but it hits: everything is on screen from the first frame (a hard cut, no slide-ins),
 * names are condensed capitals, the "vs" sits on a red block. On result.atFrame, a hard cut: the
 * winner's footage punches in (1.0 -> 1.18, then creeps), the loser's half drops to grey and dark,
 * an archive-red band slams under the winner's name and its new tally stroke appears. The bass hit is
 * cued on the same frame (BreedDocVideo). No scale pops on graphics, no glow, no shake.
 */
const PowerHalf: React.FC<{
  side: "left" | "right"; breed: BreedRef; ticks: number; won: boolean; lost: boolean; hit: number; durationInFrames: number; hero?: boolean;
}> = ({ side, breed, ticks, won, lost, hit, durationInFrames, hero }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const L = side === "left";
  const boxW = width / 2 - GUTTER / 2;
  const z = won ? punchScale(frame, hit) : 1 + 0.0008 * frame;
  const lines = splitLines(breed.name, 11);
  const size = lines.length > 1 ? 150 : breed.name.length > 9 ? 168 : 190;
  return (
    <div style={{ position: "absolute", top: 0, height, width: boxW, left: L ? 0 : width / 2 + GUTTER / 2, overflow: "hidden" }}>
      <div style={{ position: "absolute", inset: 0, scale: String(z), transformOrigin: "50% 40%" }}>
        <CoverMedia
          media={breed.media}
          name={breed.name}
          w={boxW}
          h={height}
          accent={breed.accent}
          durationInFrames={durationInFrames}
          aim={[0.5, 0.38]}
          push={[1, 1]}
          hero={hero}
          filter={lost ? "grayscale(0.9) brightness(0.5)" : undefined}
        />
      </div>
      <DocGrade top={0.45} bottom={0.8} />
      {/* Winner's band: archive red, full half-width, slammed in on the hit (hard cut). */}
      {won ? <div style={{ position: "absolute", left: 0, right: 0, bottom: 0, height: 290, backgroundColor: doc.red }} /> : null}
      <Scrim
        spread={[130, 90]}
        strength={won ? 0 : 0.7}
        style={{
          position: "absolute",
          bottom: 92,
          [L ? "left" : "right"]: 84,
          display: "flex",
          flexDirection: "column",
          alignItems: L ? "flex-start" : "flex-end",
          gap: 22,
          opacity: lost ? 0.62 : 1,
        }}
      >
        <div style={{ ...powerStyle(size), textShadow, textAlign: L ? "left" : "right" }}>
          {lines.map((ln, i) => (
            <div key={i}>{ln}</div>
          ))}
        </div>
        <div style={{ display: "flex", flexDirection: L ? "row" : "row-reverse", gap: 12 }}>
          {Array.from({ length: ticks + (won ? 1 : 0) }).map((_, i) => (
            <div key={i} style={{ width: 8, height: 44, backgroundColor: doc.text, rotate: "10deg" }} />
          ))}
        </div>
      </Scrim>
    </div>
  );
};

export const PowerVersus: React.FC<VersusSplitProps & { durationInFrames: number }> = ({
  left, right, vsText, title, result, scoreBefore, durationInFrames,
}) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const [sl, sr] = scoreBefore ?? [0, 0];
  const hit = result?.atFrame ?? 99999;
  const after = frame >= hit;
  const winL = after && result?.winner === "left";
  const winR = after && result?.winner === "right";

  return (
    <AbsoluteFill style={{ backgroundColor: doc.ink }}>
      <PowerHalf side="left" breed={left} ticks={sl} won={winL} lost={winR} hit={hit} durationInFrames={durationInFrames} hero={result?.winner === "left"} />
      <PowerHalf side="right" breed={right} ticks={sr} won={winR} lost={winL} hit={hit} durationInFrames={durationInFrames} hero={result?.winner === "right"} />
      {vsText === "" ? null : <div
        style={{
          position: "absolute",
          left: width / 2,
          top: height / 2,
          translate: "-50% -50%",
          width: 150,
          height: 150,
          backgroundColor: doc.red,
          display: "grid",
          placeItems: "center",
          boxShadow: "0 10px 30px rgba(0,0,0,0.5)",
        }}
      >
        <div style={{ ...powerStyle(96), marginTop: 6 }}>{vsText ?? "vs"}</div>
      </div>}
      {title ? (
        <div style={{ position: "absolute", top: 78, left: 0, width, display: "flex", justifyContent: "center" }}>
          <div style={{ ...labelStyle(38, doc.text), letterSpacing: "0.24em", padding: "16px 32px", backgroundColor: doc.ink }}>{title}</div>
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
