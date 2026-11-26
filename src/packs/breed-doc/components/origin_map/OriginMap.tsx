import React, { useMemo } from "react";
import { AbsoluteFill, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { doc, labelStyle, titleStyle } from "../../theme";
import { Grain } from "../shared/finish";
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

/** Where a country's name is printed: the area centroid of its largest ring, and that ring's size (map units). */
const labelPoint = (c: Country) => {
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
  let A = 0;
  let cx = 0;
  let cy = 0;
  for (let i = 0; i < best.length; i++) {
    const x0 = X(best[i][0]);
    const y0 = Y(best[i][1]);
    const x1 = X(best[(i + 1) % best.length][0]);
    const y1 = Y(best[(i + 1) % best.length][1]);
    const f = x0 * y1 - x1 * y0;
    A += f;
    cx += (x0 + x1) * f;
    cy += (y0 + y1) * f;
  }
  const xs = best.map((p) => X(p[0]));
  const ys = best.map((p) => Y(p[1]));
  const w = Math.max(...xs) - Math.min(...xs);
  const h = Math.max(...ys) - Math.min(...ys);
  if (Math.abs(A) < 1e-6) return { x: (Math.min(...xs) + Math.max(...xs)) / 2, y: (Math.min(...ys) + Math.max(...ys)) / 2, w, h };
  return { x: cx / (3 * A), y: cy / (3 * A), w, h };
};

/** Map place names follow Natural Earth's spelling; a few abbreviated forms are written out as atlases do. */
const PRINT_NAME: Record<string, string> = { "Bosnia and Herz.": "Bosnia", "N. Macedonia": "Macedonia" };

export const OriginMap: React.FC<OriginMapProps> = ({ countryCode, countryName, breedName, accent, zoomFrames, neighbourLabels, places, lit: litCountry }) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const code = countryCode.toUpperCase();
  const paths = useMemo(() => WORLD.map((c) => ({ iso: c.iso, d: c.r.map(ringPath).join("") })), []);
  const labels = useMemo(() => WORLD.map((c) => ({ iso: c.iso, name: PRINT_NAME[c.n] ?? c.n, ...labelPoint(c) })), []);
  const target = litCountry === false ? undefined : WORLD.find((c) => c.iso === code);
  const hasPlaces = (places ?? []).length > 0;
  // The country drawn lit (hatched, lifted): none when lit is false.
  const litCode = target ? code : "";
  // The hatch's ink sweep covers the whole country (every island), whatever the camera frames.
  const hbox = (() => {
    if (!target) return { x0: 0, x1: 1, y0: 0, y1: 1 };
    const xs = target.r.flat().map((p) => X(p[0]));
    const ys = target.r.flat().map((p) => Y(p[1]));
    return { x0: Math.min(...xs), x1: Math.max(...xs), y0: Math.min(...ys), y1: Math.max(...ys) };
  })();
  const aspect = width / height;

  // Camera: whole world (cropped to the inhabited latitudes) -> the country, padded.
  const world = { cx: 1800, cy: 780, w: 3600 };
  let goal = world;
  let halfMap = 0; // half the country's width, in map units
  let halfMapY = 0;
  let box = { x0: 0, x1: 1, y0: 0, y1: 1 };
  if (target || hasPlaces) {
    // With places, the camera and the ring frame the places (a town, a coast); the country is still lit.
    const b = hasPlaces
      ? (() => {
          const ps = places ?? [];
          const r = (p: (typeof ps)[number]) => (p.r ?? 0.8) * 10;
          return {
            x0: Math.min(...ps.map((p) => X(p.lon) - r(p))),
            x1: Math.max(...ps.map((p) => X(p.lon) + r(p))),
            y0: Math.min(...ps.map((p) => Y(p.lat) - r(p))),
            y1: Math.max(...ps.map((p) => Y(p.lat) + r(p))),
          };
        })()
      : mainBox(target!);
    box = b;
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
  // After the zoom lands the camera keeps creeping in (a slow push, about 4% a second), so the map never sits dead.
  const creep = 1 - 0.0014 * Math.max(0, frame - (4 + (zoomFrames ?? 24)));
  const vw = Math.exp(interpolate(t, [0, 1], [Math.log(world.w), Math.log(goal.w)])) * creep;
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
  const CARD_W = Math.max(560, countryName.length * 50, (breedName ?? "").length * 25); // room the label needs
  // Which side gets the title card is decided from the landed camera (country centred, before the slow
  // push), so the push never flips it mid-shot.
  const halfWLanded = halfMap / (goal.w / width);
  const onRight = width / 2 + halfWLanded + 80 + CARD_W < width - 30;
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
          {/* The country is lifted off the page: a soft cast shadow (light from top left) plus a tight contact edge. */}
          <filter id="lift" x="-30%" y="-30%" width="170%" height="180%">
            <feDropShadow dx={7 * unit} dy={16 * unit} stdDeviation={13 * unit} floodColor="#1E140A" floodOpacity={0.5 * lit} />
            <feDropShadow dx={1 * unit} dy={3 * unit} stdDeviation={2.5 * unit} floodColor="#1E140A" floodOpacity={0.35 * lit} />
          </filter>
          {/* Land sits a hair above the sea: a faint contact shadow on every coast. */}
          <filter id="landDepth" x="-5%" y="-5%" width="110%" height="110%">
            <feDropShadow dx={0.8 * unit} dy={1.6 * unit} stdDeviation={1.6 * unit} floodColor="#2A2016" floodOpacity={0.28} />
          </filter>
          {/* Ink front: sweeps across the country from its north-west corner, with a soft wet edge. */}
          {target
            ? (() => {
                const soft = 0.22;
                const e = lit * (1 + soft) - soft;
                return (
                  <>
                    <linearGradient id="inkSweep" gradientUnits="userSpaceOnUse" x1={hbox.x0} y1={hbox.y0} x2={hbox.x1} y2={hbox.y1}>
                      <stop offset={Math.max(0, Math.min(1, e))} stopColor="#fff" />
                      <stop offset={Math.max(0, Math.min(1, e + soft))} stopColor="#000" />
                    </linearGradient>
                    <mask id="inkMask" maskUnits="userSpaceOnUse" x={hbox.x0 - 50} y={hbox.y0 - 50} width={hbox.x1 - hbox.x0 + 100} height={hbox.y1 - hbox.y0 + 100}>
                      <rect x={hbox.x0 - 50} y={hbox.y0 - 50} width={hbox.x1 - hbox.x0 + 100} height={hbox.y1 - hbox.y0 + 100} fill="url(#inkSweep)" />
                    </mask>
                  </>
                );
              })()
            : null}
          {target ? (
            <clipPath id="countryClip">
              <path d={paths.find((p) => p.iso === litCode)?.d} />
            </clipPath>
          ) : null}
        </defs>
        {/* Graticule every 15 degrees, printed faintly. */}
        {Array.from({ length: 25 }).map((_, i) => (
          <line key={`v${i}`} x1={i * 150} y1={0} x2={i * 150} y2={1800} stroke={doc.paperInk} strokeOpacity={0.09} strokeWidth={1 * unit} />
        ))}
        {Array.from({ length: 13 }).map((_, i) => (
          <line key={`h${i}`} x1={0} y1={i * 150} x2={3600} y2={i * 150} stroke={doc.paperInk} strokeOpacity={0.09} strokeWidth={1 * unit} />
        ))}
        {/* Water lines: the coast echoed out to sea, fainter each ring, as on printed relief maps. */}
        {[22, 12, 5].map((wpx, i) => (
          <g key={`wl${wpx}`} fill="none" stroke={doc.paperInk} strokeOpacity={0.035 + 0.02 * i} strokeWidth={wpx * unit} strokeLinejoin="round">
            {paths.map((p) => (
              <path key={p.iso + p.d.length} d={p.d} />
            ))}
          </g>
        ))}
        <g filter="url(#landDepth)">
          {paths.filter((p) => p.iso !== litCode).map((p) => (
            <path key={p.iso + p.d.length} d={p.d} fill={doc.land} />
          ))}
        </g>
        {/* Terrain: Natural Earth shaded relief, multiplied into the paper (mountains darken it, plains stay clean). */}
        <image href={staticFile("overlays/map/relief_world.jpg")} x={0} y={0} width={3600} height={1800} preserveAspectRatio="none" style={{ mixBlendMode: "multiply" }} opacity={0.85} />
        {paths.filter((p) => p.iso !== litCode).map((p) => (
          <path key={`b${p.iso}${p.d.length}`} d={p.d} fill="none" stroke={doc.landLine} strokeWidth={0.9 * unit} strokeLinejoin="round" />
        ))}
        {/* The country: hatched in archive red, its border inked, lifted a little off the page. */}
        {paths.filter((p) => p.iso === litCode).map((p) => (
          <g key={p.iso} filter="url(#lift)" transform={`translate(${-3 * unit * lit} ${-6 * unit * lit})`}>
            <path d={p.d} fill={doc.land} />
            <image href={staticFile("overlays/map/relief_world.jpg")} x={0} y={0} width={3600} height={1800} preserveAspectRatio="none" clipPath="url(#countryClip)" style={{ mixBlendMode: "multiply" }} opacity={0.85} />
            <path d={p.d} fill="url(#hatch)" fillOpacity={0.85} mask="url(#inkMask)" style={{ mixBlendMode: "multiply" }} />
            <path d={p.d} fill="none" stroke={doc.red} strokeOpacity={0.3 + 0.7 * lit} strokeWidth={2.2 * unit} strokeLinejoin="round" />
          </g>
        ))}
      </svg>
      {/* Printed on paper: texture multiplied over the whole map, warm worn edges. */}
      <Img src={staticFile("overlays/paper/paper_0.png")} style={{ position: "absolute", inset: 0, width: "100%", height: "100%", mixBlendMode: "multiply" }} />
      <AbsoluteFill style={{ mixBlendMode: "multiply", background: "radial-gradient(ellipse 75% 70% at 50% 48%, rgba(255,255,255,0) 50%, rgba(110,82,52,0.32) 100%)" }} />
      <Grain opacity={0.2} blend="multiply" seed="map" />
      {neighbourLabels !== false && target
        ? (() => {
            // Printed place names for the countries around the target, at a fixed readable size (screen space,
            // so they do not balloon during the zoom). They fade in as the camera arrives, only for countries
            // big enough on screen, never over the target or its title card, never over each other.
            const appear = prog(frame, zEnd - 6, 14, EASE.reveal);
            if (appear <= 0) return null;
            const placed = [{ x0: labelX - 30, x1: labelX + CARD_W + 30, y0: labelY - 30, y1: labelY + 230 }];
            const out: React.ReactNode[] = [];
            for (const l of labels) {
              if (l.iso === litCode) continue;
              const sx = (l.x - (cx - vw / 2)) / unit + mx;
              const sy = (l.y - (cy - vh / 2)) / unit + my;
              if (l.w / unit < 170 || l.h / unit < 70) continue;
              const name = l.name.toUpperCase();
              const tw = name.length * (30 * 0.6 + 30 * 0.3) + 36; // Plex Mono advance + 0.3em tracking, plus air
              // Never across the ring (an ellipse a little wider than the country): if the name's box would
              // cut it, slide the name outward, away from the country, but only as far as its own land reaches.
              const rx = halfW + 76;
              const ry = halfH + 64;
              const inRing = (x: number, y: number) => ((x - pinX) / rx) ** 2 + ((y - pinY) / ry) ** 2 < 1;
              const dx0 = sx - pinX;
              const dy0 = sy - pinY;
              const dl = Math.hypot(dx0, dy0) || 1;
              let box: { x0: number; x1: number; y0: number; y1: number } | null = null;
              for (let step = 0; step <= 8; step++) {
                const px = sx + (dx0 / dl) * step * 32;
                const py = sy + (dy0 / dl) * step * 32;
                if (Math.abs(px - sx) > (l.w / unit) * 0.45 || Math.abs(py - sy) > (l.h / unit) * 0.45) break;
                const b = { x0: px - tw / 2, x1: px + tw / 2, y0: py - 26, y1: py + 26 };
                const corners: [number, number][] = [[b.x0, b.y0], [b.x1, b.y0], [b.x0, b.y1], [b.x1, b.y1], [px, b.y0], [px, b.y1]];
                if (corners.some(([x, y]) => inRing(x, y))) continue;
                if (b.x0 < 40 || b.x1 > width - 40 || b.y0 < 60 || b.y1 > height - 40) continue;
                if (placed.some((o) => b.x0 < o.x1 && b.x1 > o.x0 && b.y0 < o.y1 && b.y1 > o.y0)) continue;
                box = b;
                break;
              }
              if (!box) continue;
              placed.push(box);
              out.push(
                <div
                  key={l.iso}
                  style={{
                    position: "absolute",
                    left: (box.x0 + box.x1) / 2,
                    top: (box.y0 + box.y1) / 2,
                    translate: "-50% -50%",
                    ...labelStyle(30, doc.paperMuted),
                    letterSpacing: "0.3em",
                    whiteSpace: "nowrap",
                    opacity: 0.9 * appear,
                    mixBlendMode: "multiply",
                  }}
                >
                  {name}
                </div>,
              );
            }
            return out;
          })()
        : null}
      {target || hasPlaces ? (
        <>
          <svg width={width} height={height} style={{ position: "absolute", translate: `${mx}px ${my}px`, overflow: "visible" }}>
            {/* Places: an ink dot each, printed as the camera lands. */}
            {(places ?? []).map((p, i) => {
              const k = prog(frame, zEnd - 4 + i * 3, 8, EASE.reveal);
              return (
                <circle key={i} cx={(X(p.lon) - (cx - vw / 2)) / unit} cy={(Y(p.lat) - (cy - vh / 2)) / unit} r={9 * k} fill={doc.paperInk} opacity={0.85} />
              );
            })}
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
          {(places ?? []).filter((p) => p.label).map((p, i) => (
            <WipeIn key={`pl${i}`} at={zEnd + 2 + i * 3} style={{ position: "absolute", left: (X(p.lon) - (cx - vw / 2)) / unit + mx + 20, top: (Y(p.lat) - (cy - vh / 2)) / unit + my - 18 }}>
              <div style={{ ...labelStyle(30, doc.paperInk), letterSpacing: "0.16em", whiteSpace: "nowrap", mixBlendMode: "multiply" }}>{p.label}</div>
            </WipeIn>
          ))}
          <div style={{ position: "absolute", left: labelX + lx, top: labelY + ly, width: CARD_W, display: "flex", flexDirection: "column", alignItems: onRight ? "flex-start" : "flex-end" }}>
            <LineReveal lines={[countryName]} at={zEnd + 9} align={onRight ? "left" : "right"} style={{ ...titleStyle(112, doc.paperInk), fontStyle: "italic" }} />
            {breedName ? (
              <WipeIn at={zEnd + 15} style={{ marginTop: 18 }}>
                <div style={labelStyle(38, doc.red)}>{breedName}</div>
              </WipeIn>
            ) : null}
          </div>
        </>
      ) : null}
    </AbsoluteFill>
  );
};
