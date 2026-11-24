import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { captionStyle, fonts, palette } from "../../theme";
import { DogClip, shotPin } from "../dog_clip/DogClip";
import type { HookTitleProps } from "./schema";

const HookWord: React.FC<{ text: string; at: number }> = ({ text, at }) => {
  const frame = useCurrentFrame();
  if (frame < at) return null;
  return (
    <span
      style={{
        display: "inline-block",
        margin: "0 0.12em",
        color: palette.emphasisYellow,
        WebkitTextStroke: `${captionStyle.outlinePx * 3}px ${palette.outline}`,
        paintOrder: "stroke fill",
        filter: captionStyle.dropShadow,
        // Slams in from 180% to 100% over 3 frames with a tiny overshoot.
        scale: interpolate(frame, [at, at + 2, at + 3], [1.8, 0.95, 1], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        }),
      }}
    >
      {text}
    </span>
  );
};

export const HookTitle: React.FC<HookTitleProps> = ({ shot, words, wordFrames }) => {
  const { fps, width, height } = useVideoConfig();
  // Text goes in the half of the frame the face is not in (decided once, so it never jumps).
  const head = shotPin(shot, fps, width, height, 0)(0);
  const textY = head.y < height * 0.5 ? 0.76 : 0.24;
  const at = words.map((_, i) => wordFrames?.[i] ?? 2 + 6 * i);

  return (
    <DogClip shot={shot} punchAtFrame={0}>
      <AbsoluteFill>
        <div
          style={{
            position: "absolute",
            left: width / 2,
            top: textY * height,
            translate: "-50% -50%",
            width: "max-content",
            maxWidth: width * 0.92,
            textAlign: "center",
            fontFamily: fonts.display.family,
            fontWeight: fonts.display.weight,
            fontSize: 230,
            lineHeight: 1,
            rotate: "-3deg",
          }}
        >
          {words.map((w, i) => (
            <HookWord key={i} text={w} at={at[i]} />
          ))}
        </div>
      </AbsoluteFill>
    </DogClip>
  );
};
