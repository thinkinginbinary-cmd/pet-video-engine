import React from "react";
import { AbsoluteFill, Img, interpolate, staticFile, useCurrentFrame } from "remotion";
import { doc, labelStyle, titleStyle } from "../../theme";
import type { BreedRef } from "../shared/media";
import type { TierBoardProps } from "./schema";

/** Round thumbnail: the breed's photo when it has one, otherwise an accent-coloured disc. */
const Avatar: React.FC<{ breed: BreedRef; size: number }> = ({ breed, size }) => {
  const m = breed.media;
  return (
    <div
      style={{
        width: size,
        height: size,
        borderRadius: "50%",
        overflow: "hidden",
        border: `5px solid ${breed.accent}`,
        backgroundColor: doc.panel,
        flexShrink: 0,
      }}
    >
      {m?.kind === "photo" ? (
        <Img
          src={staticFile(m.still.src)}
          style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: `${m.head[0] * 100}% ${m.head[1] * 100}%` }}
        />
      ) : (
        <div style={{ width: "100%", height: "100%", background: `radial-gradient(circle, ${breed.accent}, ${doc.panel})` }} />
      )}
    </div>
  );
};

export const TierBoard: React.FC<TierBoardProps> = ({ title, tiers, entries }) => {
  const frame = useCurrentFrame();
  const top = title ? 230 : 120;
  const rowH = Math.min(170, (1080 - top - 220) / tiers.length);

  return (
    <AbsoluteFill style={{ backgroundColor: doc.bg }}>
      {title ? <div style={{ position: "absolute", left: 120, top: 80, ...titleStyle(96) }}>{title}</div> : null}
      <div style={{ position: "absolute", left: 120, right: 120, top, display: "flex", flexDirection: "column", gap: 14 }}>
        {tiers.map((t, i) => {
          const rowIn = interpolate(frame, [i * 2, i * 2 + 6], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
          return (
            <div key={t.label} style={{ display: "flex", height: rowH, opacity: rowIn, translate: `${(1 - rowIn) * -40}px 0` }}>
              <div
                style={{
                  width: rowH * 1.15,
                  backgroundColor: t.color,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  ...titleStyle(rowH * 0.62, "#0B0C10"),
                  borderRadius: "10px 0 0 10px",
                }}
              >
                {t.label}
              </div>
              <div
                style={{
                  flex: 1,
                  backgroundColor: doc.panel,
                  border: `3px solid ${doc.panelLine}`,
                  borderLeft: "none",
                  borderRadius: "0 10px 10px 0",
                  display: "flex",
                  alignItems: "center",
                  gap: 26,
                  padding: "0 26px",
                }}
              >
                {entries
                  .filter((e) => e.tier === t.label)
                  .map((e, j) => {
                    const at = e.atFrame ?? -100;
                    if (frame < at) return null;
                    const pop = interpolate(frame, [at, at + 3, at + 5], [0.3, 1.15, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
                    return (
                      <div key={j} style={{ display: "flex", alignItems: "center", gap: 16, scale: String(pop) }}>
                        <Avatar breed={e.breed} size={rowH * 0.7} />
                        <div style={{ ...labelStyle(rowH * 0.26, doc.text), textTransform: "uppercase" }}>{e.breed.name}</div>
                      </div>
                    );
                  })}
              </div>
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
