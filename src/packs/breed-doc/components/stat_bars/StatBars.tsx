import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from "remotion";
import { doc, labelStyle, titleStyle } from "../../theme";
import type { StatBarsProps } from "./schema";

const GROW = 16; // frames per bar
const GAP = 8; // frames between bars starting

export const StatBars: React.FC<StatBarsProps> = ({ title, rows, max, source }) => {
  const frame = useCurrentFrame();
  const top = max ?? Math.max(...rows.map((r) => r.value)) * 1.15;
  const barMaxW = 1180;
  const rowH = rows.length <= 3 ? 150 : 110;

  return (
    <AbsoluteFill style={{ backgroundColor: doc.bg }}>
      {/* Faint grid. */}
      <AbsoluteFill
        style={{
          backgroundImage: `linear-gradient(${doc.panelLine}55 2px, transparent 2px), linear-gradient(90deg, ${doc.panelLine}55 2px, transparent 2px)`,
          backgroundSize: "120px 120px",
          opacity: 0.6,
        }}
      />
      <div
        style={{
          position: "absolute",
          left: 120,
          top: 110,
          ...titleStyle(110),
          opacity: interpolate(frame, [0, 4], [0, 1], { extrapolateRight: "clamp" }),
          translate: `0 ${interpolate(frame, [0, 6], [30, 0], { extrapolateRight: "clamp", easing: Easing.bezier(0.16, 1, 0.3, 1) })}px`,
        }}
      >
        {title}
      </div>
      <div style={{ position: "absolute", left: 120, top: 300, display: "flex", flexDirection: "column", gap: 34 }}>
        {rows.map((r, i) => {
          const start = 6 + i * GAP;
          const k = interpolate(frame, [start, start + GROW], [0, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
            easing: Easing.bezier(0.22, 1, 0.36, 1),
          });
          const landed = frame >= start + GROW - 2;
          return (
            <div key={i} style={{ display: "flex", flexDirection: "column", gap: 10, height: rowH }}>
              <div style={{ ...labelStyle(42, doc.text), textTransform: "uppercase", opacity: frame >= start ? 1 : 0 }}>{r.name}</div>
              <div style={{ display: "flex", alignItems: "center", gap: 28 }}>
                <div
                  style={{
                    height: rowH * 0.42,
                    width: Math.max(8, barMaxW * Math.min(1, r.value / top) * k),
                    background: `linear-gradient(90deg, ${r.accent}AA, ${r.accent})`,
                    borderRadius: 8,
                    boxShadow: `0 0 30px ${r.accent}55`,
                  }}
                />
                <div
                  style={{
                    ...titleStyle(64, r.accent),
                    opacity: landed ? 1 : 0,
                    scale: String(interpolate(frame, [start + GROW - 2, start + GROW, start + GROW + 2], [1.4, 0.95, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })),
                  }}
                >
                  {r.display}
                </div>
              </div>
            </div>
          );
        })}
      </div>
      {source ? (
        <div style={{ position: "absolute", right: 70, top: 60, ...labelStyle(26), maxWidth: 700, textAlign: "right" }}>
          SOURCE: {source}
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
