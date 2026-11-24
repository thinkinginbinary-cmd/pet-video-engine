/**
 * Renders a talking-dog video from its props: beats one after another, the pop
 * caption track on top, and every sound cue (the beats' own plus automatic ones:
 * whoosh on hooks, punch-ins and chapter cards, bass drop on freezes, pop ticks
 * on captions). Props only: no file or network reads.
 */
import { Audio } from "@remotion/media";
import React, { useMemo } from "react";
import { AbsoluteFill, type CalculateMetadataFunction, Sequence, staticFile, useVideoConfig } from "remotion";
import { BigType } from "../components/big_type/BigType";
import { CartoonDog } from "../components/cartoon_dog/CartoonDog";
import { ChapterCard } from "../components/chapter_card/ChapterCard";
import { ComicPanel } from "../components/comic_panel/ComicPanel";
import { DogClip } from "../components/dog_clip/DogClip";
import { EmotionAccent } from "../components/emotion_accent/EmotionAccent";
import { EndScreen } from "../components/end_screen/EndScreen";
import { FreezeFrame } from "../components/freeze_frame/FreezeFrame";
import { HookTitle } from "../components/hook_title/HookTitle";
import { IconScene } from "../components/icon_scene/IconScene";
import { buildCaptionGroups } from "../components/pop_caption/groups";
import { PopCaption } from "../components/pop_caption/PopCaption";
import { PovCutaway } from "../components/pov_cutaway/PovCutaway";
import { RedCircle } from "../components/red_circle/RedCircle";
import { ThoughtBubble } from "../components/thought_bubble/ThoughtBubble";
import { VillainLook } from "../components/villain_look/VillainLook";
import { TestFixtureLabel } from "../test/ThemeTest";
import type { Beat, DogVideoProps } from "./schema";

/** Mix levels from the style guide (BUILD_GUIDE section 5). */
export const SFX_LEVELS_DB = { pop_tick: -20, whoosh_soft: -14, bass_drop: -10, default: -12 } as const;
const SFX_SECONDS = 2.5;

const Overlays: React.FC<{ beat: Beat }> = ({ beat }) => (
  <>
    {(beat.overlays ?? []).map((o, i) => {
      switch (o.component) {
        case "thought_bubble":
          return <ThoughtBubble key={i} {...o} durationInFrames={beat.durationInFrames} />;
        case "emotion_accent":
          return <EmotionAccent key={i} {...o} durationInFrames={beat.durationInFrames} />;
        case "villain_look":
          return <VillainLook key={i} {...o} />;
        case "red_circle":
          return <RedCircle key={i} {...o} />;
      }
    })}
  </>
);

/** One beat. Visuals that know where the dog's head is get the overlays inside them (tracking pin). */
const BeatView: React.FC<{ beat: Beat }> = ({ beat }) => {
  const v = beat.visual;
  const ov = <Overlays beat={beat} />;
  switch (v.component) {
    case "dog_clip":
      return <DogClip {...v}>{ov}</DogClip>;
    case "freeze_frame":
      return <FreezeFrame {...v}>{ov}</FreezeFrame>;
    case "cartoon_dog":
      return <CartoonDog {...v}>{ov}</CartoonDog>;
    case "icon_scene":
      return <IconScene {...v}>{ov}</IconScene>;
    case "hook_title":
      return <AbsoluteFill><HookTitle {...v} />{ov}</AbsoluteFill>;
    case "pov_cutaway":
      return <AbsoluteFill><PovCutaway {...v} durationInFrames={beat.durationInFrames} />{ov}</AbsoluteFill>;
    case "chapter_card":
      return <AbsoluteFill><ChapterCard {...v} />{ov}</AbsoluteFill>;
    case "comic_panel":
      return <AbsoluteFill><ComicPanel {...v} />{ov}</AbsoluteFill>;
    case "big_type":
      return <AbsoluteFill><BigType {...v} />{ov}</AbsoluteFill>;
    case "end_screen":
      return <AbsoluteFill><EndScreen {...v} durationInFrames={beat.durationInFrames} />{ov}</AbsoluteFill>;
  }
};

type Cue = { name: string; frame: number; db: number };

/** Every sound cue in the video, in absolute frames. Pure: same props, same cues. */
export const collectCues = (props: DogVideoProps, fps: number): Cue[] => {
  const cues: Cue[] = [];
  const level = (n: string) => SFX_LEVELS_DB[n as keyof typeof SFX_LEVELS_DB] ?? SFX_LEVELS_DB.default;
  let start = 0;
  let hookEnd = 0;
  for (const b of props.beats) {
    const v = b.visual;
    if (v.component === "hook_title") {
      cues.push({ name: "whoosh_soft", frame: start, db: level("whoosh_soft") });
      hookEnd = start + b.durationInFrames + 2 * fps;
    }
    if (v.component === "dog_clip" && v.punchAtFrame !== undefined) {
      cues.push({ name: "whoosh_soft", frame: start + v.punchAtFrame, db: level("whoosh_soft") });
    }
    if (v.component === "freeze_frame") cues.push({ name: "bass_drop", frame: start, db: level("bass_drop") });
    if (v.component === "chapter_card") cues.push({ name: "whoosh_soft", frame: start, db: level("whoosh_soft") });
    for (const s of b.sfx ?? []) cues.push({ name: s.name, frame: start + s.atFrame, db: s.volumeDb ?? level(s.name) });
    start += b.durationInFrames;
  }
  const mode = props.popSfx ?? "all";
  for (const g of buildCaptionGroups(props.captions.lines, fps, props.captions.maxWordsPerGroup ?? 3)) {
    const emph = g.words.some((w) => (w.emphasis ?? "none") !== "none");
    if (mode === "all" || (mode === "emphasis" && emph) || (mode === "hook_only" && g.startFrame < hookEnd)) {
      cues.push({ name: "pop_tick", frame: g.startFrame, db: level("pop_tick") });
    }
  }
  return cues.filter((c) => props.sfxFiles[c.name]).sort((a, b) => a.frame - b.frame);
};

const SfxTrack: React.FC<{ props: DogVideoProps }> = ({ props }) => {
  const { fps } = useVideoConfig();
  const cues = useMemo(() => collectCues(props, fps), [props, fps]);
  return (
    <>
      {cues.map((c, i) => (
        <Sequence key={i} from={c.frame} durationInFrames={Math.round(SFX_SECONDS * fps)} name={`sfx: ${c.name}`} layout="none">
          <Audio src={staticFile(props.sfxFiles[c.name])} volume={10 ** (c.db / 20)} />
        </Sequence>
      ))}
    </>
  );
};

export const DogVideo: React.FC<DogVideoProps> = (props) => {
  const { fps } = useVideoConfig();
  let start = 0;
  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      {props.beats.map((b) => {
        const from = start;
        start += b.durationInFrames;
        return (
          <Sequence key={b.id} from={from} durationInFrames={b.durationInFrames} name={`${b.id}: ${b.visual.component}`} premountFor={fps}>
            <BeatView beat={b} />
          </Sequence>
        );
      })}
      <PopCaption {...props.captions} />
      <SfxTrack props={props} />
      {props.fixtureLabel ? <TestFixtureLabel /> : null}
    </AbsoluteFill>
  );
};

export const calculateDogVideoMetadata: CalculateMetadataFunction<DogVideoProps> = ({ props }) => ({
  durationInFrames: Math.max(1, props.beats.reduce((n, b) => n + b.durationInFrames, 0)),
});
