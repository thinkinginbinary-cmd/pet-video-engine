/**
 * archive_photo — an archive still (painting, engraving, old photograph, museum object) as a 2.5D camera move.
 *
 * Purpose: the archive layer (BUILD_GUIDE section 14). The still is split into depth layers before render
 * (tools/depth: Depth Anything V2 Small): the far plate (with the near subject painted out) and the near
 * subject on transparency. The camera pushes slowly toward the subject; the near layer travels and grows
 * more than the far one, so the still reads as a dolly move with parallax. Field Archive grade on top
 * (the frame-wide grain and vignette come from Finish).
 *
 * Two framings, chosen by prepare from the image's own size so nothing is blown up past ~1.5x:
 *  - "full": the still fills the frame (large scans).
 *  - "print": a small original is shown as a print lying on the table, over a blurred, darkened copy of
 *    itself, with a paper border and a real shadow; the camera moves over the print.
 * No credit line on screen: on-screen words must come from the script, so credits go in the description.
 */
import React from "react";
import { Video } from "@remotion/media";
import { AbsoluteFill, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { z } from "zod";
import { smoothNoise } from "../../../talking-dog/components/shared/camera";
import { GRADE_FILTER } from "../../theme";
import { GradeLayers } from "../shared/media";
import { Annotations, annotationSchema, CameraStill, cameraSchema, livingSchema, rackSchema } from "./Shot";

const imgSchema = z.object({ src: z.string().min(1), width: z.number().int().positive(), height: z.number().int().positive() });

export const archivePhotoSchema = z.object({
  image: imgSchema,
  /** Depth layers from tools/depth (same size as image). Absent: a flat push (the still has no depth to use). */
  layers: z.object({ far: z.string().min(1), near: z.string().min(1) }).optional(),
  /** Where the camera pushes to, as fractions of the image. */
  focus: z.tuple([z.number().min(0).max(1), z.number().min(0).max(1)]),
  /** Zoom at the start and end of the beat (default 1.0 -> 1.12). */
  push: z.tuple([z.number().positive(), z.number().positive()]).optional(),
  framing: z.enum(["full", "print"]).optional(),
  /** Black-and-white originals stay monochrome under the warm grade. */
  mono: z.boolean().optional(),
  /** Which archive item this is (projects/<p>/archive.picks.json), for the report. Not shown. */
  archiveId: z.string().optional(),
  /**
   * This beat's move already rendered to a clip (tools/render/chunked.py, ArchivePhotoClip): played instead of
   * computing the layers, grade, blur and shadows in the browser every frame. Same pixels, far less memory.
   */
  prerendered: z.string().optional(),
  /** Shot framing (archive camera, Shot.tsx): the view at the start and end of the beat. Replaces focus/push. */
  camera: cameraSchema.optional(),
  /** Focus pull between two regions. */
  rack: rackSchema.optional(),
  /** Hand-drawn rings or arrows with labels (script words) drawing onto regions. */
  annotations: z.array(annotationSchema).optional(),
  /** Animated parts (fire flicker, smoke). */
  living: livingSchema.optional(),
});
export type ArchivePhotoProps = z.infer<typeof archivePhotoSchema>;

/** The moving still inside a w x h box. */
const Moving: React.FC<ArchivePhotoProps & { w: number; h: number; dur: number }> = ({ image, layers, focus, push, w, h, dur, mono }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const k = interpolate(frame, [0, dur], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  // Ease in and out of the move like a dolly (no snap at the cut).
  const e = k < 0.5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2;
  const m = 0.35 * k + 0.65 * e;
  const [z0, z1] = push ?? [1.0, 1.12];
  const base = Math.max(w / image.width, h / image.height);
  const grade = [GRADE_FILTER, mono ? "grayscale(1)" : ""].filter(Boolean).join(" ");
  const t = frame / fps;
  const jx = 2.5 * smoothNoise(image.src, 1, t * 0.6);
  const jy = 2.5 * smoothNoise(image.src, 2, t * 0.6);
  // Each layer: scale and how far it travels toward the focus. Near moves more (parallax).
  const place = (zoom: number, travel: number): React.CSSProperties => {
    const s = base * zoom;
    const dw = image.width * s;
    const dh = image.height * s;
    // Start centred on the image, end with the focus near the frame's centre (third), clamped to the edges.
    const cx0 = 0.5 * w - 0.5 * dw;
    const cy0 = 0.5 * h - 0.5 * dh;
    const cx1 = 0.5 * w - focus[0] * dw;
    const cy1 = 0.46 * h - focus[1] * dh;
    let left = cx0 + (cx1 - cx0) * m * travel;
    let top = cy0 + (cy1 - cy0) * m * travel;
    left = Math.min(0, Math.max(w - dw, left));
    top = Math.min(0, Math.max(h - dh, top));
    return { position: "absolute", left: left + jx, top: top + jy, width: dw, height: dh, objectFit: "fill", filter: grade };
  };
  const zFar = z0 + (z1 - z0) * m;
  if (!layers) {
    return (
      <AbsoluteFill style={{ overflow: "hidden" }}>
        <Img src={staticFile(image.src)} style={place(zFar * 1.02, 1)} />
      </AbsoluteFill>
    );
  }
  const zNear = z0 + (z1 - z0) * m * 1.9 + 0.03;
  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <Img src={staticFile(layers.far)} style={place(zFar * 1.02, 0.8)} />
      <Img src={staticFile(layers.near)} style={place(zNear, 1.25)} />
    </AbsoluteFill>
  );
};

/** One archive move on its own (no finish layer): what chunked.py pre-renders for each archive beat. */
export const archivePhotoClipSchema = z.object({ visual: archivePhotoSchema, durationInFrames: z.number().int().positive() });
export const ArchivePhotoClip: React.FC<z.infer<typeof archivePhotoClipSchema>> = ({ visual, durationInFrames }) => (
  // eslint-disable-next-line @typescript-eslint/no-use-before-define
  <ArchivePhoto {...visual} prerendered={undefined} durationInFrames={durationInFrames} />
);

export const ArchivePhoto: React.FC<ArchivePhotoProps & { durationInFrames: number; children?: React.ReactNode }> = (p) => {
  const { width, height } = useVideoConfig();
  const frame = useCurrentFrame();
  const dur = p.durationInFrames;
  if (p.prerendered) {
    return (
      <AbsoluteFill style={{ backgroundColor: "#000" }}>
        <Video src={staticFile(p.prerendered)} muted style={{ width: width, height: height }} />
        {p.children}
      </AbsoluteFill>
    );
  }
  if (p.camera) {
    const print = (p.framing ?? "full") === "print";
    const grade = [GRADE_FILTER, p.mono ? "grayscale(1)" : ""].filter(Boolean).join(" ");
    const k = interpolate(frame, [0, dur], [0, 1], { extrapolateRight: "clamp" });
    return (
      <AbsoluteFill style={{ backgroundColor: "#0F0D0A" }}>
        {print ? (
          <Img
            src={staticFile(p.image.src)}
            style={{ position: "absolute", inset: -60, width: width + 120, height: height + 120, objectFit: "cover", filter: `${grade} blur(26px) brightness(0.34) saturate(0.7)`, scale: `${1.08 + 0.04 * k}` }}
          />
        ) : null}
        <CameraStill image={p.image} layers={p.layers} camera={p.camera} rack={p.rack} living={p.living} mono={p.mono} print={print} w={width} h={height} dur={dur}>
          {(place) => (
            <>
              <GradeLayers />
              {p.annotations?.length ? <Annotations items={p.annotations} place={place} w={width} h={height} /> : null}
            </>
          )}
        </CameraStill>
        {p.children}
      </AbsoluteFill>
    );
  }
  if ((p.framing ?? "full") === "full") {
    return (
      <AbsoluteFill style={{ backgroundColor: "#000" }}>
        <Moving {...p} w={width} h={height} dur={dur} />
        <GradeLayers />
        {p.children}
      </AbsoluteFill>
    );
  }
  // Print: the original at most ~1.5x, inside a paper border, lying on the table over a blurred copy.
  const maxW = width * 0.74;
  const maxH = height * 0.78;
  const s = Math.min(maxW / p.image.width, maxH / p.image.height, 1.6);
  const pw = Math.round(p.image.width * s);
  const ph = Math.round(p.image.height * s);
  const border = 26;
  const k = interpolate(frame, [0, dur], [0, 1], { extrapolateRight: "clamp" });
  const cam = 1.0 + 0.06 * k;
  const tilt = -0.8 + 0.5 * k;
  const grade = [GRADE_FILTER, p.mono ? "grayscale(1)" : ""].filter(Boolean).join(" ");
  return (
    <AbsoluteFill style={{ backgroundColor: "#0F0D0A", overflow: "hidden" }}>
      <Img
        src={staticFile(p.image.src)}
        style={{ position: "absolute", inset: -60, width: width + 120, height: height + 120, objectFit: "cover", filter: `${grade} blur(26px) brightness(0.34) saturate(0.7)`, scale: `${1.08 + 0.04 * k}` }}
      />
      <AbsoluteFill style={{ scale: `${cam}`, transformOrigin: `${30 + 40 * p.focus[0]}% ${30 + 40 * p.focus[1]}%` }}>
        <div
          style={{
            position: "absolute",
            left: (width - pw) / 2 - border,
            top: (height - ph) / 2 - border,
            width: pw + 2 * border,
            height: ph + 2 * border,
            backgroundColor: "#E6DDCA",
            rotate: `${tilt}deg`,
            boxShadow: "0 1px 1px rgba(0,0,0,0.6), 6px 18px 26px rgba(0,0,0,0.55), 14px 46px 90px rgba(0,0,0,0.6)",
          }}
        >
          <div style={{ position: "absolute", left: border, top: border, width: pw, height: ph, overflow: "hidden" }}>
            <Moving {...p} push={[1.0, 1.06]} w={pw} h={ph} dur={dur} />
            <GradeLayers />
          </div>
        </div>
      </AbsoluteFill>
      {p.children}
    </AbsoluteFill>
  );
};
