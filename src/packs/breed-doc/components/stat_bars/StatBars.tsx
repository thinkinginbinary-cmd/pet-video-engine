import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { doc, labelStyle, numberStyle, titleStyle } from "../../theme";
import { drift, EASE, LineReveal, MoBlur, NumberLock, prog, Rule, splitLines, WipeIn } from "../shared/motion";
import type { StatBarsProps } from "./schema";

const GROW = 24; // frames a bar takes to grow
const GAP = 10; // frames between bars starting (they overlap)
const TRACK_W = 1180;

/**
 * Choreography: title rises (2) -> source label wipes on (8) -> hairline tracks draw (6..)
 * -> each bar grows with a weighted ease (14, +10 each), blurred only while it travels
 * -> its value drops into the value column and locks as the bar lands (overlapping the next bar's growth).
 * The bar is revealed with clip-path and its cap moved with translate (no layout properties animated).
 */
export const StatBars: React.FC<StatBarsProps> = ({ title, rows, max, source }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const top = max ?? Math.max(...rows.map((r) => r.value)) * 1.12;
  const rowH = rows.length <= 2 ? 220 : rows.length <= 3 ? 190 : rows.length <= 4 ? 150 : 120;
  const barH = rows.length <= 2 ? 40 : rows.length <= 3 ? 30 : 22;
  const rowsTop = rows.length <= 2 ? 450 : 400;
  const [tx, ty] = drift(title, frame, fps, 0.8);

  return (
    <AbsoluteFill style={{ backgroundColor: doc.bg }}>
      {/* Neutral soft key light from the top left: depth without a colour wash. */}
      <AbsoluteFill style={{ background: "radial-gradient(ellipse 70% 80% at 18% 10%, rgba(255,248,235,0.07) 0%, rgba(0,0,0,0) 60%)" }} />
      <div style={{ position: "absolute", left: 124 + tx, top: 128 + ty }}>
        <LineReveal lines={splitLines(title, 18)} at={2} style={titleStyle(150)} />
      </div>
      {source ? (
        <WipeIn at={8} style={{ position: "absolute", right: 110, top: 150, maxWidth: 620, textAlign: "right" }}>
          <div style={labelStyle(18, doc.dim)}>SOURCE: {source}</div>
        </WipeIn>
      ) : null}
      <div style={{ position: "absolute", left: 124 + tx * 1.3, top: rowsTop + ty * 1.3, display: "flex", flexDirection: "column" }}>
        {rows.map((r, i) => {
          const start = 14 + i * GAP;
          const len = TRACK_W * Math.min(1, r.value / top);
          const w = (f: number) => len * prog(f, start, GROW, EASE.weighted);
          const vx = w(frame) - w(frame - 1);
          return (
            <div key={i} style={{ height: rowH, display: "flex", flexDirection: "column", gap: 18 }}>
              <WipeIn at={start - 6}>
                <div style={labelStyle(24, doc.text)}>{r.name}</div>
              </WipeIn>
              <div style={{ position: "relative", height: barH, width: TRACK_W + 420 }}>
                <Rule at={6 + i * 3} width={TRACK_W} height={1} color={doc.line} style={{ position: "absolute", top: barH / 2 }} />
                <MoBlur vx={vx} style={{ position: "absolute", left: 0, top: 0 }}>
                  <div
                    style={{
                      width: len,
                      clipPath: `inset(-40% ${Math.max(0, len - w(frame))}px -40% 0)`,
                      height: barH,
                      background: `linear-gradient(180deg, ${r.accent} 0%, ${r.accent} 55%, ${r.accent}CC 100%)`,
                      boxShadow: "0 6px 18px rgba(0,0,0,0.45)",
                    }}
                  />
                </MoBlur>
                {/* End cap: a thin bright edge at the bar's tip. */}
                <div style={{ position: "absolute", left: 0, translate: `${w(frame) - 3}px 0`, top: -6, width: 3, height: barH + 12, backgroundColor: doc.text, opacity: w(frame) > 4 ? 0.9 : 0 }} />
                <div style={{ position: "absolute", left: TRACK_W + 48, top: barH / 2, translate: "0 -50%" }}>
                  <NumberLock at={start + GROW - 8} style={numberStyle(barH > 24 ? 96 : 76, doc.text)}>
                    {r.display}
                  </NumberLock>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
