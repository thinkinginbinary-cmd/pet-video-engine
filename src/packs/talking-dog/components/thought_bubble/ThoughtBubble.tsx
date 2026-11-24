import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { fonts, palette } from "../../theme";
import { overlayPop } from "../shared/overlayTiming";
import { usePin } from "../shared/pin";
import type { ThoughtBubbleProps } from "./schema";

// Puffs that make up the cloud (centre x, centre y, radius) in a 600 x 360 box.
const PUFFS: [number, number, number][] = [
  [120, 190, 105], [230, 120, 115], [370, 110, 120], [480, 175, 105],
  [430, 260, 95], [300, 270, 110], [170, 265, 95], [300, 185, 140],
];
const CLOUD_W = 600;
const CLOUD_H = 360;

const Cloud: React.FC<{ outline: number }> = ({ outline }) => (
  <svg width={CLOUD_W} height={CLOUD_H} viewBox={`0 0 ${CLOUD_W} ${CLOUD_H}`} style={{ position: "absolute", overflow: "visible" }}>
    {PUFFS.map(([x, y, r], i) => <circle key={`o${i}`} cx={x} cy={y} r={r + outline} fill={palette.outline} />)}
    {PUFFS.map(([x, y, r], i) => <circle key={`f${i}`} cx={x} cy={y} r={r} fill="#FFFFFF" />)}
  </svg>
);

export const ThoughtBubble: React.FC<ThoughtBubbleProps & { durationInFrames: number }> = ({
  text,
  style,
  fromFrame,
  toFrame,
  wordGapFrames,
  durationInFrames,
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const pin = usePin() ?? { x: width / 2, y: height * 0.55, size: height * 0.25 };
  const pop = overlayPop(frame, fps, durationInFrames, { fromFrame, toFrame });
  if (!pop.visible) return null;

  const k = height / 1080;
  // Bubble sits up and to the side with the most room, and stays inside the frame.
  const side = pin.x < width / 2 ? 1 : -1;
  const bw = CLOUD_W * k;
  const bh = CLOUD_H * k;
  const cx = Math.min(width - bw / 2 - 30 * k, Math.max(bw / 2 + 30 * k, pin.x + side * (pin.size * 0.9 + bw * 0.5)));
  const cy = Math.min(height - bh / 2 - 30 * k, Math.max(bh / 2 + 30 * k, pin.y - pin.size * 0.5 - bh * 0.35));
  const words = text.split(/\s+/);
  const gap = wordGapFrames ?? 3;

  // Trail of three puffs from the head towards the cloud.
  const trail = [0.18, 0.34, 0.5].map((t, i) => ({
    x: pin.x + (cx - pin.x) * t,
    y: pin.y - pin.size * 0.35 + (cy + bh * 0.35 - (pin.y - pin.size * 0.35)) * t,
    r: (14 + i * 9) * k,
    at: i * 1,
  }));

  return (
    <AbsoluteFill>
      {trail.map((p, i) =>
        pop.local >= p.at ? (
          <div
            key={i}
            style={{
              position: "absolute",
              left: p.x - p.r,
              top: p.y - p.r,
              width: p.r * 2,
              height: p.r * 2,
              borderRadius: "50%",
              background: "#FFFFFF",
              border: `${6 * k}px solid ${palette.outline}`,
            }}
          />
        ) : null,
      )}
      <div
        style={{
          position: "absolute",
          left: cx - bw / 2,
          top: cy - bh / 2,
          width: bw,
          height: bh,
          scale: String(pop.scale),
          transformOrigin: side > 0 ? "15% 85%" : "85% 85%",
          filter: "drop-shadow(0 10px 0 rgba(0,0,0,0.35))",
        }}
      >
        {style === "callout" ? (
          <div
            style={{
              position: "absolute",
              inset: 20 * k,
              background: "#FFFFFF",
              borderRadius: 36 * k,
              border: `${7 * k}px dashed ${palette.outline}`,
            }}
          />
        ) : (
          <div style={{ position: "absolute", inset: 0, scale: String(k), transformOrigin: "0 0" }}>
            <Cloud outline={8} />
          </div>
        )}
        <div
          style={{
            position: "absolute",
            inset: `${70 * k}px ${80 * k}px`,
            display: "flex",
            flexWrap: "wrap",
            alignContent: "center",
            justifyContent: "center",
            textAlign: "center",
            fontFamily: fonts.caption.family,
            fontWeight: fonts.caption.weight,
            fontSize: (words.length > 6 ? 46 : 58) * k,
            lineHeight: 1.12,
            color: palette.villainBlack,
          }}
        >
          {words.map((w, i) => (
            <span
              key={i}
              style={{
                margin: `0 ${0.14}em`,
                visibility: pop.local >= 3 + i * gap ? "visible" : "hidden",
                scale: String(
                  interpolate(pop.local, [3 + i * gap, 4 + i * gap, 5 + i * gap], [0.8, 1.05, 1], {
                    extrapolateLeft: "clamp",
                    extrapolateRight: "clamp",
                  }),
                ),
                display: "inline-block",
              }}
            >
              {w}
            </span>
          ))}
        </div>
      </div>
    </AbsoluteFill>
  );
};
