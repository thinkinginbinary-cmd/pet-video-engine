import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { doc, powerStyle, punchScale, textShadow } from "../../theme";
import { CoverMedia, Scrim } from "../shared/media";
import { splitLines } from "../shared/motion";
import type { RankRevealProps } from "./schema";

/**
 * Power-mode rank reveal (docs/STYLE_BIBLE.md section 6), the default for rank reveals.
 * Frame 0: hard cut to warm black with the rank as written ("#2") in huge condensed capitals, the
 * "#" in archive red. revealAtFrame: hard cut to the breed's footage, already punched in (1.18, then
 * a slow creep), the rank now big at the left over a dark scrim, the name in condensed capitals under
 * a thick red bar. The bass hit is cued on the reveal frame (BreedDocVideo). No slides, no scale pops.
 */
export const PowerRank: React.FC<RankRevealProps & { durationInFrames: number }> = ({ display, breed, revealAtFrame, durationInFrames }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const rv = revealAtFrame ?? 14;
  const hash = display.startsWith("#");
  const digits = hash ? display.slice(1) : display;
  const revealed = frame >= rv;
  const nameLines = splitLines(breed.name, 11);

  const rank = (size: number) => (
    <div style={{ display: "flex", alignItems: "flex-start", ...powerStyle(size), lineHeight: 0.8 }}>
      {hash ? <span style={{ color: doc.red, fontSize: size * 0.46, marginTop: size * 0.06, marginRight: size * 0.02 }}>#</span> : null}
      <span style={{ textShadow: revealed ? textShadow : undefined }}>{digits}</span>
    </div>
  );

  if (!revealed) {
    return (
      <AbsoluteFill style={{ backgroundColor: doc.ink, justifyContent: "center", alignItems: "center" }}>
        {rank(760)}
      </AbsoluteFill>
    );
  }
  return (
    <AbsoluteFill style={{ backgroundColor: doc.ink }}>
      <div style={{ position: "absolute", inset: 0, scale: String(punchScale(frame, rv)), transformOrigin: "62% 40%" }}>
        <CoverMedia media={breed.media} name={breed.name} w={width} h={height} accent={breed.accent} durationInFrames={durationInFrames} aim={[0.66, 0.42]} push={[1, 1]} hero />
      </div>
      <AbsoluteFill style={{ background: "linear-gradient(90deg, rgba(15,13,10,0.9) 0%, rgba(15,13,10,0.6) 34%, rgba(15,13,10,0) 60%)" }} />
      <AbsoluteFill style={{ background: "linear-gradient(0deg, rgba(15,13,10,0.7) 0%, rgba(15,13,10,0) 40%)" }} />
      <Scrim spread={[150, 60]} strength={0.55} style={{ position: "absolute", left: 110, top: 96 }}>{rank(520)}</Scrim>
      <Scrim spread={[140, 90]} strength={0.6} style={{ position: "absolute", left: 118, bottom: 100 }}>
        <div style={{ width: 200, height: 14, backgroundColor: doc.red, marginBottom: 30 }} />
        <div style={{ ...powerStyle(nameLines.length > 1 ? 150 : 190), textShadow }}>
          {nameLines.map((ln, i) => (
            <div key={i}>{ln}</div>
          ))}
        </div>
      </Scrim>
    </AbsoluteFill>
  );
};
