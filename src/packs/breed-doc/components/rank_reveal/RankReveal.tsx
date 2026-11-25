import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { doc, numberStyle, textShadow, titleStyle } from "../../theme";
import { CoverMedia, DocGrade } from "../shared/media";
import { drift, EASE, LineReveal, MoBlur, NumberLock, prog, Rule, splitLines } from "../shared/motion";
import type { RankRevealProps } from "./schema";

const PANEL_X = 0.4; // footage starts at 40% of the width

/**
 * Choreography: on ink, the rank drops into its slot and locks (2); a short accent rule draws
 * under it (12). At revealAtFrame the footage panel opens from the right edge and comes forward
 * (revealAt..+20) while the rank travels left to its place (camera ease, blurred while fast);
 * the breed's name rises under the rank (revealAt+9) and its accent rule extends (revealAt+14).
 */
export const RankReveal: React.FC<RankRevealProps & { durationInFrames: number }> = ({
  display, breed, revealAtFrame, durationInFrames,
}) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const rv = revealAtFrame ?? 14;
  const open = prog(frame, rv, 20, EASE.depth);
  const travel = (f: number) => prog(f, rv, 18, EASE.camera);
  const panelX = width * PANEL_X;
  // The rank's block: centred at first, then at the left of the ink panel.
  const blockX = (f: number) => interpolate(travel(f), [0, 1], [width / 2 - 260, 120]);
  const vx = blockX(frame) - blockX(frame - 1);
  const [tx, ty] = drift(display, frame, fps, 0.7);
  const hash = display.startsWith("#");
  const digits = hash ? display.slice(1) : display;

  return (
    <AbsoluteFill style={{ backgroundColor: doc.bg }}>
      <AbsoluteFill style={{ background: "radial-gradient(ellipse 60% 80% at 20% 30%, rgba(255,248,235,0.06) 0%, rgba(0,0,0,0) 60%)" }} />
      {/* Footage panel: opens from its right edge, slightly scaled back, coming forward as it opens. */}
      <div
        style={{
          position: "absolute",
          left: panelX,
          top: 0,
          width: width - panelX,
          height,
          clipPath: `inset(0 0 0 ${(1 - open) * 100}%)`,
          scale: String(1.04 - 0.04 * open),
          transformOrigin: "100% 50%",
          boxShadow: "-30px 0 60px rgba(0,0,0,0.55)",
        }}
      >
        <CoverMedia
          media={breed.media}
          name={breed.name}
          w={width - panelX}
          h={height}
          accent={breed.accent}
          durationInFrames={durationInFrames}
          push={[1.1, 1.02]}
        />
        <DocGrade top={0.25} bottom={0.4} />
        <AbsoluteFill style={{ background: "linear-gradient(90deg, rgba(13,14,17,0.55) 0%, rgba(13,14,17,0) 22%)" }} />
      </div>
      <MoBlur vx={vx} style={{ position: "absolute", left: 0, top: 150, translate: `${blockX(frame) + tx}px ${ty}px` }}>
        <div style={{ display: "flex", alignItems: "flex-start", gap: 6 }}>
          {hash ? (
            <NumberLock at={2} style={numberStyle(200, breed.accent)}>
              #
            </NumberLock>
          ) : null}
          <NumberLock at={4} style={{ ...numberStyle(560), textShadow, lineHeight: 0.8 }}>
            {digits}
          </NumberLock>
        </div>
        <div style={{ marginTop: 40 }}>
          <Rule at={12} width={110 + 130 * prog(frame, rv + 14, 16, EASE.reveal)} height={6} color={breed.accent} />
        </div>
      </MoBlur>
      <div style={{ position: "absolute", left: 120 + tx * 1.3, top: 760 + ty * 1.3 }}>
        <LineReveal lines={splitLines(breed.name, 11)} at={rv + 9} style={{ ...titleStyle(breed.name.length > 9 ? 112 : 128), textShadow }} />
      </div>
    </AbsoluteFill>
  );
};
