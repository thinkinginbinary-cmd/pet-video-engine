import React from "react";
import { AbsoluteFill, Sequence, useVideoConfig } from "remotion";
import { palette } from "../../theme";
import { DogClip } from "../dog_clip/DogClip";
import { END_SCREEN_ZONES, type EndScreenProps } from "./schema";

export const EndScreen: React.FC<EndScreenProps & { durationInFrames: number }> = ({ shots, framesPerShot, showGuides, durationInFrames }) => {
  const { width, height } = useVideoConfig();
  const per = framesPerShot ?? 120;
  const count = Math.ceil(durationInFrames / per);
  return (
    <AbsoluteFill>
      {Array.from({ length: count }).map((_, i) => (
        <Sequence key={i} from={i * per} durationInFrames={per} name={`end clip ${i + 1}`}>
          <DogClip shot={shots[i % shots.length]} />
        </Sequence>
      ))}
      <AbsoluteFill style={{ backgroundColor: "rgba(11,11,15,0.45)" }} />
      {END_SCREEN_ZONES.map((z, i) => (
        <div
          key={i}
          style={{
            position: "absolute",
            left: z.x * width,
            top: z.y * height,
            width: z.w * width,
            height: z.h * height,
            borderRadius: z.kind === "subscribe" ? "50%" : 18,
            border: `10px solid ${palette.emphasisYellow}`,
            boxShadow: `0 0 0 8px ${palette.outline}, 0 14px 0 8px rgba(0,0,0,0.35)`,
            backgroundColor: showGuides ? "rgba(255,214,10,0.18)" : "transparent",
            rotate: i === 0 ? "-1.5deg" : i === 1 ? "1.5deg" : "0deg",
          }}
        />
      ))}
    </AbsoluteFill>
  );
};
