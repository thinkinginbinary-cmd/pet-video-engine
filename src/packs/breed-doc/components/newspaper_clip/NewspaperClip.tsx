/**
 * newspaper_clip — a typeset press clipping with a highlighter sweep.
 *
 * Purpose: shows what a publication said, as a printed clipping cut from the page and laid on the table
 * (Johnny Harris / MagnatesMedia document look). Never a screenshot or a copy of a website or logo: the
 * outlet name is set in the channel's own serif as a masthead. Every word comes from the script's
 * [NEWSPAPER: outlet, date | "headline" | HIGHLIGHT: "quote"] cue: the outlet, the date, the headline and the
 * highlighted quote, word for word (the report lists each quote for the owner to check against the source).
 *
 * Choreography: the clipping slides onto the table and settles (0..14, paper_slide) -> masthead wipes (8) ->
 * date line (12) -> rule draws (12) -> headline rises line by line (16) -> quote lines rise (headline + 10)
 * -> the highlighter sweeps the quote (or the headline) line by line at reading speed (marker_squeak).
 * The camera pushes slowly toward the highlighted lines the whole time.
 */
import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { z } from "zod";
import { doc, labelStyle, titleStyle } from "../../theme";
import { Paper } from "../shared/finish";
import { breedMediaSchema, CoverMedia } from "../shared/media";
import { drift, Highlight, LineReveal, Rule, splitLines, WipeIn } from "../shared/motion";

export const newspaperClipSchema = z.object({
  outlet: z.string().min(1),
  date: z.string().optional(),
  headline: z.string().min(1),
  quote: z.string().optional(),
  /** What the highlighter marks: the quote (default when there is one) or the headline. */
  highlight: z.enum(["quote", "headline"]).optional(),
  /** Footage or archive photo behind the table, blurred and darkened (the story's subject). */
  backdrop: breedMediaSchema.optional(),
});
export type NewspaperClipProps = z.infer<typeof newspaperClipSchema>;

/** Frame at which the highlighter starts, and how long it takes per line (for the sound cue). */
export const clipTiming = (p: NewspaperClipProps) => {
  const head = splitLines(p.headline, 24);
  const quote = p.quote ? splitLines(p.quote, 40) : [];
  const headAt = 16;
  const quoteAt = headAt + head.length * 4 + 12;
  const onHeadline = (p.highlight ?? (p.quote ? "quote" : "headline")) === "headline" || !p.quote;
  const markAt = onHeadline ? headAt + head.length * 4 + 14 : quoteAt + quote.length * 4 + 10;
  const perLine = 16;
  return { head, quote, headAt, quoteAt, onHeadline, markAt, perLine, markLines: onHeadline ? head.length : quote.length };
};

/** A torn/cut edge: scissors along the top and bottom, slightly irregular. */
const cutPath = (w: number, h: number, seed: number) => {
  const pts: string[] = [];
  const n = 28;
  const j = (i: number, k: number) => Math.sin(i * 12.9898 + seed * 78.233 + k) * 43758.5453 % 1;
  for (let i = 0; i <= n; i++) pts.push(`${(i / n) * w}px ${Math.abs(j(i, 1)) * 7}px`);
  for (let i = n; i >= 0; i--) pts.push(`${(i / n) * w}px ${h - Math.abs(j(i, 2)) * 7}px`);
  return `polygon(${pts.join(",")})`;
};

export const NewspaperClip: React.FC<NewspaperClipProps & { durationInFrames?: number }> = (p) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const dur = p.durationInFrames ?? 6 * fps;
  const T = clipTiming(p);
  const W = 1240;
  const headSize = T.head.length <= 2 ? 84 : 74;
  const quoteSize = T.quote.length <= 3 ? 60 : 52;
  const H = 150 + 70 + T.head.length * headSize * 1.12 + (T.quote.length ? 60 + T.quote.length * quoteSize * 1.35 : 0) + 120;

  // The clipping slides in from below right and settles with a small turn (no overshoot).
  const k = interpolate(frame, [0, 14], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.bezier(0.16, 1, 0.3, 1) });
  const [dx, dy] = drift(p.headline, frame, fps, 0.6);
  // Camera: slow push toward the highlighted block.
  const push = interpolate(frame, [0, dur], [1.0, 1.07], { extrapolateRight: "clamp" });
  const focusY = T.onHeadline ? 0.4 : 0.66;

  return (
    <AbsoluteFill style={{ backgroundColor: doc.ink, overflow: "hidden" }}>
      {p.backdrop ? (
        <AbsoluteFill>
          <CoverMedia media={p.backdrop} w={width} h={height} accent={doc.red} durationInFrames={dur} push={[1.12, 1.18]} filter="blur(16px) brightness(0.38) saturate(0.7)" />
        </AbsoluteFill>
      ) : (
        <AbsoluteFill style={{ background: "radial-gradient(ellipse 70% 70% at 40% 35%, rgba(255,240,215,0.07) 0%, rgba(0,0,0,0) 70%)" }} />
      )}
      <AbsoluteFill style={{ scale: `${push}`, transformOrigin: `50% ${focusY * 100}%` }}>
        <div
          style={{
            position: "absolute",
            left: (width - W) / 2,
            top: (height - H) / 2,
            width: W,
            height: H,
            rotate: `${-1.1 + (1 - k) * 3}deg`,
            translate: `${dx + (1 - k) * 260}px ${dy + (1 - k) * height * 0.6}px`,
            filter: "drop-shadow(0 1px 1px rgba(0,0,0,0.6)) drop-shadow(6px 18px 22px rgba(0,0,0,0.55)) drop-shadow(14px 40px 70px rgba(0,0,0,0.5))",
          }}
        >
          <div style={{ position: "absolute", inset: 0, clipPath: cutPath(W, H, p.outlet.length) }}>
            <Paper tone="#E9E1CF" edge={0.3}>
              <div style={{ position: "absolute", left: 80, right: 80, top: 64 }}>
                <WipeIn at={8}>
                  <div style={{ ...titleStyle(88, doc.paperInk), fontWeight: 700, letterSpacing: "-0.01em", textAlign: "center", mixBlendMode: "multiply" }}>{p.outlet}</div>
                </WipeIn>
                <div style={{ marginTop: 18 }}>
                  <Rule at={12} width="100%" height={3} color={doc.paperInk} />
                </div>
                {p.date ? (
                  <WipeIn at={12} style={{ marginTop: 14, display: "flex", justifyContent: "center" }}>
                    <div style={{ ...labelStyle(30, doc.paperMuted), letterSpacing: "0.22em" }}>{p.date}</div>
                  </WipeIn>
                ) : null}
                <div style={{ marginTop: 10 }}>
                  <Rule at={14} width="100%" height={1} color={doc.paperLine} />
                </div>
                <div style={{ marginTop: 40 }}>
                  {T.onHeadline ? (
                    <MarkedLines lines={T.head} at={T.headAt} markAt={T.markAt} perLine={T.perLine} style={{ ...titleStyle(headSize, doc.paperInk), fontWeight: 600 }} />
                  ) : (
                    <LineReveal lines={T.head} at={T.headAt} style={{ ...titleStyle(headSize, doc.paperInk), fontWeight: 600, lineHeight: 1.08 }} />
                  )}
                </div>
                {T.quote.length ? (
                  <div style={{ marginTop: 48 }}>
                    {T.onHeadline ? (
                      <LineReveal lines={T.quote} at={T.quoteAt} style={{ ...titleStyle(quoteSize, doc.paperInk), lineHeight: 1.3 }} />
                    ) : (
                      <MarkedLines lines={T.quote} at={T.quoteAt} markAt={T.markAt} perLine={T.perLine} style={{ ...titleStyle(quoteSize, doc.paperInk), lineHeight: 1.3 }} />
                    )}
                  </div>
                ) : null}
              </div>
            </Paper>
          </div>
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/** Lines that rise in, then get a highlighter sweep one after another. */
const MarkedLines: React.FC<{ lines: string[]; at: number; markAt: number; perLine: number; style: React.CSSProperties }> = ({ lines, at, markAt, perLine, style }) => (
  <div style={{ display: "flex", flexDirection: "column", gap: Number(style.fontSize ?? 60) * 0.18 }}>
    {lines.map((ln, i) => (
      <div key={i}>
        <Highlight at={markAt + i * perLine} dur={perLine}>
          <LineReveal lines={[ln]} at={at + i * 4} style={style} />
        </Highlight>
      </div>
    ))}
  </div>
);
