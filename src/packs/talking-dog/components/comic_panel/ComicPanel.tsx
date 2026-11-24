import React from "react";
import { AbsoluteFill, Img, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { fonts, palette, speakerColor } from "../../theme";
import { CartoonDogFigure } from "../cartoon_dog/CartoonDog";
import { IconFigure } from "../icon_scene/IconScene";
import { ICON_BG } from "../icon_scene/icons";
import type { ComicPanelProps } from "./schema";

type Panel = ComicPanelProps["panels"][number];
const BORDER = 14;
const GUTTER = 26;
const SLANT = 70; // px the dividing edges lean

const Bubble: React.FC<{ text: string; speaker: string; panelW: number; at: number }> = ({ text, speaker, panelW, at }) => {
  const frame = useCurrentFrame();
  const local = frame - at;
  if (local < 0) return null;
  const isDog = speaker.trim().toUpperCase() === "DOG";
  return (
    <div
      style={{
        position: "absolute",
        top: 40,
        left: "50%",
        translate: "-50% 0",
        maxWidth: panelW * 0.82,
        width: "max-content",
        padding: "22px 34px",
        background: "#FFFFFF",
        borderRadius: 40,
        border: `8px solid ${palette.outline}`,
        boxShadow: `0 0 0 8px ${isDog ? "#FFFFFF" : speakerColor(speaker)}, 0 12px 0 8px rgba(0,0,0,0.3)`,
        fontFamily: fonts.caption.family,
        fontWeight: fonts.caption.weight,
        fontSize: 52,
        lineHeight: 1.1,
        textAlign: "center",
        color: palette.villainBlack,
        scale: String(interpolate(local, [0, 2, 4], [0.5, 1.08, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })),
        transformOrigin: "50% 100%",
      }}
    >
      {text}
      {/* Tail */}
      <div
        style={{
          position: "absolute",
          bottom: -40,
          left: "38%",
          width: 0,
          height: 0,
          borderLeft: "22px solid transparent",
          borderRight: "22px solid transparent",
          borderTop: `44px solid ${palette.outline}`,
        }}
      />
      <div
        style={{
          position: "absolute",
          bottom: -26,
          left: "calc(38% + 9px)",
          width: 0,
          height: 0,
          borderLeft: "13px solid transparent",
          borderRight: "13px solid transparent",
          borderTop: "28px solid #FFFFFF",
        }}
      />
    </div>
  );
};

const PanelContent: React.FC<{ panel: Panel; w: number; h: number }> = ({ panel, w, h }) => {
  const c = panel.content;
  if (c.kind === "still") {
    const [fx, fy] = c.focus ?? [0.5, 0.4];
    return (
      <Img
        src={staticFile(c.still.src)}
        style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: `${fx * 100}% ${fy * 100}%` }}
      />
    );
  }
  if (c.kind === "cartoon") {
    const box = h * 0.92;
    return (
      <AbsoluteFill style={{ background: panel.background ?? "#5BC0EB" }}>
        <div style={{ position: "absolute", left: w / 2 - box / 2, top: h - box }}>
          <CartoonDogFigure {...c} boxPx={box} />
        </div>
      </AbsoluteFill>
    );
  }
  const size = Math.min(w, h) * 0.62;
  return (
    <AbsoluteFill style={{ background: panel.background ?? ICON_BG[c.icon], justifyContent: "flex-end", alignItems: "center", paddingBottom: h * 0.06 }}>
      <IconFigure {...c} sizePx={size} />
    </AbsoluteFill>
  );
};

/** Panel outline in frame px: slanted dividers shared by neighbours, straight outer edges. */
const panelPolygon = (i: number, n: number, width: number, height: number) => {
  const e = (k: number) => (k * width) / n;
  const top = GUTTER;
  const bot = height - GUTTER;
  const lt = i === 0 ? GUTTER : e(i) + SLANT / 2 + GUTTER / 2;
  const lb = i === 0 ? GUTTER : e(i) - SLANT / 2 + GUTTER / 2;
  const rt = i === n - 1 ? width - GUTTER : e(i + 1) + SLANT / 2 - GUTTER / 2;
  const rb = i === n - 1 ? width - GUTTER : e(i + 1) - SLANT / 2 - GUTTER / 2;
  return [[lt, top], [rt, top], [rb, bot], [lb, bot]] as const;
};

export const ComicPanel: React.FC<ComicPanelProps> = ({ panels }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const n = panels.length;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#FFF3C4",
        backgroundImage: `radial-gradient(${palette.alertRed}33 4px, transparent 4.5px)`,
        backgroundSize: "22px 22px",
      }}
    >
      {panels.map((p, i) => {
        const at = p.fromFrame ?? i * 8;
        const poly = panelPolygon(i, n, width, height);
        const minX = Math.min(...poly.map((q) => q[0]));
        const maxX = Math.max(...poly.map((q) => q[0]));
        const w = maxX - minX;
        const h = height - 2 * GUTTER;
        const local = (pts: readonly (readonly [number, number])[]) => pts.map(([x, y]) => [x - minX, y - GUTTER]);
        const lp = local(poly);
        const clip = `polygon(${lp.map(([x, y]) => `${x}px ${y}px`).join(", ")})`;
        const f = frame - at;
        return (
          <Sequence key={i} from={at} layout="none" name={`panel ${i + 1}`}>
            <div
              style={{
                position: "absolute",
                left: minX,
                top: GUTTER,
                width: w,
                height: h,
                scale: String(interpolate(f, [0, 3, 5], [0.85, 1.03, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })),
                rotate: `${(i % 2 === 0 ? -1 : 1) * 0.8}deg`,
              }}
            >
              <div style={{ position: "absolute", inset: 0, clipPath: clip, overflow: "hidden", background: "#FFF" }}>
                <PanelContent panel={p} w={w} h={h} />
              </div>
              <svg width={w} height={h} style={{ position: "absolute", inset: 0, overflow: "visible" }}>
                <polygon
                  points={lp.map(([x, y]) => `${x},${y}`).join(" ")}
                  fill="none"
                  stroke={palette.outline}
                  strokeWidth={BORDER}
                  strokeLinejoin="round"
                />
              </svg>
              {p.bubble ? <Bubble text={p.bubble.text} speaker={p.bubble.speaker} panelW={w} at={4} /> : null}
            </div>
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};
