import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { RedCircle } from "../red_circle/RedCircle";
import { driftAt } from "../shared/camera";
import { Footage } from "../shared/Footage";
import { layoutFor } from "../shared/shot";
import type { PovCutawayProps } from "./schema";

export const PovCutaway: React.FC<PovCutawayProps & { durationInFrames: number }> = ({
  shot,
  pushIn,
  circle,
  durationInFrames,
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const drift = driftAt(shot.src, frame, fps, width, height);
  const push = interpolate(frame, [0, durationInFrames], [1, pushIn ?? 1.06], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <AbsoluteFill>
      <Footage
        media={{ kind: "video", src: shot.src, startSec: shot.startSec }}
        layout={layoutFor(shot.width, shot.height, width, height)}
        camera={{ ...drift, scale: drift.scale * push }}
      />
      {circle ? <RedCircle {...circle} /> : null}
    </AbsoluteFill>
  );
};
