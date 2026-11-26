import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { doc, labelStyle, numberStyle, splitUnit, titleStyle } from "../../theme";
import { Sheet } from "../shared/finish";
import { CoverMedia } from "../shared/media";
import { drift, EASE, Highlight, LineReveal, NumberLock, prog, Rule, splitLines, WipeIn } from "../shared/motion";
import type { StatBarsProps } from "./schema";

const GROW = 24; // frames a bar takes to grow
const GAP = 10; // frames between bars starting (they overlap)
const TICKS = 10; // unlabelled scale ticks (no numbers the script doesn't say)
const INSET = 104; // footage shows around the card when there is a backdrop
export const SLIDE = 12; // frames the card takes to slide onto the footage (its contents start as it lands)

/** Sizes per row count: everything readable on a phone (no label under 30 px at 1080p). */
const SIZES = (n: number) =>
  n <= 2
    ? { rowH: 236, barH: 96, num: 200, name: 42, unit: 40, track: 980 }
    : n <= 3
      ? { rowH: 178, barH: 70, num: 150, name: 38, unit: 34, track: 1020 }
      : n <= 4
        ? { rowH: 140, barH: 50, num: 112, name: 34, unit: 30, track: 1060 }
        : { rowH: 112, barH: 38, num: 88, name: 30, unit: 30, track: 1060 };

/**
 * Field Archive stat chart: printed on a paper card. With a backdrop, the card lies over blurred,
 * darkened footage of a breed in the chart and casts a real paper shadow on it; without one it lies
 * on the dark table. Serif title, mono source line, each breed a printed ink bar (multiplied, so the
 * paper shows through) on a ruled track with unlabelled ticks; values in big serif figures with mono
 * units. The largest value gets a highlighter sweep once every bar has landed.
 *
 * Choreography: title rises (2) -> source wipes (8) -> tracks and ticks draw (6..) -> each bar grows
 * with a weighted ease (14, +10 each) -> its value drops and locks as the bar lands -> highlighter (last bar + 6).
 * The backdrop pushes in slowly the whole time (far layer), the card drifts a little more (near layer).
 */
export const StatBars: React.FC<StatBarsProps & { durationInFrames?: number }> = ({ title, rows, max, source, backdrop, durationInFrames }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const top = max ?? Math.max(...rows.map((r) => r.value)) * 1.12;
  const best = Math.max(...rows.map((r) => r.value));
  const S = SIZES(rows.length);
  const rowsTop = rows.length <= 2 ? 330 : 300;
  const [sx, sy] = drift(title, frame, fps, 0.5);
  const lastLand = 14 + (rows.length - 1) * GAP + GROW;

  const behind = backdrop ? (
    <AbsoluteFill>
      <CoverMedia
        media={backdrop}
        w={width}
        h={height}
        accent={rows[0].accent}
        durationInFrames={durationInFrames ?? 4 * fps}
        push={[1.14, 1.2]}
        filter="blur(14px) brightness(0.42) saturate(0.8)"
      />
      <AbsoluteFill style={{ background: "radial-gradient(ellipse 80% 80% at 50% 50%, rgba(10,8,6,0.2) 40%, rgba(10,8,6,0.7) 100%)" }} />
    </AbsoluteFill>
  ) : undefined;

  return (
    <Sheet drift={[sx, sy]} inset={backdrop ? INSET : 64} tilt={backdrop ? -0.6 : -0.35} backdrop={behind} slideIn={backdrop ? SLIDE : 0}>
      <AbsoluteFill>
        <div style={{ position: "absolute", left: 100, top: 76 }}>
          <LineReveal lines={splitLines(title, 22)} at={2} style={titleStyle(124, doc.paperInk)} />
        </div>
        {source ? (
          <WipeIn at={8} style={{ position: "absolute", left: 104, top: 222, maxWidth: 1300 }}>
            <div style={labelStyle(30, doc.paperMuted)}>Source: {source}</div>
          </WipeIn>
        ) : null}
        <div style={{ position: "absolute", left: 100, top: 282, right: 100 }}>
          <Rule at={4} width="100%" height={1} color={doc.paperLine} />
        </div>
        <div style={{ position: "absolute", left: 100, top: rowsTop, display: "flex", flexDirection: "column" }}>
          {rows.map((r, i) => {
            const start = 14 + i * GAP;
            const len = S.track * Math.min(1, r.value / top);
            const k = prog(frame, start, GROW, EASE.weighted);
            const [fig, unit] = splitUnit(r.display);
            const lead = r.value === best && rows.length > 1;
            return (
              <div key={i} style={{ height: S.rowH, display: "flex", flexDirection: "column", gap: 18 }}>
                <WipeIn at={start - 6}>
                  <div style={labelStyle(S.name, doc.paperInk)}>{r.name}</div>
                </WipeIn>
                <div style={{ position: "relative", height: S.barH, width: S.track + 620 }}>
                  {/* Ruled track with unlabelled ticks. */}
                  <Rule at={6 + i * 3} width={S.track} height={2} color={doc.paperLine} style={{ position: "absolute", top: S.barH }} />
                  {Array.from({ length: TICKS + 1 }).map((_, t) => (
                    <div
                      key={t}
                      style={{
                        position: "absolute",
                        left: (S.track * t) / TICKS,
                        top: S.barH - (t % 5 === 0 ? 18 : 9),
                        width: 2,
                        height: t % 5 === 0 ? 18 : 9,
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
                      height: S.barH - 3,
                      backgroundColor: r.accent,
                      mixBlendMode: "multiply",
                      opacity: 0.92,
                      clipPath: `inset(0 ${Math.max(0, len * (1 - k))}px 0 0)`,
                    }}
                  />
                  <div style={{ position: "absolute", left: S.track + 56, top: S.barH, translate: "0 -86%", display: "flex", alignItems: "baseline", gap: 14 }}>
                    <Highlight at={lead ? lastLand + 6 : 99999} dur={14}>
                      {/* The unit locks with its figure: one move, not two. */}
                      <NumberLock at={start + GROW - 8} style={numberStyle(S.num, doc.paperInk)}>
                        {fig}
                        {unit ? <span style={{ ...labelStyle(S.unit, doc.paperInk), marginLeft: 18, letterSpacing: "0.14em" }}>{unit}</span> : null}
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
