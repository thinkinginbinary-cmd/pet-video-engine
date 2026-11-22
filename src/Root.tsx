import { Composition, Folder } from "remotion";
import { ChapterCard } from "./packs/talking-dog/components/chapter_card/ChapterCard";
import { chapterCardSchema } from "./packs/talking-dog/components/chapter_card/schema";
import { PopCaption } from "./packs/talking-dog/components/pop_caption/PopCaption";
import { popCaptionSchema } from "./packs/talking-dog/components/pop_caption/schema";
import { fixtureCaptions, fixtureChapterCard } from "./packs/talking-dog/test/fixture";
import { ThemeTest, themeTestSchema } from "./packs/talking-dog/test/ThemeTest";

export const RemotionRoot: React.FC = () => {
  return (
    <Folder name="talking-dog">
      <Composition
        id="TalkingDogThemeTest"
        component={ThemeTest}
        schema={themeTestSchema}
        defaultProps={{ chapterCard: fixtureChapterCard, captions: fixtureCaptions }}
        durationInFrames={300}
        fps={30}
        width={1920}
        height={1080}
      />
      <Composition
        id="PopCaption"
        component={PopCaption}
        schema={popCaptionSchema}
        defaultProps={fixtureCaptions}
        durationInFrames={300}
        fps={30}
        width={1920}
        height={1080}
      />
      <Composition
        id="ChapterCard"
        component={ChapterCard}
        schema={chapterCardSchema}
        defaultProps={fixtureChapterCard}
        durationInFrames={30}
        fps={30}
        width={1920}
        height={1080}
      />
    </Folder>
  );
};
