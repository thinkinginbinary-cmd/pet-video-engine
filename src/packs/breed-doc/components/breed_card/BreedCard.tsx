import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { doc, docMotion, labelStyle, titleStyle } from "../../theme";
import { Flag, hasFlag } from "../shared/flags";
import { CoverMedia, DocGrade } from "../shared/media";
import type { BreedCardProps } from "./schema";

const ease = Easing.bezier(0.16, 1, 0.3, 1);

/** Slides in from the left at a given frame. */
const In: React.FC<{ at: number; children: React.ReactNode; style?: React.CSSProperties }> = ({ at, children, style }) => {
  const frame = useCurrentFrame();
  return (
    <div
      style={{
        ...style,
        opacity: interpolate(frame, [at, at + 3], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
        translate: `${interpolate(frame, [at, at + docMotion.inFrames], [-60, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease })}px 0`,
      }}
    >
      {children}
    </div>
  );
};

export const BreedCard: React.FC<BreedCardProps & { durationInFrames: number }> = ({
  breed, country, rows, chips, blurBackground, durationInFrames,
}) => {
  const { width, height } = useVideoConfig();
  const st = docMotion.staggerFrames;
  let at = 2;
  const next = () => (at += st);

  return (
    <AbsoluteFill style={{ backgroundColor: doc.bg }}>
      <CoverMedia
        media={breed.media}
        w={width}
        h={height}
        accent={breed.accent}
        durationInFrames={durationInFrames}
        filter={blurBackground ? "blur(18px) brightness(0.7)" : undefined}
      />
      <DocGrade />
      {/* Dark side panel so the text reads over any footage. */}
      <AbsoluteFill style={{ background: "linear-gradient(90deg, rgba(10,11,15,0.92) 0%, rgba(10,11,15,0.75) 38%, rgba(10,11,15,0) 62%)" }} />
      <div style={{ position: "absolute", left: 110, top: 150, width: 880, display: "flex", flexDirection: "column", gap: 26 }}>
        <In at={at}>
          <div style={{ width: 120, height: 10, backgroundColor: breed.accent }} />
        </In>
        <In at={next()}>
          <div style={titleStyle(breed.name.length > 10 ? 118 : 140)}>{breed.name}</div>
        </In>
        {country ? (
          <In at={next()} style={{ display: "flex", alignItems: "center", gap: 22 }}>
            {hasFlag(country.code) ? <Flag code={country.code} height={54} /> : null}
            <div style={labelStyle(50, doc.text)}>{country.name}</div>
          </In>
        ) : null}
        {(rows ?? []).length ? (
          <div style={{ display: "flex", flexDirection: "column", gap: 10, marginTop: 8 }}>
            {(rows ?? []).map((r, i) => (
              <In key={i} at={next()} style={{ display: "flex", alignItems: "baseline", gap: 24, borderTop: `2px solid ${doc.panelLine}`, paddingTop: 12 }}>
                <div style={{ ...labelStyle(36), width: 260, textTransform: "uppercase" }}>{r.label}</div>
                <div style={titleStyle(64, breed.accent)}>{r.display}</div>
              </In>
            ))}
          </div>
        ) : null}
        {(chips ?? []).length ? (
          <div style={{ display: "flex", flexWrap: "wrap", gap: 14, marginTop: 10 }}>
            {(chips ?? []).map((c, i) => (
              <In key={i} at={next()}>
                <div style={{ ...labelStyle(34, doc.text), padding: "10px 22px", border: `3px solid ${breed.accent}`, borderRadius: 40 }}>{c}</div>
              </In>
            ))}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};
