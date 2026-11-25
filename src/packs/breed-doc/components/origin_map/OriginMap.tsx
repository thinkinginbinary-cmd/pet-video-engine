import React, { useMemo } from "react";
import { AbsoluteFill, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { doc, labelStyle, titleStyle } from "../../theme";
import { drift, EASE, InkPath, LineReveal, prog, WipeIn } from "../shared/motion";
import type { OriginMapProps } from "./schema";
import { type Country, WORLD } from "./world";

// Equirectangular world: 3600 x 1800 map units (10 units per degree).
const X = (lon: number) => (lon + 180) * 10;
const Y = (lat: number) => (90 - lat) * 10;

const ringPath = (ring: [number, number][]) =>
  ring.map(([lon, lat], i) => `${i ? "L" : "M"}${X(lon).toFixed(0)},${Y(lat).toFixed(0)}`).join("") + "Z";

/** Bounding box of a country's largest ring (so France zooms to France, not to its overseas regions). */
const mainBox = (c: Country) => {
  let best = c.r[0];
  let bestA = -1;
  for (const r of c.r) {
    const xs = r.map((p) => p[0]);
    const ys = r.map((p) => p[1]);
    const a = (Math.max(...xs) - Math.min(...xs)) * (Math.max(...ys) - Math.min(...ys));
    if (a > bestA) {
      bestA = a;
      best = r;
    }
  }
  const xs = best.map((p) => X(p[0]));
  const ys = best.map((p) => Y(p[1]));
  return { x0: Math.min(...xs), x1: Math.max(...xs), y0: Math.min(...ys), y1: Math.max(...ys) };
};

export const OriginMap: React.FC<OriginMapProps> = ({ countryCode, countryName, breedName, accent, zoomFrames }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const code = countryCode.toUpperCase();
  const paths = useMemo(() => WORLD.map((c) => ({ iso: c.iso, d: c.r.map(ringPath).join("") })), []);
  const target = WORLD.find((c) => c.iso === code);
  const aspect = width / height;

  // Camera: whole world (cropped to the inhabited latitudes) -> the country, padded.
  const world = { cx: 1800, cy: 780, w: 3600 };
  let goal = world;
  let halfMap = 0; // half the country's width, in map units
  let halfMapY = 0;
  if (target) {
    const b = mainBox(target);
    halfMap = (b.x1 - b.x0) / 2;
    halfMapY = (b.y1 - b.y0) / 2;
    const w = Math.max((b.x1 - b.x0) * 3.2, ((b.y1 - b.y0) * 2.6) * aspect, 260);
    goal = { cx: (b.x0 + b.x1) / 2, cy: (b.y0 + b.y1) / 2, w };
  }
  const zf = zoomFrames ?? 24;
  const t = interpolate(frame, [4, 4 + zf], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: EASE.camera,
  });
  // Zoom in log space so it feels like a steady camera move.
  const vw = Math.exp(interpolate(t, [0, 1], [Math.log(world.w), Math.log(goal.w)]));
  const cx = interpolate(t, [0, 1], [world.cx, goal.cx]);
  const cy = interpolate(t, [0, 1], [world.cy, goal.cy]);
  const vh = vw / aspect;
  const unit = vw / width; // map units per screen px
  const zEnd = 4 + zf;
  const lit = prog(frame, 4 + zf * 0.55, zf * 0.5, EASE.reveal);
  const pinX = (goal.cx - (cx - vw / 2)) / unit;
  const pinY = (goal.cy - (cy - vh / 2)) / unit;
  // Map (far) drifts less than the label (near): layered parallax.
  const [mx, my] = drift(code, frame, fps, 0.35);
  const [lx, ly] = drift(code, frame, fps, 1);
  // Label beside the country's outline (never on top of it): right if there is room, else left.
  const halfW = halfMap / unit;
  const CARD_W = 560; // room the label needs
  const onRight = pinX + halfW + 110 + CARD_W < width - 40;
  const labelX = onRight ? pinX + halfW + 110 : Math.max(50, pinX - halfW - 110 - CARD_W);
  // The leader line meets the card's near edge.
  const anchorX = onRight ? labelX : labelX + CARD_W;
  const labelY = Math.max(120, pinY - 330);
  const halfH = halfMapY / unit;
  // A loose hand-drawn ring around the country (slightly more than one turn, uneven radius).
  const ring = (() => {
    const rx = halfW + 46;
    const ry = halfH + 40;
    const pts: string[] = [];
    let len = 0;
    let px = 0;
    let py = 0;
    for (let i = 0; i <= 64; i++) {
      const a = -2.2 + (i / 64) * Math.PI * 2 * 1.07;
      const wob = 1 + 0.035 * Math.sin(a * 3 + 1.3) + 0.02 * Math.sin(a * 5);
      const x = pinX + rx * wob * Math.cos(a);
      const y = pinY + ry * wob * Math.sin(a);
      if (i) len += Math.hypot(x - px, y - py);
      pts.push(`${i ? "L" : "M"}${x.toFixed(1)},${y.toFixed(1)}`);
      px = x;
      py = y;
    }
    return { d: pts.join(""), len: len + 4 };
  })();
  const anchorY = labelY + 60;
  // Leader line from the ring's edge to the label (its true length, so it draws at the intended speed).
  const leadX0 = onRight ? pinX + halfW + 46 : pinX - halfW - 46;
  const leadX1 = anchorX + lx - mx + (onRight ? -14 : 14);
  const leadY1 = anchorY + ly - my;

  return (
    <AbsoluteFill style={{ backgroundColor: doc.sea }}>
      <svg width={width} height={height} viewBox={`${cx - vw / 2} ${cy - vh / 2} ${vw} ${vh}`} style={{ position: "absolute", translate: `${mx}px ${my}px` }}>
        <defs>
          <pattern id="hatch" patternUnits="userSpaceOnUse" width={7 * unit} height={7 * unit} patternTransform="rotate(40)">
            <rect width={7 * unit} height={7 * unit} fill={doc.land} />
            <line x1={0} y1={0} x2={0} y2={7 * unit} stroke={doc.red} strokeWidth={2.6 * unit} />
          </pattern>
          <filter id="lift" x="-20%" y="-20%" width="140%" height="160%">
            <feDropShadow dx={0} dy={5 * unit} stdDeviation={7 * unit} floodColor="#3B2A18" floodOpacity={0.45 * lit} />
          </filter>
        </defs>
        {/* Graticule every 15 degrees, printed faintly. */}
        {Array.from({ length: 25 }).map((_, i) => (
          <line key={`v${i}`} x1={i * 150} y1={0} x2={i * 150} y2={1800} stroke={doc.paperInk} strokeOpacity={0.09} strokeWidth={1 * unit} />
        ))}
        {Array.from({ length: 13 }).map((_, i) => (
          <line key={`h${i}`} x1={0} y1={i * 150} x2={3600} y2={i * 150} stroke={doc.paperInk} strokeOpacity={0.09} strokeWidth={1 * unit} />
        ))}
        {paths.filter((p) => p.iso !== code).map((p) => (
          <path key={p.iso + p.d.length} d={p.d} fill={doc.land} stroke={doc.landLine} strokeWidth={0.9 * unit} strokeLinejoin="round" />
        ))}
        {/* The country: hatched in archive red, its border inked, lifted a little off the page. */}
        {paths.filter((p) => p.iso === code).map((p) => (
          <g key={p.iso} filter="url(#lift)">
            <path d={p.d} fill={doc.land} />
            <path d={p.d} fill="url(#hatch)" fillOpacity={lit} />
            <path d={p.d} fill="none" stroke={doc.red} strokeOpacity={0.3 + 0.7 * lit} strokeWidth={2.2 * unit} strokeLinejoin="round" />
          </g>
        ))}
      </svg>
      {/* Printed on paper: texture multiplied over the whole map, warm worn edges. */}
      <Img src={staticFile("overlays/paper/paper_0.png")} style={{ position: "absolute", inset: 0, width: "100%", height: "100%", mixBlendMode: "multiply" }} />
      <AbsoluteFill style={{ mixBlendMode: "multiply", background: "radial-gradient(ellipse 75% 70% at 50% 48%, rgba(255,255,255,0) 50%, rgba(110,82,52,0.32) 100%)" }} />
      {target ? (
        <>
          <svg width={width} height={height} style={{ position: "absolute", translate: `${mx}px ${my}px`, overflow: "visible" }}>
            {/* A pen accelerates then slows, so the ring uses the in-out camera ease, not the UI reveal ease. */}
            <InkPath d={ring.d} at={zEnd - 2} dur={16} length={ring.len} width={4} opacity={0.9} ease={EASE.camera} />
            <InkPath
              d={`M${leadX0},${pinY} L${leadX1},${leadY1}`}
              at={zEnd + 8}
              dur={10}
              length={Math.hypot(leadX1 - leadX0, leadY1 - pinY) + 2}
              color={doc.paperInk}
              width={1.5}
              opacity={0.75}
            />
          </svg>
          <div style={{ position: "absolute", left: labelX + lx, top: labelY + ly, width: CARD_W, display: "flex", flexDirection: "column", alignItems: onRight ? "flex-start" : "flex-end" }}>
            <LineReveal lines={[countryName]} at={zEnd + 9} align={onRight ? "left" : "right"} style={{ ...titleStyle(112, doc.paperInk), fontStyle: "italic" }} />
            {breedName ? (
              <WipeIn at={zEnd + 15} style={{ marginTop: 18 }}>
                <div style={labelStyle(22, doc.red)}>{breedName}</div>
              </WipeIn>
            ) : null}
          </div>
        </>
      ) : null}
    </AbsoluteFill>
  );
};
