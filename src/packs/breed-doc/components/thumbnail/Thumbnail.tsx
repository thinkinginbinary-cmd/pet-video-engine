/**
 * YouTube thumbnail (1280x720 still) in the channel's look, so the thumbnail and the video read as one brand.
 *
 * Three layouts, all from the Field Archive system (docs/STYLE_BIBLE.md):
 *   archive  the photo fills the frame, subject on one side; serif title on the other; red pen ring on the subject
 *   power    power-mode capitals (Barlow Condensed), one word on an archive-red band; subject pushed in close
 *   case     a case file: the photo as a print on a dark table, red pen ring, title typed on a paper tag with a
 *            highlighter across the key word
 *
 * Thumbnail rules (they are seen at 168x94 in the sidebar and ~360x200 on phones): at most 4 words, type sized to
 * fill its column (never under 84 px), one subject, strong contrast, nothing important in the bottom-right corner (YouTube's
 * duration stamp sits there). Words come from the script (tools/render/thumbnails.py picks them or the owner sets
 * them); no logos, no arrows, no emoji, no neon or glow.
 */
import React from "react";
import { AbsoluteFill, Img, staticFile } from "remotion";
import { z } from "zod";
import { GRADE_FILTER, doc, labelStyle, powerStyle, titleStyle } from "../../theme";
import { GradeLayers } from "../shared/media";
import { Grain, Paper, Vignette } from "../shared/finish";

export const THUMB_W = 1280;
export const THUMB_H = 720;

const frac = z.number().min(0).max(1);

export const thumbnailSchema = z.object({
  layout: z.enum(["archive", "power", "case"]),
  /** An image under public/ (a checked archive photo or a frame of a checked clip). */
  image: z.object({ src: z.string().min(1), width: z.number().positive(), height: z.number().positive() }),
  /** The subject's centre, as fractions of the image. */
  focus: z.tuple([frac, frac]),
  /** The subject's box [x, y, w, h] as fractions of the image; the red pen ring goes around it. */
  subject: z.tuple([frac, frac, frac, frac]).optional(),
  /** 1-3 short lines, at most 4 words in total (from the script). */
  title: z.array(z.string().min(1)).min(1).max(3),
  /** One word or phrase of the title to mark (red band in power, highlighter in case). */
  highlight: z.string().optional(),
  /** A small mono label above the title (e.g. a date or a category), optional. */
  label: z.string().optional(),
  /** Which side the title goes on; default: away from the subject. */
  side: z.enum(["left", "right"]).optional(),
  fixtureLabel: z.boolean().optional(),
});
export type ThumbnailProps = z.infer<typeof thumbnailSchema>;

/** Cover-crop an image into a box so that `focus` lands at `target` (fractions of the box), as far as cover allows. */
const coverPlacement = (
  img: { width: number; height: number },
  box: { w: number; h: number },
  focus: [number, number],
  target: [number, number],
  zoom = 1,
) => {
  const s = Math.max(box.w / img.width, box.h / img.height) * zoom;
  const w = img.width * s;
  const h = img.height * s;
  const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));
  const left = clamp(target[0] * box.w - focus[0] * w, box.w - w, 0);
  const top = clamp(target[1] * box.h - focus[1] * h, box.h - h, 0);
  return { left, top, w, h, s };
};

/** Largest size (<= max) at which the longest line fits `width`; `em` is the font's average character width. */
const fitSize = (lines: string[], width: number, max: number, em: number) => {
  const longest = Math.max(...lines.map((l) => l.length));
  return Math.max(84, Math.min(max, Math.floor(width / (longest * em))));
};

const sideOf = (p: ThumbnailProps): "left" | "right" => p.side ?? (p.focus[0] > 0.5 ? "left" : "right");

/** The red pen ring around the subject: a slightly uneven ellipse, drawn twice like a quick pen stroke. */
const PenRing: React.FC<{ cx: number; cy: number; rx: number; ry: number; width?: number }> = ({ cx, cy, rx, ry, width = 9 }) => {
  const path = (k: number, dx: number, dy: number) => {
    const pts: string[] = [];
    for (let i = 0; i <= 64; i++) {
      const a = (i / 64) * Math.PI * 2.12 - 0.5; // overshoots the start a little, like a hand-drawn loop
      const wob = 1 + 0.035 * Math.sin(a * 3 + k) + 0.02 * Math.sin(a * 7 + k * 2);
      pts.push(`${(cx + dx + Math.cos(a) * rx * wob).toFixed(1)},${(cy + dy + Math.sin(a) * ry * wob).toFixed(1)}`);
    }
    return `M${pts.join(" L")}`;
  };
  return (
    <svg width={THUMB_W} height={THUMB_H} style={{ position: "absolute", inset: 0 }}>
      <path d={path(0.4, 0, 0)} fill="none" stroke={doc.red} strokeWidth={width} strokeLinecap="round" strokeLinejoin="round" opacity={0.95} />
      <path d={path(2.1, 3, -2)} fill="none" stroke={doc.red} strokeWidth={width * 0.45} strokeLinecap="round" opacity={0.6} />
    </svg>
  );
};

/** Title words with the highlight marked by `mark` (a red band, or a highlighter stroke). */
const Words: React.FC<{ text: string; highlight?: string; style: React.CSSProperties; mark: "band" | "marker" }> = ({ text, highlight, style, mark }) => {
  if (!highlight || !text.toLowerCase().includes(highlight.toLowerCase())) return <span style={style}>{text}</span>;
  const i = text.toLowerCase().indexOf(highlight.toLowerCase());
  const [a, b, c] = [text.slice(0, i), text.slice(i, i + highlight.length), text.slice(i + highlight.length)];
  const marked: React.CSSProperties =
    mark === "band"
      ? { backgroundColor: doc.red, padding: "0 0.12em", boxDecorationBreak: "clone", WebkitBoxDecorationBreak: "clone" }
      : {
          backgroundImage: `linear-gradient(176deg, rgba(0,0,0,0) 30%, ${doc.marker} 31%, ${doc.marker} 88%, rgba(0,0,0,0) 89%)`,
          mixBlendMode: "multiply",
          padding: "0 0.06em",
        };
  return (
    <span style={style}>
      {a}
      <span style={marked}>{b}</span>
      {c}
    </span>
  );
};

const FixtureTag: React.FC = () => (
  <div style={{ position: "absolute", left: 18, top: 16, ...labelStyle(16, "#fff"), background: doc.red, padding: "4px 10px" }}>Test fixture</div>
);

const Photo: React.FC<{ p: ThumbnailProps; box: { w: number; h: number }; target: [number, number]; zoom?: number; grade?: string }> = ({ p, box, target, zoom = 1, grade }) => {
  const pl = coverPlacement(p.image, box, p.focus, target, zoom);
  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <Img
        src={staticFile(p.image.src)}
        style={{ position: "absolute", left: pl.left, top: pl.top, width: pl.w, height: pl.h, filter: grade ?? GRADE_FILTER }}
      />
      <GradeLayers />
    </AbsoluteFill>
  );
};

/** Where the subject box lands on screen after the cover placement (for the pen ring). */
const subjectOnScreen = (p: ThumbnailProps, box: { w: number; h: number }, target: [number, number], zoom = 1, off = { x: 0, y: 0 }) => {
  const pl = coverPlacement(p.image, box, p.focus, target, zoom);
  const [sx, sy, sw, sh] = p.subject ?? [p.focus[0] - 0.15, p.focus[1] - 0.18, 0.3, 0.36];
  return {
    cx: off.x + pl.left + (sx + sw / 2) * pl.w,
    cy: off.y + pl.top + (sy + sh / 2) * pl.h,
    rx: ((sw * pl.w) / 2) * 1.12,
    ry: ((sh * pl.h) / 2) * 1.12,
  };
};

// ------------------------------------------------------------------ archive

const ArchiveLayout: React.FC<{ p: ThumbnailProps }> = ({ p }) => {
  const side = sideOf(p);
  const box = { w: THUMB_W, h: THUMB_H };
  const target: [number, number] = [side === "left" ? 0.68 : 0.32, 0.5];
  const ring = subjectOnScreen(p, box, target);
  const size = fitSize(p.title, 600, 150, 0.47);
  return (
    <AbsoluteFill style={{ backgroundColor: doc.ink }}>
      <Photo p={p} box={box} target={target} grade="contrast(1.12) saturate(0.82) brightness(0.98) sepia(0.1)" />
      {/* The title side falls into warm black so the type reads at 168 px wide. */}
      <AbsoluteFill
        style={{
          background:
            side === "left"
              ? "linear-gradient(90deg, rgba(15,13,10,0.94) 0%, rgba(15,13,10,0.78) 34%, rgba(15,13,10,0) 62%)"
              : "linear-gradient(270deg, rgba(15,13,10,0.94) 0%, rgba(15,13,10,0.78) 34%, rgba(15,13,10,0) 62%)",
        }}
      />
      <Vignette strength={0.45} />
      <PenRing {...ring} />
      <div
        style={{
          position: "absolute",
          top: 0,
          bottom: 0,
          [side]: 64,
          width: 620,
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          alignItems: side === "left" ? "flex-start" : "flex-end",
          textAlign: side,
        }}
      >
        {p.label ? <div style={{ ...labelStyle(26, doc.text), marginBottom: 18, opacity: 0.85 }}>{p.label}</div> : null}
        <div style={{ width: 86, height: 6, background: doc.red, marginBottom: 26 }} />
        {p.title.map((t, i) => (
          <div key={i} style={{ ...titleStyle(size, doc.text), lineHeight: 0.98, textShadow: "0 2px 4px rgba(0,0,0,0.5), 0 8px 30px rgba(0,0,0,0.55)" }}>
            <Words text={t} highlight={p.highlight} style={{}} mark="band" />
          </div>
        ))}
      </div>
      <Grain opacity={0.12} seed="thumb" />
    </AbsoluteFill>
  );
};

// ------------------------------------------------------------------ power

const PowerLayout: React.FC<{ p: ThumbnailProps }> = ({ p }) => {
  const side = sideOf(p);
  const box = { w: THUMB_W, h: THUMB_H };
  const target: [number, number] = [side === "left" ? 0.7 : 0.3, 0.46];
  const size = fitSize(p.title.map((t) => t.toUpperCase()), 680, 210, 0.46);
  return (
    <AbsoluteFill style={{ backgroundColor: doc.ink }}>
      <Photo p={p} box={box} target={target} zoom={1.22} grade="contrast(1.2) saturate(0.7) brightness(0.9) sepia(0.08)" />
      <AbsoluteFill
        style={{
          background:
            side === "left"
              ? "linear-gradient(90deg, rgba(15,13,10,0.92) 0%, rgba(15,13,10,0.6) 40%, rgba(15,13,10,0) 64%)"
              : "linear-gradient(270deg, rgba(15,13,10,0.92) 0%, rgba(15,13,10,0.6) 40%, rgba(15,13,10,0) 64%)",
        }}
      />
      <Vignette strength={0.55} />
      <div
        style={{
          position: "absolute",
          top: 0,
          bottom: 0,
          [side]: 56,
          width: 700,
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          alignItems: side === "left" ? "flex-start" : "flex-end",
          textAlign: side,
        }}
      >
        {p.label ? <div style={{ ...labelStyle(26, doc.text), marginBottom: 24, opacity: 0.85 }}>{p.label}</div> : null}
        {p.title.map((t, i) => (
          <div key={i} style={{ ...powerStyle(size, doc.text), textShadow: "0 3px 6px rgba(0,0,0,0.55)", marginBottom: 6 }}>
            <Words text={t} highlight={p.highlight} style={{}} mark="band" />
          </div>
        ))}
      </div>
      <Grain opacity={0.12} seed="thumbp" />
    </AbsoluteFill>
  );
};

// ------------------------------------------------------------------ case file

const CaseLayout: React.FC<{ p: ThumbnailProps }> = ({ p }) => {
  const side = sideOf(p);
  // The print: a bordered photo on the subject's side, turned slightly.
  const printBox = { w: 660, h: 560 };
  const border = 22;
  const inner = { w: printBox.w - 2 * border, h: printBox.h - 2 * border };
  const printLeft = side === "left" ? THUMB_W - printBox.w - 70 : 70;
  const printTop = (THUMB_H - printBox.h) / 2;
  const tilt = side === "left" ? 2.2 : -2.2;
  const ring = subjectOnScreen(p, inner, [0.5, 0.5], 1.05);
  const size = fitSize(p.title, 430, 118, 0.47);
  return (
    <AbsoluteFill style={{ backgroundColor: doc.ink }}>
      <AbsoluteFill style={{ background: "radial-gradient(ellipse 70% 70% at 40% 35%, rgba(255,240,215,0.08) 0%, rgba(0,0,0,0) 70%)" }} />
      <div
        style={{
          position: "absolute",
          left: printLeft,
          top: printTop,
          width: printBox.w,
          height: printBox.h,
          rotate: `${tilt}deg`,
          background: "#EFE8DA",
          boxShadow: "0 1px 1px rgba(0,0,0,0.6), 8px 22px 30px rgba(0,0,0,0.55), 16px 50px 90px rgba(0,0,0,0.6)",
        }}
      >
        <div style={{ position: "absolute", left: border, top: border, width: inner.w, height: inner.h, overflow: "hidden" }}>
          <Photo p={p} box={inner} target={[0.5, 0.5]} zoom={1.05} grade="contrast(1.1) saturate(0.8) brightness(0.97) sepia(0.12)" />
        </div>
        <div style={{ position: "absolute", left: border, top: border, width: inner.w, height: inner.h }}>
          <svg width={inner.w} height={inner.h} style={{ position: "absolute", inset: 0, overflow: "visible" }}>
            <ellipse cx={ring.cx} cy={ring.cy} rx={ring.rx} ry={ring.ry} fill="none" stroke={doc.red} strokeWidth={8} opacity={0.95} />
          </svg>
        </div>
      </div>
      {/* The tag: a strip of paper with the title typed on it. */}
      <div
        style={{
          position: "absolute",
          [side]: 70,
          top: THUMB_H * 0.24,
          width: 500,
          rotate: `${-tilt * 0.6}deg`,
          boxShadow: "0 1px 1px rgba(0,0,0,0.5), 4px 14px 24px rgba(0,0,0,0.55)",
        }}
      >
        <div style={{ position: "relative", padding: "30px 34px 34px" }}>
          <Paper edge={0.3} />
          <div style={{ position: "relative" }}>
            {p.label ? <div style={{ ...labelStyle(22, doc.paperMuted), marginBottom: 14 }}>{p.label}</div> : null}
            {p.title.map((t, i) => (
              <div key={i} style={{ ...titleStyle(size, doc.paperInk), lineHeight: 1.0 }}>
                <Words text={t} highlight={p.highlight} style={{}} mark="marker" />
              </div>
            ))}
          </div>
        </div>
      </div>
      <Vignette strength={0.5} />
      <Grain opacity={0.12} seed="thumbc" />
    </AbsoluteFill>
  );
};

export const Thumbnail: React.FC<ThumbnailProps> = (p) => (
  <AbsoluteFill>
    {p.layout === "archive" ? <ArchiveLayout p={p} /> : p.layout === "power" ? <PowerLayout p={p} /> : <CaseLayout p={p} />}
    {p.fixtureLabel ? <FixtureTag /> : null}
  </AbsoluteFill>
);
