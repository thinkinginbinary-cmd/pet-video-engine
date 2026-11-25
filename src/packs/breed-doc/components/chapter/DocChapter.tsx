/**
 * Field Archive chapter card (chapter_card with style "doc"; the talking-dog comic card stays as
 * it is). LEMMiNO's dip to black plus Dodford's underlined serif title: a title like
 * "Round 1: Size" is set as a mono kicker ("Round 1") over the serif word ("Size"), the script's
 * words unchanged, with a red ink underline drawing left to right beneath it.
 *
 * Choreography (30-frame card): a faint film-gate burn breathes at the left edge (0-24; light leaks
 * are used only here) -> kicker wipes on (2) -> the title rises out of its mask (5) -> red underline
 * draws (11-21, finished before the exit) -> slow push the whole time -> in the last 8 frames everything lifts away and fades.
 */
import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { doc, labelStyle, titleStyle } from "../../theme";
import { LightLeak } from "../shared/finish";
import { DUR, EASE, LineReveal, prog, Rule, splitLines, WipeIn } from "../shared/motion";

export const DocChapter: React.FC<{ title: string; accent: string }> = ({ title }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const cut = title.indexOf(":");
  const kicker = cut > 0 ? title.slice(0, cut).trim() : null;
  const main = cut > 0 ? title.slice(cut + 1).trim() : title;
  const lines = splitLines(main, 16);
  const size = lines.length > 1 ? 170 : main.length > 10 ? 200 : 250;
  const out = prog(frame, durationInFrames - DUR.exit, DUR.exit, EASE.exit);
  const push = interpolate(frame, [0, durationInFrames], [1, 1.03]);
  const leakLen = Math.min(24, durationInFrames - 4);

  return (
    <AbsoluteFill style={{ backgroundColor: doc.ink }}>
      <AbsoluteFill
        style={{
          justifyContent: "center",
          alignItems: "center",
          scale: String(push),
          translate: `0 ${-40 * out}px`,
          opacity: 1 - out,
        }}
      >
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center" }}>
          {kicker ? (
            <WipeIn at={2} style={{ marginBottom: 34 }}>
              <div style={{ ...labelStyle(24, doc.muted), letterSpacing: "0.34em" }}>{kicker}</div>
            </WipeIn>
          ) : null}
          <LineReveal lines={lines} at={5} align="center" style={titleStyle(size)} />
          <Rule at={11} width={Math.min(560, size * main.length * 0.42)} height={3} color={doc.red} dur={10} style={{ marginTop: 30 }} />
        </div>
      </AbsoluteFill>
      <LightLeak k={frame / leakLen} seed={title} />
    </AbsoluteFill>
  );
};
