/**
 * timeline — a non-numeric [STAT:] as dated steps along a printed line.
 *
 * Purpose: "1750 everywhere | 1850 scarce | 1900 gone": the decline (or rise) of something told as dates and
 * words, printed in ink on a paper sheet. Every word and date comes from the script's [STAT:] cue; the source
 * line comes from its [SOURCE:] note.
 *
 * Choreography: sheet on the table -> title rises (2) -> source wipes (8) -> the ink line draws left to right
 * at a steady pen speed (10..) -> as the pen reaches each step its tick drops, the date locks (type_thud) and
 * the word rises under it -> the last step is struck in archive red with a pen underline (pen_scratch).
 * The camera drifts with the pen, so the eye follows the line.
 */
import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { z } from "zod";
import { doc, labelStyle, numberStyle, titleStyle } from "../../theme";
import { Sheet } from "../shared/finish";
import { drift, EASE, fitTitle, LineReveal, NumberLock, prog, Rule, splitLines, WipeIn } from "../shared/motion";

export const timelineSchema = z.object({
  title: z.string().min(1),
  steps: z.array(z.object({ when: z.string().min(1), text: z.string().min(1) })).min(2).max(6),
  source: z.string().optional(),
  /** Mark the last step in archive red (the end of the story: "gone"). Default true. */
  markLast: z.boolean().optional(),
});
export type TimelineProps = z.infer<typeof timelineSchema>;

const LINE_AT = 10;
const PER_STEP = 16;

/** Frame each step lands (for the sound cues). */
export const stepFrames = (n: number) => Array.from({ length: n }, (_, i) => LINE_AT + 6 + i * PER_STEP);

export const Timeline: React.FC<TimelineProps> = ({ title, steps, source, markLast }) => {
  const frame = useCurrentFrame();
  const { width, fps } = useVideoConfig();
  const x0 = 180;
  const x1 = width - 128 * 2 - 180;
  const y = 600;
  const span = x1 - x0;
  const pos = (i: number) => x0 + (steps.length === 1 ? 0 : (span * i) / (steps.length - 1));
  const lineEnd = stepFrames(steps.length)[steps.length - 1];
  const penX = interpolate(frame, [LINE_AT, lineEnd], [x0, x1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const [sx, sy] = drift(title, frame, fps, 0.5);
  const T = fitTitle(title, width - 2 * 128 - 220, 110); // long titles fit; the source line sits under them
  const follow = -0.04 * (penX - (x0 + x1) / 2);
  const last = markLast !== false;
  return (
    <Sheet drift={[sx + follow, sy]} inset={128} tilt={-0.4}>
      <AbsoluteFill>
        <div style={{ position: "absolute", left: 110, top: 80 }}>
          <LineReveal lines={T.lines} at={2} style={{ ...titleStyle(T.size, doc.paperInk), whiteSpace: "nowrap" }} />
        </div>
        {source ? (
          <WipeIn at={8} style={{ position: "absolute", left: 114, top: Math.max(230, 80 + T.height + 30) }}>
            <div style={labelStyle(30, doc.paperMuted)}>Source: {source}</div>
          </WipeIn>
        ) : null}
        {/* The ink line, drawn at the pen's speed. */}
        <div style={{ position: "absolute", left: x0, top: y - 2, width: penX - x0, height: 4, backgroundColor: doc.paperInk, mixBlendMode: "multiply", opacity: 0.85 }} />
        {steps.map((s, i) => {
          const at = stepFrames(steps.length)[i];
          const isLast = last && i === steps.length - 1;
          const tick = prog(frame, at - 2, 8, EASE.weighted);
          const ink = isLast ? doc.red : doc.paperInk;
          return (
            <React.Fragment key={i}>
              <div style={{ position: "absolute", left: pos(i) - 2, top: y - 36, width: 4, height: 72 * tick, backgroundColor: ink, mixBlendMode: "multiply" }} />
              <div style={{ position: "absolute", left: pos(i), top: y - 220, translate: "-50% 0", display: "flex", justifyContent: "center", width: 400 }}>
                <NumberLock at={at} style={numberStyle(140, ink)}>
                  {s.when}
                </NumberLock>
              </div>
              <div style={{ position: "absolute", left: pos(i), top: y + 64, translate: "-50% 0", width: 420, display: "flex", flexDirection: "column", alignItems: "center" }}>
                <LineReveal lines={splitLines(s.text, 16)} at={at + 4} align="center" style={{ ...titleStyle(isLast ? 84 : 72, ink), fontStyle: "italic" }} />
                {isLast ? (
                  <div style={{ marginTop: 10 }}>
                    <Rule at={at + 12} width={260} height={5} color={doc.red} />
                  </div>
                ) : null}
              </div>
            </React.Fragment>
          );
        })}
      </AbsoluteFill>
    </Sheet>
  );
};
