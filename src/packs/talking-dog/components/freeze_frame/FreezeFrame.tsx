import React from "react";
import { AbsoluteFill, Easing, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { type Camera, applyCamera } from "../shared/camera";
import { Footage } from "../shared/Footage";
import { PinProvider } from "../shared/pin";
import { layoutFor } from "../shared/shot";
import type { FreezeFrameProps } from "./schema";

/** Freeze length the style guide asks for. */
export const FREEZE_SECONDS = 0.5;

export const FreezeFrame: React.FC<FreezeFrameProps & { children?: React.ReactNode }> = ({
  still,
  cutout,
  head,
  zoom,
  children,
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const layout = layoutFor(still.width, still.height, width, height);
  const hx = layout.x + head[0] * layout.w;
  const hy = layout.y + head[1] * layout.h;
  const frames = Math.round(FREEZE_SECONDS * fps);

  const cameraAt = (f: number): Camera => ({
    scale: interpolate(f, [0, frames], [1, zoom ?? 1.07], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: Easing.bezier(0.16, 1, 0.3, 1),
    }),
    originX: hx,
    originY: hy,
    dx: 0,
    dy: 0,
  });
  const camera = cameraAt(frame);

  return (
    <PinProvider
      pin={(f) => {
        const c = cameraAt(f);
        const p = applyCamera(c, hx, hy);
        return { x: p.x, y: p.y, size: 0.22 * layout.h * c.scale };
      }}
    >
      <AbsoluteFill>
        <Footage
          media={{ kind: "image", src: still.src }}
          layout={layout}
          camera={camera}
          filter="grayscale(1) contrast(1.15)"
        >
          {/* The dog stays in colour. */}
          <Img
            src={staticFile(cutout)}
            style={{ position: "absolute", left: layout.x, top: layout.y, width: layout.w, height: layout.h }}
          />
        </Footage>
        {children}
      </AbsoluteFill>
    </PinProvider>
  );
};
