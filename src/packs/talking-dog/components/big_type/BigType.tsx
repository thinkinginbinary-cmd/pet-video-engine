import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { captionStyle, fonts, msToFrame, palette } from "../../theme";
import { hash01, smoothNoise } from "../shared/camera";
import type { BigTypeProps } from "./schema";

const DEFAULT_BGS = ["#1B1B2F", "#E5262B", "#3E7CB1", "#6A4AA5", "#0B0B0F"];
const endsSentence = (t: string) => /[.?!…:]["')\]]*$/.test(t);

export const BigType: React.FC<BigTypeProps> = ({ words, backgrounds }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const bgs = backgrounds ?? DEFAULT_BGS;

  // Split into sentences; each sentence has its own screen.
  const sentences: { words: (BigTypeProps["words"][number] & { f: number })[] }[] = [];
  let cur: (BigTypeProps["words"][number] & { f: number })[] = [];
  for (const w of words) {
    cur.push({ ...w, f: msToFrame(w.startMs, fps) });
    if (endsSentence(w.text)) {
      sentences.push({ words: cur });
      cur = [];
    }
  }
  if (cur.length) sentences.push({ words: cur });

  let si = 0;
  for (let i = 0; i < sentences.length; i++) if (frame >= sentences[i].words[0].f) si = i;
  const s = sentences[si];
  const lastBig = [...s.words].reverse().find((w) => w.emphasis === "big" && frame >= w.f);
  const shakeAmt = lastBig ? interpolate(frame - lastBig.f, [0, 8], [22, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 0;
  const shakeX = shakeAmt * smoothNoise("bt", 1, frame * 0.9);
  const shakeY = shakeAmt * smoothNoise("bt", 2, frame * 0.9);

  // Fewer words = bigger type.
  const n = s.words.length;
  const base = (n <= 1 ? 300 : n <= 2 ? 240 : n <= 4 ? 190 : 150) * (height / 1080);
  // Poppins Black capitals are about 0.8 em wide: shrink until the longest word fits 86% of the width.
  const widest = Math.max(...s.words.map((w) => w.text.length * (w.emphasis === "big" ? 1.18 : 1)));
  const fontSize = Math.min(base, (width * 0.86) / (widest * 0.8));

  return (
    <AbsoluteFill style={{ backgroundColor: bgs[si % bgs.length], overflow: "hidden" }}>
      {/* Background pop on each new sentence: a ring flashes out from the centre. */}
      <AbsoluteFill
        style={{
          background: `radial-gradient(circle at 50% 50%, rgba(255,255,255,0.22) ${interpolate(frame - s.words[0].f, [0, 8], [0, 75], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })}%, rgba(255,255,255,0) ${interpolate(frame - s.words[0].f, [0, 8], [8, 85], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })}%)`,
        }}
      />
      <AbsoluteFill
        style={{
          justifyContent: "center",
          alignItems: "center",
          translate: `${shakeX}px ${shakeY}px`,
          padding: `0 ${width * 0.06}px`,
        }}
      >
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            justifyContent: "center",
            alignItems: "center",
            gap: `0 ${fontSize * 0.25}px`,
            fontFamily: fonts.display.family,
            fontWeight: fonts.display.weight,
            fontSize,
            lineHeight: 1.02,
            textAlign: "center",
          }}
        >
          {s.words.map((w, i) => {
            const on = frame >= w.f;
            const big = w.emphasis === "big";
            const color = big ? palette.bigEmphasisGreen : w.emphasis === "emphasis" ? palette.emphasisYellow : palette.captionWhite;
            return (
              <span
                key={i}
                style={{
                  display: "inline-block",
                  visibility: on ? "visible" : "hidden",
                  color,
                  fontSize: big ? fontSize * 1.18 : fontSize,
                  WebkitTextStroke: `${captionStyle.outlinePx * 3}px ${palette.outline}`,
                  paintOrder: "stroke fill",
                  filter: "drop-shadow(0 14px 0 rgba(0,0,0,0.6))",
                  rotate: `${(hash01(w.text, i) - 0.5) * 8}deg`,
                  // Slam: 240% -> 95% -> 100% over 4 frames.
                  scale: String(interpolate(frame, [w.f, w.f + 2, w.f + 4], [2.4, 0.95, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })),
                }}
              >
                {w.text}
              </span>
            );
          })}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
