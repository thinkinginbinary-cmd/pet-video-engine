import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { doc, numberStyle, titleStyle } from "../../theme";
import { Paper } from "../shared/finish";
import { CoverMedia, DocGrade } from "../shared/media";
import { drift, EASE, LineReveal, MoBlur, NumberLock, prog, Rule, splitLines } from "../shared/motion";
import { PowerRank } from "./PowerRank";
import type { RankRevealProps } from "./schema";

const PANEL_X = 0.4; // footage starts at 40% of the width

/**
 * Field Archive rank reveal: a catalogue page. On paper, the rank's figure is printed huge in light
 * serif with its "#" in mono red, like an index entry. At revealAtFrame the footage panel opens from
 * the right edge and lies over the paper (its shadow falls on the page) while the figure travels left
 * to its place (camera ease, blurred only while fast); the breed's name rises under it and the index
 * rule (red tick + hairline) draws.
 */
export const RankReveal: React.FC<RankRevealProps & { durationInFrames: number }> = (props) =>
  props.mode === "archive" ? <ArchiveRank {...props} /> : <PowerRank {...props} />;

const ArchiveRank: React.FC<RankRevealProps & { durationInFrames: number }> = ({
  display, breed, revealAtFrame, durationInFrames,
}) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const rv = revealAtFrame ?? 14;
  const open = prog(frame, rv, 20, EASE.depth);
  const travel = (f: number) => prog(f, rv, 18, EASE.camera);
  const panelX = width * PANEL_X;
  const blockX = (f: number) => interpolate(travel(f), [0, 1], [width / 2 - 230, 120]);
  const vx = blockX(frame) - blockX(frame - 1);
  const [tx, ty] = drift(display, frame, fps, 0.6);
  const hash = display.startsWith("#");
  const digits = hash ? display.slice(1) : display;

  return (
    <AbsoluteFill style={{ backgroundColor: doc.ink }}>
      <Paper edge={0.28} />
      <div
        style={{
          position: "absolute",
          left: panelX,
          top: 0,
          width: width - panelX,
          height,
          clipPath: `inset(0 0 0 ${(1 - open) * 100}%)`,
          scale: String(1.03 - 0.03 * open),
          transformOrigin: "100% 50%",
        }}
      >
        <CoverMedia media={breed.media} name={breed.name} w={width - panelX} h={height} accent={breed.accent} durationInFrames={durationInFrames} push={[1.1, 1.03]} hero />
        <DocGrade top={0.2} bottom={0.3} />
      </div>
      {/* The footage edge's shadow on the paper. */}
      <div
        style={{
          position: "absolute",
          left: panelX + (width - panelX) * (1 - open) - 60,
          top: 0,
          width: 60,
          height,
          background: "linear-gradient(90deg, rgba(60,40,20,0) 0%, rgba(60,40,20,0.22) 100%)",
          mixBlendMode: "multiply",
          opacity: open > 0 ? 1 : 0,
        }}
      />
      <MoBlur vx={vx} style={{ position: "absolute", left: 0, top: 40, translate: `${blockX(frame) + tx}px ${ty}px` }}>
        <div style={{ display: "flex", alignItems: "flex-start", gap: 4 }}>
          {hash ? (
            <div style={{ marginTop: 150 }}>
              <NumberLock at={2} style={{ ...numberStyle(150, doc.red), fontWeight: 400 }}>
                #
              </NumberLock>
            </div>
          ) : null}
          <NumberLock at={4} style={{ ...numberStyle(600, doc.paperInk), fontWeight: 250, lineHeight: 1.05 }}>
            {digits}
          </NumberLock>
        </div>
      </MoBlur>
      <div style={{ position: "absolute", left: 128 + tx * 1.2, top: 742 + ty * 1.2, opacity: open > 0 ? 1 : 0 }}>
        <div style={{ display: "flex", alignItems: "center", marginBottom: 30 }}>
          <Rule at={rv + 8} width={48} height={4} color={doc.red} />
          <Rule at={rv + 10} width={460} height={1} color={doc.paperLine} />
        </div>
        <LineReveal lines={splitLines(breed.name, 12)} at={rv + 9} style={titleStyle(breed.name.length > 9 ? 118 : 132, doc.paperInk)} />
      </div>
    </AbsoluteFill>
  );
};
