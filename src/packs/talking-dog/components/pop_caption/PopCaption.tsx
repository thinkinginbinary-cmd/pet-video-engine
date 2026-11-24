import React, { useMemo } from "react";
import {
  AbsoluteFill,
  Sequence,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { captionStyle, fonts, motion, palette, speakerColor } from "../../theme";
import { buildCaptionGroups, type CaptionGroup } from "./groups";
import type { CaptionWord, PopCaptionProps } from "./schema";

const wordColor = (speaker: string, emphasis: CaptionWord["emphasis"]) => {
  if (emphasis === "big") return palette.bigEmphasisGreen;
  if (emphasis === "emphasis") return palette.emphasisYellow;
  return speakerColor(speaker);
};

/** One word. Hidden (but holding its space) until spoken, then pops 80 -> 105 -> 100%. */
const PopWord: React.FC<{
  word: CaptionWord;
  localStart: number;
  speaker: string;
}> = ({ word, localStart, speaker }) => {
  const frame = useCurrentFrame();
  const visible = frame >= localStart;
  const big = word.emphasis === "big";

  return (
    <span
      style={{
        display: "inline-block",
        visibility: visible ? "visible" : "hidden",
        color: wordColor(speaker, word.emphasis),
        fontSize: captionStyle.fontSizePx * (big ? captionStyle.bigEmphasisSizeMultiplier : 1),
        WebkitTextStroke: `${captionStyle.outlinePx * 2}px ${palette.outline}`,
        paintOrder: "stroke fill",
        filter: captionStyle.dropShadow,
        margin: "0 0.16em",
        scale: interpolate(
          frame,
          [localStart, localStart + 1, localStart + 2],
          [...motion.popScaleKeyframes],
          { extrapolateLeft: "clamp", extrapolateRight: "clamp" },
        ),
      }}
    >
      {word.text}
    </span>
  );
};

const Group: React.FC<{ group: CaptionGroup }> = ({ group }) => {
  const { width, height } = useVideoConfig();
  return (
    <div
      style={{
        position: "absolute",
        left: group.anchor.x * width,
        top: group.anchor.y * height,
        translate: "-50% -50%",
        rotate: `${group.tiltDeg}deg`,
        maxWidth: group.maxWidth ? group.maxWidth * width : captionStyle.maxWidthPx,
        width: "max-content",
        textAlign: "center",
        fontFamily: fonts.caption.family,
        fontWeight: fonts.caption.weight,
        lineHeight: 1.1,
      }}
    >
      {group.words.map((w, i) => (
        <PopWord
          key={i}
          word={w}
          speaker={group.speaker}
          localStart={w.startFrame - group.startFrame}
        />
      ))}
    </div>
  );
};

export const PopCaption: React.FC<PopCaptionProps> = ({ lines, maxWordsPerGroup }) => {
  const { fps } = useVideoConfig();
  const groups = useMemo(
    () => buildCaptionGroups(lines, fps, maxWordsPerGroup ?? 3),
    [lines, fps, maxWordsPerGroup],
  );

  return (
    <AbsoluteFill>
      {groups.map((g, i) => (
        <Sequence
          key={i}
          name={`caption: ${g.words.map((w) => w.text).join(" ")}`}
          from={g.startFrame}
          durationInFrames={g.endFrame - g.startFrame}
          layout="none"
        >
          <Group group={g} />
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};
