import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { doc, labelStyle, numberStyle, titleStyle } from "../../theme";
import { fitTitle } from "../shared/motion";
import type { SizeCompareProps } from "./schema";

/** Generic large dog, side view, facing right. Box 210 x 160; floor at y=160, shoulder (withers) at y=40. */
const DOG_PATH =
  "M 28 58 C 18 62 10 74 6 90 L 13 92 C 17 80 23 72 30 70 L 32 104 C 36 124 40 142 42 160 L 58 160 C 58 142 60 124 66 106 " +
  "L 128 106 C 134 126 136 144 136 160 L 152 160 C 152 140 154 118 160 96 C 166 82 170 66 174 54 L 204 42 " +
  "C 206 36 204 30 198 27 L 186 24 C 180 16 172 12 164 14 L 158 20 C 154 26 150 32 140 40 Z";
const DOG = { w: 210, h: 160, withersY: 40, topY: 12 };

/** Generic adult, front view. Box 100 x 400; head top at y=0, feet at y=400. */
const HUMAN_PATH =
  "M 50 0 C 62 0 70 9 70 22 C 70 36 62 46 50 46 C 38 46 30 36 30 22 C 30 9 38 0 50 0 Z " +
  "M 30 54 L 70 54 C 82 54 90 62 92 74 L 98 190 C 98 198 88 200 86 192 L 78 92 L 76 92 L 76 392 C 76 400 60 400 60 392 " +
  "L 54 230 L 46 230 L 40 392 C 40 400 24 400 24 392 L 24 92 L 22 92 L 14 192 C 12 200 2 198 2 190 L 8 74 C 10 62 18 54 30 54 Z";
const HUMAN = { w: 100, h: 400 };

/** Generic bear, side view, facing left (towards the dogs). Box 260 x 160; floor at y=160. */
const BEAR_PATH =
  "M 8 80 C 10 72 18 64 30 58 C 36 50 40 44 46 42 C 50 38 56 40 58 46 C 70 38 84 32 100 30 C 112 24 126 22 140 28 " +
  "C 168 30 196 34 222 44 C 240 52 252 66 254 90 C 255 106 250 118 246 126 C 244 140 244 150 246 160 L 214 160 " +
  "C 214 148 212 136 208 126 C 190 124 150 124 126 126 C 120 136 116 148 116 160 L 84 160 C 84 146 82 132 78 120 " +
  "C 70 112 62 104 54 98 C 44 96 32 94 22 92 C 14 90 8 86 8 80 Z";
const BEAR = { w: 260, h: 160 };

const ease = Easing.bezier(0.16, 1, 0.3, 1);

export const SizeCompare: React.FC<SizeCompareProps> = (props) =>
  props.scaleBy === "weight" ? <WeightCompare {...props} /> : <HeightCompare {...props} />;

/** Silhouettes sized by the cube root of their weight, on a paper sheet. */
/** The card title, fitted to the width (shrinks, then wraps) so it never runs into what sits under it. */
const Title: React.FC<{ text: string; color?: string; max: number; w: number }> = ({ text, color, max, w }) => {
  const T = fitTitle(text, w - 240, max, Math.min(84, max));
  return (
    <div style={{ position: "absolute", left: 120, top: 70, ...titleStyle(T.size, color), whiteSpace: "nowrap" }}>
      {T.lines.map((ln, i) => <div key={i}>{ln}</div>)}
    </div>
  );
};

const WeightCompare: React.FC<SizeCompareProps> = ({ figures, title, source }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const floorY = height * 0.8;
  const box = (k: string) => (k === "bear" ? BEAR : k === "human" ? HUMAN : DOG);
  const lin = figures.map((f) => Math.cbrt(f.weightKg ?? 1));
  const unitH = (height * 0.4) / Math.max(...lin);
  const sizes = figures.map((f, i) => {
    const b = box(f.kind);
    const h = lin[i] * unitH;
    return { w: (b.w / b.h) * h, h };
  });
  const gap = 140;
  const total = sizes.reduce((a, b) => a + b.w, 0) + gap * (figures.length - 1);
  let x = (width - total) / 2;
  return (
    <AbsoluteFill style={{ backgroundColor: doc.paper }}>
      <AbsoluteFill style={{ background: "radial-gradient(ellipse 75% 70% at 50% 48%, rgba(255,255,255,0) 55%, rgba(120,92,60,0.25) 100%)" }} />
      {title ? <Title text={title} color={doc.paperInk} max={96} w={width} /> : null}
      {source ? <div style={{ position: "absolute", left: 124, top: Math.max(196, 70 + (title ? fitTitle(title, width - 240, 96).height : 0) + 30), ...labelStyle(30, doc.paperMuted) }}>Source: {source}</div> : null}
      <div style={{ position: "absolute", left: 100, right: 100, top: floorY, height: 4, backgroundColor: doc.paperInk, opacity: 0.6 }} />
      {figures.map((f, i) => {
        const sz = sizes[i];
        const left = x;
        x += sz.w + gap;
        const at = 6 + i * 14;
        const k = interpolate(frame, [at, at + 14], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease });
        const labelK = interpolate(frame, [at + 10, at + 18], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        const b = box(f.kind);
        return (
          <React.Fragment key={i}>
            <svg width={sz.w} height={sz.h} viewBox={`0 0 ${b.w} ${b.h}`} style={{ position: "absolute", left, top: floorY - sz.h, scale: `1 ${k}`, transformOrigin: "50% 100%", overflow: "visible", mixBlendMode: "multiply" }}>
              <path d={f.kind === "bear" ? BEAR_PATH : f.kind === "human" ? HUMAN_PATH : DOG_PATH} fill={f.accent} />
            </svg>
            <div style={{ position: "absolute", left: left + sz.w / 2, top: floorY - sz.h - 96, translate: "-50% 0", ...numberStyle(76, doc.paperInk), opacity: labelK, whiteSpace: "nowrap" }}>
              {f.display}
            </div>
            {f.name ? (
              <div style={{ position: "absolute", left: left + sz.w / 2, top: floorY + 24, translate: "-50% 0", ...labelStyle(34, doc.paperInk), textTransform: "uppercase", opacity: labelK, whiteSpace: "nowrap" }}>
                {f.name}
              </div>
            ) : null}
          </React.Fragment>
        );
      })}
    </AbsoluteFill>
  );
};

const HeightCompare: React.FC<SizeCompareProps> = ({ figures: figs, title }) => {
  const figures = figs.map((f) => ({ ...f, heightCm: f.heightCm ?? 1 }));
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  // Floor high enough that names stay above the caption band at the bottom.
  const floorY = height * 0.72;
  // Tallest thing drawn (dog head tops stand above the shoulder) takes 60% of the frame height.
  const drawnCm = (f: (typeof figures)[number]) =>
    f.kind === "dog" ? f.heightCm * ((DOG.h - DOG.topY) / (DOG.h - DOG.withersY)) : f.heightCm;
  const pxPerCm = (height * 0.6) / Math.max(...figures.map(drawnCm));
  const sizes = figures.map((f) => {
    if (f.kind === "dog") {
      const s = (f.heightCm * pxPerCm) / (DOG.h - DOG.withersY);
      return { w: DOG.w * s, h: DOG.h * s, s, markY: floorY - f.heightCm * pxPerCm };
    }
    const s = (f.heightCm * pxPerCm) / HUMAN.h;
    return { w: HUMAN.w * s, h: HUMAN.h * s, s, markY: floorY - f.heightCm * pxPerCm };
  });
  const gap = 90;
  const total = sizes.reduce((a, b) => a + b.w, 0) + gap * (figures.length - 1);
  let x = (width - total) / 2;

  return (
    <AbsoluteFill style={{ backgroundColor: doc.bg }}>
      <AbsoluteFill
        style={{
          backgroundImage: `linear-gradient(${doc.panelLine}44 2px, transparent 2px)`,
          backgroundSize: `100% ${pxPerCm * 25}px`,
          backgroundPosition: `0 ${floorY % (pxPerCm * 25)}px`,
        }}
      />
      {title ? <Title text={title} max={90} w={width} /> : null}
      <div style={{ position: "absolute", left: 80, right: 80, top: floorY, height: 6, backgroundColor: doc.panelLine }} />
      {figures.map((f, i) => {
        const sz = sizes[i];
        const left = x;
        x += sz.w + gap;
        const at = 2 + i * 6;
        const k = interpolate(frame, [at, at + 10], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease });
        const labelK = interpolate(frame, [at + 8, at + 12], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        return (
          <React.Fragment key={i}>
            <svg
              width={sz.w}
              height={sz.h}
              viewBox={f.kind === "dog" ? `0 0 ${DOG.w} ${DOG.h}` : `0 0 ${HUMAN.w} ${HUMAN.h}`}
              style={{
                position: "absolute",
                left,
                top: floorY - sz.h,
                scale: `1 ${k}`,
                transformOrigin: "50% 100%",
                overflow: "visible",
              }}
            >
              <path d={f.kind === "dog" ? DOG_PATH : HUMAN_PATH} fill={f.accent} fillRule="nonzero" />
            </svg>
            {/* Height line at the shoulder (dogs) or the top of the head (people). */}
            <div
              style={{
                position: "absolute",
                left: left - 30,
                width: sz.w + 60,
                top: sz.markY,
                borderTop: `4px dashed ${f.accent}`,
                opacity: labelK,
              }}
            />
            <div
              style={{
                position: "absolute",
                left: left + sz.w / 2,
                top: sz.markY - 80,
                translate: "-50% 0",
                ...titleStyle(56, f.accent),
                opacity: labelK,
                whiteSpace: "nowrap",
              }}
            >
              {f.display}
            </div>
            {f.name ? (
              <div
                style={{
                  position: "absolute",
                  left: left + sz.w / 2,
                  top: floorY + 22,
                  translate: "-50% 0",
                  ...labelStyle(38, doc.text),
                  textTransform: "uppercase",
                  opacity: labelK,
                  whiteSpace: "nowrap",
                }}
              >
                {f.name}
              </div>
            ) : null}
          </React.Fragment>
        );
      })}
    </AbsoluteFill>
  );
};
