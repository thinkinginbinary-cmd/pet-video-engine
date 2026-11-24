import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { fonts, palette } from "../../theme";
import { overlayPop } from "../shared/overlayTiming";
import { type Pin, usePin } from "../shared/pin";
import type { EmotionAccentProps } from "./schema";

/** Classic "popping vein": four bulging arcs around a centre, in a 100 x 100 box. */
const Vein: React.FC<{ size: number }> = ({ size }) => {
  const arc = "M 38 12 Q 50 34 34 38 Q 22 40 12 36";
  return (
    <svg width={size} height={size} viewBox="0 0 100 100" style={{ overflow: "visible" }}>
      {[0, 90, 180, 270].map((r) => (
        <g key={r} transform={`rotate(${r} 50 50)`}>
          <path d={arc} fill="none" stroke={palette.outline} strokeWidth={17} strokeLinecap="round" />
          <path d={arc} fill="none" stroke={palette.alertRed} strokeWidth={10} strokeLinecap="round" />
        </g>
      ))}
    </svg>
  );
};

/** Keeps a mark of the given size fully inside the frame. */
const clampIn = (v: number, half: number, max: number) => Math.min(max - half, Math.max(half, v));

const Angry: React.FC<{ pin: Pin; t: number; scale: number; width: number; height: number }> = ({ pin, t, scale, width, height }) => {
  const size = Math.max(height * 0.13, pin.size * 0.8);
  // Throbs about four times a second.
  const throb = 1 + 0.14 * Math.max(0, Math.sin(t * 2 * Math.PI * 4));
  return (
    <div
      style={{
        position: "absolute",
        left: clampIn(pin.x + pin.size * 0.55, size / 2, width) - size / 2,
        top: clampIn(pin.y - pin.size * 0.7, size / 2, height) - size / 2,
        scale: String(scale * throb),
        filter: "drop-shadow(0 4px 0 rgba(0,0,0,0.4))",
      }}
    >
      <Vein size={size} />
    </div>
  );
};

const Mark: React.FC<{ text: string; color: string; fontSize: number }> = ({ text, color, fontSize }) => (
  <span
    style={{
      fontFamily: fonts.display.family,
      fontWeight: fonts.display.weight,
      fontSize,
      color,
      WebkitTextStroke: `${fontSize * 0.12}px ${palette.outline}`,
      paintOrder: "stroke fill",
      filter: "drop-shadow(0 5px 0 rgba(0,0,0,0.45))",
    }}
  >
    {text}
  </span>
);

const Confused: React.FC<{ pin: Pin; t: number; scale: number; width: number; height: number }> = ({ pin, t, scale, width, height }) => {
  // Big heads (close-ups, the cartoon) would push the marks off the top: cap the spacing.
  const s = Math.min(pin.size, height * 0.2);
  const fs = Math.max(height * 0.09, s * 0.7);
  const marks = [
    { dx: -0.55, dy: -0.95, ph: 0, s: 0.8 },
    { dx: 0.05, dy: -1.25, ph: 1.7, s: 1.1 },
    { dx: 0.6, dy: -0.9, ph: 3.1, s: 0.9 },
  ];
  return (
    <>
      {marks.map((m, i) => (
        <div
          key={i}
          style={{
            position: "absolute",
            left: clampIn(pin.x + m.dx * s * 1.3, fs * 0.5, width),
            top: clampIn(pin.y - pin.size * 0.45 + m.dy * s, fs * 0.6, height) + Math.sin(t * 5 + m.ph) * fs * 0.08,
            translate: "-50% -50%",
            rotate: `${Math.sin(t * 3.2 + m.ph) * 18}deg`,
            scale: String(scale * m.s),
          }}
        >
          <Mark text="?" color="#FFFFFF" fontSize={fs} />
        </div>
      ))}
    </>
  );
};

const Shock: React.FC<{ pin: Pin; t: number; scale: number; width: number; height: number }> = ({
  pin, t, scale, width, height,
}) => {
  const n = 16;
  const inner = pin.size * 1.25; // starts outside the head, never across the face
  const grow = Math.min(1, t * 6); // lines shoot out over about 160 ms
  const flicker = 0.85 + 0.15 * Math.sin(t * 40);
  return (
    <>
      <svg width={width} height={height} style={{ position: "absolute", overflow: "visible" }}>
        {Array.from({ length: n }).map((_, i) => {
          const a = (i / n) * 2 * Math.PI + 0.15;
          const len = pin.size * (i % 2 === 0 ? 0.6 : 0.4) * grow;
          const x1 = pin.x + Math.cos(a) * inner;
          const y1 = pin.y + Math.sin(a) * inner;
          const x2 = pin.x + Math.cos(a) * (inner + len);
          const y2 = pin.y + Math.sin(a) * (inner + len);
          return (
            <g key={i} opacity={flicker}>
              <line x1={x1} y1={y1} x2={x2} y2={y2} stroke={palette.outline} strokeWidth={18} strokeLinecap="round" />
              <line x1={x1} y1={y1} x2={x2} y2={y2} stroke={i % 2 === 0 ? "#FFFFFF" : palette.emphasisYellow} strokeWidth={10} strokeLinecap="round" />
            </g>
          );
        })}
      </svg>
      <div
        style={{
          position: "absolute",
          left: clampIn(pin.x + pin.size * 1.1, height * 0.07, width),
          top: clampIn(pin.y - pin.size * 1.1, height * 0.09, height),
          translate: "-50% -50%",
          rotate: "12deg",
          scale: String(scale),
        }}
      >
        <Mark text="!" color={palette.emphasisYellow} fontSize={Math.max(110, pin.size * 0.9)} />
      </div>
    </>
  );
};

export const EmotionAccent: React.FC<EmotionAccentProps & { durationInFrames: number }> = ({
  kind,
  fromFrame,
  toFrame,
  durationInFrames,
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const pin = usePin() ?? { x: width / 2, y: height * 0.45, size: height * 0.25 };
  const pop = overlayPop(frame, fps, durationInFrames, { fromFrame, toFrame });
  if (!pop.visible) return null;
  const t = pop.local / fps;
  return (
    <AbsoluteFill>
      {kind === "angry" ? <Angry pin={pin} t={t} scale={pop.scale} width={width} height={height} /> : null}
      {kind === "confused" ? <Confused pin={pin} t={t} scale={pop.scale} width={width} height={height} /> : null}
      {kind === "shock" ? <Shock pin={pin} t={t} scale={pop.scale} width={width} height={height} /> : null}
    </AbsoluteFill>
  );
};
