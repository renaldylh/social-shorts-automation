import React from "react";
import { IllustrationProps } from "./CharacterArt";

const INK = "#2C2220";

export const WorldGlobeTravelArt: React.FC<IllustrationProps> = ({ frame, fps }) => {
  const t = frame / fps;
  const rot = t * 28;
  const contShift = ((t * 28) % 240) - 120;
  const planeAngle = t * 55;

  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <defs>
        <clipPath id="ws_globe_clip">
          <circle cx="260" cy="264" r="168" />
        </clipPath>
      </defs>
      <circle cx="260" cy="264" r="218" fill="#BAE6FD" opacity="0.4" />
      <circle cx="260" cy="264" r="168" fill="#38BDF8" stroke={INK} strokeWidth="6" />
      <g clipPath="url(#ws_globe_clip)">
        <g transform={`translate(${contShift.toFixed(1)}, 0) scale(1.12)`}>
          <path d="M 150 205 C 185 182, 240 208, 224 256 C 210 296, 152 292, 144 252 Z" fill="#67CA6E" stroke={INK} strokeWidth="4" />
          <path d="M 275 182 C 330 168, 376 205, 360 264 C 344 316, 290 326, 276 276 Z" fill="#82D87C" stroke={INK} strokeWidth="4" />
          <path d="M 218 320 C 265 305, 315 335, 300 385 C 260 400, 212 375, 218 320 Z" fill="#67CA6E" stroke={INK} strokeWidth="4" />
          <path d="M 38 220 C 80 198, 120 232, 105 278 C 72 296, 38 272, 38 220 Z" fill="#67CA6E" stroke={INK} strokeWidth="4" />
        </g>
        {/* Cartoon cloud band */}
        <ellipse cx="220" cy="188" rx="48" ry="13" fill="#FFFFFF" opacity="0.74" />
        <ellipse cx="305" cy="322" rx="56" ry="14" fill="#FFFFFF" opacity="0.68" />
      </g>
      <circle cx="260" cy="264" r="168" fill="none" stroke={INK} strokeWidth="6" />
      {/* Orbit ring & popping location pins */}
      <ellipse
        cx="260"
        cy="264"
        rx="214"
        ry="84"
        fill="none"
        stroke="#FFFFFF"
        strokeWidth="4.5"
        strokeDasharray="14 10"
        transform={`rotate(-18 260 264)`}
      />
      <g transform={`rotate(${planeAngle.toFixed(1)} 260 264) translate(0, -196)`}>
        <path d="M -22 0 L 18 -6 L 28 0 L 18 6 Z" fill="#FF5A5F" stroke={INK} strokeWidth="3.5" />
        <polygon points="-4,-3 8,-20 14,-20 6,-3" fill="#FFD43B" stroke={INK} strokeWidth="3" />
      </g>
      {/* Cute red map pins */}
      {[
        { x: 205, y: 208 },
        { x: 315, y: 238 },
      ].map((p, i) => (
        <g key={i} transform={`translate(${p.x}, ${(p.y + Math.sin(t * 4 + i) * 5).toFixed(1)})`}>
          <circle cx="0" cy="-14" r="14" fill="#EF4444" stroke={INK} strokeWidth="3.5" />
          <polygon points="-7,-6 7,-6 0,8" fill="#EF4444" stroke={INK} strokeWidth="3" />
          <circle cx="0" cy="-14" r="5" fill="#FFFDF7" />
        </g>
      ))}
    </svg>
  );
};

export const CountryFlagCardArt: React.FC<IllustrationProps> = ({ frame, fps }) => {
  const t = frame / fps;
  const tilt = Math.sin(t * 2.2) * 3;
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <g transform={`rotate(${tilt.toFixed(1)} 260 260)`}>
        <rect x="86" y="128" width="348" height="264" rx="28" fill="#FFFDF7" stroke={INK} strokeWidth="6" />
        <rect x="108" y="150" width="304" height="156" rx="18" fill="#BAE6FD" stroke={INK} strokeWidth="4" />
        <circle cx="260" cy="228" r="56" fill="#38BDF8" stroke={INK} strokeWidth="4" />
        <path d="M 225 220 Q 260 195 295 225 Q 260 260 225 220 Z" fill="#67CA6E" stroke={INK} strokeWidth="3" />
        {/* Passport stamp circle */}
        <g transform="translate(362, 336) rotate(-14)">
          <circle cx="0" cy="0" r="34" fill="none" stroke="#EF4444" strokeWidth="4" strokeDasharray="7 4" />
          <text x="0" y="6" textAnchor="middle" fontSize="15" fontWeight="900" fill="#EF4444">PASPOR</text>
        </g>
        <rect x="114" y="330" width="180" height="22" rx="11" fill="#FFD43B" stroke={INK} strokeWidth="3.5" />
      </g>
    </svg>
  );
};

export const JapanLandmarkArt: React.FC<IllustrationProps> = ({ frame, fps }) => {
  const t = frame / fps;
  const trainX = ((t * 140) % 520) - 110;
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <defs>
        <clipPath id="ws_jp_clip">
          <rect x="20" y="28" width="480" height="464" rx="28" />
        </clipPath>
      </defs>
      <rect x="20" y="28" width="480" height="464" rx="28" fill="#B8E6FF" stroke={INK} strokeWidth="6" />
      <g clipPath="url(#ws_jp_clip)">
        <circle cx="395" cy="122" r="40" fill="#FF7B54" />
        {/* Clouds */}
        <ellipse cx="145" cy="116" rx="48" ry="18" fill="#FFFFFF" opacity="0.88" />
        {/* Mt Fuji */}
        <path d="M 48 400 L 216 184 L 304 184 L 472 400 Z" fill="#5D87C9" stroke={INK} strokeWidth="5.5" strokeLinejoin="round" />
        <path d="M 216 184 L 304 184 L 338 238 L 298 226 L 260 248 L 222 226 L 182 238 Z" fill="#FFFFFF" stroke={INK} strokeWidth="4" />
        {/* Vermilion Torii */}
        <g transform="translate(124, 290)">
          <rect x="-26" y="14" width="11" height="82" fill="#EF4444" stroke={INK} strokeWidth="3.5" />
          <rect x="15" y="14" width="11" height="82" fill="#EF4444" stroke={INK} strokeWidth="3.5" />
          <path d="M -44 10 Q 0 22 44 10 L 38 22 Q 0 28 -38 22 Z" fill="#EF4444" stroke={INK} strokeWidth="3.5" />
          <rect x="-34" y="34" width="68" height="10" fill="#EF4444" stroke={INK} strokeWidth="3" />
        </g>
        {/* Bullet train track & cute Shinkansen */}
        <rect x="16" y="370" width="488" height="20" fill="#64748B" stroke={INK} strokeWidth="4.5" />
        <g transform={`translate(${trainX.toFixed(1)}, 334)`}>
          <path d="M 0 12 L 136 12 Q 178 12 188 36 L 0 36 Z" fill="#FFFFFF" stroke={INK} strokeWidth="4" />
          <rect x="0" y="25" width="174" height="7" fill="#0EA5E9" />
          {[18, 48, 78, 108].map((x) => (
            <rect key={x} x={x} y="16" width="19" height="8" rx="2" fill="#38BDF8" stroke={INK} strokeWidth="2" />
          ))}
        </g>
        <rect x="16" y="390" width="488" height="108" fill="#67CA6E" stroke={INK} strokeWidth="4.5" />
        {/* Sakura petals */}
        {[0, 1, 2, 3, 4, 5].map((i) => {
          const sx = 65 + ((i * 82 + t * 50) % 410);
          const sy = 75 + ((i * 68 + t * 70) % 340);
          return <ellipse key={i} cx={sx} cy={sy} rx="9" ry="5.5" fill="#FFB7CE" stroke="#EC4899" strokeWidth="1.5" />;
        })}
      </g>
      <rect x="20" y="28" width="480" height="464" rx="28" fill="none" stroke={INK} strokeWidth="6" />
    </svg>
  );
};

export const IndonesiaArchipelagoArt: React.FC<IllustrationProps> = ({ frame, fps }) => {
  const t = frame / fps;
  const wave = Math.sin(t * 3) * 8;
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="260" r="196" fill="#BAE6FD" stroke={INK} strokeWidth="6" />
      <circle cx="385" cy="145" r="32" fill="#FFD43B" stroke={INK} strokeWidth="4" />
      {/* Turquoise waves */}
      <path d={`M 84 316 Q ${170 + wave} 296 260 316 T 436 316 L 420 390 Q 260 465 100 390 Z`} fill="#0EA5E9" stroke={INK} strokeWidth="4.5" />
      {/* Emerald islands + stupa */}
      <path d="M 112 316 C 145 272, 220 272, 250 316 Z" fill="#22C55E" stroke={INK} strokeWidth="4.5" />
      <path d="M 238 316 C 278 260, 355 262, 405 316 Z" fill="#16A34A" stroke={INK} strokeWidth="4.5" />
      {/* Red-white flag pennant */}
      <line x1="258" y1="210" x2="258" y2="292" stroke={INK} strokeWidth="5" strokeLinecap="round" />
      <rect x="258" y="210" width="66" height="22" fill="#EF4444" stroke={INK} strokeWidth="3.5" />
      <rect x="258" y="232" width="66" height="22" fill="#FFFFFF" stroke={INK} strokeWidth="3.5" />
    </svg>
  );
};

export const EuropeLandmarkArt: React.FC<IllustrationProps> = ({ frame, fps }) => {
  const t = frame / fps;
  const cloud = Math.sin(t * 1.4) * 14;
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="260" r="196" fill="#D7EEFF" stroke={INK} strokeWidth="6" />
      <ellipse cx={165 + cloud} cy="155" rx="44" ry="18" fill="#FFFFFF" stroke={INK} strokeWidth="3" />
      <path d="M 150 390 C 195 300, 212 200, 222 115 L 238 115 C 248 200, 265 300, 310 390 L 270 390 C 254 340, 206 340, 190 390 Z" fill="#64748B" stroke={INK} strokeWidth="5" />
      <rect x="315" y="215" width="76" height="175" fill="#FDE68A" stroke={INK} strokeWidth="5" />
      <polygon points="308,220 353,155 398,220" fill="#475569" stroke={INK} strokeWidth="4.5" />
      <circle cx="353" cy="268" r="22" fill="#FFFDF7" stroke={INK} strokeWidth="4" />
      <path d="M 96 385 L 424 385" stroke={INK} strokeWidth="6" strokeLinecap="round" />
    </svg>
  );
};

export const EgyptPyramidArt: React.FC<IllustrationProps> = ({ frame, fps }) => {
  const t = frame / fps;
  const glow = 1 + 0.05 * Math.sin(t * 3);
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="260" r="196" fill="#FCE7B2" stroke={INK} strokeWidth="6" />
      <circle cx="375" cy="148" r={36 * glow} fill="#FDE047" stroke={INK} strokeWidth="4" />
      <polygon points="98,376 232,188 366,376" fill="#F59E0B" stroke={INK} strokeWidth="5.5" strokeLinejoin="round" />
      <polygon points="232,188 366,376 285,376" fill="#D97706" opacity="0.7" />
      <polygon points="248,376 348,236 446,376" fill="#FBBF24" stroke={INK} strokeWidth="5.5" strokeLinejoin="round" />
      <rect x="86" y="376" width="348" height="24" rx="10" fill="#FCD34D" stroke={INK} strokeWidth="4.5" />
    </svg>
  );
};

export const AncientHistoryScrollArt: React.FC<IllustrationProps> = ({ frame, fps }) => {
  const t = frame / fps;
  const quillRot = -12 + Math.sin(t * 4) * 6;
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="260" r="194" fill="#FFE8C2" opacity="0.55" />
      {/* Unrolled parchment */}
      <rect x="116" y="136" width="288" height="248" rx="14" fill="#FFF3DA" stroke={INK} strokeWidth="5.5" />
      <rect x="96" y="120" width="328" height="36" rx="18" fill="#D99B66" stroke={INK} strokeWidth="5" />
      <rect x="96" y="364" width="328" height="36" rx="18" fill="#D99B66" stroke={INK} strokeWidth="5" />
      {/* Timeline lines inside scroll */}
      {[195, 238, 281, 324].map((y, i) => (
        <g key={i}>
          <circle cx="162" cy={y} r="9" fill={i === 2 ? "#EF4444" : "#F59E0B"} stroke={INK} strokeWidth="3" />
          <line x1="186" y1={y} x2={340 - (i % 2) * 45} y2={y} stroke="#854D0E" strokeWidth="10" strokeLinecap="round" opacity="0.65" />
        </g>
      ))}
      {/* Feather quill */}
      <g transform={`translate(375, 240) rotate(${quillRot.toFixed(1)})`}>
        <path d="M 0 52 Q -10 -24 28 -78 Q 48 -36 10 52 Z" fill="#38BDF8" stroke={INK} strokeWidth="4.5" />
        <line x1="6" y1="42" x2="-4" y2="76" stroke="#FFFDF7" strokeWidth="6" strokeLinecap="round" />
      </g>
    </svg>
  );
};

export const StorybookCastleArt: React.FC<IllustrationProps> = ({ frame, fps }) => {
  const t = frame / fps;
  const starY = Math.sin(t * 3.5) * 8;
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="260" r="192" fill="#FFF3DA" stroke={INK} strokeWidth="5.5" />
      {/* Rainbow arc */}
      <path d="M 130 275 A 130 130 0 0 1 390 275" fill="none" stroke="#FF7B54" strokeWidth="12" opacity="0.7" />
      <path d="M 146 275 A 114 114 0 0 1 374 275" fill="none" stroke="#FFD43B" strokeWidth="12" opacity="0.8" />
      {/* Popping storybook castle */}
      <rect x="180" y="210" width="160" height="120" fill="#FFFDF7" stroke={INK} strokeWidth="5" />
      <rect x="150" y="175" width="44" height="155" fill="#FCE7F3" stroke={INK} strokeWidth="5" />
      <polygon points="142,178 172,126 202,178" fill="#FF5A5F" stroke={INK} strokeWidth="4.5" />
      <rect x="326" y="175" width="44" height="155" fill="#FCE7F3" stroke={INK} strokeWidth="5" />
      <polygon points="318,178 348,126 378,178" fill="#FF5A5F" stroke={INK} strokeWidth="4.5" />
      <polygon points="222,210 260,136 298,210" fill="#38BDF8" stroke={INK} strokeWidth="5" />
      <path d="M 240 330 L 240 282 A 20 20 0 0 1 280 282 L 280 330 Z" fill="#D97706" stroke={INK} strokeWidth="4" />
      {/* Open storybook pages at base */}
      <path d="M 88 335 Q 174 314 260 342 Q 346 314 432 335 L 420 398 Q 340 375 260 402 Q 180 375 100 398 Z" fill="#FFFFFF" stroke={INK} strokeWidth="5.5" />
      <polygon
        points={`260,${94 + starY} 266,${106 + starY} 278,${110 + starY} 266,${114 + starY} 260,${126 + starY} 254,${114 + starY} 242,${110 + starY} 254,${106 + starY}`}
        fill="#FFD43B"
        stroke={INK}
        strokeWidth="3"
      />
    </svg>
  );
};

export const OceanShipVoyageArt: React.FC<IllustrationProps> = ({ frame, fps }) => {
  const t = frame / fps;
  const rock = Math.sin(t * 2.5) * 6;
  const bob = Math.cos(t * 2.5) * 7;
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="260" r="194" fill="#B8E7FF" stroke={INK} strokeWidth="6" />
      <circle cx="385" cy="145" r="30" fill="#FFD43B" stroke={INK} strokeWidth="4" />
      <g transform={`translate(0, ${bob.toFixed(1)}) rotate(${rock.toFixed(1)} 260 285)`}>
        <line x1="256" y1="125" x2="256" y2="295" stroke={INK} strokeWidth="8" strokeLinecap="round" />
        <path d="M 262 135 C 334 175, 344 238, 262 272 Z" fill="#FFFDF7" stroke={INK} strokeWidth="5" />
        <path d="M 250 155 C 195 190, 188 238, 250 264 Z" fill="#FF7B54" stroke={INK} strokeWidth="5" />
        <path d="M 155 292 L 365 292 L 336 346 L 184 346 Z" fill="#B45309" stroke={INK} strokeWidth="5.5" strokeLinejoin="round" />
      </g>
      <path d="M 80 342 Q 170 322 260 342 T 440 342 L 420 400 Q 260 470 100 400 Z" fill="#0EA5E9" stroke={INK} strokeWidth="5" />
    </svg>
  );
};

export const CityStreetLifeArt: React.FC<IllustrationProps> = ({ frame, fps }) => {
  const t = frame / fps;
  const sparkle = 0.8 + 0.25 * Math.sin(t * 5);
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="260" r="194" fill="#DCF4FF" stroke={INK} strokeWidth="6" />
      {/* Cute pastel shop & apartment buildings */}
      <rect x="115" y="185" width="110" height="175" rx="8" fill="#93C5FD" stroke={INK} strokeWidth="5" />
      <rect x="235" y="145" width="120" height="215" rx="8" fill="#FFFDF7" stroke={INK} strokeWidth="5" />
      <rect x="365" y="205" width="60" height="155" rx="8" fill="#FDBA74" stroke={INK} strokeWidth="5" />
      {/* Striped red-white shop awning */}
      <path d="M 225 268 L 365 268 L 375 294 L 215 294 Z" fill="#EF4444" stroke={INK} strokeWidth="4.5" />
      {/* Clean street & trees */}
      <rect x="86" y="348" width="348" height="44" rx="14" fill="#94A3B8" stroke={INK} strokeWidth="5" />
      <circle cx="132" cy="316" r="28" fill="#4ADE80" stroke={INK} strokeWidth="4.5" />
      <circle cx="395" cy="316" r="24" fill="#22C55E" stroke={INK} strokeWidth="4.5" />
      {/* Sparkles showing super clean street */}
      <polygon
        points="295,112 301,126 315,132 301,138 295,152 289,138 275,132 289,126"
        fill="#FFD43B"
        stroke={INK}
        strokeWidth="2.5"
        transform={`scale(${sparkle.toFixed(2)})`}
        style={{ transformOrigin: "295px 132px" }}
      />
    </svg>
  );
};

export const MountainVolcanoArt: React.FC<IllustrationProps> = ({ frame, fps }) => {
  const t = frame / fps;
  const puff = (t * 28) % 50;
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="260" r="194" fill="#B8E7FF" stroke={INK} strokeWidth="6" />
      <circle cx="245" cy={145 - puff * 0.5} r="22" fill="#FFFFFF" opacity="0.85" />
      <circle cx="280" cy={125 - puff * 0.6} r="26" fill="#FFFFFF" opacity="0.7" />
      <path d="M 96 382 L 222 182 L 298 182 L 424 382 Z" fill="#22C55E" stroke={INK} strokeWidth="5.5" strokeLinejoin="round" />
      <path d="M 222 182 L 298 182 L 320 225 L 278 212 L 260 232 L 240 212 L 200 225 Z" fill="#F97316" stroke={INK} strokeWidth="4" />
    </svg>
  );
};

export const MagicPocketGadgetArt: React.FC<IllustrationProps> = ({ frame, fps }) => {
  const t = frame / fps;
  const popY = Math.sin(t * 3.5) * 10;
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="260" r="196" fill="#38B6FF" stroke={INK} strokeWidth="6" />
      <ellipse cx="260" cy="306" rx="146" ry="122" fill="#FFFDF7" stroke={INK} strokeWidth="5.5" />
      {/* Magic pocket opening */}
      <path d="M 148 296 L 372 296 C 372 396, 148 396, 148 296 Z" fill="#FFFFFF" stroke={INK} strokeWidth="5.5" />
      {/* Popping items out of the pocket */}
      <g transform={`translate(0, ${popY.toFixed(1)})`}>
        {/* Mini globe */}
        <circle cx="195" cy="215" r="42" fill="#60CCFF" stroke={INK} strokeWidth="4.5" />
        <path d="M 176 208 Q 195 190 214 214 Q 192 238 176 208 Z" fill="#67CA6E" stroke={INK} strokeWidth="3" />
        {/* Bright lightbulb */}
        <path d="M 244 210 C 234 176, 286 176, 276 210 Z" fill="#FFD43B" stroke={INK} strokeWidth="4.5" />
        <rect x="249" y="210" width="22" height="12" rx="4" fill="#CBD5E1" stroke={INK} strokeWidth="3.5" />
        {/* Star spark */}
        <polygon points="325,172 334,194 358,200 334,206 325,228 316,206 292,200 316,194" fill="#FFD43B" stroke={INK} strokeWidth="4" />
      </g>
    </svg>
  );
};
