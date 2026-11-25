import React, { useMemo } from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { doc, labelStyle, textShadow, titleStyle } from "../../theme";
import { DepthIn, drift, EASE, LineReveal, prog, WipeIn } from "../shared/motion";
import { Flag, hasFlag } from "../shared/flags";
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
  if (target) {
    const b = mainBox(target);
    halfMap = (b.x1 - b.x0) / 2;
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
  const lead = prog(frame, zEnd - 2, 12, EASE.reveal);
  // Label beside the country's outline (never on top of it): right if there is room, else left.
  const halfW = halfMap / unit;
  const CARD_W = 620; // room the label needs
  const onRight = pinX + halfW + 60 + CARD_W < width - 40;
  const labelX = onRight ? pinX + halfW + 60 : Math.max(50, pinX - halfW - 60 - CARD_W);
  // The leader line meets the card's near edge.
  const anchorX = onRight ? labelX : labelX + CARD_W;
  const labelY = Math.max(110, pinY - 300);
  const pinK = prog(frame, zEnd - 4, 10, EASE.reveal);

  return (
    <AbsoluteFill style={{ backgroundColor: "#0A0C0F" }}>
      <svg width={width} height={height} viewBox={`${cx - vw / 2} ${cy - vh / 2} ${vw} ${vh}`} style={{ position: "absolute", translate: `${mx}px ${my}px` }}>
        <defs>
          <filter id="lift" x="-20%" y="-20%" width="140%" height="160%">
            <feDropShadow dx={0} dy={10 * unit} stdDeviation={12 * unit} floodColor="#000" floodOpacity={0.7 * lit} />
          </filter>
        </defs>
        {/* Graticule every 15 degrees, very faint. */}
        {Array.from({ length: 25 }).map((_, i) => (
          <line key={`v${i}`} x1={i * 150} y1={0} x2={i * 150} y2={1800} stroke="#15181D" strokeWidth={1 * unit} />
        ))}
        {Array.from({ length: 13 }).map((_, i) => (
          <line key={`h${i}`} x1={0} y1={i * 150} x2={3600} y2={i * 150} stroke="#15181D" strokeWidth={1 * unit} />
        ))}
        {paths.filter((p) => p.iso !== code).map((p) => (
          <path key={p.iso + p.d.length} d={p.d} fill={doc.land} fillOpacity={1 - 0.3 * lit} stroke={doc.landLine} strokeWidth={0.9 * unit} strokeLinejoin="round" />
        ))}
        {/* The country: lifted off the map (extrusion + soft shadow), in the breed's accent. */}
        {paths.filter((p) => p.iso === code).map((p) => (
          <g key={p.iso} filter="url(#lift)" transform={`translate(0 ${-4 * unit * lit})`}>
            <path d={p.d} fill="#050607" transform={`translate(0 ${5 * unit * lit})`} />
            <path d={p.d} fill={accent} fillOpacity={0.2 + 0.7 * lit} stroke={doc.text} strokeOpacity={0.35 + 0.5 * lit} strokeWidth={1.6 * unit} strokeLinejoin="round" />
          </g>
        ))}
      </svg>
      {target ? (
        <>
          {/* Pin and leader line to the label (no pulsing ring). */}
          <svg width={width} height={height} style={{ position: "absolute", translate: `${mx}px ${my}px`, overflow: "visible" }}>
            <line
              x1={pinX}
              y1={pinY}
              x2={pinX + (anchorX + lx - mx - pinX) * lead}
              y2={pinY + (labelY + 70 + ly - my - pinY) * lead}
              stroke={doc.text}
              strokeOpacity={0.7}
              strokeWidth={1.5}
            />
            <circle cx={pinX} cy={pinY} r={30 - 16 * pinK} fill="none" stroke={doc.text} strokeWidth={1.5} opacity={pinK * (1 - pinK) * 2.4} />
            <circle cx={pinX} cy={pinY} r={6 + 3 * pinK} fill={doc.text} stroke={doc.ink} strokeWidth={4} opacity={pinK} />
          </svg>
          <div style={{ position: "absolute", left: labelX + lx, top: labelY + ly }}>
            <DepthIn at={zEnd + 2} from={onRight ? "right" : "left"} style={{ minWidth: CARD_W, boxSizing: "border-box", padding: "30px 44px 34px", backgroundColor: "rgba(12,13,16,0.9)", borderTop: `2px solid ${accent}` }}>
              <div style={{ display: "flex", alignItems: "center", gap: 22 }}>
                {hasFlag(code) ? (
                  <WipeIn at={zEnd + 6}>
                    <div style={{ lineHeight: 0, outline: "1px solid rgba(255,255,255,0.18)" }}>
                      <Flag code={code} height={44} />
                    </div>
                  </WipeIn>
                ) : null}
                <LineReveal lines={[countryName]} at={zEnd + 7} style={{ ...titleStyle(104), textShadow }} />
              </div>
              {breedName ? (
                <WipeIn at={zEnd + 13} style={{ marginTop: 16 }}>
                  <div style={labelStyle(24, accent)}>{breedName}</div>
                </WipeIn>
              ) : null}
            </DepthIn>
          </div>
        </>
      ) : null}
    </AbsoluteFill>
  );
};
