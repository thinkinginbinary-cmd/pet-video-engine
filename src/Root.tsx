import { Composition, Folder, Still } from "remotion";
import { Thumbnail, thumbnailSchema, THUMB_W, THUMB_H } from "./packs/breed-doc/components/thumbnail/Thumbnail";
import { ChapterCard } from "./packs/talking-dog/components/chapter_card/ChapterCard";
import { chapterCardSchema } from "./packs/talking-dog/components/chapter_card/schema";
import { PopCaption } from "./packs/talking-dog/components/pop_caption/PopCaption";
import { popCaptionSchema } from "./packs/talking-dog/components/pop_caption/schema";
import { fixtureCaptions, fixtureChapterCard } from "./packs/talking-dog/test/fixture";
import { ThemeTest, themeTestSchema } from "./packs/talking-dog/test/ThemeTest";
import { BreedDocVideo, calculateBreedDocMetadata } from "./packs/breed-doc/video/BreedDocVideo";
import { type BreedDocVideoProps, breedDocVideoSchema } from "./packs/breed-doc/video/schema";
import { STYLE_FRAMES, StyleFrame } from "./packs/breed-doc/test/StyleFrames";
import { ArchivePhotoClip, archivePhotoClipSchema } from "./packs/breed-doc/components/archive_photo/ArchivePhoto";
import { DogVideo, calculateDogVideoMetadata } from "./packs/talking-dog/video/DogVideo";
import { type DogVideoProps, dogVideoSchema } from "./packs/talking-dog/video/schema";

// Placeholder until real props are passed with --props (tools/render/prepare.py writes them).
const placeholderVideo: DogVideoProps = {
  fixtureLabel: true,
  beats: [
    {
      id: "b1",
      durationInFrames: 60,
      visual: {
        component: "big_type",
        words: [
          { text: "EXCUSE", startMs: 0, emphasis: "big" },
          { text: "ME?!", startMs: 400, emphasis: "big" },
        ],
      },
    },
  ],
  captions: { lines: [] },
  sfxFiles: {},
};

// Placeholder until real props are passed with --props (tools/render/prepare.py writes them).
const placeholderBreedDoc: BreedDocVideoProps = {
  fixtureLabel: true,
  beats: [
    {
      id: "b1",
      durationInFrames: 45,
      visual: { component: "origin_map", countryCode: "DE", countryName: "Germany", accent: "#C98A3E" },
    },
  ],
  captions: { lines: [] },
  sfxFiles: {},
};

export const RemotionRoot: React.FC = () => {
  return (
    <>
    <Folder name="breed-doc">
      <Composition
        id="BreedDocVideo"
        component={BreedDocVideo}
        schema={breedDocVideoSchema}
        defaultProps={placeholderBreedDoc}
        calculateMetadata={calculateBreedDocMetadata}
        durationInFrames={45}
        fps={30}
        width={1920}
        height={1080}
      />
      {/* One archive move rendered on its own (tools/render/chunked.py pre-renders every archive beat with it). */}
      <Composition
        id="ArchivePhotoClip"
        component={ArchivePhotoClip}
        schema={archivePhotoClipSchema}
        defaultProps={{ visual: { image: { src: "media/placeholder.jpg", width: 16, height: 9 }, focus: [0.5, 0.5] as [number, number] }, durationInFrames: 30 }}
        calculateMetadata={({ props }) => ({ durationInFrames: props.durationInFrames })}
        durationInFrames={30}
        fps={30}
        width={1920}
        height={1080}
      />
      {/* YouTube thumbnail still (tools/render/thumbnails.py picks the image and the script's words). */}
      <Still
        id="Thumbnail"
        component={Thumbnail}
        schema={thumbnailSchema}
        defaultProps={{
          layout: "archive" as const,
          image: { src: "media/placeholder.jpg", width: 16, height: 9 },
          focus: [0.5, 0.5] as [number, number],
          title: ["Test fixture"],
          fixtureLabel: true,
        }}
        width={THUMB_W}
        height={THUMB_H}
      />
      <Folder name="style-frames">
        {STYLE_FRAMES.map((f, i) => (
          <Composition
            key={f.id}
            id={f.id}
            component={StyleFrame}
            durationInFrames={f.durationInFrames}
            fps={30}
            width={1920}
            height={1080}
            defaultProps={{ index: i }}
          />
        ))}
      </Folder>
    </Folder>
    <Folder name="talking-dog">
      <Composition
        id="DogVideo"
        component={DogVideo}
        schema={dogVideoSchema}
        defaultProps={placeholderVideo}
        calculateMetadata={calculateDogVideoMetadata}
        durationInFrames={60}
        fps={30}
        width={1920}
        height={1080}
      />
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
    </>
  );
};
