import React, { useCallback } from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { type Camera, applyCamera, driftAt } from "../shared/camera";
import { Footage } from "../shared/Footage";
import { type Pin, PinProvider } from "../shared/pin";
import { type Shot, layoutFor, trackRow } from "../shared/shot";
import { PUNCH_SCALE, type DogClipProps } from "./schema";

export const VILLAIN_GRADE = "contrast(1.18) saturate(1.25) brightness(0.88) hue-rotate(-8deg)";

/** Head point and size on screen before any camera move. */
const rawHead = (shot: Shot, frame: number, W: number, H: number) => {
  const L = layoutFor(shot.width, shot.height, W, H);
  const r = trackRow(shot.track, frame);
  if (!r) return { x: W / 2, y: H * 0.4, size: H * 0.25 };
  const [hx, hy, x1, y1, x2, y2] = r;
  const bw = (x2 - x1) * L.w;
  const bh = (y2 - y1) * L.h;
  return { x: L.x + hx * L.w, y: L.y + hy * L.h, size: Math.max(60, 0.5 * Math.min(bw, bh)) };
};

/**
 * The full camera for a beat frame: drift, then (from the punch frame on) a hard
 * 130% scale around where the head was on the punch frame.
 */
export const shotCamera = (
  shot: Shot,
  frame: number,
  fps: number,
  W: number,
  H: number,
  punchAtFrame: number | undefined,
): Camera => {
  const d = driftAt(shot.src, frame, fps, W, H);
  if (punchAtFrame === undefined || frame < punchAtFrame) return d;
  const focus = applyCamera(d, rawHead(shot, punchAtFrame, W, H).x, rawHead(shot, punchAtFrame, W, H).y);
  // Compose: drift first, then scale PUNCH_SCALE around the focus point.
  return {
    scale: d.scale * PUNCH_SCALE,
    originX: d.originX,
    originY: d.originY,
    dx: focus.x - d.originX + PUNCH_SCALE * (d.originX + d.dx - focus.x),
    dy: focus.y - d.originY + PUNCH_SCALE * (d.originY + d.dy - focus.y),
  };
};

/** The tracking pin for a shot under its camera. */
export const shotPin = (
  shot: Shot,
  fps: number,
  W: number,
  H: number,
  punchAtFrame: number | undefined,
) => (frame: number): Pin => {
  const c = shotCamera(shot, frame, fps, W, H, punchAtFrame);
  const h = rawHead(shot, frame, W, H);
  const p = applyCamera(c, h.x, h.y);
  return { x: p.x, y: p.y, size: h.size * c.scale };
};

export const DogClip: React.FC<DogClipProps & { children?: React.ReactNode }> = ({
  shot,
  punchAtFrame,
  grade,
  children,
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const layout = layoutFor(shot.width, shot.height, width, height);
  const camera = shotCamera(shot, frame, fps, width, height, punchAtFrame);
  const pin = useCallback(
    (f: number) => shotPin(shot, fps, width, height, punchAtFrame)(f),
    [shot, fps, width, height, punchAtFrame],
  );

  return (
    <PinProvider pin={pin}>
      <AbsoluteFill>
        <Footage
          media={{ kind: "video", src: shot.src, startSec: shot.startSec }}
          layout={layout}
          camera={camera}
          filter={grade === "villain" ? VILLAIN_GRADE : undefined}
        />
        {children}
      </AbsoluteFill>
    </PinProvider>
  );
};
