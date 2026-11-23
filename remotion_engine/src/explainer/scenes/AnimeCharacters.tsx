import React from "react";
import { interpolate } from "remotion";

const INK = "#2C2220";

export type TabbyMode =
  | "panic_jump"
  | "shiver_towel"
  | "soaked_droopy"
  | "agile_leap"
  | "ear_twitch_closeup"
  | "cozy_purr";

/** Kucing oranye cel-shaded 2-tone dengan rim highlight, squash-stretch, kedipan mata & 6 mode aksi */
export const AnimeTabbyCat: React.FC<{
  mode: TabbyMode;
  t: number;
  x?: number;
  y?: number;
  scale?: number;
}> = ({ mode, t, x = 540, y = 920, scale = 1 }) => {
  const blinkPhase = (t * 0.42) % 1;
  const isBlinking = mode !== "panic_jump" && mode !== "cozy_purr" && blinkPhase > 0.92 && blinkPhase < 0.97;

  let sx = 1;
  let sy = 1;
  let rot = 0;
  let dy = 0;
  let dx = 0;

  if (mode === "panic_jump") {
    const cycle = Math.abs(Math.sin(t * 5.2));
    dy = -cycle * 85;
    sx = 0.92 + (1 - cycle) * 0.16;
    sy = 1.09 - (1 - cycle) * 0.16;
    rot = Math.sin(t * 14) * 5;
  } else if (mode === "shiver_towel") {
    dx = Math.sin(t * 42) * 5;
    dy = Math.sin(t * 6) * 4;
  } else if (mode === "soaked_droopy") {
    dy = 22 + Math.sin(t * 2.4) * 5;
    sx = 1.05;
    sy = 0.95;
  } else if (mode === "agile_leap") {
    const arc = (t * 0.85) % 1;
    dx = interpolate(arc, [0, 1], [-120, 120]);
    dy = -Math.sin(arc * Math.PI) * 140;
    rot = interpolate(arc, [0, 0.5, 1], [-18, -4, 16]);
    sx = 1.08;
    sy = 0.94;
  } else if (mode === "ear_twitch_closeup") {
    dy = Math.sin(t * 2.8) * 6;
    rot = Math.sin(t * 9) * 2.5;
  } else {
    // cozy_purr
    const breath = 1 + 0.03 * Math.sin(t * 2.6);
    sx = breath;
    sy = 2 - breath;
    dy = Math.sin(t * 2.6) * 4;
  }

  const furMain = mode === "soaked_droopy" ? "#EA580C" : "#FB923C";
  const furShadow = mode === "soaked_droopy" ? "#9A3412" : "#DC6814";
  const furRim = mode === "soaked_droopy" ? "#FDBA74" : "#FFEDD5";
  const tailSwing = mode === "panic_jump" ? Math.sin(t * 18) * 18 : Math.sin(t * 3.8) * 12;
  const earTwitch = mode === "ear_twitch_closeup" ? Math.sin(t * 24) * 10 : mode === "soaked_droopy" ? 34 : 0;

  return (
    <g
      transform={`translate(${(x + dx).toFixed(1)}, ${(y + dy).toFixed(1)}) rotate(${rot.toFixed(1)}) scale(${(
        scale * sx
      ).toFixed(3)}, ${(scale * sy).toFixed(3)})`}
    >
      {/* Ekor mengembang / lepek */}
      <g transform={`rotate(${tailSwing.toFixed(1)} 95 75)`}>
        <path
          d={
            mode === "soaked_droopy"
              ? "M 95 75 C 165 95, 195 160, 170 205"
              : mode === "panic_jump"
              ? "M 95 75 C 235 30, 260 -115, 185 -165"
              : "M 95 75 C 210 55, 225 -55, 178 -98"
          }
          fill="none"
          stroke={furMain}
          strokeWidth={mode === "soaked_droopy" ? "22" : "38"}
          strokeLinecap="round"
        />
        <path
          d={
            mode === "soaked_droopy"
              ? "M 95 75 C 165 95, 195 160, 170 205"
              : mode === "panic_jump"
              ? "M 95 75 C 235 30, 260 -115, 185 -165"
              : "M 95 75 C 210 55, 225 -55, 178 -98"
          }
          fill="none"
          stroke={INK}
          strokeWidth="6.5"
          strokeLinecap="round"
        />
      </g>

      {/* Badan dengan cel shading 2-tone + rim light */}
      <ellipse cx="0" cy="52" rx="122" ry="108" fill={furMain} stroke={INK} strokeWidth="6.5" />
      <path d="M -98 118 C -25 164, 92 146, 118 60 C 98 124, -18 148, -98 118 Z" fill={furShadow} opacity="0.62" />
      <ellipse cx="0" cy="70" rx="68" ry="74" fill="#FFF7ED" />

      {/* Handuk pembungkus saat menggigil */}
      {mode === "shiver_towel" && (
        <g>
          <path
            d="M -126 -15 Q 0 24 126 -15 L 140 128 Q 0 164 -140 128 Z"
            fill="#F8FAFC"
            stroke={INK}
            strokeWidth="6"
            strokeLinejoin="round"
          />
          <path d="M -132 48 Q 0 80 132 48" fill="none" stroke="#38BDF8" strokeWidth="14" opacity="0.55" />
        </g>
      )}

      {/* Kaki & tangan */}
      {mode !== "shiver_towel" && (
        <>
          <ellipse cx="-122" cy="22" rx="26" ry="44" fill={furMain} stroke={INK} strokeWidth="5.5" transform="rotate(-38 -122 22)" />
          <ellipse cx="122" cy="22" rx="26" ry="44" fill={furMain} stroke={INK} strokeWidth="5.5" transform="rotate(38 122 22)" />
          <ellipse cx="-82" cy="146" rx="34" ry="22" fill="#FFF7ED" stroke={INK} strokeWidth="5" />
          <ellipse cx="82" cy="146" rx="34" ry="22" fill="#FFF7ED" stroke={INK} strokeWidth="5" />
        </>
      )}

      {/* Telinga kiri & kanan (turun saat basah atau berkedut saat ear_twitch) */}
      <g transform={`rotate(${(-earTwitch).toFixed(1)} -72 -118)`}>
        <polygon points="-110,-92 -88,-212 -14,-130" fill={furMain} stroke={INK} strokeWidth="6.5" strokeLinejoin="round" />
        <polygon points="-88,-112 -74,-180 -32,-128" fill="#FDA4AF" />
      </g>
      <g transform={`rotate(${earTwitch.toFixed(1)} 72 -118)`}>
        <polygon points="110,-92 88,-212 14,-130" fill={furMain} stroke={INK} strokeWidth="6.5" strokeLinejoin="round" />
        <polygon points="88,-112 74,-180 32,-128" fill="#FDA4AF" />
      </g>

      {/* Kepala cel-shaded + rim highlight atas */}
      <ellipse cx="0" cy="-68" rx="124" ry="100" fill={furMain} stroke={INK} strokeWidth="6.5" />
      <path d="M -78 -136 Q 0 -164 78 -136" fill="none" stroke={furRim} strokeWidth="10" strokeLinecap="round" opacity="0.72" />
      {/* Garis belang dahi */}
      <path d="M 0 -164 L 0 -124 M -26 -156 L -18 -122 M 26 -156 L 18 -122" stroke="#9A3412" strokeWidth="9" strokeLinecap="round" />

      {/* Mata ekspresif sesuai mode */}
      {mode === "cozy_purr" ? (
        <>
          <path d="M -68 -74 Q -46 -98 -24 -74" fill="none" stroke={INK} strokeWidth="7" strokeLinecap="round" />
          <path d="M 24 -74 Q 46 -98 68 -74" fill="none" stroke={INK} strokeWidth="7" strokeLinecap="round" />
          <ellipse cx="-78" cy="-48" rx="18" ry="10" fill="#FB7185" opacity="0.55" />
          <ellipse cx="78" cy="-48" rx="18" ry="10" fill="#FB7185" opacity="0.55" />
        </>
      ) : isBlinking ? (
        <>
          <line x1="-70" y1="-74" x2="-22" y2="-74" stroke={INK} strokeWidth="6.5" strokeLinecap="round" />
          <line x1="22" y1="-74" x2="70" y2="-74" stroke={INK} strokeWidth="6.5" strokeLinecap="round" />
        </>
      ) : (
        <>
          <circle cx="-46" cy="-76" r={mode === "panic_jump" ? 32 : 26} fill="#FFFFFF" stroke={INK} strokeWidth="5" />
          <circle cx="46" cy="-76" r={mode === "panic_jump" ? 32 : 26} fill="#FFFFFF" stroke={INK} strokeWidth="5" />
          <circle cx={-45 + Math.sin(t * 7) * 3} cy="-76" r={mode === "panic_jump" ? 9 : 13} fill={INK} />
          <circle cx={45 + Math.sin(t * 7) * 3} cy="-76" r={mode === "panic_jump" ? 9 : 13} fill={INK} />
          <circle cx="-51" cy="-83" r="5" fill="#FFFFFF" />
          <circle cx="39" cy="-83" r="5" fill="#FFFFFF" />
          {mode === "soaked_droopy" && (
            <>
              <line x1="-74" y1="-98" x2="-20" y2="-86" stroke={INK} strokeWidth="6" strokeLinecap="round" />
              <line x1="74" y1="-98" x2="20" y2="-86" stroke={INK} strokeWidth="6" strokeLinecap="round" />
            </>
          )}
        </>
      )}

      {/* Hidung, mulut, & kumis */}
      <polygon points="-9,-42 9,-42 0,-30" fill="#FB7185" stroke={INK} strokeWidth="3" />
      {mode === "panic_jump" || mode === "soaked_droopy" ? (
        <ellipse cx="0" cy="-12" rx="22" ry={mode === "panic_jump" ? 20 : 12} fill="#BE123C" stroke={INK} strokeWidth="4.5" />
      ) : (
        <path d="M -20 -18 Q -10 -4 0 -16 Q 10 -4 20 -18" fill="none" stroke={INK} strokeWidth="5" strokeLinecap="round" />
      )}
      <line x1="-88" y1="-54" x2="-155" y2="-66" stroke={INK} strokeWidth="4.2" strokeLinecap="round" />
      <line x1="-88" y1="-34" x2="-155" y2="-30" stroke={INK} strokeWidth="4.2" strokeLinecap="round" />
      <line x1="88" y1="-54" x2="155" y2="-66" stroke={INK} strokeWidth="4.2" strokeLinecap="round" />
      <line x1="88" y1="-34" x2="155" y2="-30" stroke={INK} strokeWidth="4.2" strokeLinecap="round" />

      {/* Tetes air menetes di badan jika soaked_droopy */}
      {mode === "soaked_droopy" &&
        [-68, 0, 70].map((tx, idx) => {
          const dropY = 85 + ((t * 145 + idx * 42) % 95);
          return (
            <path
              key={idx}
              d={`M ${tx} ${dropY} C ${tx - 10} ${dropY + 20}, ${tx + 10} ${dropY + 20}, ${tx} ${dropY} Z`}
              fill="#38BDF8"
              stroke="#0369A1"
              strokeWidth="2.5"
            />
          );
        })}
    </g>
  );
};

/** Kucing gurun Afrika (Felis lybica) cel-shaded ramping dengan siklus lari 4 kaki halus */
export const AnimeDesertWildcat: React.FC<{ t: number; x: number; y: number; scale?: number }> = ({
  t,
  x,
  y,
  scale = 1,
}) => {
  const phase = t * 11;
  const frontA = Math.sin(phase) * 34;
  const backA = -Math.sin(phase + 0.5) * 34;
  const bodyBob = -Math.abs(Math.cos(phase)) * 18;
  const bodyStretch = 1 + Math.sin(phase * 2) * 0.06;

  return (
    <g transform={`translate(${x.toFixed(1)}, ${(y + bodyBob).toFixed(1)}) scale(${scale})`}>
      <ellipse cx="0" cy={112 - bodyBob * 0.7} rx="125" ry="20" fill="rgba(120, 53, 15, 0.28)" />
      {/* Ekor panjang melambai */}
      <path
        d={`M -92 0 Q -165 ${(Math.sin(t * 8) * 28 - 22).toFixed(1)} -205 ${(Math.cos(t * 8) * 22 - 48).toFixed(1)}`}
        fill="none"
        stroke="#F5B041"
        strokeWidth="22"
        strokeLinecap="round"
      />
      <path
        d={`M -92 0 Q -165 ${(Math.sin(t * 8) * 28 - 22).toFixed(1)} -205 ${(Math.cos(t * 8) * 22 - 48).toFixed(1)}`}
        fill="none"
        stroke={INK}
        strokeWidth="5.5"
        strokeLinecap="round"
      />
      {/* Kaki belakang & depan dengan sudut lari artikulasi */}
      <line x1="-68" y1="22" x2={-78 + backA} y2="104" stroke="#C87F24" strokeWidth="20" strokeLinecap="round" />
      <line x1="68" y1="22" x2={78 - frontA} y2="104" stroke="#C87F24" strokeWidth="20" strokeLinecap="round" />

      {/* Badan ramping merenggang-menguncup */}
      <ellipse cx="0" cy="0" rx={112 * bodyStretch} ry={52 / bodyStretch} fill="#F8C471" stroke={INK} strokeWidth="6" />
      <path d="M -85 26 Q 0 54 88 22" fill="none" stroke="#D98B2B" strokeWidth="14" strokeLinecap="round" opacity="0.6" />

      {/* Kaki depan utama */}
      <line x1="-45" y1="26" x2={-52 - backA} y2="108" stroke="#F8C471" strokeWidth="20" strokeLinecap="round" />
      <line x1="45" y1="26" x2={58 + frontA} y2="108" stroke="#F8C471" strokeWidth="20" strokeLinecap="round" />

      {/* Kepala & telinga gurun besar */}
      <g transform={`translate(106, -34) rotate(${(Math.sin(phase) * 4).toFixed(1)})`}>
        <polygon points="-24,-22 0,-95 24,-28" fill="#E59838" stroke={INK} strokeWidth="5.5" strokeLinejoin="round" />
        <polygon points="8,-26 36,-92 48,-22" fill="#F8C471" stroke={INK} strokeWidth="5.5" strokeLinejoin="round" />
        <ellipse cx="0" cy="0" rx="52" ry="44" fill="#F8C471" stroke={INK} strokeWidth="6" />
        <circle cx="18" cy="-8" r="10" fill="#FEF08A" stroke={INK} strokeWidth="3.5" />
        <circle cx="20" cy="-8" r="4.5" fill={INK} />
        <polygon points="44,0 54,4 46,12" fill="#FB7185" stroke={INK} strokeWidth="2.5" />
      </g>
    </g>
  );
};

/** Kucing Turkish Van berkacamata renang + anak harimau berenang gembira di laguna */
export const AnimeSwimmingCats: React.FC<{ t: number }> = ({ t }) => {
  const swimX = 610 + Math.sin(t * 2.1) * 95;
  const waveY = Math.sin(t * 3.8) * 12;
  const paddle = Math.sin(t * 9) * 14;

  return (
    <g>
      {/* Anak harimau belang lucu mendayung di kiri */}
      <g transform={`translate(${(255 + Math.cos(t * 1.9) * 35).toFixed(1)}, ${(1020 - waveY * 0.7).toFixed(1)})`}>
        <circle cx="-54" cy="-76" r="24" fill="#F97316" stroke={INK} strokeWidth="5" />
        <circle cx="54" cy="-76" r="24" fill="#F97316" stroke={INK} strokeWidth="5" />
        <ellipse cx="0" cy="-26" rx="84" ry="70" fill="#FB923C" stroke={INK} strokeWidth="6" />
        {/* Belang harimau */}
        <path d="M 0 -94 L 0 -66 M -36 -74 L -24 -52 M 36 -74 L 24 -52" stroke={INK} strokeWidth="7" strokeLinecap="round" />
        <path d="M -38 -26 Q -28 -38 -18 -26" fill="none" stroke={INK} strokeWidth="6" strokeLinecap="round" />
        <path d="M 18 -26 Q 28 -38 38 -26" fill="none" stroke={INK} strokeWidth="6" strokeLinecap="round" />
        <path d="M -20 4 Q 0 24 20 4" fill="none" stroke={INK} strokeWidth="5.5" strokeLinecap="round" />
        {/* Riak air putih di sekitar harimau */}
        <ellipse cx="0" cy="40" rx="115" ry="18" fill="none" stroke="#FFFFFF" strokeWidth="6" opacity="0.72" />
      </g>

      {/* Kucing Turkish Van putih bersih pakai kacamata renang berenang bebas */}
      <g transform={`translate(${swimX.toFixed(1)}, ${(975 + waveY * 0.85).toFixed(1)}) rotate(${(Math.sin(t * 2.5) * 4).toFixed(1)})`}>
        <ellipse cx="0" cy="36" rx="140" ry="62" fill="#FFFDF7" stroke={INK} strokeWidth="6" />
        {/* Kaki mendayung */}
        <ellipse cx="-95" cy={56 + paddle} rx="32" ry="18" fill="#FFFDF7" stroke={INK} strokeWidth="5" />
        <ellipse cx="95" cy={56 - paddle} rx="32" ry="18" fill="#FFFDF7" stroke={INK} strokeWidth="5" />
        {/* Kepala + telinga oranye khas Turkish Van */}
        <polygon points="-76,-65 -98,-156 -22,-102" fill="#F97316" stroke={INK} strokeWidth="6" strokeLinejoin="round" />
        <polygon points="76,-65 98,-156 22,-102" fill="#F97316" stroke={INK} strokeWidth="6" strokeLinejoin="round" />
        <ellipse cx="0" cy="-42" rx="98" ry="82" fill="#FFFDF7" stroke={INK} strokeWidth="6" />
        {/* Kacamata renang cyan berkilau */}
        <rect x="-74" y="-72" width="60" height="44" rx="18" fill="#38BDF8" stroke={INK} strokeWidth="5" />
        <rect x="14" y="-72" width="60" height="44" rx="18" fill="#38BDF8" stroke={INK} strokeWidth="5" />
        <line x1="-58" y1="-60" x2="-34" y2="-44" stroke="#FFFFFF" strokeWidth="5" strokeLinecap="round" opacity="0.8" />
        <line x1="30" y1="-60" x2="54" y2="-44" stroke="#FFFFFF" strokeWidth="5" strokeLinecap="round" opacity="0.8" />
        <line x1="-14" y1="-50" x2="14" y2="-50" stroke={INK} strokeWidth="6" />
        <path d="M -22 -8 Q 0 18 22 -8" fill="none" stroke={INK} strokeWidth="5.5" strokeLinecap="round" />
        {/* Lingkaran riak air & cipratan */}
        <ellipse cx="0" cy="72" rx="185" ry="26" fill="none" stroke="#E0F2FE" strokeWidth="7" opacity="0.82" />
      </g>
    </g>
  );
};

export type OwlMode = "rotate_270" | "closeup_eyes" | "wings_spread" | "sleepy_happy";

/** Burung hantu cel-shaded detail dengan kepala berputar 0°->270°, bulu dada berlapis, & sayap mengembang */
export const AnimeHornedOwl: React.FC<{
  mode: OwlMode;
  t: number;
  x?: number;
  y?: number;
  scale?: number;
  headDeg?: number;
}> = ({ mode, t, x = 540, y = 960, scale = 1, headDeg }) => {
  const phase = (Math.sin(t * 1.45 - Math.PI / 2) + 1) / 2;
  const computedHeadDeg = headDeg ?? (mode === "rotate_270" ? phase * 270 : mode === "wings_spread" ? Math.sin(t * 2) * 18 : 0);
  const wingFlap = mode === "wings_spread" ? Math.sin(t * 5.2) * 14 : 0;
  const blink = (t * 0.38) % 1 > 0.93;

  return (
    <g transform={`translate(${x}, ${y}) scale(${scale})`}>
      {/* Sayap megah mengembang saat wings_spread */}
      {mode === "wings_spread" && (
        <>
          <g transform={`rotate(${(-12 + wingFlap).toFixed(1)} -120 -10)`}>
            <path
              d="M -110 -20 C -260 -130, -340 -20, -290 85 C -235 125, -145 85, -100 45 Z"
              fill="#92400E"
              stroke={INK}
              strokeWidth="6.5"
              strokeLinejoin="round"
            />
          </g>
          <g transform={`rotate(${(12 - wingFlap).toFixed(1)} 120 -10)`}>
            <path
              d="M 110 -20 C 260 -130, 340 -20, 290 85 C 235 125, 145 85, 100 45 Z"
              fill="#92400E"
              stroke={INK}
              strokeWidth="6.5"
              strokeLinejoin="round"
            />
          </g>
        </>
      )}

      {/* Badan cel-shaded bertengger tegak */}
      <ellipse cx="0" cy="25" rx="142" ry="182" fill="#9A4816" stroke={INK} strokeWidth="7" />
      <path d="M -98 158 C -20 212, 118 190, 134 55 C 102 150, -18 178, -98 158 Z" fill="#7C340C" opacity="0.58" />
      <ellipse cx="0" cy="54" rx="92" ry="132" fill="#FDE68A" />
      <path d="M -42 15 Q 0 38 42 15 M -48 62 Q 0 88 48 62 M -38 110 Q 0 132 38 110" fill="none" stroke="#B45309" strokeWidth="5.5" strokeLinecap="round" />
      {/* Cakar kuning cengkram dahan */}
      <path d="M -55 196 L -70 230 M -38 198 L -38 233 M 38 198 L 38 233 M 55 196 L 70 230" stroke="#F59E0B" strokeWidth="14" strokeLinecap="round" />

      {/* Kepala burung hantu berputar bebas */}
      <g transform={`translate(0, -195) rotate(${computedHeadDeg.toFixed(1)})`}>
        <polygon points="-108,-88 -148,-168 -44,-120" fill="#78350F" stroke={INK} strokeWidth="6" strokeLinejoin="round" />
        <polygon points="108,-88 148,-168 44,-120" fill="#78350F" stroke={INK} strokeWidth="6" strokeLinejoin="round" />
        <ellipse cx="0" cy="0" rx="142" ry="120" fill="#B45309" stroke={INK} strokeWidth="7" />
        <path d="M -92 -82 Q 0 -116 92 -82" fill="none" stroke="#F59E0B" strokeWidth="8" strokeLinecap="round" opacity="0.45" />
        {/* Cakram wajah emas krem */}
        <circle cx="-52" cy="-8" r="46" fill="#FEF3C7" stroke={INK} strokeWidth="5" />
        <circle cx="52" cy="-8" r="46" fill="#FEF3C7" stroke={INK} strokeWidth="5" />
        {mode === "sleepy_happy" ? (
          <>
            <path d="M -76 -10 Q -52 -30 -28 -10" fill="none" stroke={INK} strokeWidth="6.5" strokeLinecap="round" />
            <path d="M 28 -10 Q 52 -30 76 -10" fill="none" stroke={INK} strokeWidth="6.5" strokeLinecap="round" />
          </>
        ) : blink ? (
          <>
            <line x1="-80" y1="-8" x2="-24" y2="-8" stroke={INK} strokeWidth="6.5" strokeLinecap="round" />
            <line x1="24" y1="-8" x2="80" y2="-8" stroke={INK} strokeWidth="6.5" strokeLinecap="round" />
          </>
        ) : (
          <>
            <circle cx="-52" cy="-8" r="30" fill="#FACC15" stroke={INK} strokeWidth="4" />
            <circle cx="52" cy="-8" r="30" fill="#FACC15" stroke={INK} strokeWidth="4" />
            <circle cx="-52" cy="-8" r="14" fill={INK} />
            <circle cx="52" cy="-8" r="14" fill={INK} />
            <circle cx="-59" cy="-16" r="6" fill="#FFFFFF" />
            <circle cx="45" cy="-16" r="6" fill="#FFFFFF" />
          </>
        )}
        <polygon points="-16,22 16,22 0,56" fill="#F97316" stroke={INK} strokeWidth="4.5" strokeLinejoin="round" />
      </g>
    </g>
  );
};

/** Insinyur / pekerja Mesir kuno bergaji membawa gulungan cetak biru & roti hadiah */
export const AnimeEgyptEngineer: React.FC<{ t: number; x: number; y: number; scale?: number }> = ({
  t,
  x,
  y,
  scale = 1,
}) => {
  const bob = Math.sin(t * 3.4) * 8;
  return (
    <g transform={`translate(${x}, ${(y + bob).toFixed(1)}) scale(${scale})`}>
      {/* Badan & kain linen putih */}
      <ellipse cx="0" cy="40" rx="68" ry="88" fill="#D98A4E" stroke={INK} strokeWidth="6" />
      <polygon points="-62,55 62,55 76,140 -76,140" fill="#FFFDF7" stroke={INK} strokeWidth="6" strokeLinejoin="round" />
      {/* Kalung emas Wesekh Mesir */}
      <path d="M -46 -32 Q 0 18 46 -32" fill="none" stroke="#FACC15" strokeWidth="22" strokeLinecap="round" />
      <path d="M -46 -32 Q 0 18 46 -32" fill="none" stroke={INK} strokeWidth="4" strokeLinecap="round" opacity="0.35" />

      {/* Kepala + penutup kepala nemes */}
      <path d="M -68 -135 Q 0 -185 68 -135 L 82 -26 L -82 -26 Z" fill="#1D4ED8" stroke={INK} strokeWidth="6" strokeLinejoin="round" />
      <line x1="-68" y1="-112" x2="68" y2="-112" stroke="#FACC15" strokeWidth="10" />
      <circle cx="0" cy="-82" r="54" fill="#E09456" stroke={INK} strokeWidth="6" />
      <circle cx="-18" cy="-86" r="7" fill={INK} />
      <circle cx="18" cy="-86" r="7" fill={INK} />
      <path d="M -16 -62 Q 0 -46 16 -62" fill="none" stroke={INK} strokeWidth="5" strokeLinecap="round" />

      {/* Gulungan papirus cetak biru di tangan kanan */}
      <g transform="translate(88, 12) rotate(-14)">
        <rect x="-26" y="-58" width="52" height="116" rx="14" fill="#FEF3C7" stroke={INK} strokeWidth="5" />
        <polygon points="-14,10 0,-22 14,10" fill="#F59E0B" stroke={INK} strokeWidth="3" />
      </g>
      {/* Kantong koin gaji & roti di tangan kiri */}
      <g transform="translate(-88, 18)">
        <circle cx="0" cy="0" r="32" fill="#FDE047" stroke={INK} strokeWidth="5" />
        <text x="0" y="10" textAnchor="middle" fontSize="30" fontWeight="900" fill="#854D0E">💰</text>
      </g>
    </g>
  );
};

/** Piring terbang UFO komikal bergoyang untuk panel Mitos */
export const AnimeUfoAlien: React.FC<{ t: number; x: number; y: number; scale?: number }> = ({
  t,
  x,
  y,
  scale = 1,
}) => {
  const hover = Math.sin(t * 3.8) * 16;
  const tilt = Math.sin(t * 2.5) * 6;
  return (
    <g transform={`translate(${x}, ${(y + hover).toFixed(1)}) rotate(${tilt.toFixed(1)}) scale(${scale})`}>
      {/* Sinar traktor hijau transparan */}
      <polygon points="-55,35 55,35 125,210 -125,210" fill="#4ADE80" opacity="0.28" />
      {/* Kubah kaca & alien kecil lucu */}
      <path d="M -68 -10 C -68 -95, 68 -95, 68 -10 Z" fill="#A5F3FC" stroke={INK} strokeWidth="6" />
      <circle cx="0" cy="-38" r="24" fill="#4ADE80" stroke={INK} strokeWidth="4.5" />
      <circle cx="-9" cy="-42" r="5" fill={INK} />
      <circle cx="9" cy="-42" r="5" fill={INK} />
      {/* Piring metalik */}
      <ellipse cx="0" cy="12" rx="135" ry="38" fill="#CBD5E1" stroke={INK} strokeWidth="6.5" />
      {[-80, -30, 30, 80].map((lx, i) => (
        <circle key={i} cx={lx} cy="16" r="10" fill={i % 2 === 0 ? "#FACC15" : "#FB7185"} stroke={INK} strokeWidth="3" />
      ))}
    </g>
  );
};
