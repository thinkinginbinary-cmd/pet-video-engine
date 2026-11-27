/**
 * The archive camera: one shot over a still, framed by boxes instead of a fixed push.
 *
 * The planner (src/packs/breed-doc/plan/shots.py) gives each shot a `camera` (the part of the image in view at the
 * start and at the end, as fractions of the image, already 16:9 on screen and never magnified past the image's
 * limit), so one still makes several different shots: the wide, then details (eyes, hands, the flowers, the
 * wheel), each a slow move. Optional:
 *  - rack: a focus pull, the sharp area travelling from one region to another while the rest stays soft;
 *  - annotations: a hand-drawn ring (or arrow) drawing onto a region, with a label in the script's own words,
 *    timed to the word that names it;
 *  - living: the fire inside its SAM2 mask flickers, and soft smoke rises from above it.
 * Depth layers (near/far), when present, give parallax: the near layer travels a little further and grows.
 */
import React from "react";
import { AbsoluteFill, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { z } from "zod";
import { smoothNoise } from "../../../talking-dog/components/shared/camera";
import { doc, GRADE_FILTER } from "../../theme";
import { EASE, InkPath, prog } from "../shared/motion";

const box = z.tuple([z.number(), z.number(), z.number(), z.number()]);
export type Box = z.infer<typeof box>;

export const cameraSchema = z.object({ from: box, to: box });
export const rackSchema = z.object({ from: box, to: box });
export const annotationSchema = z.object({
  kind: z.enum(["circle", "arrow", "tag"]),
  /** The region, as fractions of the image. */
  box,
  /** Words from the script (checked by the validator). */
  label: z.string().optional(),
  /** Frame the mark starts drawing. */
  at: z.number().int().nonnegative(),
});
export const livingSchema = z.object({
  /** RGBA mask (same size as the image) of the flames. */
  fireMask: z.string().optional(),
  /** Where smoke rises from, as fractions of the image. */
  smokeFrom: z.tuple([z.number(), z.number()]).optional(),
});
export type Annotation = z.infer<typeof annotationSchema>;

type Img_ = { src: string; width: number; height: number };

const ease = (k: number) => {
  const e = k < 0.5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2;
  return 0.3 * k + 0.7 * e;
};
const lerpBox = (a: Box, b: Box, k: number): Box => [0, 1, 2, 3].map((i) => a[i] + (b[i] - a[i]) * k) as Box;

/** Screen placement of the image for a view box (image fractions) in a w x h frame. */
export const placeFor = (v: Box, image: Img_, w: number) => {
  const vw = (v[2] - v[0]) * image.width;
  const s = w / vw;
  return { s, left: -v[0] * image.width * s, top: -v[1] * image.height * s, dw: image.width * s, dh: image.height * s };
};

/** Where an image-fraction box sits on screen. */
const toScreen = (b: Box, p: ReturnType<typeof placeFor>) => ({
  x0: p.left + b[0] * p.dw,
  y0: p.top + b[1] * p.dh,
  x1: p.left + b[2] * p.dw,
  y1: p.top + b[3] * p.dh,
});

/** A hand-drawn ring around a screen rect: a slightly wobbly ellipse that overshoots its start. */
const ringPath = (x0: number, y0: number, x1: number, y1: number, seed: string) => {
  const cx = (x0 + x1) / 2;
  const cy = (y0 + y1) / 2;
  const rx = Math.max(40, ((x1 - x0) / 2) * 1.16);
  const ry = Math.max(34, ((y1 - y0) / 2) * 1.2);
  const pts: string[] = [];
  const n = 48;
  for (let i = 0; i <= n; i++) {
    const a = -1.9 + (i / n) * (Math.PI * 2 + 0.55);
    const wob = 1 + 0.035 * smoothNoise(seed, 1, i / 6) + 0.05 * (i / n);
    pts.push(`${i === 0 ? "M" : "L"} ${(cx + Math.cos(a) * rx * wob).toFixed(1)} ${(cy + Math.sin(a) * ry * wob).toFixed(1)}`);
  }
  return { d: pts.join(" "), len: Math.PI * (rx + ry) * 1.12, cx, cy, rx, ry };
};

const LABEL_PX = 50;
const labelBox = (a: Annotation, ring: ReturnType<typeof ringPath>, w: number, h: number) => {
  const tw = (a.label ?? "").length * LABEL_PX * 0.47 + 40;
  if (a.kind === "tag") return { right: false, lx: 150, ly: h - 190, tw };
  const right = ring.cx < w * 0.58;
  let lx = right ? ring.cx + ring.rx + 60 : ring.cx - ring.rx - 60;
  lx = right ? Math.min(w - 90 - tw, lx) : Math.max(90 + tw, lx);
  const ly = Math.min(h - 150, Math.max(150, ring.cy - ring.ry * 0.35));
  return { right, lx, ly, tw };
};

export const Annotations: React.FC<{ items: Annotation[]; place: ReturnType<typeof placeFor>; w: number; h: number }> = ({ items, place, w, h }) => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <svg width={w} height={h} style={{ position: "absolute", inset: 0 }}>
        {items.map((a, i) => {
          const r = toScreen(a.box, place);
          const ring = ringPath(r.x0, r.y0, r.x1, r.y1, `ann${i}${a.label ?? ""}`);
          if (a.kind === "tag") return null;
          const { right, lx, ly } = labelBox(a, ring, w, h);
          const ex = ring.cx + (right ? ring.rx : -ring.rx) * 0.94;
          const ey = ring.cy - ring.ry * 0.3;
          const lead = `M ${ex.toFixed(1)} ${ey.toFixed(1)} Q ${((ex + lx) / 2).toFixed(1)} ${(Math.min(ey, ly) - 30).toFixed(1)} ${lx.toFixed(1)} ${ly.toFixed(1)}`;
          if (a.kind === "arrow") {
            const tip = { x: right ? r.x1 + 10 : r.x0 - 10, y: (r.y0 + r.y1) / 2 };
            const d = `M ${lx.toFixed(1)} ${ly.toFixed(1)} Q ${((lx + tip.x) / 2).toFixed(1)} ${(ly - 60).toFixed(1)} ${tip.x.toFixed(1)} ${tip.y.toFixed(1)}`;
            const dir = right ? 1 : -1;
            const head = `M ${(tip.x + dir * 26).toFixed(1)} ${(tip.y - 16).toFixed(1)} L ${tip.x.toFixed(1)} ${tip.y.toFixed(1)} L ${(tip.x + dir * 28).toFixed(1)} ${(tip.y + 12).toFixed(1)}`;
            return (
              <g key={i} style={{ filter: "drop-shadow(0 2px 3px rgba(0,0,0,0.45))" }}>
                <InkPath d={d} at={a.at + 6} dur={14} length={Math.hypot(tip.x - lx, tip.y - ly) * 1.3} width={5} />
                <InkPath d={head} at={a.at + 18} dur={6} length={70} width={5} />
              </g>
            );
          }
          return (
            <g key={i} style={{ filter: "drop-shadow(0 2px 3px rgba(0,0,0,0.45))" }}>
              <InkPath d={ring.d} at={a.at} dur={16} length={ring.len} width={5} />
              {a.label ? <InkPath d={lead} at={a.at + 14} dur={8} length={Math.hypot(lx - ex, ly - ey) * 1.25} width={3} /> : null}
            </g>
          );
        })}
      </svg>
      {items.map((a, i) => {
        if (!a.label) return null;
        const r = toScreen(a.box, place);
        const ring = ringPath(r.x0, r.y0, r.x1, r.y1, `ann${i}${a.label}`);
        const { right, lx, ly } = labelBox(a, ring, w, h);
        const k = prog(frame, a.at + (a.kind === "circle" ? 18 : 2), 12, EASE.reveal);
        return (
          <div
            key={`l${i}`}
            style={{
              position: "absolute",
              top: ly - 36,
              ...(right || a.kind === "tag" ? { left: lx + 6 } : { right: w - lx + 6 }),
              // a small paper tag with ink lettering: reads on light engravings and dark photos alike
              padding: "6px 18px 9px",
              backgroundColor: "#E9E0CC",
              boxShadow: "0 1px 1px rgba(0,0,0,0.35), 2px 6px 14px rgba(0,0,0,0.35)",
              borderLeft: a.kind === "tag" ? `6px solid ${doc.red}` : undefined,
              rotate: "-1deg",
              fontFamily: "Newsreader",
              fontStyle: "italic",
              fontWeight: 500,
              fontSize: LABEL_PX,
              lineHeight: 1.05,
              color: doc.paperInk,
              whiteSpace: "nowrap",
              opacity: k,
              translate: `0 ${(1 - k) * 14}px`,
            }}
          >
            {a.label}
          </div>
        );
      })}
    </AbsoluteFill>
  );
};

/** Soft smoke rising from a point (image fractions), drawn in image space under the camera. */
const Smoke: React.FC<{ from: [number, number]; image: Img_; seed: string }> = ({ from, image, seed }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const puffs = 6;
  const size = image.width * 0.07;
  return (
    <>
      {Array.from({ length: puffs }).map((_, i) => {
        const life = 4.2;
        const ph = ((t + (i * life) / puffs) % life) / life; // 0..1 over its life
        const x = from[0] * image.width + smoothNoise(seed, i + 1, t * 0.5) * size * 0.5 + ph * size * 0.4;
        const y = from[1] * image.height - ph * size * 3.2;
        const r = size * (0.5 + ph * 1.1);
        const op = Math.sin(Math.PI * ph) * 0.2;
        return (
          <div
            key={i}
            style={{
              position: "absolute",
              left: x - r,
              top: y - r,
              width: 2 * r,
              height: 2 * r,
              borderRadius: "50%",
              background: "radial-gradient(circle, rgba(70,64,58,0.9) 0%, rgba(70,64,58,0.35) 45%, rgba(70,64,58,0) 72%)",
              opacity: op,
              mixBlendMode: "multiply",
              filter: `blur(${(size * 0.12).toFixed(1)}px)`,
            }}
          />
        );
      })}
    </>
  );
};

/** One archive shot in a w x h frame (the still, its layers, its living parts), camera-driven. */
export const CameraStill: React.FC<{
  image: Img_;
  layers?: { far: string; near: string };
  camera: { from: Box; to: Box };
  rack?: { from: Box; to: Box };
  living?: z.infer<typeof livingSchema>;
  mono?: boolean;
  /** Print framing: a paper border and shadow around the image (the camera may show the table around it). */
  print?: boolean;
  w: number;
  h: number;
  dur: number;
  children?: (place: ReturnType<typeof placeFor>) => React.ReactNode;
}> = ({ image, layers, camera, rack, living, mono, print, w, h, dur, children }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const k = ease(interpolate(frame, [0, dur], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }));
  const v = lerpBox(camera.from, camera.to, k);
  const p = placeFor(v, image, w);
  const t = frame / fps;
  const jx = 2.2 * smoothNoise(image.src, 1, t * 0.6);
  const jy = 2.2 * smoothNoise(image.src, 2, t * 0.6);
  const grade = [GRADE_FILTER, mono ? "grayscale(1)" : ""].filter(Boolean).join(" ");
  const at = (q: ReturnType<typeof placeFor>, extra?: React.CSSProperties): React.CSSProperties => ({
    position: "absolute", left: q.left + jx, top: q.top + jy, width: q.dw, height: q.dh, objectFit: "fill", ...extra,
  });
  // near layer: travels a bit further along the move and sits slightly closer
  let pn = p;
  if (layers) {
    const vn = lerpBox(camera.from, camera.to, Math.min(1, k * 1.12));
    const cx = (vn[0] + vn[2]) / 2;
    const cy = (vn[1] + vn[3]) / 2;
    const z = 1 + 0.03 * k;
    pn = placeFor([cx - (vn[2] - vn[0]) / 2 / z, cy - (vn[3] - vn[1]) / 2 / z, cx + (vn[2] - vn[0]) / 2 / z, cy + (vn[3] - vn[1]) / 2 / z], image, w);
  }
  const base = layers ? layers.far : image.src;
  // focus pull: sharp inside a soft-edged ellipse that travels between two regions
  let rackMask: string | undefined;
  if (rack) {
    const rb = lerpBox(rack.from, rack.to, ease(interpolate(frame, [dur * 0.25, dur * 0.7], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })));
    const r = toScreen(rb, p);
    const rx = Math.max(160, (r.x1 - r.x0) * 0.75);
    const ry = Math.max(140, (r.y1 - r.y0) * 0.8);
    rackMask = `radial-gradient(ellipse ${rx.toFixed(0)}px ${ry.toFixed(0)}px at ${((r.x0 + r.x1) / 2).toFixed(0)}px ${((r.y0 + r.y1) / 2).toFixed(0)}px, #000 55%, transparent 100%)`;
  }
  const flick = 1 + 0.16 * smoothNoise(image.src + "fire", 4, t * 6) + 0.08 * smoothNoise(image.src + "fire", 5, t * 13);
  const border = print ? Math.max(image.width, image.height) * 0.028 : 0;
  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      {print ? (
        <div
          style={{
            position: "absolute",
            left: p.left + jx - border * p.s,
            top: p.top + jy - border * p.s,
            width: p.dw + 2 * border * p.s,
            height: p.dh + 2 * border * p.s,
            backgroundColor: "#E6DDCA",
            boxShadow: "0 1px 1px rgba(0,0,0,0.6), 6px 18px 26px rgba(0,0,0,0.55), 14px 46px 90px rgba(0,0,0,0.6)",
          }}
        />
      ) : null}
      <Img src={staticFile(base)} style={at(p, { filter: [grade, rack ? "blur(7px)" : ""].filter(Boolean).join(" ") })} />
      {rack ? <Img src={staticFile(base)} style={at(p, { filter: grade, WebkitMaskImage: rackMask, maskImage: rackMask })} /> : null}
      {living?.fireMask ? (
        <Img
          src={staticFile(base)}
          style={at(p, {
            filter: `${grade} brightness(${flick.toFixed(3)}) contrast(1.05)`,
            WebkitMaskImage: `url(${staticFile(living.fireMask)})`,
            maskImage: `url(${staticFile(living.fireMask)})`,
            WebkitMaskSize: "100% 100%",
            maskSize: "100% 100%",
            translate: `0 ${(-1.5 * Math.abs(smoothNoise(image.src, 6, t * 5))).toFixed(2)}px`,
          })}
        />
      ) : null}
      {living?.smokeFrom ? (
        <div style={{ position: "absolute", left: p.left + jx, top: p.top + jy, width: image.width, height: image.height, transform: `scale(${p.s})`, transformOrigin: "0 0" }}>
          <Smoke from={living.smokeFrom} image={image} seed={image.src} />
        </div>
      ) : null}
      {layers ? <Img src={staticFile(layers.near)} style={at(pn, { filter: grade })} /> : null}
      {children ? children(p) : null}
    </AbsoluteFill>
  );
};
