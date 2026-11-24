import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { palette } from "../../theme";
import { hash01 } from "../shared/camera";
import type { RedCircleProps } from "./schema";

const DRAW_MS = 300;

/** A loop of 1.15 turns with a gently wobbling radius, as an SVG path. */
const loopPath = (cx: number, cy: number, r: number, seed: string) => {
  const turns = 1.15;
  const steps = 90;
  const start = -Math.PI * (0.6 + 0.3 * hash01(seed, 1));
  const squash = 0.78 + 0.12 * hash01(seed, 2); // a bit wider than tall, like a quick marker loop
  let d = "";
  for (let i = 0; i <= steps; i++) {
    const t = i / steps;
    const a = start + t * turns * 2 * Math.PI;
    const wob = 1 + 0.06 * Math.sin(3 * a + 6 * hash01(seed, 3)) + 0.05 * t; // drifts outward on the overshoot
    const x = cx + r * 1.15 * wob * Math.cos(a);
    const y = cy + r * squash * wob * Math.sin(a);
    d += `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)} `;
  }
  return d;
};

export const RedCircle: React.FC<RedCircleProps> = ({ x, y, radius, fromFrame, seed }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const start = fromFrame ?? 0;
  const drawFrames = Math.max(3, Math.round((DRAW_MS / 1000) * fps));
  const path = loopPath(x * width, y * height, radius * height, seed ?? `${x},${y}`);
  const stroke = Math.max(8, height * 0.012);

  if (frame < start) return null;
  return (
    <AbsoluteFill>
      <svg width={width} height={height} style={{ position: "absolute", overflow: "visible" }}>
        <path
          d={path}
          pathLength={1}
          fill="none"
          stroke={palette.alertRed}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeDasharray="1 1"
          strokeDashoffset={interpolate(frame, [start, start + drawFrames], [1, 0], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
            easing: Easing.bezier(0.33, 0, 0.2, 1),
          })}
          style={{ filter: "drop-shadow(0 4px 0 rgba(0,0,0,0.45))" }}
        />
      </svg>
    </AbsoluteFill>
  );
};
