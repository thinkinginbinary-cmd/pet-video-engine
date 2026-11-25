/**
 * Simple national flags (3:2) for common breed-origin countries, drawn in code.
 * A country not listed here shows no flag (its name is still shown).
 */
import React from "react";

type FlagDef = (w: number, h: number) => React.ReactNode;

const v3 = (a: string, b: string, c: string): FlagDef => (w, h) => (
  <>
    <rect x={0} y={0} width={w / 3} height={h} fill={a} />
    <rect x={w / 3} y={0} width={w / 3} height={h} fill={b} />
    <rect x={(2 * w) / 3} y={0} width={w / 3} height={h} fill={c} />
  </>
);
const h3 = (a: string, b: string, c: string): FlagDef => (w, h) => (
  <>
    <rect x={0} y={0} width={w} height={h / 3} fill={a} />
    <rect x={0} y={h / 3} width={w} height={h / 3} fill={b} />
    <rect x={0} y={(2 * h) / 3} width={w} height={h / 3} fill={c} />
  </>
);

const FLAGS: Record<string, FlagDef> = {
  DE: h3("#000000", "#DD0000", "#FFCE00"),
  IT: v3("#009246", "#FFFFFF", "#CE2B37"),
  FR: v3("#0055A4", "#FFFFFF", "#EF4135"),
  BE: v3("#000000", "#FDDA24", "#EF3340"),
  IE: v3("#169B62", "#FFFFFF", "#FF883E"),
  RU: h3("#FFFFFF", "#0039A6", "#D52B1E"),
  NL: h3("#AE1C28", "#FFFFFF", "#21468B"),
  HU: h3("#CE2939", "#FFFFFF", "#477050"),
  JP: (w, h) => (
    <>
      <rect width={w} height={h} fill="#FFFFFF" />
      <circle cx={w / 2} cy={h / 2} r={h * 0.3} fill="#BC002D" />
    </>
  ),
  CH: (w, h) => (
    <>
      <rect width={w} height={h} fill="#DA291C" />
      <rect x={w / 2 - h * 0.1} y={h * 0.2} width={h * 0.2} height={h * 0.6} fill="#FFFFFF" />
      <rect x={w / 2 - h * 0.3} y={h * 0.4} width={h * 0.6} height={h * 0.2} fill="#FFFFFF" />
    </>
  ),
  TR: (w, h) => (
    <>
      <rect width={w} height={h} fill="#E30A17" />
      <circle cx={w * 0.38} cy={h / 2} r={h * 0.25} fill="#FFFFFF" />
      <circle cx={w * 0.42} cy={h / 2} r={h * 0.2} fill="#E30A17" />
      <polygon
        points={Array.from({ length: 10 })
          .map((_, i) => {
            const a = -Math.PI / 2 + (i * Math.PI) / 5;
            const r = i % 2 === 0 ? h * 0.12 : h * 0.05;
            return `${w * 0.6 + Math.cos(a) * r},${h / 2 + Math.sin(a) * r}`;
          })
          .join(" ")}
        fill="#FFFFFF"
      />
    </>
  ),
};

export const hasFlag = (code: string) => code.toUpperCase() in FLAGS;

export const Flag: React.FC<{ code: string; height: number }> = ({ code, height }) => {
  const def = FLAGS[code.toUpperCase()];
  if (!def) return null;
  const w = height * 1.5;
  return (
    <svg width={w} height={height} viewBox={`0 0 ${w} ${height}`} style={{ borderRadius: 4, boxShadow: "0 0 0 2px rgba(255,255,255,0.25)" }}>
      {def(w, height)}
    </svg>
  );
};
