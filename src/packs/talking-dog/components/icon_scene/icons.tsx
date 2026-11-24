/**
 * Original flat icons, each in a 400 x 400 box with a thick dark outline.
 * No logos, brands or third-party art.
 */
import React from "react";
import type { IconName } from "./schema";

const O = "#1E1E24"; // outline
const W = 12; // outline width
const s = { stroke: O, strokeWidth: W, strokeLinejoin: "round" as const, strokeLinecap: "round" as const };

const FoodBowl: React.FC<{ full: boolean }> = ({ full }) => (
  <g>
    {full
      ? [
          [130, 205], [165, 185], [200, 178], [235, 186], [270, 205], [150, 220], [190, 205], [228, 210], [255, 222], [205, 228],
        ].map(([x, y], i) => <ellipse key={i} cx={x} cy={y} rx={24} ry={17} fill="#9A5B2B" {...s} strokeWidth={7} />)
      : null}
    <path d="M 70 225 L 330 225 L 300 315 Q 200 335 100 315 Z" fill="#E5262B" {...s} />
    <ellipse cx={200} cy={225} rx={130} ry={26} fill={full ? "#7A4520" : "#B71C22"} {...s} />
    <path d="M 120 280 Q 200 292 280 280" fill="none" stroke="#FFFFFF" strokeOpacity={0.5} strokeWidth={10} strokeLinecap="round" />
  </g>
);

const BonePath = "M 110 170 a 34 34 0 1 1 40 -42 L 250 128 a 34 34 0 1 1 40 42 a 34 34 0 1 1 -40 42 L 150 212 a 34 34 0 1 1 -40 -42 Z";
const Bone: React.FC = () => <path d={BonePath} fill="#FFF4DC" {...s} transform="translate(0 30) rotate(-12 200 170)" />;

const TreatJar: React.FC = () => (
  <g>
    <rect x={105} y={120} width={190} height={215} rx={38} fill="#CFEFFF" fillOpacity={0.85} {...s} />
    {[[150, 290, 10], [215, 300, -20], [175, 245, 25], [240, 250, 5], [150, 205, -15], [220, 205, 18]].map(([x, y, r], i) => (
      <path key={i} d={BonePath} fill="#E9B872" stroke={O} strokeWidth={14} transform={`translate(${x - 200 * 0.22} ${y - 170 * 0.22}) rotate(${r}) scale(0.22)`} />
    ))}
    <rect x={95} y={88} width={210} height={46} rx={14} fill="#E5262B" {...s} />
    <rect x={180} y={68} width={40} height={26} rx={8} fill="#E5262B" {...s} />
  </g>
);

const Door: React.FC = () => (
  <g>
    <rect x={110} y={50} width={180} height={310} rx={10} fill="#3E7CB1" {...s} />
    <rect x={135} y={80} width={130} height={100} rx={8} fill="#5B9BD5" {...s} strokeWidth={8} />
    <rect x={135} y={205} width={130} height={125} rx={8} fill="#5B9BD5" {...s} strokeWidth={8} />
    <circle cx={262} cy={200} r={13} fill="#FFD60A" {...s} strokeWidth={7} />
    <rect x={80} y={355} width={240} height={18} rx={6} fill="#8D6E63" {...s} strokeWidth={8} />
  </g>
);

const Leash: React.FC = () => (
  <g>
    <circle cx={200} cy={70} r={14} fill="#9E9E9E" {...s} strokeWidth={8} />
    <path d="M 200 84 C 120 160 300 200 200 260 C 150 290 170 320 200 330" fill="none" stroke={O} strokeWidth={34} strokeLinecap="round" />
    <path d="M 200 84 C 120 160 300 200 200 260 C 150 290 170 320 200 330" fill="none" stroke="#E5262B" strokeWidth={20} strokeLinecap="round" />
    <path d="M 175 330 a 30 34 0 1 0 50 0" fill="none" stroke={O} strokeWidth={30} strokeLinecap="round" />
    <path d="M 175 330 a 30 34 0 1 0 50 0" fill="none" stroke="#E5262B" strokeWidth={16} strokeLinecap="round" />
  </g>
);

const Couch: React.FC = () => (
  <g>
    <rect x={70} y={140} width={260} height={110} rx={30} fill="#8E6CC9" {...s} />
    <rect x={95} y={215} width={210} height={70} rx={18} fill="#A486DB" {...s} />
    <rect x={45} y={185} width={70} height={130} rx={26} fill="#7A57B8" {...s} />
    <rect x={285} y={185} width={70} height={130} rx={26} fill="#7A57B8" {...s} />
    <rect x={65} y={300} width={270} height={34} rx={10} fill="#6A4AA5" {...s} />
    <rect x={80} y={330} width={20} height={30} fill={O} />
    <rect x={300} y={330} width={20} height={30} fill={O} />
  </g>
);

const Squirrel: React.FC = () => (
  <g>
    <path d="M 245 320 C 360 300 360 150 300 110 C 260 85 230 120 262 150 C 300 185 290 250 245 260 Z" fill="#B5652B" {...s} />
    <ellipse cx={200} cy={260} rx={62} ry={78} fill="#C97B3E" {...s} />
    <ellipse cx={192} cy={272} rx={34} ry={46} fill="#F2D3A8" />
    <circle cx={175} cy={165} r={52} fill="#C97B3E" {...s} />
    <path d="M 150 125 L 142 88 L 172 116 Z" fill="#C97B3E" {...s} strokeWidth={8} />
    <circle cx={160} cy={158} r={9} fill={O} />
    <circle cx={128} cy={180} r={7} fill={O} />
    <ellipse cx={170} cy={228} rx={16} ry={10} fill="#8A4B1F" {...s} strokeWidth={6} />
    <ellipse cx={175} cy={330} rx={30} ry={12} fill="#C97B3E" {...s} strokeWidth={8} />
  </g>
);

const Bathtub: React.FC = () => (
  <g>
    {[[150, 120, 30], [205, 95, 38], [260, 125, 28], [175, 150, 26], [235, 150, 30]].map(([x, y, r], i) => (
      <circle key={i} cx={x} cy={y} r={r} fill="#FFFFFF" {...s} strokeWidth={7} />
    ))}
    <path d="M 60 180 L 340 180 L 320 290 Q 300 320 260 320 L 140 320 Q 100 320 80 290 Z" fill="#F5F7FA" {...s} />
    <rect x={45} y={168} width={310} height={30} rx={12} fill="#DDE3EA" {...s} />
    <path d="M 110 320 L 95 355 M 290 320 L 305 355" stroke={O} strokeWidth={W} strokeLinecap="round" />
    <path d="M 330 170 L 330 80 Q 330 60 310 60 L 285 60" fill="none" stroke={O} strokeWidth={W} strokeLinecap="round" />
  </g>
);

const VetBag: React.FC = () => (
  <g>
    <path d="M 150 120 Q 150 80 200 80 Q 250 80 250 120" fill="none" stroke={O} strokeWidth={22} strokeLinecap="round" />
    <path d="M 75 150 L 325 150 L 310 330 L 90 330 Z" fill="#2E7D6B" {...s} />
    <rect x={75} y={140} width={250} height={36} rx={12} fill="#256A5A" {...s} />
    {/* A white paw on the bag (no medical cross: that emblem is protected). */}
    <g transform="translate(200 255)" fill="#FFFFFF">
      <ellipse cx={0} cy={16} rx={30} ry={24} />
      <ellipse cx={-30} cy={-16} rx={11} ry={14} />
      <ellipse cx={-11} cy={-32} rx={11} ry={14} />
      <ellipse cx={11} cy={-32} rx={11} ry={14} />
      <ellipse cx={30} cy={-16} rx={11} ry={14} />
    </g>
  </g>
);

/** A generic mail carrier silhouette: cap, satchel. Not anyone in particular. */
const MailCarrier: React.FC = () => (
  <g fill="#263238">
    <circle cx={200} cy={110} r={42} />
    <path d="M 152 98 Q 200 52 248 98 L 262 104 L 150 104 Z" />
    <path d="M 140 165 Q 200 145 260 165 L 275 300 L 125 300 Z" />
    <rect x={140} y={295} width={45} height={75} rx={12} />
    <rect x={215} y={295} width={45} height={75} rx={12} />
    <path d="M 150 160 L 280 260" stroke="#263238" strokeWidth={14} />
    <rect x={250} y={235} width={80} height={65} rx={10} fill="#455A64" />
    <rect x={262} y={222} width={52} height={22} rx={4} fill="#FFFFFF" />
  </g>
);

export const Icon: React.FC<{ name: IconName; full?: boolean }> = ({ name, full }) => {
  switch (name) {
    case "food_bowl": return <FoodBowl full={full === true} />;
    case "bone": return <Bone />;
    case "treat_jar": return <TreatJar />;
    case "door": return <Door />;
    case "leash": return <Leash />;
    case "couch": return <Couch />;
    case "squirrel": return <Squirrel />;
    case "bathtub": return <Bathtub />;
    case "vet_bag": return <VetBag />;
    case "mail_carrier": return <MailCarrier />;
  }
};

/**
 * Where to draw the red circle for each icon in icon_scene: centre y in the
 * 400 box (0..1) and the circle radius as a fraction of the icon box.
 */
export const ICON_FOCUS: Record<IconName, { cy: number; r: number }> = {
  food_bowl: { cy: 0.66, r: 0.3 }, bone: { cy: 0.5, r: 0.32 }, treat_jar: { cy: 0.5, r: 0.42 },
  door: { cy: 0.53, r: 0.46 }, leash: { cy: 0.54, r: 0.42 }, couch: { cy: 0.62, r: 0.4 },
  squirrel: { cy: 0.54, r: 0.42 }, bathtub: { cy: 0.52, r: 0.42 }, vet_bag: { cy: 0.51, r: 0.4 },
  mail_carrier: { cy: 0.55, r: 0.46 },
};

/** A good background colour for each icon (contrasts with it). */
export const ICON_BG: Record<IconName, string> = {
  food_bowl: "#FFD60A", bone: "#5BC0EB", treat_jar: "#FFB3D1", door: "#FFD60A", leash: "#8FD3FF",
  couch: "#FFE08A", squirrel: "#9BE564", bathtub: "#8FD3FF", vet_bag: "#FFE08A", mail_carrier: "#FFB3D1",
};
