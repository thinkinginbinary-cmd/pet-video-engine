import React from "react";
import { AbsoluteFill, Sequence, useVideoConfig } from "remotion";
import { z } from "zod";
import { ChapterCard } from "../components/chapter_card/ChapterCard";
import { chapterCardSchema } from "../components/chapter_card/schema";
import { PopCaption } from "../components/pop_caption/PopCaption";
import { popCaptionSchema } from "../components/pop_caption/schema";

export const themeTestSchema = z.object({
  chapterCard: chapterCardSchema,
  captions: popCaptionSchema,
});

/** Required on every test render so fixture content is never mistaken for real output. */
export const TestFixtureLabel: React.FC = () => (
  <div
    style={{
      position: "absolute",
      top: 28,
      left: 28,
      padding: "8px 18px",
      borderRadius: 10,
      backgroundColor: "rgba(229,38,43,0.9)",
      color: "white",
      fontFamily: "sans-serif",
      fontWeight: 700,
      fontSize: 30,
    }}
  >
    Test fixture
  </div>
);

/** 10-second test: plain dark background, chapter card, then the caption track. */
export const ThemeTest: React.FC<z.infer<typeof themeTestSchema>> = ({
  chapterCard,
  captions,
}) => {
  const { fps } = useVideoConfig();
  return (
    <AbsoluteFill style={{ backgroundColor: "#1A1A22" }}>
      <PopCaption {...captions} />
      <Sequence name="chapter_card" durationInFrames={1 * fps}>
        <ChapterCard {...chapterCard} />
      </Sequence>
      <TestFixtureLabel />
    </AbsoluteFill>
  );
};
