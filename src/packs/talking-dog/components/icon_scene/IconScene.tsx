import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { palette } from "../../theme";
import { RedCircle } from "../red_circle/RedCircle";
import { Icon, ICON_BG, ICON_FOCUS } from "./icons";
import type { IconSceneProps } from "./schema";

/** Just the icon, sized to a box, with its motion. Used by icon_scene and comic_panel. */
export const IconFigure: React.FC<IconSceneProps & { sizePx: number }> = ({ icon, state, motion, sizePx }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const m = motion ?? "bounce";
  // Pops in over ~150 ms with overshoot, then bounces or shakes.
  const popIn = interpolate(frame, [0, 3, 5], [0.3, 1.1, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const bounceY = m === "bounce" ? -Math.abs(Math.sin(t * Math.PI * 2.2)) * sizePx * 0.06 : 0;
  const squash = m === "bounce" ? 1 + 0.05 * Math.cos(t * Math.PI * 4.4) : 1;
  const shakeX = m === "shake" ? Math.sin(t * 2 * Math.PI * 9) * sizePx * 0.02 : 0;
  const shakeR = m === "shake" ? Math.sin(t * 2 * Math.PI * 7) * 4 : 0;

  return (
    <svg
      width={sizePx}
      height={sizePx}
      viewBox="0 0 400 400"
      style={{
        overflow: "visible",
        translate: `${shakeX}px ${bounceY}px`,
        rotate: `${shakeR}deg`,
        scale: `${popIn * squash} ${popIn / squash}`,
        transformOrigin: "50% 90%",
        filter: "drop-shadow(0 14px 0 rgba(0,0,0,0.25))",
      }}
    >
      <Icon name={icon} full={state === "full"} />
    </svg>
  );
};

export const IconScene: React.FC<IconSceneProps & { children?: React.ReactNode }> = (props) => {
  const { width, height } = useVideoConfig();
  const size = height * 0.7;
  return (
    <AbsoluteFill
      style={{
        background: `radial-gradient(circle at 50% 48%, rgba(255,255,255,0.55), rgba(255,255,255,0) 55%), ${props.background ?? ICON_BG[props.icon]}`,
        justifyContent: "center",
        alignItems: "center",
      }}
    >
      {/* Comic speed rays behind the icon. */}
      <svg width={width} height={height} style={{ position: "absolute", opacity: 0.18 }}>
        {Array.from({ length: 18 }).map((_, i) => {
          const a = (i / 18) * 2 * Math.PI;
          const r = Math.hypot(width, height);
          return (
            <path
              key={i}
              d={`M ${width / 2} ${height / 2} L ${width / 2 + Math.cos(a - 0.08) * r} ${height / 2 + Math.sin(a - 0.08) * r} L ${width / 2 + Math.cos(a + 0.08) * r} ${height / 2 + Math.sin(a + 0.08) * r} Z`}
              fill={palette.captionWhite}
            />
          );
        })}
      </svg>
      <IconFigure {...props} sizePx={size} />
      {props.circle ? (
        <RedCircle
          x={0.5}
          y={0.5 + (ICON_FOCUS[props.icon].cy - 0.5) * (size / height)}
          radius={ICON_FOCUS[props.icon].r * (size / height)}
          fromFrame={4}
          seed={props.icon}
        />
      ) : null}
      {props.children}
    </AbsoluteFill>
  );
};
