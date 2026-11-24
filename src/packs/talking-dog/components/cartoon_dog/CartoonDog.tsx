/**
 * The channel's own cartoon dog: an original flat-vector character drawn in a
 * 600 x 600 box (floor at y = 545). Everything is plain SVG shapes.
 */
import React, { useId } from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { palette } from "../../theme";
import { hash01 } from "../shared/camera";
import { PinProvider } from "../shared/pin";
import { COATS, type CartoonDogProps, type Coat } from "./schema";

type Expr = NonNullable<CartoonDogProps["expression"]>;
type Pose = CartoonDogProps["pose"];
const INK = "#2A1C14";
const TONGUE = "#F07A8A";

// ---------------------------------------------------------------- face settings per expression
const FACE: Record<Expr, { lid: number; browIn: number; browOut: number; browInR?: number; browOutR?: number; pupil: number; eyeRy: number }> = {
  neutral: { lid: 0, browIn: 0, browOut: 0, pupil: 1, eyeRy: 27 },
  smug: { lid: 0.45, browIn: 4, browOut: 0, browInR: -8, browOutR: -16, pupil: 1, eyeRy: 27 },
  shocked: { lid: 0, browIn: -16, browOut: -12, pupil: 0.6, eyeRy: 32 },
  angry: { lid: 0.25, browIn: 15, browOut: -6, pupil: 0.9, eyeRy: 26 },
  sad: { lid: 0.3, browIn: -14, browOut: 6, pupil: 1.15, eyeRy: 27 },
  plotting: { lid: 0.5, browIn: 11, browOut: 2, pupil: 0.85, eyeRy: 26 },
};

// ---------------------------------------------------------------- head (centre at 0,0)
const Eye: React.FC<{
  side: -1 | 1; expr: Expr; closed: boolean; gx: number; gy: number; pupilScale: number; coat: Coat; clipId: string;
}> = ({ side, expr, closed, gx, gy, pupilScale, coat, clipId }) => {
  const f = FACE[expr];
  const ex = side * 46;
  const ey = -18;
  const inner = side < 0 ? (f.browIn) : (f.browInR ?? f.browIn);
  const outer = side < 0 ? (f.browOut) : (f.browOutR ?? f.browOut);
  const brow = (
    <line
      x1={ex - side * 4} y1={ey - 42 + inner}
      x2={ex + side * 30} y2={ey - 42 + outer}
      stroke={coat.ear} strokeWidth={11} strokeLinecap="round"
    />
  );
  if (closed) {
    return (
      <g>
        {brow}
        <path d={`M ${ex - 21} ${ey + 2} Q ${ex} ${ey + 16} ${ex + 21} ${ey + 2}`} fill="none" stroke={INK} strokeWidth={7} strokeLinecap="round" />
      </g>
    );
  }
  const ry = f.eyeRy;
  const pr = 14 * f.pupil * pupilScale;
  return (
    <g>
      <clipPath id={clipId}>
        <ellipse cx={ex} cy={ey} rx={24} ry={ry} />
      </clipPath>
      <ellipse cx={ex} cy={ey} rx={24} ry={ry} fill="#FFFFFF" stroke={INK} strokeWidth={4} />
      <g clipPath={`url(#${clipId})`}>
        <circle cx={ex + gx * 9} cy={ey + gy * 10} r={pr} fill={INK} />
        <circle cx={ex + gx * 9 - pr * 0.35} cy={ey + gy * 10 - pr * 0.4} r={pr * 0.32} fill="#FFFFFF" />
        {/* Eyelid: covers the top part of the eye for smug, plotting, angry, sad. */}
        {f.lid > 0 ? (
          <rect x={ex - 30} y={ey - ry - 2} width={60} height={2 * ry * f.lid + 2} fill={coat.base} />
        ) : null}
      </g>
      {f.lid > 0 ? (
        <line x1={ex - 24} y1={ey - ry + 2 * ry * f.lid} x2={ex + 24} y2={ey - ry + 2 * ry * f.lid} stroke={INK} strokeWidth={4} strokeLinecap="round" />
      ) : null}
      {brow}
    </g>
  );
};

const Mouth: React.FC<{ expr: Expr; open: number }> = ({ expr, open }) => {
  if (open > 0 || expr === "shocked") {
    const o = Math.max(open, expr === "shocked" ? 0.8 : 0);
    const ry = 7 + 26 * o;
    const rx = expr === "shocked" ? 20 : 30;
    return (
      <g>
        <line x1={0} y1={42} x2={0} y2={60} stroke={INK} strokeWidth={6} strokeLinecap="round" />
        <ellipse cx={0} cy={64 + ry * 0.6} rx={rx} ry={ry} fill="#3A1414" stroke={INK} strokeWidth={5} />
        {expr === "angry" ? <rect x={-rx + 6} y={64 + ry * 0.6 - ry + 3} width={2 * rx - 12} height={Math.min(10, ry * 0.6)} rx={3} fill="#FFFFFF" /> : null}
        {o > 0.3 ? <ellipse cx={0} cy={64 + ry * 1.15} rx={rx * 0.62} ry={ry * 0.45} fill={TONGUE} /> : null}
      </g>
    );
  }
  const paths: Record<Expr, string> = {
    neutral: "M -32 62 Q -16 78 0 64 Q 16 78 32 62",
    smug: "M -30 68 Q 4 74 36 56",
    shocked: "",
    angry: "M -32 70 L 32 70",
    sad: "M -28 78 Q 0 60 28 78",
    plotting: "M -44 58 Q 0 96 44 58",
  };
  return (
    <g>
      <line x1={0} y1={42} x2={0} y2={expr === "sad" ? 66 : 63} stroke={INK} strokeWidth={6} strokeLinecap="round" />
      {expr === "plotting" ? <path d="M -44 58 Q 0 96 44 58 Z" fill="#3A1414" /> : null}
      {expr === "plotting" ? <path d="M -36 62 Q 0 74 36 62" fill="none" stroke="#FFFFFF" strokeWidth={7} /> : null}
      {expr === "angry" ? <rect x={-32} y={63} width={64} height={14} rx={4} fill="#FFFFFF" stroke={INK} strokeWidth={4} /> : null}
      <path d={paths[expr]} fill="none" stroke={INK} strokeWidth={6} strokeLinecap="round" strokeLinejoin="round" />
    </g>
  );
};

const Head: React.FC<{
  coat: Coat; expr: Expr; mouthOpen: number; eyesClosed: boolean; gx: number; gy: number; pupilScale: number; earSwing: number; uid: string;
}> = ({ coat, expr, mouthOpen, eyesClosed, gx, gy, pupilScale, earSwing, uid }) => (
  <g>
    <ellipse cx={-98} cy={-4} rx={42} ry={84} fill={coat.ear} transform={`rotate(${18 + earSwing} -98 -60)`} />
    <ellipse cx={98} cy={-4} rx={42} ry={84} fill={coat.ear} transform={`rotate(${-18 - earSwing} 98 -60)`} />
    <ellipse cx={0} cy={0} rx={112} ry={104} fill={coat.base} />
    <ellipse cx={0} cy={-62} rx={58} ry={26} fill={coat.light} opacity={0.35} />
    <ellipse cx={0} cy={50} rx={72} ry={52} fill={coat.light} />
    <Eye side={-1} expr={expr} closed={eyesClosed} gx={gx} gy={gy} pupilScale={pupilScale} coat={coat} clipId={`${uid}-l`} />
    <Eye side={1} expr={expr} closed={eyesClosed} gx={gx} gy={gy} pupilScale={pupilScale} coat={coat} clipId={`${uid}-r`} />
    <Mouth expr={expr} open={mouthOpen} />
    <ellipse cx={0} cy={24} rx={27} ry={19} fill={INK} />
    <ellipse cx={-8} cy={17} rx={8} ry={5} fill="#FFFFFF" opacity={0.6} />
  </g>
);

// ---------------------------------------------------------------- poses
type PoseOut = {
  body: React.ReactNode;
  head: { x: number; y: number; rot: number; scale: number };
  gaze: [number, number];
  pupilScale?: number;
  earSwing?: number;
  closedEyes?: boolean;
  front?: React.ReactNode;
};

const leg = (x1: number, y1: number, ang: number, len: number, coat: Coat, key: string) => {
  const a = (ang * Math.PI) / 180;
  const x2 = x1 + Math.sin(a) * len;
  const y2 = y1 + Math.cos(a) * len;
  return (
    <g key={key}>
      <line x1={x1} y1={y1} x2={x2} y2={y2} stroke={coat.base} strokeWidth={36} strokeLinecap="round" />
      <circle cx={x2} cy={y2} r={19} fill={coat.light} />
    </g>
  );
};

const sitBody = (coat: Coat, wag: number) => (
  <g>
    <path d="M 400 500 Q 500 470 520 390" fill="none" stroke={coat.base} strokeWidth={34} strokeLinecap="round" transform={`rotate(${wag} 400 500)`} />
    <ellipse cx={300} cy={470} rx={150} ry={80} fill={coat.shade} />
    <ellipse cx={300} cy={390} rx={115} ry={140} fill={coat.base} />
    <ellipse cx={300} cy={378} rx={62} ry={95} fill={coat.light} />
    <rect x={250} y={400} width={38} height={135} rx={18} fill={coat.base} />
    <rect x={312} y={400} width={38} height={135} rx={18} fill={coat.base} />
    <ellipse cx={269} cy={538} rx={30} ry={14} fill={coat.light} />
    <ellipse cx={331} cy={538} rx={30} ry={14} fill={coat.light} />
  </g>
);

const lieBody = (coat: Coat, wag: number) => (
  <g>
    <path d="M 480 505 Q 545 520 575 492" fill="none" stroke={coat.base} strokeWidth={32} strokeLinecap="round" transform={`rotate(${wag * 0.5} 480 505)`} />
    <ellipse cx={335} cy={470} rx={200} ry={76} fill={coat.base} />
    <ellipse cx={445} cy={462} rx={88} ry={66} fill={coat.shade} />
    <ellipse cx={225} cy={482} rx={62} ry={50} fill={coat.light} />
    <ellipse cx={118} cy={532} rx={58} ry={18} fill={coat.base} />
    <ellipse cx={180} cy={538} rx={58} ry={18} fill={coat.base} />
    <ellipse cx={80} cy={532} rx={20} ry={14} fill={coat.light} />
    <ellipse cx={142} cy={538} rx={20} ry={14} fill={coat.light} />
  </g>
);

const posePieces = (pose: Pose, coat: Coat, t: number): PoseOut => {
  const wag = 10 * Math.sin(t * 2 * Math.PI * 2.2);
  switch (pose) {
    case "sit":
      return { body: sitBody(coat, wag), head: { x: 300, y: 215, rot: 0, scale: 1 }, gaze: [0, 0] };
    case "head_tilt":
      return { body: sitBody(coat, wag), head: { x: 300, y: 218, rot: 17, scale: 1 }, gaze: [0.3, -0.4] };
    case "stare":
      return { body: sitBody(coat, 0), head: { x: 300, y: 215, rot: 0, scale: 1.04 }, gaze: [0, 0], pupilScale: 0.8 };
    case "side_eye":
      return { body: sitBody(coat, 0), head: { x: 306, y: 216, rot: -6, scale: 1 }, gaze: [1, 0.1] };
    case "lie_down":
      return { body: lieBody(coat, wag), head: { x: 172, y: 405, rot: -4, scale: 0.92 }, gaze: [-0.2, 0.2] };
    case "sleep":
      return { body: lieBody(coat, 0), head: { x: 165, y: 432, rot: -10, scale: 0.92 }, gaze: [0, 0], closedEyes: true };
    case "beg": {
      const bob = 7 * Math.sin(t * 2 * Math.PI * 2.5);
      return {
        body: (
          <g>
            <path d="M 380 520 Q 470 532 525 500" fill="none" stroke={coat.base} strokeWidth={32} strokeLinecap="round" transform={`rotate(${wag * 0.6} 380 520)`} />
            <ellipse cx={300} cy={492} rx={142} ry={60} fill={coat.shade} />
            <ellipse cx={222} cy={538} rx={42} ry={15} fill={coat.light} />
            <ellipse cx={378} cy={538} rx={42} ry={15} fill={coat.light} />
            <ellipse cx={300} cy={372} rx={102} ry={150} fill={coat.base} />
            <ellipse cx={300} cy={364} rx={56} ry={100} fill={coat.light} />
          </g>
        ),
        front: (
          <g transform={`translate(0 ${bob})`}>
            <line x1={262} y1={330} x2={250} y2={268} stroke={coat.base} strokeWidth={36} strokeLinecap="round" />
            <line x1={338} y1={330} x2={350} y2={268} stroke={coat.base} strokeWidth={36} strokeLinecap="round" />
            <circle cx={250} cy={262} r={22} fill={coat.light} />
            <circle cx={350} cy={262} r={22} fill={coat.light} />
          </g>
        ),
        head: { x: 300, y: 172, rot: 4, scale: 1 },
        gaze: [0, -0.35],
        pupilScale: 1.3,
      };
    }
    case "run": {
      const ph = t * 2 * Math.PI * 3;
      const bob = -12 * Math.abs(Math.sin(ph));
      return {
        body: (
          <g transform={`translate(0 ${bob})`}>
            <path d="M 140 330 Q 80 300 40 262" fill="none" stroke={coat.base} strokeWidth={32} strokeLinecap="round" />
            {leg(215, 385, 38 * Math.sin(ph), 125, coat, "b1")}
            {leg(395, 380, -38 * Math.sin(ph), 125, coat, "f1")}
            <ellipse cx={300} cy={350} rx={175} ry={74} fill={coat.base} transform="rotate(-4 300 350)" />
            <ellipse cx={405} cy={372} rx={58} ry={46} fill={coat.light} />
            {leg(238, 392, -38 * Math.sin(ph + 0.6), 120, coat, "b2")}
            {leg(372, 388, 38 * Math.sin(ph + 0.6), 120, coat, "f2")}
            {[0, 1, 2].map((i) => {
              const x = 30 + ((i * 90 + t * 900) % 270);
              return <line key={i} x1={x} y1={560 + i * 10} x2={x + 70} y2={560 + i * 10} stroke="#FFFFFF" strokeOpacity={0.7} strokeWidth={8} strokeLinecap="round" />;
            })}
          </g>
        ),
        head: { x: 468, y: 245 + bob, rot: 8, scale: 0.95 },
        gaze: [0.7, 0],
        earSwing: 38 + 8 * Math.sin(ph * 2),
      };
    }
  }
};

// ---------------------------------------------------------------- component
const BOX = 600;

export const CartoonDogFigure: React.FC<CartoonDogProps & { boxPx: number }> = ({
  pose, expression, coat, speaking, boxPx,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const uid = useId().replace(/:/g, "");
  const c = COATS[coat ?? "golden"];
  const expr: Expr = expression ?? "neutral";
  const t = frame / fps;
  const p = posePieces(pose, c, t);
  const ms = (frame / fps) * 1000;
  const talking = (speaking ?? []).some((s) => ms >= s.startMs && ms < s.endMs);
  const mouthOpen = talking ? (Math.floor(frame / 3) % 2 === 0 ? 1 : 0.3) : 0;
  const blinkOffset = Math.floor(hash01(`${pose}-${expr}-${coat ?? "golden"}`) * 90);
  const blinking = (frame + blinkOffset) % 96 < 3;
  const breathe = 1 + 0.012 * Math.sin(t * 2 * Math.PI * 0.5);

  return (
    <svg width={boxPx} height={boxPx} viewBox={`0 0 ${BOX} ${BOX}`} style={{ overflow: "visible" }}>
      <ellipse cx={pose === "lie_down" || pose === "sleep" ? 320 : 300} cy={550} rx={pose === "run" ? 160 : 210} ry={22} fill="rgba(0,0,0,0.18)" />
      <g transform={`translate(300 545) scale(1 ${breathe}) translate(-300 -545)`}>
        {p.body}
        <g transform={`translate(${p.head.x} ${p.head.y}) rotate(${p.head.rot}) scale(${p.head.scale})`}>
          <Head
            coat={c}
            expr={expr}
            mouthOpen={mouthOpen}
            eyesClosed={p.closedEyes === true || blinking}
            gx={p.gaze[0]}
            gy={p.gaze[1]}
            pupilScale={p.pupilScale ?? 1}
            earSwing={p.earSwing ?? 0}
            uid={uid}
          />
        </g>
        {p.front}
        {pose === "sleep"
          ? [0, 1, 2].map((i) => {
              const k = ((t * 0.7 + i / 3) % 1);
              return (
                <text
                  key={i}
                  x={230 + k * 120}
                  y={360 - k * 200}
                  fontFamily="Poppins"
                  fontWeight={900}
                  fontSize={50 + 30 * k}
                  fill="#FFFFFF"
                  stroke={INK}
                  strokeWidth={6}
                  paintOrder="stroke"
                  opacity={1 - k * 0.8}
                >
                  Z
                </text>
              );
            })
          : null}
      </g>
    </svg>
  );
};

/** Where the head sits in the 600 box for each pose (for the tracking pin). */
export const cartoonHead = (pose: Pose, t: number) => {
  const p = posePieces(pose, COATS.golden, t);
  return { x: p.head.x, y: p.head.y, size: 215 * p.head.scale };
};

export const CartoonDog: React.FC<CartoonDogProps & { children?: React.ReactNode }> = (props) => {
  const { width, height, fps } = useVideoConfig();
  const boxPx = height * 0.95;
  const left = (props.x ?? 0.5) * width - boxPx / 2;
  const top = height - boxPx - height * 0.02;
  const bg = props.background ?? "#5BC0EB";

  return (
    <PinProvider
      pin={(f) => {
        const h = cartoonHead(props.pose, f / fps);
        const s = boxPx / BOX;
        return { x: left + h.x * s, y: top + h.y * s, size: h.size * s };
      }}
    >
      <AbsoluteFill
        style={{
          background: `radial-gradient(ellipse 70% 70% at ${(props.x ?? 0.5) * 100}% 55%, rgba(255,255,255,0.35), rgba(255,255,255,0) 70%), ${bg}`,
        }}
      >
        {/* Comic dots in the corners. */}
        <AbsoluteFill
          style={{
            backgroundImage: `radial-gradient(${palette.villainBlack}22 3px, transparent 3.5px)`,
            backgroundSize: "26px 26px",
            maskImage: "radial-gradient(ellipse 80% 80% at 50% 50%, transparent 55%, black 100%)",
          }}
        />
        <div style={{ position: "absolute", left, top }}>
          <CartoonDogFigure {...props} boxPx={boxPx} />
        </div>
        {props.children}
      </AbsoluteFill>
    </PinProvider>
  );
};
