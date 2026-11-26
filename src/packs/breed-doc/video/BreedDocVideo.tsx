/**
 * Renders a breed documentary from its props: beats in order, the narration
 * caption track, and sound cues (each beat's own plus automatic ones: whoosh on
 * chapter cards, rank reveals and punch-ins, a bass hit when a rank is revealed,
 * a ding when a versus round is won, pop ticks on emphasised captions).
 * Props only: no file or network reads.
 */
import { Audio } from "@remotion/media";
import React, { useMemo } from "react";
import { AbsoluteFill, type CalculateMetadataFunction, Sequence, staticFile, useVideoConfig } from "remotion";
import { BigType } from "../../talking-dog/components/big_type/BigType";
import { ChapterCard } from "../../talking-dog/components/chapter_card/ChapterCard";
import { FreezeFrame } from "../../talking-dog/components/freeze_frame/FreezeFrame";
import { buildCaptionGroups } from "../../talking-dog/components/pop_caption/groups";
import { PopCaption } from "../../talking-dog/components/pop_caption/PopCaption";
import { PovCutaway } from "../../talking-dog/components/pov_cutaway/PovCutaway";
import { RedCircle } from "../../talking-dog/components/red_circle/RedCircle";
import { TestFixtureLabel } from "../../talking-dog/test/ThemeTest";
import { SFX_LEVELS_DB } from "../../talking-dog/video/DogVideo";
import { BreedCard } from "../components/breed_card/BreedCard";
import { BreedClip, PhotoMotion } from "../components/breed_clip/BreedClip";
import { HookContext } from "../components/shared/media";
import { DocChapter } from "../components/chapter/DocChapter";
import { ChecklistCard } from "../components/checklist_card/ChecklistCard";
import { FinalBoard } from "../components/final_board/FinalBoard";
import { OriginMap } from "../components/origin_map/OriginMap";
import { RankReveal } from "../components/rank_reveal/RankReveal";
import { SizeCompare } from "../components/size_compare/SizeCompare";
import { StatBars } from "../components/stat_bars/StatBars";
import { Finish } from "../components/shared/finish";
import { TierBoard } from "../components/tier_board/TierBoard";
import { TypePlate } from "../components/type_plate/TypePlate";
import { doc } from "../theme";
import { VersusSplit } from "../components/versus_split/VersusSplit";
import type { BreedDocVideoProps, DocBeat } from "./schema";

const SFX_SECONDS = 2.5;

const Overlays: React.FC<{ beat: DocBeat }> = ({ beat }) => (
  <>{(beat.overlays ?? []).map((o, i) => (o.component === "red_circle" ? <RedCircle key={i} {...o} /> : null))}</>
);

export const BeatView: React.FC<{ beat: DocBeat }> = ({ beat }) => {
  const v = beat.visual;
  const d = beat.durationInFrames;
  const ov = <Overlays beat={beat} />;
  const wrap = (el: React.ReactNode) => <AbsoluteFill>{el}{ov}</AbsoluteFill>;
  switch (v.component) {
    case "breed_clip": return <BreedClip {...v}>{ov}</BreedClip>;
    case "photo_motion": return <PhotoMotion {...v} durationInFrames={d}>{ov}</PhotoMotion>;
    case "breed_card": return wrap(<BreedCard {...v} durationInFrames={d} />);
    case "stat_bars": return wrap(<StatBars {...v} durationInFrames={d} />);
    case "versus_split": return wrap(<VersusSplit {...v} durationInFrames={d} />);
    case "rank_reveal": return wrap(<RankReveal {...v} durationInFrames={d} />);
    case "tier_board": return wrap(<TierBoard {...v} />);
    case "origin_map": return wrap(<OriginMap {...v} />);
    case "size_compare": return wrap(<SizeCompare {...v} />);
    case "checklist_card": return wrap(<ChecklistCard {...v} />);
    case "final_board": return wrap(<FinalBoard {...v} durationInFrames={d} />);
    case "chapter_card":
      return wrap(v.style === "comic" ? <ChapterCard {...v} /> : <DocChapter title={v.title} accent={v.accent ?? doc.gold} media={v.media} />);
    case "type_plate": return wrap(<TypePlate {...v} durationInFrames={d} />);
    case "big_type": return wrap(<BigType {...v} />);
    case "freeze_frame": return <FreezeFrame {...v}>{ov}</FreezeFrame>;
    case "pov_cutaway": return wrap(<PovCutaway {...v} durationInFrames={d} />);
  }
};

const HOOK_SECONDS = 5;

type Cue = { name: string; frame: number; db: number };

export const collectDocCues = (props: BreedDocVideoProps, fps: number): Cue[] => {
  const level = (n: string) => SFX_LEVELS_DB[n as keyof typeof SFX_LEVELS_DB] ?? SFX_LEVELS_DB.default;
  const cues: Cue[] = [];
  let start = 0;
  for (const b of props.beats) {
    const v = b.visual;
    const add = (name: string, at: number, db?: number) => cues.push({ name, frame: start + at, db: db ?? level(name) });
    if (v.component === "chapter_card") add("whoosh_soft", 0);
    if (v.component === "rank_reveal") {
      // Power mode (the default) is a hard cut: no whoosh, just the bass hit on the reveal.
      if (v.mode === "archive") add("whoosh_soft", 0);
      add("bass_drop", v.revealAtFrame ?? 14);
    }
    if (v.component === "breed_clip" && v.punchAtFrame !== undefined) add("whoosh_soft", v.punchAtFrame);
    if (v.component === "versus_split" && v.result) {
      if (v.mode === "power") add("bass_drop", v.result.atFrame);
      else add("ding", v.result.atFrame, -12);
    }
    for (const s of b.sfx ?? []) add(s.name, s.atFrame, s.volumeDb);
    start += b.durationInFrames;
  }
  const mode = props.popSfx ?? "emphasis";
  for (const g of buildCaptionGroups(props.captions.lines, fps, props.captions.maxWordsPerGroup ?? 3)) {
    const emph = g.words.some((w) => (w.emphasis ?? "none") !== "none");
    if (mode === "all" || (mode === "emphasis" && emph) || (mode === "hook_only" && g.startFrame < 4 * fps)) {
      cues.push({ name: "pop_tick", frame: g.startFrame, db: level("pop_tick") });
    }
  }
  return cues.filter((c) => props.sfxFiles[c.name]).sort((a, b) => a.frame - b.frame);
};

const SfxTrack: React.FC<{ props: BreedDocVideoProps }> = ({ props }) => {
  const { fps } = useVideoConfig();
  const cues = useMemo(() => collectDocCues(props, fps), [props, fps]);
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

export const BreedDocVideo: React.FC<BreedDocVideoProps> = (props) => {
  const { fps } = useVideoConfig();
  let start = 0;
  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      {props.beats.map((b) => {
        const from = start;
        start += b.durationInFrames;
        return (
          <Sequence key={b.id} from={from} durationInFrames={b.durationInFrames} name={`${b.id}: ${b.visual.component}`} premountFor={fps}>
            {/* The hook (first 5 s) is a hero moment: every clip in it must be sharp (CLAUDE.md). */}
            <HookContext.Provider value={from < HOOK_SECONDS * fps}>
              <BeatView beat={b} />
            </HookContext.Provider>
          </Sequence>
        );
      })}
      <Finish />
      <PopCaption {...props.captions} />
      <SfxTrack props={props} />
      {props.fixtureLabel ? <TestFixtureLabel /> : null}
    </AbsoluteFill>
  );
};

export const calculateBreedDocMetadata: CalculateMetadataFunction<BreedDocVideoProps> = ({ props }) => ({
  durationInFrames: Math.max(1, props.beats.reduce((n, b) => n + b.durationInFrames, 0)),
});
