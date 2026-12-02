/**
 * breed-doc motion system. Every element type has its own choreography; there are
 * no generic scale pops and nothing enters all at once.
 *
 *   text lines   rise out of a mask, one line after another      (LineReveal)
 *   labels       wipe on from the left edge of their own box      (WipeIn)
 *   numbers      drop into a slot and lock with a weighted ease   (NumberLock)
 *   rules        draw from their left end                         (Rule)
 *   cards        come forward out of depth, shadow growing        (DepthIn)
 *   highlights   a marker sweeps behind printed words, left->right (Highlight)
 *   ink marks    lines and circles draw along their own path       (InkPath)
 *
 * Fast moves get directional motion blur from their own speed (MoBlur), so blur
 * appears only while something travels and is gone when it lands. All motion is a
 * pure function of the frame (Remotion renders frames out of order).
 */
import React, { useId } from "react";
import { Easing, interpolate, useCurrentFrame } from "remotion";
import { smoothNoise } from "../../../talking-dog/components/shared/camera";
import { doc } from "../../theme";

export const EASE = {
  /** Text and labels: leaves fast, settles long. */
  reveal: Easing.bezier(0.22, 1, 0.36, 1),
  /** Numbers and heavy things: a slow lift, a fast fall, a firm stop (no overshoot). */
  weighted: Easing.bezier(0.76, 0, 0.24, 1),
  /** Cards coming forward out of depth. */
  depth: Easing.bezier(0.16, 1, 0.3, 1),
  /** Camera moves: smooth at both ends. */
  camera: Easing.bezier(0.65, 0, 0.35, 1),
  /** Exits: start gently, leave fast. */
  exit: Easing.bezier(0.7, 0, 0.84, 0),
} as const;

/** Frames per move (30 fps). Entrances are longer than exits; small things are faster. */
export const DUR = { line: 15, label: 12, number: 14, rule: 18, card: 22, exit: 8 } as const;
export const STAGGER = { line: 4, item: 7 } as const;

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

/** 0 -> 1 progress of a move starting at `at` and lasting `dur` frames. */
export const prog = (frame: number, at: number, dur: number, ease: (t: number) => number) =>
  interpolate(frame, [at, at + dur], [0, 1], { ...clamp, easing: ease });

/** Directional motion blur (SVG Gaussian blur, separate x and y) from a move's speed in px per frame. */
export const MoBlur: React.FC<{ vx?: number; vy?: number; cap?: number; style?: React.CSSProperties; children: React.ReactNode }> = ({
  vx = 0, vy = 0, cap = 30, style, children,
}) => {
  const id = "mb" + useId().replace(/[^a-zA-Z0-9]/g, "");
  const sx = Math.min(cap, Math.abs(vx) * 0.4);
  const sy = Math.min(cap, Math.abs(vy) * 0.4);
  if (sx < 0.35 && sy < 0.35) return <div style={style}>{children}</div>;
  return (
    <>
      <svg width={0} height={0} style={{ position: "absolute" }} aria-hidden>
        <filter id={id} x="-30%" y="-30%" width="160%" height="160%">
          <feGaussianBlur stdDeviation={`${sx.toFixed(2)} ${sy.toFixed(2)}`} />
        </filter>
      </svg>
      <div style={{ ...style, filter: `url(#${id})` }}>{children}</div>
    </>
  );
};

/** Blur cap for a type style: thin serif strokes (weight under 500) smear sooner, so they get a lower cap. */
const blurCap = (style: React.CSSProperties) => (Number(style.fontWeight ?? 400) < 500 ? 7 : 30);

/** Splits a script line into lines of about `maxChars` (whole words only). */
export const splitLines = (text: string, maxChars: number): string[] => {
  const out: string[] = [];
  for (const word of text.split(/\s+/).filter(Boolean)) {
    const last = out[out.length - 1];
    if (last !== undefined && (last + " " + word).length <= maxChars) out[out.length - 1] = last + " " + word;
    else out.push(word);
  }
  return out;
};

/**
 * A card title that always fits its width: one line, shrunk from `max` down to `min` px if needed; past that it
 * wraps at `min` px. Callers place what sits under the title from its returned bottom, so nothing overlaps it.
 * Width per character is a safe estimate for Newsreader at titleStyle's tracking (checked on rendered stills).
 */
export const fitTitle = (title: string, width: number, max = 124, min = 84) => {
  const ADV = 0.5;
  const one = Math.floor(width / (Math.max(1, title.length) * ADV));
  if (one >= min) return { size: Math.min(max, one), lines: [title], height: Math.min(max, one) * 0.95 };
  const lines = splitLines(title, Math.floor(width / (min * ADV)));
  return { size: min, lines, height: lines.length * min * 0.95 };
};

/** Bigger type travels further, so it takes longer: 10 frames for small type up to 18 for hero type. */
export const lineFrames = (fontSize: number) => Math.round(Math.min(18, Math.max(10, 8 + fontSize / 25)));

/** Lines rise out of their own mask, staggered, overlapping. */
export const LineReveal: React.FC<{
  lines: string[];
  at: number;
  style: React.CSSProperties;
  stagger?: number;
  align?: "left" | "center" | "right";
}> = ({ lines, at, style, stagger = STAGGER.line, align = "left" }) => {
  const frame = useCurrentFrame();
  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: align === "left" ? "flex-start" : align === "right" ? "flex-end" : "center" }}>
      {lines.map((ln, i) => {
        const s = at + i * stagger;
        const fontSize = Number(style.fontSize ?? 100);
        const dur = lineFrames(fontSize);
        const y = (f: number) => (1 - prog(f, s, dur, EASE.reveal)) * 112;
        return (
          // The mask: padded so ascenders, descenders and the text shadow are not cut.
          <div key={i} style={{ overflow: "hidden", padding: "0.06em 0.12em 0.1em", margin: "-0.06em -0.12em -0.1em" }}>
            <MoBlur vy={((y(frame) - y(frame - 1)) / 100) * fontSize} cap={blurCap(style)}>
              <div style={{ ...style, whiteSpace: "nowrap", translate: `0 ${y(frame)}%` }}>{ln}</div>
            </MoBlur>
          </div>
        );
      })}
    </div>
  );
};

/** A label wipes on from its left edge while drifting a few px into place. */
export const WipeIn: React.FC<{ at: number; style?: React.CSSProperties; children: React.ReactNode }> = ({ at, style, children }) => {
  const frame = useCurrentFrame();
  const k = prog(frame, at, DUR.label, EASE.reveal);
  return (
    <div style={{ ...style, clipPath: `inset(-20% ${(1 - k) * 100}% -20% -2%)`, translate: `${(1 - k) * 14}px 0` }}>{children}</div>
  );
};

/** A number drops into its slot from above and locks: weighted ease, tracking tightens as it lands. */
export const NumberLock: React.FC<{ at: number; style: React.CSSProperties; children: React.ReactNode }> = ({ at, style, children }) => {
  const frame = useCurrentFrame();
  const y = (f: number) => -(1 - prog(f, at, DUR.number, EASE.weighted)) * 105;
  const k = prog(frame, at, DUR.number, EASE.weighted);
  const fontSize = Number(style.fontSize ?? 100);
  return (
    <div style={{ overflow: "hidden", padding: "0.08em 0.1em 0.06em", margin: "-0.08em -0.1em -0.06em" }}>
      <MoBlur vy={((y(frame) - y(frame - 1)) / 100) * fontSize} cap={blurCap(style)}>
        <div style={{ ...style, whiteSpace: "nowrap", translate: `0 ${y(frame)}%`, letterSpacing: `${0.07 - 0.06 * k}em` }}>{children}</div>
      </MoBlur>
    </div>
  );
};

/** A connector word ("vs") closes in from wide tracking while fading up: it locks the two sides together. */
export const TrackIn: React.FC<{ at: number; style: React.CSSProperties; children: string }> = ({ at, style, children }) => {
  const frame = useCurrentFrame();
  const k = prog(frame, at, 14, EASE.reveal);
  const ls = 0.5 - 0.46 * k;
  return <div style={{ ...style, whiteSpace: "nowrap", letterSpacing: `${ls}em`, marginRight: `${-ls}em`, opacity: k }}>{children}</div>;
};

/** A hairline or accent rule draws from its left end. */
export const Rule: React.FC<{ at: number; width: number | string; height?: number; color?: string; dur?: number; style?: React.CSSProperties }> = ({
  at, width, height = 2, color = doc.line, dur = DUR.rule, style,
}) => {
  const frame = useCurrentFrame();
  return (
    <div
      style={{
        width,
        height,
        backgroundColor: color,
        transformOrigin: "0 50%",
        scale: `${prog(frame, at, dur, EASE.reveal)} 1`,
        ...style,
      }}
    />
  );
};

/** A card comes forward out of depth: from behind and slightly below, tilted back; its shadow grows as it nears. */
export const DepthIn: React.FC<{ at: number; style?: React.CSSProperties; children: React.ReactNode; from?: "below" | "left" | "right" }> = ({
  at, style, children, from = "below",
}) => {
  const frame = useCurrentFrame();
  const k = prog(frame, at, DUR.card, EASE.depth);
  const dx = from === "left" ? -70 : from === "right" ? 70 : 0;
  const dy = from === "below" ? 34 : 0;
  const z = -220 * (1 - k);
  const shadowA = 0.15 + 0.3 * k;
  return (
    <div style={{ perspective: 1400, perspectiveOrigin: "50% 40%" }}>
      <div
        style={{
          ...style,
          transform: `translate3d(${dx * (1 - k)}px, ${dy * (1 - k)}px, ${z}px) rotateX(${7 * (1 - k)}deg) rotateY(${(dx / 70) * -5 * (1 - k)}deg)`,
          opacity: interpolate(frame, [at, at + 6], [0, 1], clamp),
          boxShadow: `0 ${2 + 2 * k}px ${4 * k + 2}px rgba(0,0,0,${0.2 + 0.15 * k}), 0 ${6 + 16 * k}px ${14 + 30 * k}px rgba(0,0,0,${shadowA})`,
        }}
      >
        {children}
      </div>
    </div>
  );
};

/**
 * Shared slow camera drift. Layers further from the viewer move less (depth 0.2),
 * nearer layers more (depth 1), which gives graphics a layered, parallax feel.
 */
export const drift = (seed: string, frame: number, fps: number, depth: number, amp = 7): [number, number] => {
  const t = frame / fps;
  return [amp * depth * smoothNoise(seed, 11, t * 0.6), amp * 0.6 * depth * smoothNoise(seed, 12, t * 0.6)];
};

/**
 * A highlighter sweeps behind printed words, left to right, at reading speed (MagnatesMedia /
 * Johnny Harris document highlight). Multiplied, so the paper texture shows through, and slightly
 * uneven at the ends like a real marker.
 */
export const Highlight: React.FC<{ at: number; dur?: number; color?: string; style?: React.CSSProperties; children: React.ReactNode }> = ({
  at, dur = 14, color = doc.marker, style, children,
}) => {
  const frame = useCurrentFrame();
  const k = prog(frame, at, dur, Easing.bezier(0.45, 0, 0.25, 1));
  return (
    <div style={{ position: "relative", display: "inline-block", ...style }}>
      <div
        style={{
          position: "absolute",
          left: "-0.12em",
          right: "-0.12em",
          top: "18%",
          bottom: "4%",
          backgroundColor: color,
          mixBlendMode: "multiply",
          borderRadius: "0.06em 0.16em 0.1em 0.2em",
          transformOrigin: "0 50%",
          scale: `${k} 1`,
          rotate: "-0.6deg",
        }}
      />
      <div style={{ position: "relative" }}>{children}</div>
    </div>
  );
};

/**
 * An ink mark (leader line, hand-drawn circle, underline) draws along its own path. The path
 * is in the parent SVG's units; `length` is its length (an estimate is fine, slightly over).
 */
export const InkPath: React.FC<{
  d: string; at: number; dur?: number; length: number; color?: string; width?: number; opacity?: number; ease?: (t: number) => number;
}> = ({ d, at, dur = 16, length, color = doc.red, width = 3, opacity = 1, ease = EASE.reveal }) => {
  const frame = useCurrentFrame();
  const k = prog(frame, at, dur, ease);
  if (k <= 0) return null;
  return (
    <path
      d={d}
      fill="none"
      stroke={color}
      strokeWidth={width}
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeOpacity={opacity}
      strokeDasharray={`${length} ${length}`}
      strokeDashoffset={length * (1 - k)}
    />
  );
};
