/**
 * Breed media: a checked clip or photo of one breed, filling a box ("cover"),
 * keeping the dog's head in view, with a slow push and handheld drift so it is
 * never static, and the pack's one colour grade so every source looks like the
 * same film. Filled in before rendering by tools/render/prepare.py; only shots
 * that passed the breed check for that breed are ever used.
 *
 * No media: a dark graded plate with the breed's name set huge and faint (never a
 * different breed). Photos get a clean camera move on the whole flat photo (PhotoMove).
 */
import { Video } from "@remotion/media";
import React, { createContext, useContext } from "react";
import { AbsoluteFill, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { z } from "zod";
import { smoothNoise } from "../../../talking-dog/components/shared/camera";
import { shotSchema, stillSchema, trackRow } from "../../../talking-dog/components/shared/shot";
import { doc, GRADE_FILTER, labelStyle, textShadow, titleStyle } from "../../theme";
import { WipeIn } from "./motion";

export const breedMediaSchema = z.discriminatedUnion("kind", [
  z.object({ kind: z.literal("video"), shot: shotSchema }),
  z.object({
    kind: z.literal("photo"),
    still: stillSchema,
    /** Head point as fractions of the photo. */
    head: z.tuple([z.number().min(0).max(1), z.number().min(0).max(1)]),
  }),
]);
export type BreedMedia = z.infer<typeof breedMediaSchema>;

/** A breed as components show it: its name (from the script), accent colour, and optional media. */
export const breedRefSchema = z.object({
  name: z.string().min(1),
  accent: z.string(),
  media: breedMediaSchema.optional(),
});
export type BreedRef = z.infer<typeof breedRefSchema>;

const focusOf = (m: BreedMedia): [number, number] => {
  if (m.kind === "photo") return m.head;
  const r = trackRow(m.shot.track, 0);
  return r ? [r[0], r[1]] : [0.5, 0.4];
};

/**
 * The Field Archive film stock over graded footage: warm highlights, neutral-warm shadows (no
 * teal), and blacks lifted to warm black so footage sits with the paper and ink graphics.
 */
export const GradeLayers: React.FC = () => (
  <>
    <AbsoluteFill style={{ backgroundColor: "#3A2A1A", mixBlendMode: "soft-light", opacity: 0.32, pointerEvents: "none" }} />
    <AbsoluteFill
      style={{
        background: "linear-gradient(180deg, rgba(240,205,150,0.08) 0%, rgba(240,205,150,0.03) 60%, rgba(0,0,0,0) 100%)",
        mixBlendMode: "overlay",
        pointerEvents: "none",
      }}
    />
    <AbsoluteFill style={{ backgroundColor: "#17130F", mixBlendMode: "lighten", pointerEvents: "none" }} />
  </>
);

/**
 * The fallback when a breed has no checked clip or photo (never a different breed): a dark,
 * warm plate with the breed's name set huge in faint serif italic, drifting slowly.
 */
export const NamePlate: React.FC<{ name?: string; accent: string; w: number; h: number }> = ({ name, w, h }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const x = interpolate(frame, [0, 6 * fps], [0, -50]);
  const size = Math.min(h * 0.42, (w * 0.84) / Math.max(4, (name ?? "").length * 0.5));
  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: doc.bg }}>
      <AbsoluteFill style={{ background: `radial-gradient(ellipse 80% 70% at 40% 35%, rgba(255,236,205,0.07) 0%, rgba(0,0,0,0) 65%), linear-gradient(180deg, #1A1612 0%, ${doc.ink} 100%)` }} />
      {name ? (
        <div
          style={{
            position: "absolute",
            left: w * 0.08 + x,
            top: h * 0.36,
            translate: "0 -50%",
            ...titleStyle(size, "rgba(237,230,216,0.07)"),
            fontStyle: "italic",
            whiteSpace: "nowrap",
          }}
        >
          {name}
        </div>
      ) : null}
    </AbsoluteFill>
  );
};

/*
 * Footage quality (CLAUDE.md, "Sharp footage for hero moments"). Hero moments (hook, breed cards,
 * rank reveals, #1, versus winner) show only sharp clips at 1080p or better for the box they fill;
 * a softer clip may only be a quick cut or sit behind blur. The score comes from
 * tools/clipfinder/quality.py (kept in step with HERO_MIN_SHARPNESS in tools/render/prepare.py).
 */
export const HERO_MIN_SHARPNESS = 300;
/** A clip may be blown up this much and still count as 1080p for its box (covers the slow push). */
const MAX_UPSCALE = 1.25;
/** Held longer than this, a soft clip is no longer a quick cut. */
const QUICK_CUT_FRAMES = 45;

/** True inside the video's hook (BreedDocVideo): every clip there is held to the hero standard. */
export const HookContext = createContext(false);

/** Whether a clip is sharp enough, and big enough, to be shown as is in a w x h box. */
export const heroReady = (media: BreedMedia | undefined, w: number, h: number): boolean => {
  if (!media || media.kind !== "video") return true;
  const q = media.shot.quality;
  if (!q) return true; // shots from before scoring; prepare.py scores everything it places
  return q.sharpness >= HERO_MIN_SHARPNESS && Math.max(w / q.width, h / q.height) <= MAX_UPSCALE;
};

export const CoverMedia: React.FC<{
  media?: BreedMedia;
  w: number;
  h: number;
  accent: string;
  /** Breed name for the no-media plate. */
  name?: string;
  /** Push-in over the beat (default 1.0 -> 1.08). */
  push?: [number, number];
  durationInFrames?: number;
  /** Extra filter after the grade (blur, dimming, greyscale). */
  filter?: string;
  seed?: string;
  /** Where the head should sit in the box, as fractions (default centre, upper part). */
  aim?: [number, number];
  /** Playback speed; 0.5 = slow motion (chapter cards). */
  rate?: number;
  /** A hero slot: a soft clip here is shown behind blur. */
  hero?: boolean;
}> = ({ media, w, h, accent, name, push, durationInFrames, filter, seed, aim, rate, hero }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const hook = useContext(HookContext);
  // A soft clip is fine as a quick cut or already blurred; in a hero slot, the hook, or a long hold it
  // goes behind blur, darkened, so the type carries the moment.
  const held = (durationInFrames ?? 0) > QUICK_CUT_FRAMES;
  const soft = !heroReady(media, w, h) && (hero || hook || held) && !(filter ?? "").includes("blur(");
  if (soft) filter = [filter, "blur(18px) brightness(0.55) saturate(0.85)"].filter(Boolean).join(" ");
  if (!media) return <NamePlate name={name} accent={accent} w={w} h={h} />;
  if (media.kind === "photo") {
    return <PhotoMove still={media.still} head={media.head} w={w} h={h} durationInFrames={durationInFrames ?? 4 * fps} filter={filter} push={push} />;
  }
  const sw = media.shot.width;
  const sh = media.shot.height;
  const [fx, fy] = focusOf(media);
  const [ax, ay] = aim ?? [0.5, 0.42];
  const [p0, p1] = push ?? [1.0, 1.08];
  const z = interpolate(frame, [0, durationInFrames ?? 4 * fps], [p0, p1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const s = Math.max(w / sw, h / sh) * z;
  const dw = sw * s;
  const dh = sh * s;
  // Keep the head near the aim point, without showing an edge.
  const left = Math.min(0, Math.max(w - dw, w * ax - fx * dw));
  const top = Math.min(0, Math.max(h - dh, h * ay - fy * dh));
  const t = frame / fps;
  const key = seed ?? media.shot.src;
  const jx = 4 * smoothNoise(key, 1, t);
  const jy = 4 * smoothNoise(key, 2, t);
  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: "#000" }}>
      <Video
        src={staticFile(media.shot.src)}
        trimBefore={Math.round(media.shot.startSec * fps)}
        playbackRate={rate ?? 1}
        muted
        style={{
          position: "absolute",
          left: left + jx - 6,
          top: top + jy - 6,
          width: dw + 12,
          height: dh + 12,
          objectFit: "fill",
          filter: [GRADE_FILTER, filter].filter(Boolean).join(" "),
        }}
      />
      <GradeLayers />
    </AbsoluteFill>
  );
};

/**
 * A photo with a clean camera move: the whole flat photo, sharp, pushing in slowly while it pans toward the
 * dog's head, eased in and out like a dolly. One image, one layer: no depth cut-outs, no blurred copy behind
 * (owner, 2 Dec: the old 2.5D cut-out left a smeared halo around the dog). Grade on the photo; grain and
 * vignette come from the frame-wide finish.
 */
export const PhotoMove: React.FC<{
  still: z.infer<typeof stillSchema>;
  head: [number, number];
  w: number;
  h: number;
  durationInFrames: number;
  filter?: string;
  /** Zoom at the start and end of the beat (default 1.02 -> 1.12). */
  push?: [number, number];
}> = ({ still, head, w, h, durationInFrames, filter, push }) => {
  const frame = useCurrentFrame();
  const k = interpolate(frame, [0, durationInFrames], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const e = k < 0.5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2;
  const m = 0.35 * k + 0.65 * e; // gentle start, no snap at the cut
  const [z0, z1] = push ?? [1.02, 1.12];
  const s = Math.max(w / still.width, h / still.height) * (z0 + (z1 - z0) * m);
  const dw = still.width * s;
  const dh = still.height * s;
  // From the photo's centre toward the head (head ends a little above centre), never showing an edge.
  const pan = 0.25 + 0.75 * m;
  const fx = 0.5 + (head[0] - 0.5) * pan;
  const fy = 0.5 + (head[1] - 0.5) * pan;
  const left = Math.min(0, Math.max(w - dw, w * 0.5 - fx * dw));
  const top = Math.min(0, Math.max(h - dh, h * 0.46 - fy * dh));
  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: "#000" }}>
      <Img
        src={staticFile(still.src)}
        style={{ position: "absolute", left, top, width: dw, height: dh, objectFit: "fill", filter: [GRADE_FILTER, filter].filter(Boolean).join(" ") }}
      />
      <GradeLayers />
    </AbsoluteFill>
  );
};

/** A soft bottom and top scrim so type reads over footage (neutral, not a colour wash). */
export const DocGrade: React.FC<{ top?: number; bottom?: number }> = ({ top = 0.45, bottom = 0.6 }) => (
  <AbsoluteFill
    style={{
      pointerEvents: "none",
      background: `linear-gradient(180deg, rgba(0,0,0,${top}) 0%, rgba(0,0,0,0) 26%, rgba(0,0,0,0) 58%, rgba(0,0,0,${bottom}) 100%)`,
    }}
  />
);

/** Lower-left tag naming the breed on screen: accent rule, then the name wipes on. */
export const BreedTag: React.FC<{ name: string; accent: string; side?: "left" | "right" }> = ({ name, accent, side }) => (
  <div
    style={{
      position: "absolute",
      bottom: 92,
      [side === "right" ? "right" : "left"]: 96,
      display: "flex",
      alignItems: "center",
      gap: 18,
    }}
  >
    <WipeIn at={2}>
      <div style={{ width: 6, height: 44, backgroundColor: accent }} />
    </WipeIn>
    <WipeIn at={5}>
      <div style={{ ...labelStyle(30, doc.text), letterSpacing: "0.22em", textShadow }}>{name}</div>
    </WipeIn>
  </div>
);

/**
 * A soft dark pool behind type placed over footage, so names and numbers read on any shot. Neutral
 * warm black, feathered to nothing at its edge (closest-side ellipse): a shadow, never a glow or a box.
 */
export const Scrim: React.FC<{
  children: React.ReactNode;
  /** How far the pool reaches past the type, in px (x, y). */
  spread?: [number, number];
  strength?: number;
  style?: React.CSSProperties;
}> = ({ children, spread = [120, 80], strength = 0.62, style }) => (
  <div style={{ position: "relative", isolation: "isolate", ...style }}>
    <div
      style={{
        position: "absolute",
        left: -spread[0],
        right: -spread[0],
        top: -spread[1],
        bottom: -spread[1],
        zIndex: -1,
        pointerEvents: "none",
        background: `radial-gradient(closest-side, rgba(12,10,8,${strength}) 0%, rgba(12,10,8,${strength * 0.72}) 50%, rgba(12,10,8,0) 100%)`,
      }}
    />
    {children}
  </div>
);
