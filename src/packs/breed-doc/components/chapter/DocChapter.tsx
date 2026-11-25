/**
 * Documentary chapter card (chapter_card with style "doc"; the talking-dog comic
 * card stays as it is). A title like "Round 1: Size" is set as a small kicker
 * ("Round 1") over the big word ("Size"), the script's words unchanged.
 *
 * Choreography (30-frame card): a warm light leak sweeps across (0-24, the only
 * place light leaks are used) -> kicker wipes on (2) -> the big word rises out of
 * its mask (5) -> accent rule draws (11) -> slow push the whole time -> in the last
 * 8 frames everything lifts away with an accelerating ease.
 */
import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { doc, labelStyle, textShadow, titleStyle } from "../../theme";
import { LightLeak } from "../shared/finish";
import { DUR, EASE, LineReveal, prog, Rule, splitLines, WipeIn } from "../shared/motion";

export const DocChapter: React.FC<{ title: string; accent: string }> = ({ title, accent }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const cut = title.indexOf(":");
  const kicker = cut > 0 ? title.slice(0, cut).trim() : null;
  const main = cut > 0 ? title.slice(cut + 1).trim() : title;
  const lines = splitLines(main, 14);
  const size = lines.length > 1 ? 190 : main.length > 10 ? 220 : 280;
  const out = prog(frame, durationInFrames - DUR.exit, DUR.exit, EASE.exit);
  const push = interpolate(frame, [0, durationInFrames], [1, 1.035]);
  const leakLen = Math.min(24, durationInFrames - 4);

  return (
    <AbsoluteFill style={{ backgroundColor: doc.ink }}>
      <AbsoluteFill style={{ background: "radial-gradient(ellipse 70% 60% at 50% 45%, rgba(255,246,230,0.06) 0%, rgba(0,0,0,0) 70%)" }} />
      <AbsoluteFill
        style={{
          justifyContent: "center",
          alignItems: "center",
          scale: String(push),
          translate: `0 ${-60 * out}px`,
          opacity: 1 - out,
        }}
      >
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 26 }}>
          {kicker ? (
            <WipeIn at={2}>
              <div style={{ ...labelStyle(32, accent), letterSpacing: "0.3em" }}>{kicker}</div>
            </WipeIn>
          ) : null}
          <LineReveal lines={lines} at={5} align="center" style={{ ...titleStyle(size), textShadow }} />
          <Rule at={11} width={180} height={5} color={accent} style={{ transformOrigin: "50% 50%" }} />
        </div>
      </AbsoluteFill>
      <LightLeak k={frame / leakLen} seed={title} />
    </AbsoluteFill>
  );
};
