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
import { ArchivePhoto } from "../components/archive_photo/ArchivePhoto";
import { clipTiming, NewspaperClip } from "../components/newspaper_clip/NewspaperClip";
import { stepFrames, Timeline } from "../components/timeline/Timeline";
import type { BreedDocVideoProps, DocBeat } from "./schema";
import { BRoll, CompareDiagram, Dust, FilmBurn, QuoteCard } from "../components/inserts/Inserts";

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
    case "archive_photo": return <ArchivePhoto {...v} durationInFrames={d}>{ov}</ArchivePhoto>;
    case "newspaper_clip": return wrap(<NewspaperClip {...v} durationInFrames={d} />);
    case "timeline": return wrap(<Timeline {...v} />);
    case "broll": return <BRoll {...v} durationInFrames={d}>{ov}</BRoll>;
    case "quote_card": return wrap(<QuoteCard {...v} durationInFrames={d} />);
    case "compare_diagram": return wrap(<CompareDiagram {...v} durationInFrames={d} />);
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
    // One sound per move (motion audit): sheets slide (paper_slide), pen strokes draw rings, rules and
    // tally marks (pen_scratch), the highlighter squeaks (marker_squeak), figures lock with a soft thud
    // (type_thud), power mode hits with a bass punch (bass_hit). Frames match each component's choreography.
    // Repeated graphics (breed cards, charts) stay quiet: their sounds sit low under the voice.
    if (v.component === "chapter_card") {
      add("whoosh_soft", 0);
      if (v.style !== "comic") add("pen_scratch", 11, -20); // underline draws 11-21
    }
    if (v.component === "breed_card") {
      add("pen_scratch", 12, -24); // index rule
      (v.rows ?? []).forEach((_, i) => add("type_thud", 19 + i * 5 + 10, -20)); // each figure settles 10 frames into its lock
    }
    if (v.component === "stat_bars") {
      if (v.backdrop) add("paper_slide", 0, -14); // the card slides onto the footage
      v.rows.forEach((_, i) => add("type_thud", 14 + i * 10 + 24 - 8 + 10, -19)); // value settles 10 frames into its lock
      if (v.rows.length > 1) add("marker_squeak", 14 + (v.rows.length - 1) * 10 + 24 + 6, -17); // highlighter on the lead
    }
    if (v.component === "origin_map") {
      const zEnd = 4 + (v.zoomFrames ?? 24);
      add("whoosh_soft", 4, -20); // world -> country
      add("pen_scratch", zEnd - 2, -14); // the ring
      add("pen_scratch", zEnd + 8, -22); // the leader line
    }
    if (v.component === "rank_reveal") {
      const rv = v.revealAtFrame ?? 14;
      if (v.mode === "archive") {
        add("type_thud", 4 + 10, -17); // the rank settles
        add("whoosh_soft", rv, -18); // the footage panel opens
        add("pen_scratch", rv + 8, -22); // index rule
      } else {
        add("bass_hit", rv); // power mode: hard cut and a bass punch on the reveal
      }
    }
    if (v.component === "breed_clip" && v.punchAtFrame !== undefined) add("whoosh_soft", v.punchAtFrame);
    if (v.component === "newspaper_clip") {
      const t = clipTiming(v);
      add("paper_slide", 0, -16); // the clipping lands on the table
      for (let i = 0; i < t.markLines; i++) add("marker_squeak", t.markAt + i * t.perLine, -21); // one stroke per line
    }
    if (v.component === "timeline") {
      stepFrames(v.steps.length).forEach((f, i) => add("type_thud", f + 10, -20)); // each date locks
      add("pen_scratch", 10, -24); // the pen starts the line
      if (v.markLast !== false) add("pen_scratch", stepFrames(v.steps.length)[v.steps.length - 1] + 12, -18); // the red underline
    }
    if (v.component === "size_compare" && v.scaleBy === "weight") v.figures.forEach((_, i) => add("type_thud", 6 + i * 14 + 12, -19));
    if (v.component === "versus_split") {
      if (v.mode === "power") {
        if (v.result) add("bass_hit", v.result.atFrame);
      } else {
        add("paper_slide", 9, -20); // the paper "vs" tag
        if (v.result) add("pen_scratch", v.result.atFrame, -16); // the winner's tally stroke
      }
    }
    if (v.component === "quote_card") add("paper_slide", 0, -18);
    if (v.component === "compare_diagram") {
      add("paper_slide", 0, -18);
      add("pen_scratch", 32, -18); // the arrow
    }
    if (v.component === "archive_photo") for (const a of v.annotations ?? []) add("pen_scratch", a.at, -22); // the ring draws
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
      {/* Film burn across every chapter change (texture; light effects stay at chapter changes only). */}
      {(() => {
        let at = 0;
        return props.beats.map((b) => {
          const from = at;
          at += b.durationInFrames;
          return b.visual.component === "chapter_card" && from > 0 ? (
            <Sequence key={`burn${b.id}`} from={Math.max(0, from - 9)} durationInFrames={20} name="film burn" layout="none">
              <FilmBurn seed={b.id} len={20} />
            </Sequence>
          ) : null;
        });
      })()}
      <Finish />
      <Dust />
      <PopCaption {...props.captions} />
      <SfxTrack props={props} />
      {props.voiceover ? <Audio src={staticFile(props.voiceover)} /> : null}
      {props.fixtureLabel ? <TestFixtureLabel /> : null}
    </AbsoluteFill>
  );
};

export const calculateBreedDocMetadata: CalculateMetadataFunction<BreedDocVideoProps> = ({ props }) => ({
  durationInFrames: Math.max(1, props.beats.reduce((n, b) => n + b.durationInFrames, 0)),
});
