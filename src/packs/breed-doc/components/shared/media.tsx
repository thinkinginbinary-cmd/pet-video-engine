/**
 * Breed media: a checked clip or photo of one breed, filling a box ("cover"),
 * keeping the dog's head in view, with a slow push and handheld drift so it is
 * never static. Filled in before rendering by tools/render/prepare.py; only
 * shots that passed the breed check for that breed are ever used.
 * No media = an accent-coloured panel (never a different breed).
 */
import { Video } from "@remotion/media";
import React from "react";
import { AbsoluteFill, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { z } from "zod";
import { smoothNoise } from "../../../talking-dog/components/shared/camera";
import { shotSchema, stillSchema, trackRow } from "../../../talking-dog/components/shared/shot";
import { doc } from "../../theme";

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

export const CoverMedia: React.FC<{
  media?: BreedMedia;
  w: number;
  h: number;
  accent: string;
  /** Push-in over the beat (default 1.0 -> 1.08). */
  push?: [number, number];
  durationInFrames?: number;
  filter?: string;
  seed?: string;
}> = ({ media, w, h, accent, push, durationInFrames, filter, seed }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (!media) {
    return (
      <AbsoluteFill
        style={{
          background: `linear-gradient(135deg, ${accent}55, ${doc.panel} 60%), repeating-linear-gradient(45deg, ${accent}22 0 18px, transparent 18px 36px)`,
        }}
      />
    );
  }
  const sw = media.kind === "video" ? media.shot.width : media.still.width;
  const sh = media.kind === "video" ? media.shot.height : media.still.height;
  const [fx, fy] = focusOf(media);
  const [p0, p1] = push ?? [1.0, 1.08];
  const z = interpolate(frame, [0, durationInFrames ?? 4 * fps], [p0, p1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const s = Math.max(w / sw, h / sh) * z;
  const dw = sw * s;
  const dh = sh * s;
  // Keep the head near the box's centre (upper third for the y), without showing an edge.
  const left = Math.min(0, Math.max(w - dw, w / 2 - fx * dw));
  const top = Math.min(0, Math.max(h - dh, h * 0.42 - fy * dh));
  const t = frame / fps;
  const key = seed ?? (media.kind === "video" ? media.shot.src : media.still.src);
  const jx = 4 * smoothNoise(key, 1, t);
  const jy = 4 * smoothNoise(key, 2, t);
  const style: React.CSSProperties = {
    position: "absolute",
    left: left + jx - 6,
    top: top + jy - 6,
    width: dw + 12,
    height: dh + 12,
    objectFit: "fill",
    filter,
  };
  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: "#000" }}>
      {media.kind === "video" ? (
        <Video src={staticFile(media.shot.src)} trimBefore={Math.round(media.shot.startSec * fps)} muted style={style} />
      ) : (
        <Img src={staticFile(media.still.src)} style={style} />
      )}
    </AbsoluteFill>
  );
};

/** The pack's documentary grade, laid over footage: a little contrast and a soft vignette. */
export const DocGrade: React.FC = () => (
  <AbsoluteFill
    style={{
      background: "radial-gradient(ellipse 75% 75% at 50% 45%, rgba(0,0,0,0) 55%, rgba(0,0,0,0.55) 100%)",
      pointerEvents: "none",
    }}
  />
);

/** Small corner tag naming the breed on screen, in its accent colour. */
export const BreedTag: React.FC<{ name: string; accent: string; side?: "left" | "right" }> = ({ name, accent, side }) => {
  const frame = useCurrentFrame();
  return (
    <div
      style={{
        position: "absolute",
        top: 54,
        [side === "right" ? "right" : "left"]: 60,
        display: "flex",
        alignItems: "center",
        gap: 14,
        padding: "10px 22px 10px 16px",
        backgroundColor: "rgba(10,11,15,0.78)",
        borderLeft: `8px solid ${accent}`,
        fontFamily: "Poppins",
        fontWeight: 900,
        fontSize: 40,
        color: doc.text,
        textTransform: "uppercase",
        translate: `${interpolate(frame, [0, 6], [side === "right" ? 40 : -40, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })}px 0`,
        opacity: interpolate(frame, [0, 4], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
      }}
    >
      {name}
    </div>
  );
};
