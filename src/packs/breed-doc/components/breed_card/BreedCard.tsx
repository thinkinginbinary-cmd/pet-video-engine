import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { doc, labelStyle, numberStyle, splitUnit, textShadow, titleStyle } from "../../theme";
import { Flag, hasFlag } from "../shared/flags";
import { CoverMedia, DocGrade, Scrim } from "../shared/media";
import { drift, LineReveal, NumberLock, Rule, splitLines, WipeIn } from "../shared/motion";
import type { BreedCardProps } from "./schema";

/**
 * Field Archive breed card: footage first, type kept small and quiet on its dark side (LEMMiNO
 * restraint). Mono country line -> serif name -> index rule (red tick + hairline) -> facts as a
 * row of figures with mono units, separated by hairlines (no box) -> temperament words in mono.
 *
 * Choreography (frames): country line wipes on (3) -> name rises line by line (5) -> red tick then
 * hairline draw (12 / 14) -> each fact's label wipes (16, +5) and its figure drops and locks (19, +5)
 * -> temperament words last (26). All landed by about 1 s; breed cards repeat through a video.
 */
export const BreedCard: React.FC<BreedCardProps & { durationInFrames: number }> = ({
  breed, country, rows, chips, blurBackground, durationInFrames,
}) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const [tx, ty] = drift(breed.name, frame, fps, 1);
  const nameLines = splitLines(breed.name, 12);
  const nameSize = nameLines.length > 1 ? 170 : breed.name.length > 9 ? 190 : 220;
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
        aim={[0.66, 0.42]}
        push={[1.12, 1.17]}
        hero
        filter={blurBackground ? "blur(16px) brightness(0.75)" : undefined}
      />
      <DocGrade top={0.25} bottom={0.6} />
      <AbsoluteFill
        style={{ background: "linear-gradient(90deg, rgba(15,13,10,0.86) 0%, rgba(15,13,10,0.55) 30%, rgba(15,13,10,0) 56%)" }}
      />
      <Scrim spread={[140, 110]} style={{ position: "absolute", left: 128 + tx, top: 270 + ty, display: "flex", flexDirection: "column" }}>
        {country ? (
          <WipeIn at={3} style={{ display: "flex", alignItems: "center", gap: 16, marginBottom: 26 }}>
            {hasFlag(country.code) ? (
              <div style={{ lineHeight: 0, outline: "1px solid rgba(255,255,255,0.2)", filter: "saturate(0.75) brightness(0.95)" }}>
                <Flag code={country.code} height={30} />
              </div>
            ) : null}
            <div style={{ ...labelStyle(36, doc.text), letterSpacing: "0.22em", textShadow }}>{country.name}</div>
          </WipeIn>
        ) : null}
        <LineReveal lines={nameLines} at={5} style={{ ...titleStyle(nameSize), textShadow }} />
        {/* Index rule: a red tick, then a hairline running on from it. */}
        <div style={{ display: "flex", alignItems: "center", marginTop: 34 }}>
          <Rule at={12} width={56} height={4} color={doc.red} dur={8} />
          <Rule at={18} width={460} height={1} color={doc.line} dur={14} />
        </div>
        {(chips ?? []).length ? (
          <WipeIn at={26} style={{ marginTop: 22 }}>
            <div style={{ ...labelStyle(32, doc.text), letterSpacing: "0.18em", textShadow, display: "flex", gap: 22 }}>
              {(chips ?? []).map((c, i) => (
                <span key={i} style={{ display: "flex", gap: 18 }}>
                  {i ? <span style={{ color: doc.dim }}>/</span> : null}
                  {c}
                </span>
              ))}
            </div>
          </WipeIn>
        ) : null}
      </Scrim>
      {facts.length ? (
        // Figures are big; worded facts ("short-legged, long-bodied") shrink so the row always fits the frame.
        <Scrim spread={[120, 70]} style={{ position: "absolute", left: 128 + tx * 1.3, bottom: 100 + ty * 1.3, display: "flex" }}>
          {facts.map((r, i) => {
            const [fig, unit] = splitUnit(r.display);
            const chars = facts.reduce((n, f) => n + f.display.length, 0);
            const valueSize = Math.max(56, Math.min(112, Math.floor((1600 - 96 * facts.length) / (chars * 0.5))));
            return (
              <div
                key={i}
                style={{
                  paddingLeft: i ? 48 : 0,
                  paddingRight: 48,
                  borderLeft: i ? `1px solid ${doc.line}` : undefined,
                  display: "flex",
                  flexDirection: "column",
                  gap: 10,
                }}
              >
                <WipeIn at={16 + i * 5}>
                  <div style={{ ...labelStyle(32, doc.text), textShadow }}>{r.label}</div>
                </WipeIn>
                {/* The unit is part of the figure's move (it locks with it), not a separate entrance. */}
                <NumberLock at={19 + i * 5} style={{ ...numberStyle(valueSize), textShadow }}>
                  {fig}
                  {unit ? <span style={{ ...labelStyle(40, doc.text), marginLeft: 14, letterSpacing: "0.12em" }}>{unit}</span> : null}
                </NumberLock>
              </div>
            );
          })}
        </Scrim>
      ) : null}
    </AbsoluteFill>
  );
};
