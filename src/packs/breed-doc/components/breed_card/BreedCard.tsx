import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { doc, labelStyle, numberStyle, textShadow, titleStyle } from "../../theme";
import { Flag, hasFlag } from "../shared/flags";
import { CoverMedia, DocGrade } from "../shared/media";
import { DepthIn, drift, LineReveal, NumberLock, Rule, splitLines, WipeIn } from "../shared/motion";
import type { BreedCardProps } from "./schema";

/**
 * Choreography (frames): footage is already there (it is a cut) -> country label wipes on (3)
 * -> name rises line by line (5) -> accent rule draws (12) -> fact strip comes forward out of depth (14)
 * -> each value drops in and locks (19, +5 each) -> temperament words last (24). Everything has landed
 * by about 1 s: breed cards repeat through a video and must not make the viewer wait.
 */
export const BreedCard: React.FC<BreedCardProps & { durationInFrames: number }> = ({
  breed, country, rows, chips, blurBackground, durationInFrames,
}) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const [tx, ty] = drift(breed.name, frame, fps, 1);
  const nameLines = splitLines(breed.name, 11);
  const nameSize = nameLines.length > 1 ? 196 : breed.name.length > 9 ? 210 : 240;
  const facts = rows ?? [];

  return (
    <AbsoluteFill style={{ backgroundColor: doc.bg }}>
      <CoverMedia
        media={breed.media}
        name={breed.name}
        w={width}
        h={height}
        accent={breed.accent}
        durationInFrames={durationInFrames}
        aim={[0.68, 0.42]}
        push={[1.14, 1.2]}
        filter={blurBackground ? "blur(16px) brightness(0.75)" : undefined}
      />
      <DocGrade top={0.3} bottom={0.55} />
      <AbsoluteFill
        style={{ background: "linear-gradient(90deg, rgba(10,11,13,0.9) 0%, rgba(10,11,13,0.62) 30%, rgba(10,11,13,0) 58%)" }}
      />
      {/* Type layer: nearer than the footage, so it drifts a little more (parallax). */}
      <div style={{ position: "absolute", left: 124 + tx, top: 236 + ty, display: "flex", flexDirection: "column", gap: 30 }}>
        {country ? (
          <WipeIn at={3} style={{ display: "flex", alignItems: "center", gap: 18 }}>
            {hasFlag(country.code) ? (
              <div style={{ boxShadow: doc.shadowFar, outline: "1px solid rgba(255,255,255,0.18)", lineHeight: 0 }}>
                <Flag code={country.code} height={30} />
              </div>
            ) : null}
            <div style={{ ...labelStyle(26, doc.text), textShadow }}>{country.name}</div>
          </WipeIn>
        ) : null}
        <LineReveal lines={nameLines} at={5} style={{ ...titleStyle(nameSize), textShadow }} />
        <Rule at={12} width={150} height={6} color={breed.accent} />
        {(chips ?? []).length ? (
          <WipeIn at={24}>
            <div style={{ ...labelStyle(24, doc.muted), textShadow, display: "flex", gap: 22 }}>
              {(chips ?? []).map((c, i) => (
                <span key={i} style={{ display: "flex", gap: 22 }}>
                  {i ? <span style={{ color: breed.accent }}>/</span> : null}
                  {c}
                </span>
              ))}
            </div>
          </WipeIn>
        ) : null}
      </div>
      {facts.length ? (
        <div style={{ position: "absolute", left: 124 + tx * 1.4, bottom: 110 + ty * 1.4 }}>
          <DepthIn at={14} style={{ display: "flex", backgroundColor: "rgba(14,15,18,0.86)", borderTop: `2px solid ${breed.accent}` }}>
            {facts.map((r, i) => (
              <div
                key={i}
                style={{
                  padding: "26px 44px 30px",
                  borderLeft: i ? `1px solid ${doc.line}` : undefined,
                  display: "flex",
                  flexDirection: "column",
                  gap: 14,
                  minWidth: 230,
                }}
              >
                <WipeIn at={16 + i * 5}>
                  <div style={labelStyle(20)}>{r.label}</div>
                </WipeIn>
                <NumberLock at={19 + i * 5} style={numberStyle(92)}>
                  {r.display}
                </NumberLock>
              </div>
            ))}
          </DepthIn>
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
