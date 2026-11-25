import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { doc, labelStyle, titleStyle } from "../../theme";
import type { ChecklistCardProps } from "./schema";

const Mark: React.FC<{ good: boolean; size: number }> = ({ good, size }) => (
  <svg width={size} height={size} viewBox="0 0 100 100" style={{ flexShrink: 0 }}>
    <rect x={4} y={4} width={92} height={92} rx={18} fill={good ? doc.good : doc.bad} />
    {good ? (
      <path d="M 26 52 L 43 69 L 76 32" fill="none" stroke="#0B0C10" strokeWidth={13} strokeLinecap="round" strokeLinejoin="round" />
    ) : (
      <path d="M 30 30 L 70 70 M 70 30 L 30 70" fill="none" stroke="#0B0C10" strokeWidth={13} strokeLinecap="round" />
    )}
  </svg>
);

export const ChecklistCard: React.FC<ChecklistCardProps> = ({ title, accent, columns }) => {
  const frame = useCurrentFrame();
  let base = 4;
  return (
    <AbsoluteFill style={{ backgroundColor: doc.bg, padding: "100px 120px" }}>
      {title ? (
        <div style={{ ...titleStyle(96), marginBottom: 50, borderLeft: `14px solid ${accent ?? doc.gold}`, paddingLeft: 30 }}>{title}</div>
      ) : null}
      <div style={{ display: "flex", gap: 60, flex: 1 }}>
        {columns.map((col, ci) => {
          const colStart = base;
          base += col.items.length * 6 + 4;
          const good = col.tone === "good";
          return (
            <div
              key={ci}
              style={{
                flex: 1,
                backgroundColor: doc.panel,
                border: `4px solid ${good ? doc.good : doc.bad}55`,
                borderRadius: 20,
                padding: "40px 46px",
                display: "flex",
                flexDirection: "column",
                gap: 26,
                opacity: interpolate(frame, [colStart - 4, colStart], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
                maxHeight: 640,
              }}
            >
              <div style={titleStyle(72, good ? doc.good : doc.bad)}>{col.heading}</div>
              {col.items.map((it, ii) => {
                const at = col.itemFrames?.[ii] ?? colStart + 4 + ii * 6;
                const k = interpolate(frame, [at, at + 3, at + 5], [0, 1.2, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
                return (
                  <div key={ii} style={{ display: "flex", alignItems: "center", gap: 26, opacity: frame >= at ? 1 : 0 }}>
                    <div style={{ scale: String(k) }}>
                      <Mark good={good} size={70} />
                    </div>
                    <div style={labelStyle(50, doc.text)}>{it}</div>
                  </div>
                );
              })}
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
