import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { doc, labelStyle, numberStyle, splitUnit, titleStyle } from "../../theme";
import { Sheet } from "../shared/finish";
import { drift, EASE, Highlight, LineReveal, NumberLock, prog, Rule, splitLines, WipeIn } from "../shared/motion";
import type { StatBarsProps } from "./schema";

const GROW = 24; // frames a bar takes to grow
const GAP = 10; // frames between bars starting (they overlap)
const TRACK_W = 1060;
const TICKS = 10; // unlabelled scale ticks (no numbers the script doesn't say)

/**
 * Field Archive stat chart: printed on a sheet of paper lying on the dark table. Serif title,
 * mono source line, each breed a printed ink bar (multiplied, so the paper shows through) on a
 * ruled track with unlabelled ticks; values in serif figures with mono units. The largest value
 * gets a highlighter sweep once every bar has landed.
 *
 * Choreography: title rises (2) -> source wipes (8) -> tracks and ticks draw (6..) -> each bar grows
 * with a weighted ease (14, +10 each) -> its value drops and locks as the bar lands -> highlighter (last bar + 6).
 */
export const StatBars: React.FC<StatBarsProps> = ({ title, rows, max, source }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const top = max ?? Math.max(...rows.map((r) => r.value)) * 1.12;
  const best = Math.max(...rows.map((r) => r.value));
  const rowH = rows.length <= 2 ? 200 : rows.length <= 3 ? 170 : rows.length <= 4 ? 134 : 108;
  const barH = rows.length <= 2 ? 44 : rows.length <= 3 ? 34 : 24;
  const rowsTop = rows.length <= 2 ? 500 : 410;
  const [sx, sy] = drift(title, frame, fps, 0.5);
  const lastLand = 14 + (rows.length - 1) * GAP + GROW;

  return (
    <Sheet drift={[sx, sy]}>
      <AbsoluteFill>
        <div style={{ position: "absolute", left: 110, top: 104 }}>
          <LineReveal lines={splitLines(title, 22)} at={2} style={titleStyle(132, doc.paperInk)} />
        </div>
        {source ? (
          <WipeIn at={8} style={{ position: "absolute", left: 114, top: 268, maxWidth: 900 }}>
            <div style={labelStyle(17, doc.paperMuted)}>Source: {source}</div>
          </WipeIn>
        ) : null}
        <div style={{ position: "absolute", left: 110, top: 300, right: 110 }}>
          <Rule at={4} width="100%" height={1} color={doc.paperLine} />
        </div>
        <div style={{ position: "absolute", left: 110, top: rowsTop, display: "flex", flexDirection: "column" }}>
          {rows.map((r, i) => {
            const start = 14 + i * GAP;
            const len = TRACK_W * Math.min(1, r.value / top);
            const k = prog(frame, start, GROW, EASE.weighted);
            const [fig, unit] = splitUnit(r.display);
            const lead = r.value === best && rows.length > 1;
            return (
              <div key={i} style={{ height: rowH, display: "flex", flexDirection: "column", gap: 16 }}>
                <WipeIn at={start - 6}>
                  <div style={labelStyle(21, doc.paperInk)}>{r.name}</div>
                </WipeIn>
                <div style={{ position: "relative", height: barH, width: TRACK_W + 560 }}>
                  {/* Ruled track with unlabelled ticks. */}
                  <Rule at={6 + i * 3} width={TRACK_W} height={1} color={doc.paperLine} style={{ position: "absolute", top: barH }} />
                  {Array.from({ length: TICKS + 1 }).map((_, t) => (
                    <div
                      key={t}
                      style={{
                        position: "absolute",
                        left: (TRACK_W * t) / TICKS,
                        top: barH - (t % 5 === 0 ? 12 : 6),
                        width: 1,
                        height: t % 5 === 0 ? 12 : 6,
                        backgroundColor: doc.paperInk,
                        opacity: 0.3 * prog(frame, 8 + i * 3 + t, 6, EASE.reveal),
                      }}
                    />
                  ))}
                  {/* The bar: printed ink, revealed with clip-path (no layout animated). */}
                  <div
                    style={{
                      position: "absolute",
                      left: 0,
                      top: 0,
                      width: len,
                      height: barH - 2,
                      backgroundColor: r.accent,
                      mixBlendMode: "multiply",
                      opacity: 0.92,
                      clipPath: `inset(0 ${Math.max(0, len * (1 - k))}px 0 0)`,
                    }}
                  />
                  <div style={{ position: "absolute", left: TRACK_W + 56, top: barH, translate: "0 -82%", display: "flex", alignItems: "baseline", gap: 14 }}>
                    <Highlight at={lead ? lastLand + 6 : 99999} dur={14}>
                      {/* The unit locks with its figure: one move, not two. */}
                      <NumberLock at={start + GROW - 8} style={numberStyle(barH > 30 ? 104 : 80, doc.paperInk)}>
                        {fig}
                        {unit ? <span style={{ ...labelStyle(22, doc.paperInk), marginLeft: 14, letterSpacing: "0.16em" }}>{unit}</span> : null}
                      </NumberLock>
                    </Highlight>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </AbsoluteFill>
    </Sheet>
  );
};
