/**
 * Inserts between archive images (breed-doc):
 *  - broll: location or object stock footage (tools/broll/find.py), full frame, documentary grade, slow push.
 *    At most 5 s of a clip (CLAUDE.md). Never a dog (checked), never on-screen text.
 *  - quote_card: a line from the script set as a pull quote on paper, with who said or wrote it (script words).
 *  - compare_diagram: two archive details side by side on paper, each labelled in the script's words, with an
 *    ink arrow and a verb between them (e.g. dog wheel -> clock jack, "replaced").
 * Film burn (chapter changes only) and dust (every frame, faint) are part of the finishing layer.
 */
import { Video } from "@remotion/media";
import React from "react";
import { AbsoluteFill, Img, interpolate, random, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { z } from "zod";
import { smoothNoise } from "../../../talking-dog/components/shared/camera";
import { shotSchema } from "../../../talking-dog/components/shared/shot";
import { doc, GRADE_FILTER, labelStyle, titleStyle } from "../../theme";
import { Sheet } from "../shared/finish";
import { GradeLayers } from "../shared/media";
import { EASE, InkPath, LineReveal, prog, Rule, splitLines } from "../shared/motion";

// ---------------------------------------------------------------- broll

export const brollSchema = z.object({
  shot: shotSchema,
  /** Zoom at the start and end (default 1.03 -> 1.1). */
  push: z.tuple([z.number().positive(), z.number().positive()]).optional(),
  /** Which way the push drifts, as fractions of the frame (default slight right). */
  drift: z.tuple([z.number(), z.number()]).optional(),
  /** What the footage shows (plan note, never on screen). */
  shows: z.string().optional(),
});
export type BRollProps = z.infer<typeof brollSchema>;

export const BRoll: React.FC<BRollProps & { durationInFrames: number; children?: React.ReactNode }> = ({ shot, push, drift, durationInFrames, children }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const k = interpolate(frame, [0, durationInFrames], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const [z0, z1] = push ?? [1.03, 1.1];
  const z = z0 + (z1 - z0) * k;
  const [dx, dy] = drift ?? [0.012, -0.006];
  const s = Math.max(width / shot.width, height / shot.height) * z;
  const dw = shot.width * s;
  const dh = shot.height * s;
  const t = frame / fps;
  const left = (width - dw) / 2 + dx * width * (k - 0.5) + 2 * smoothNoise(shot.src, 1, t);
  const top = (height - dh) / 2 + dy * height * (k - 0.5) + 2 * smoothNoise(shot.src, 2, t);
  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: "#000" }}>
      <Video
        src={staticFile(shot.src)}
        trimBefore={Math.round(shot.startSec * fps)}
        muted
        style={{ position: "absolute", left, top, width: dw, height: dh, objectFit: "fill", filter: `${GRADE_FILTER} saturate(0.85)` }}
      />
      <GradeLayers />
      {children}
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- quote card

export const quoteCardSchema = z.object({
  quote: z.string().min(1),
  attribution: z.string().optional(),
  accent: z.string().optional(),
});
export type QuoteCardProps = z.infer<typeof quoteCardSchema>;

export const QuoteCard: React.FC<QuoteCardProps & { durationInFrames: number }> = ({ quote, attribution, accent, durationInFrames }) => {
  const frame = useCurrentFrame();
  const lines = splitLines(quote, quote.length > 60 ? 26 : 20);
  const size = lines.length <= 2 ? 120 : lines.length === 3 ? 100 : 84;
  const drift = interpolate(frame, [0, durationInFrames], [0, -14]);
  return (
    <Sheet slideIn={14} tilt={-0.5} drift={[drift, 0]}>
      <AbsoluteFill style={{ justifyContent: "center", paddingLeft: 210, paddingRight: 180 }}>
        {attribution ? (
          <div style={{ ...titleStyle(260, accent ?? doc.red), position: "absolute", left: 120, top: 170, opacity: prog(frame, 8, 12, EASE.reveal) * 0.9, lineHeight: 1 }}>
            {"“"}
          </div>
        ) : (
          <div style={{ position: "absolute", left: 140, top: 300, bottom: 300, width: 8, backgroundColor: accent ?? doc.red, opacity: prog(frame, 8, 12, EASE.reveal) }} />
        )}
        <LineReveal lines={lines} at={12} style={{ ...titleStyle(size, doc.paperInk), fontStyle: "italic" }} />
        {attribution ? (
          <div style={{ marginTop: 46, display: "flex", alignItems: "center", gap: 22 }}>
            <Rule at={14 + lines.length * 4} width={90} height={4} color={accent ?? doc.red} />
            <div style={{ ...labelStyle(30, doc.paperMuted), opacity: prog(frame, 18 + lines.length * 4, 12, EASE.reveal) }}>{attribution.toUpperCase()}</div>
          </div>
        ) : null}
      </AbsoluteFill>
    </Sheet>
  );
};

// ---------------------------------------------------------------- compare diagram

const panelSchema = z.object({
  image: z.object({ src: z.string().min(1), width: z.number().int().positive(), height: z.number().int().positive() }),
  /** The part of the image shown, as fractions [x0, y0, x1, y1]. */
  view: z.tuple([z.number(), z.number(), z.number(), z.number()]),
  label: z.string().min(1),
  mono: z.boolean().optional(),
  archiveId: z.string().optional(),
});
export const compareDiagramSchema = z.object({
  left: panelSchema,
  right: panelSchema,
  /** The word on the arrow (script words). */
  verb: z.string().optional(),
  accent: z.string().optional(),
});
export type CompareDiagramProps = z.infer<typeof compareDiagramSchema>;

const Panel: React.FC<{ p: z.infer<typeof panelSchema>; x: number; y: number; w: number; h: number; at: number }> = ({ p, x, y, w, h, at }) => {
  const frame = useCurrentFrame();
  const k = prog(frame, at, 16, EASE.reveal);
  const [v0, v1, v2] = p.view;
  const s = w / ((v2 - v0) * p.image.width);
  const grade = [GRADE_FILTER, p.mono ? "grayscale(1)" : ""].filter(Boolean).join(" ");
  return (
    <div style={{ position: "absolute", left: x, top: y + (1 - k) * 30, width: w, height: h + 90, opacity: k }}>
      <div style={{ position: "absolute", inset: `-14px -14px auto -14px`, height: h + 28, backgroundColor: "#F1EADB", boxShadow: "0 1px 1px rgba(0,0,0,0.35), 4px 12px 22px rgba(0,0,0,0.28)", rotate: "-0.6deg" }} />
      <div style={{ position: "absolute", left: 0, top: 0, width: w, height: h, overflow: "hidden", rotate: "-0.6deg" }}>
        <Img src={staticFile(p.image.src)} style={{ position: "absolute", left: -v0 * p.image.width * s, top: -v1 * p.image.height * s, width: p.image.width * s, height: p.image.height * s, filter: grade }} />
      </div>
      <div style={{ position: "absolute", left: 0, top: h + 34, width: w, textAlign: "center", fontFamily: "Newsreader", fontStyle: "italic", fontWeight: 500, fontSize: 56, color: doc.paperInk, opacity: prog(frame, at + 12, 12, EASE.reveal) }}>
        {p.label}
      </div>
    </div>
  );
};

export const CompareDiagram: React.FC<CompareDiagramProps & { durationInFrames: number }> = ({ left, right, verb, accent }) => {
  const frame = useCurrentFrame();
  const pw = 560;
  const ph = 500;
  const y = 190;
  const lx = 190;
  const rx = 1920 - 190 - pw;
  const ax0 = lx + pw + 40;
  const ax1 = rx - 40;
  const ay = y + ph / 2;
  const arrow = `M ${ax0} ${ay} C ${ax0 + 60} ${ay - 46}, ${ax1 - 60} ${ay - 46}, ${ax1} ${ay}`;
  const head = `M ${ax1 - 30} ${ay - 22} L ${ax1} ${ay} L ${ax1 - 34} ${ay + 14}`;
  return (
    <Sheet slideIn={12} tilt={-0.3}>
      <Panel p={left} x={lx - 64} y={y - 64} w={pw} h={ph} at={4} />
      <Panel p={right} x={rx - 64} y={y - 64} w={pw} h={ph} at={18} />
      <svg width={1920 - 128} height={1080 - 128} style={{ position: "absolute", inset: 0 }}>
        <g transform="translate(-64,-64)">
          <InkPath d={arrow} at={32} dur={14} length={(ax1 - ax0) * 1.15} width={6} color={accent ?? doc.red} />
          <InkPath d={head} at={44} dur={6} length={80} width={6} color={accent ?? doc.red} />
        </g>
      </svg>
      {verb ? (
        <div style={{ position: "absolute", left: ax0 - 64, width: ax1 - ax0, top: ay - 64 - 120, textAlign: "center", fontFamily: "Newsreader", fontStyle: "italic", fontSize: 54, color: accent ?? doc.red, opacity: prog(frame, 40, 12, EASE.reveal) }}>
          {verb}
        </div>
      ) : null}
    </Sheet>
  );
};

// ---------------------------------------------------------------- texture

/** A film burn across a chapter change: warm light blooms in from one edge, peaks on the cut, and clears. */
export const FilmBurn: React.FC<{ seed: string; len: number }> = ({ seed, len }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const k = frame / len;
  if (k <= 0 || k >= 1) return null;
  const a = Math.sin(Math.PI * k) ** 1.4;
  const fromLeft = random(seed) < 0.5;
  const x = (fromLeft ? -0.15 + 0.5 * k : 1.15 - 0.5 * k) * width;
  const y = (0.3 + 0.4 * random(seed + "y")) * height;
  const blob = (dx: number, dy: number, r: number, c: string, o: number) => (
    <div style={{ position: "absolute", left: x + dx - r, top: y + dy - r, width: 2 * r, height: 2 * r * 1.3, borderRadius: "50%", background: c, opacity: o, filter: `blur(${r * 0.35}px)` }} />
  );
  return (
    <AbsoluteFill style={{ mixBlendMode: "screen", pointerEvents: "none", opacity: a * 0.7, overflow: "hidden" }}>
      {blob(0, 0, 760 * (0.6 + k), "radial-gradient(circle, rgba(255,150,60,0.95) 0%, rgba(200,70,20,0.6) 45%, rgba(0,0,0,0) 72%)", 0.85)}
      {blob(-80, 60, 380 * (0.6 + k), "radial-gradient(circle, rgba(255,226,170,1) 0%, rgba(255,170,90,0.5) 50%, rgba(0,0,0,0) 75%)", 0.8)}
      {blob(220, -260, 300, "radial-gradient(circle, rgba(255,120,40,0.8) 0%, rgba(0,0,0,0) 70%)", 0.6)}
      <AbsoluteFill style={{ backgroundColor: "rgba(255,214,160,1)", opacity: Math.max(0, 1 - Math.abs(k - 0.5) * 9) * 0.22 }} />
    </AbsoluteFill>
  );
};

/** Faint dust and the odd hair on the film, a new pattern every frame (deterministic). */
export const Dust: React.FC = () => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const n = 3 + Math.floor(random(`dn${frame}`) * 6);
  const specks = Array.from({ length: n }).map((_, i) => {
    const r = random(`dr${frame}-${i}`);
    return {
      x: random(`dx${frame}-${i}`) * width,
      y: random(`dy${frame}-${i}`) * height,
      s: 1.5 + r * r * 5,
      light: random(`dl${frame}-${i}`) < 0.35,
    };
  });
  const hair = random(`dh${frame}`) < 0.06;
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      {specks.map((d, i) => (
        <div key={i} style={{ position: "absolute", left: d.x, top: d.y, width: d.s, height: d.s * (0.7 + random(`da${frame}-${i}`) * 0.8), borderRadius: "45%", backgroundColor: d.light ? "rgba(240,232,215,0.55)" : "rgba(10,8,6,0.6)" }} />
      ))}
      {hair ? (
        <svg width={width} height={height} style={{ position: "absolute", inset: 0 }}>
          <path
            d={`M ${random(`hx${frame}`) * width} ${random(`hy${frame}`) * height} q ${30 + random(`hq${frame}`) * 60} ${-20 + random(`hr${frame}`) * 40} ${80 + random(`hs${frame}`) * 60} ${random(`ht${frame}`) * 50}`}
            stroke="rgba(10,8,6,0.45)"
            strokeWidth={1.4}
            fill="none"
          />
        </svg>
      ) : null}
    </AbsoluteFill>
  );
};
