import React, { useMemo } from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { doc, labelStyle, titleStyle } from "../../theme";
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
  const { width, height } = useVideoConfig();
  const code = countryCode.toUpperCase();
  const paths = useMemo(() => WORLD.map((c) => ({ iso: c.iso, d: c.r.map(ringPath).join("") })), []);
  const target = WORLD.find((c) => c.iso === code);
  const aspect = width / height;

  // Camera: whole world (cropped to the inhabited latitudes) -> the country, padded.
  const world = { cx: 1800, cy: 780, w: 3600 };
  let goal = world;
  if (target) {
    const b = mainBox(target);
    const w = Math.max((b.x1 - b.x0) * 3.2, ((b.y1 - b.y0) * 2.6) * aspect, 260);
    goal = { cx: (b.x0 + b.x1) / 2, cy: (b.y0 + b.y1) / 2, w };
  }
  const zf = zoomFrames ?? 24;
  const t = interpolate(frame, [4, 4 + zf], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.65, 0, 0.35, 1),
  });
  // Zoom in log space so it feels like a steady camera move.
  const vw = Math.exp(interpolate(t, [0, 1], [Math.log(world.w), Math.log(goal.w)]));
  const cx = interpolate(t, [0, 1], [world.cx, goal.cx]);
  const cy = interpolate(t, [0, 1], [world.cy, goal.cy]);
  const vh = vw / aspect;
  const unit = vw / width; // map units per screen px
  const lit = interpolate(frame, [4 + zf * 0.7, 4 + zf], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const pinX = (goal.cx - (cx - vw / 2)) / unit;
  const pinY = (goal.cy - (cy - vh / 2)) / unit;
  const pulse = (frame % 30) / 30;

  return (
    <AbsoluteFill style={{ backgroundColor: "#090B10" }}>
      <svg width={width} height={height} viewBox={`${cx - vw / 2} ${cy - vh / 2} ${vw} ${vh}`} style={{ position: "absolute" }}>
        {/* Graticule every 30 degrees. */}
        {Array.from({ length: 13 }).map((_, i) => (
          <line key={`v${i}`} x1={i * 300} y1={0} x2={i * 300} y2={1800} stroke="#1A1E28" strokeWidth={2 * unit} />
        ))}
        {Array.from({ length: 7 }).map((_, i) => (
          <line key={`h${i}`} x1={0} y1={i * 300} x2={3600} y2={i * 300} stroke="#1A1E28" strokeWidth={2 * unit} />
        ))}
        {paths.map((p) => (
          <path
            key={p.iso + p.d.length}
            d={p.d}
            fill={p.iso === code ? accent : "#23262F"}
            fillOpacity={p.iso === code ? 0.25 + 0.75 * lit : 1}
            stroke={p.iso === code ? accent : "#3A3F4D"}
            strokeWidth={(p.iso === code ? 3 : 1.2) * unit}
            strokeLinejoin="round"
          />
        ))}
      </svg>
      {target ? (
        <>
          <div
            style={{
              position: "absolute",
              left: pinX - 60,
              top: pinY - 60,
              width: 120,
              height: 120,
              borderRadius: "50%",
              border: `6px solid ${accent}`,
              opacity: lit * (1 - pulse),
              scale: String(0.4 + pulse),
            }}
          />
          <div style={{ position: "absolute", left: pinX - 14, top: pinY - 14, width: 28, height: 28, borderRadius: "50%", backgroundColor: doc.text, border: `6px solid ${accent}`, opacity: lit }} />
          <div
            style={{
              position: "absolute",
              left: Math.min(width - 760, pinX + 70),
              top: Math.max(80, pinY - 170),
              padding: "22px 34px",
              backgroundColor: "rgba(10,11,15,0.9)",
              borderLeft: `10px solid ${accent}`,
              opacity: lit,
              translate: `${(1 - lit) * 40}px 0`,
              display: "flex",
              flexDirection: "column",
              gap: 10,
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: 20 }}>
              {hasFlag(code) ? <Flag code={code} height={56} /> : null}
              <div style={titleStyle(84)}>{countryName}</div>
            </div>
            {breedName ? <div style={{ ...labelStyle(40, accent), textTransform: "uppercase" }}>{breedName}</div> : null}
          </div>
        </>
      ) : null}
    </AbsoluteFill>
  );
};
