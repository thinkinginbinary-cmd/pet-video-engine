import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { doc, labelStyle, textShadow, titleStyle } from "../../theme";
import { Paper } from "../shared/finish";
import { type BreedRef, CoverMedia, DocGrade, Scrim } from "../shared/media";
import { DepthIn, drift, EASE, LineReveal, MoBlur, prog, Rule, splitLines, WipeIn } from "../shared/motion";
import { PowerVersus } from "./PowerVersus";
import type { VersusSplitProps } from "./schema";

const ENTER = 16;
const GUTTER = 10; // the dark gap between the two halves

/**
 * Field Archive versus: two films side by side, split straight down the middle by a thin dark
 * gutter (no gaming slant). The script's "vs" is printed on a small paper tag pinned over the
 * gutter. Round title in mono at the top; each name in serif at the bottom with a hairline and
 * rounds won as tally strokes (no digits, so no number the script doesn't say).
 *
 * Choreography: halves slide in from their own sides (0-16, blurred while fast) -> tag comes
 * forward out of depth (9) -> both names rise together (12) -> round title wipes on (18).
 * Round result at result.atFrame: the other half drains to grey and dims; the winner's hairline
 * turns red and its new tally stroke draws.
 */
const Half: React.FC<{
  side: "left" | "right"; breed: BreedRef; ticks: number; won: boolean; lost: boolean; resultK: number; durationInFrames: number; hero?: boolean;
}> = ({ side, breed, ticks, won, lost, resultK, durationInFrames, hero }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const L = side === "left";
  const boxW = width / 2 - GUTTER / 2;
  const x = (f: number) => (1 - prog(f, 0, ENTER, EASE.depth)) * (L ? -1 : 1) * width * 0.12;
  const [tx, ty] = drift(breed.name, frame, fps, 1);
  const nameAt = 12; // both names land together (motion audit): the dogs, not the type, carry the moment
  const origin = L ? "0 50%" : "100% 50%";
  return (
    <div style={{ position: "absolute", top: 0, height, width: boxW, left: L ? 0 : width / 2 + GUTTER / 2, overflow: "hidden" }}>
      <MoBlur vx={x(frame) - x(frame - 1)} style={{ position: "absolute", inset: 0, translate: `${x(frame)}px 0` }}>
        <div style={{ position: "absolute", inset: 0 }}>
          <CoverMedia
            media={breed.media}
            name={breed.name}
            w={boxW}
            h={height}
            accent={breed.accent}
            durationInFrames={durationInFrames}
            aim={[0.5, 0.4]}
            hero={hero}
            filter={lost ? `grayscale(${0.85 * resultK}) brightness(${1 - 0.4 * resultK})` : undefined}
          />
          <DocGrade top={0.5} bottom={0.75} />
        </div>
      </MoBlur>
      <Scrim
        spread={[130, 90]}
        style={{
          position: "absolute",
          bottom: 100 + ty,
          [L ? "left" : "right"]: 96 + (L ? tx : -tx),
          display: "flex",
          flexDirection: "column",
          alignItems: L ? "flex-start" : "flex-end",
          gap: 24,
          opacity: lost ? 1 - 0.18 * resultK : 1,
        }}
      >
        <LineReveal lines={splitLines(breed.name, 12)} at={nameAt} align={L ? "left" : "right"} style={{ ...titleStyle(breed.name.length > 9 ? 112 : 124), textShadow }} />
        <div style={{ display: "flex", flexDirection: L ? "row" : "row-reverse", alignItems: "flex-end", gap: 14 }}>
          <div style={{ position: "relative", width: 300, height: 2, marginBottom: 2 }}>
            <Rule at={nameAt + 6} width={300} height={1} color={doc.line} style={{ position: "absolute", transformOrigin: origin }} />
            {won ? <Rule at={0} width={300 * resultK} height={2} color={doc.red} style={{ position: "absolute", [L ? "left" : "right"]: 0, transformOrigin: origin }} /> : null}
          </div>
          {/* Tally strokes: rounds won. */}
          {Array.from({ length: ticks + (won ? 1 : 0) }).map((_, i) => {
            const k = i === ticks ? resultK : prog(frame, nameAt + 10 + i * 3, 8, EASE.reveal);
            return (
              <div
                key={i}
                style={{ width: 3, height: 30, backgroundColor: i === ticks ? doc.red : doc.text, transformOrigin: "50% 100%", scale: `1 ${k}`, rotate: "8deg" }}
              />
            );
          })}
        </div>
      </Scrim>
    </div>
  );
};

export const VersusSplit: React.FC<VersusSplitProps & { durationInFrames: number }> = (props) =>
  props.mode === "power" ? <PowerVersus {...props} /> : <ArchiveVersus {...props} />;

const ArchiveVersus: React.FC<VersusSplitProps & { durationInFrames: number }> = ({
  left, right, vsText, title, result, scoreBefore, durationInFrames,
}) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const [sl, sr] = scoreBefore ?? [0, 0];
  const resultK = result ? prog(frame, result.atFrame, 12, EASE.reveal) : 0;
  const winL = result?.winner === "left" && resultK > 0;
  const winR = result?.winner === "right" && resultK > 0;

  return (
    <AbsoluteFill style={{ backgroundColor: doc.ink }}>
      <Half side="left" breed={left} ticks={sl} won={winL} lost={winR} resultK={resultK} durationInFrames={durationInFrames} hero={result?.winner === "left"} />
      <Half side="right" breed={right} ticks={sr} won={winR} lost={winL} resultK={resultK} durationInFrames={durationInFrames} hero={result?.winner === "right"} />
      {/* The paper tag pinned over the gutter, with the script's "vs" printed on it. */}
      {vsText === "" ? null : <div style={{ position: "absolute", left: width / 2, top: height / 2, translate: "-50% -50%" }}>
        <DepthIn at={9}>
          <div style={{ width: 132, height: 132, position: "relative", rotate: "-2deg" }}>
            <Paper edge={0.3}>
              <AbsoluteFill style={{ justifyContent: "center", alignItems: "center" }}>
                <div style={{ ...titleStyle(76, doc.paperInk), fontStyle: "italic", marginTop: -8 }}>{vsText ?? "vs"}</div>
              </AbsoluteFill>
            </Paper>
          </div>
        </DepthIn>
      </div>}
      {title ? (
        <div style={{ position: "absolute", top: 82, left: 0, width, display: "flex", justifyContent: "center" }}>
          <WipeIn at={18}>
            <div style={{ ...labelStyle(36, doc.text), letterSpacing: "0.24em", textShadow, padding: "14px 30px", backgroundColor: "rgba(15,13,10,0.78)" }}>{title}</div>
          </WipeIn>
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
