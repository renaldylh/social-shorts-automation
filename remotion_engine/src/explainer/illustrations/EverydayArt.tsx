import React from "react";
import { IllustrationProps } from "./CharacterArt";

export const WaterPipeTrapArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const wave = Math.sin(t * 3.5) * 4;
  const gasY = Math.sin(t * 2.8) * 10;

  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="260" r="196" fill={theme.accentPrimary} opacity="0.12" />
      {/* Potongan pipa S-trap transparan */}
      <path
        d="M 120 140 L 120 295 C 120 375, 220 375, 220 295 C 220 225, 325 225, 325 295 L 325 360 L 420 360"
        fill="none"
        stroke="#94A3B8"
        strokeWidth="66"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M 120 140 L 120 295 C 120 375, 220 375, 220 295 C 220 225, 325 225, 325 295 L 325 360 L 420 360"
        fill="none"
        stroke="#0F172A"
        strokeWidth="52"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      {/* Genangan air water seal di lekukan bawah */}
      <path
        d={`M 96 ${295 + wave} C 96 368, 244 368, 244 ${295 - wave} L 244 268 C 215 268, 200 285, 170 285 C 140 285, 120 268, 96 268 Z`}
        fill={theme.accentPrimary}
        opacity="0.92"
      />
      {/* Partikel gas beracun tertahan di kanan */}
      {[
        { cx: 365, cy: 342 },
        { cx: 392, cy: 364 },
        { cx: 338, cy: 318 },
      ].map((g, idx) => (
        <g key={idx} transform={`translate(${(Math.sin(t * 3 + idx) * 6).toFixed(1)}, ${gasY.toFixed(1)})`}>
          <circle cx={g.cx} cy={g.cy} r="13" fill="#4ADE80" stroke="#0F172A" strokeWidth="3" />
        </g>
      ))}
      {/* Tanda blokir merah */}
      <circle cx="282" cy="260" r="24" fill={theme.danger} stroke="#0F172A" strokeWidth="4" />
      <line x1="271" y1="249" x2="293" y2="271" stroke="#FFFFFF" strokeWidth="5" strokeLinecap="round" />
      <line x1="293" y1="249" x2="271" y2="271" stroke="#FFFFFF" strokeWidth="5" strokeLinecap="round" />
      <rect x="82" y="388" width="180" height="36" rx="18" fill={theme.accentPrimary} />
      <text x="172" y="412" textAnchor="middle" fontSize="17" fontWeight="900" fill="#0F172A">
        WATER SEAL
      </text>
    </svg>
  );
};

export const AsphaltRoadArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const truckX = 110 + ((t * 68) % 240);
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      {/* Matahari terik */}
      <circle cx="405" cy="120" r="46" fill={theme.accentWarm} />
      <circle cx="405" cy="120" r={62 + Math.sin(t * 3) * 5} fill={theme.accentWarm} opacity="0.24" />
      {/* Lapisan pondasi tanah & batu */}
      <rect x="44" y="346" width="432" height="58" rx="10" fill="#78350F" stroke="#0F172A" strokeWidth="5" />
      <rect x="44" y="310" width="432" height="40" fill="#64748B" stroke="#0F172A" strokeWidth="4" />
      {/* Lapisan aspal bergelombang */}
      <path
        d="M 44 268 Q 100 250 156 268 T 268 268 T 380 268 T 476 268 L 476 312 L 44 312 Z"
        fill="#1E293B"
        stroke="#0F172A"
        strokeWidth="5"
      />
      <line x1="70" y1="288" x2="450" y2="288" stroke={theme.accentWarm} strokeWidth="5" strokeDasharray="24 18" />
      {/* Truk berat */}
      <g transform={`translate(${truckX.toFixed(1)}, 196)`}>
        <rect x="-56" y="0" width="78" height="46" rx="8" fill={theme.accentPrimary} stroke="#0F172A" strokeWidth="4.5" />
        <path d="M 22 14 L 54 14 L 64 30 L 64 46 L 22 46 Z" fill={theme.accentWarm} stroke="#0F172A" strokeWidth="4.5" />
        <circle cx="-30" cy="52" r="14" fill="#0F172A" stroke="#CBD5E1" strokeWidth="4" />
        <circle cx="38" cy="52" r="14" fill="#0F172A" stroke="#CBD5E1" strokeWidth="4" />
      </g>
    </svg>
  );
};

export const AirplaneSkyArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const bob = Math.sin(t * 2.5) * 10;
  const cloudShift = (t * 80) % 240;
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="260" r="196" fill={theme.accentPrimary} opacity="0.16" />
      {/* Awan bergerak */}
      <g transform={`translate(${(-cloudShift).toFixed(1)}, 0)`}>
        <ellipse cx="140" cy="340" rx="58" ry="24" fill="#FFFFFF" opacity="0.65" />
        <ellipse cx="360" cy="180" rx="68" ry="26" fill="#FFFFFF" opacity="0.55" />
        <ellipse cx="560" cy="340" rx="58" ry="24" fill="#FFFFFF" opacity="0.65" />
      </g>
      <g transform={`translate(0, ${bob.toFixed(1)}) rotate(-12 260 260)`}>
        <path
          d="M 100 262 L 365 232 C 415 228, 434 252, 395 270 L 116 296 L 94 282 Z"
          fill="#F8FAFC"
          stroke="#0F172A"
          strokeWidth="6"
          strokeLinejoin="round"
        />
        <polygon points="215,248 275,155 315,158 272,244" fill={theme.accentPrimary} stroke="#0F172A" strokeWidth="5" />
        <polygon points="215,282 268,358 302,354 265,278" fill={theme.accentPrimary} stroke="#0F172A" strokeWidth="5" />
        <polygon points="105,264 78,214 114,214 134,262" fill={theme.accentWarm} stroke="#0F172A" strokeWidth="5" />
      </g>
    </svg>
  );
};

export const AcAirflowArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const waveOffset = -((t * 100) % 60);
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <rect x="86" y="130" width="348" height="114" rx="22" fill="#F8FAFC" stroke="#0F172A" strokeWidth="6" />
      <rect x="114" y="206" width="292" height="20" rx="8" fill="#334155" />
      <circle cx="386" cy="166" r="10" fill={theme.success} />
      <text x="150" y="176" fontSize="26" fontWeight="900" fill="#0F172A">18°C</text>
      {[160, 260, 360].map((x, idx) => (
        <path
          key={idx}
          d={`M ${x} 248 Q ${x - 24} 310 ${x + 12} 370 T ${x} 430`}
          fill="none"
          stroke={theme.accentPrimary}
          strokeWidth="8"
          strokeLinecap="round"
          strokeDasharray="18 14"
          strokeDashoffset={waveOffset + idx * 14}
        />
      ))}
    </svg>
  );
};

export const IceSublimationArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const shrink = 0.88 + 0.12 * Math.cos(t * 2.2);
  const vaporY = (t * 45) % 85;
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="270" r="185" fill={theme.accentPrimary} opacity="0.14" />
      <g transform={`translate(260, 300) scale(${shrink.toFixed(3)}) translate(-260, -300)`}>
        <rect x="165" y="210" width="190" height="175" rx="26" fill="#BAE6FD" stroke="#0F172A" strokeWidth="6" />
        <polygon points="185,235 245,235 185,305" fill="#FFFFFF" opacity="0.55" />
      </g>
      {[195, 260, 325].map((x, i) => (
        <circle
          key={i}
          cx={x + Math.sin(t * 3 + i) * 8}
          cy={185 - ((vaporY + i * 24) % 85)}
          r="11"
          fill="#E0F2FE"
          opacity="0.72"
        />
      ))}
    </svg>
  );
};

export const CatWaterArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const earTwitch = Math.sin(t * 4.5) * 4;
  const dropY = (t * 95) % 90;

  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="250" r="186" fill={theme.accentPrimary} opacity="0.16" />
      {/* Kucing kartun ekspresif */}
      <g transform={`translate(0, ${(Math.sin(t * 2.8) * 5).toFixed(1)})`}>
        {/* Ekor */}
        <path d="M 326 378 Q 410 342 396 276" fill="none" stroke="#FB923C" strokeWidth="26" strokeLinecap="round" />
        {/* Badan */}
        <ellipse cx="260" cy="348" rx="88" ry="86" fill="#FB923C" stroke="#0F172A" strokeWidth="6" />
        <ellipse cx="260" cy="358" rx="46" ry="56" fill="#FFEDD5" />
        {/* Telinga */}
        <polygon points="164,172 184,96 232,146" fill="#FB923C" stroke="#0F172A" strokeWidth="6" strokeLinejoin="round" transform={`rotate(${earTwitch.toFixed(1)} 190 150)`} />
        <polygon points="356,172 336,96 288,146" fill="#FB923C" stroke="#0F172A" strokeWidth="6" strokeLinejoin="round" transform={`rotate(${(-earTwitch).toFixed(1)} 330 150)`} />
        {/* Kepala */}
        <ellipse cx="260" cy="204" rx="102" ry="86" fill="#FB923C" stroke="#0F172A" strokeWidth="6" />
        {/* Mata kaget besar */}
        <circle cx="218" cy="198" r="24" fill="#FFFFFF" stroke="#0F172A" strokeWidth="4.5" />
        <circle cx="302" cy="198" r="24" fill="#FFFFFF" stroke="#0F172A" strokeWidth="4.5" />
        <circle cx="222" cy="198" r="10" fill="#0F172A" />
        <circle cx="306" cy="198" r="10" fill="#0F172A" />
        {/* Hidung & kumis */}
        <polygon points="252,222 268,222 260,234" fill="#F43F5E" />
        <path d="M 244 244 Q 260 234 276 244" fill="none" stroke="#0F172A" strokeWidth="4.5" strokeLinecap="round" />
        <line x1="150" y1="210" x2="195" y2="216" stroke="#0F172A" strokeWidth="4" strokeLinecap="round" />
        <line x1="370" y1="210" x2="325" y2="216" stroke="#0F172A" strokeWidth="4" strokeLinecap="round" />
      </g>
      {/* Tetes air jatuh */}
      {[124, 396].map((x, idx) => (
        <path
          key={idx}
          d={`M ${x} ${120 + ((dropY + idx * 42) % 90)} C ${x - 14} ${145 + ((dropY + idx * 42) % 90)}, ${x + 14} ${145 + ((dropY + idx * 42) % 90)}, ${x} ${120 + ((dropY + idx * 42) % 90)} Z`}
          fill={theme.accentPrimary}
          stroke="#0F172A"
          strokeWidth="3.5"
        />
      ))}
    </svg>
  );
};

export const OwlRotateArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const headAngle = Math.sin(t * 2.0) * 38;
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="260" r="190" fill={theme.accentPrimary} opacity="0.14" />
      {/* Busur derajat 270 */}
      <circle cx="260" cy="196" r="144" fill="none" stroke={theme.accentWarm} strokeWidth="6" strokeDasharray="620 280" strokeLinecap="round" opacity="0.55" />
      {/* Badan burung hantu diam menghadap depan */}
      <ellipse cx="260" cy="346" rx="92" ry="104" fill="#92400E" stroke="#0F172A" strokeWidth="6" />
      <ellipse cx="260" cy="356" rx="56" ry="72" fill="#FDE68A" />
      {/* Kepala berputar */}
      <g transform={`rotate(${headAngle.toFixed(1)} 260 198)`}>
        <ellipse cx="260" cy="196" rx="98" ry="82" fill="#B45309" stroke="#0F172A" strokeWidth="6" />
        <polygon points="172,140 195,98 220,136" fill="#78350F" stroke="#0F172A" strokeWidth="5" />
        <polygon points="348,140 325,98 300,136" fill="#78350F" stroke="#0F172A" strokeWidth="5" />
        <circle cx="220" cy="196" r="36" fill="#FEF3C7" stroke="#0F172A" strokeWidth="5" />
        <circle cx="300" cy="196" r="36" fill="#FEF3C7" stroke="#0F172A" strokeWidth="5" />
        <circle cx="220" cy="196" r="17" fill="#0F172A" />
        <circle cx="300" cy="196" r="17" fill="#0F172A" />
        <circle cx="226" cy="189" r="6" fill="#FFFFFF" />
        <circle cx="306" cy="189" r="6" fill="#FFFFFF" />
        <polygon points="248,214 272,214 260,238" fill={theme.accentWarm} stroke="#0F172A" strokeWidth="4" />
      </g>
    </svg>
  );
};

export const AntColonyArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const march = (t * 60) % 120;
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="260" r="185" fill={theme.accentWarm} opacity="0.14" />
      <path d="M 55 340 Q 260 280 465 340" fill="none" stroke={theme.accentPrimary} strokeWidth="6" strokeDasharray="16 12" />
      {[0, 1, 2].map((i) => {
        const x = 110 + ((i * 125 + march) % 320);
        const y = 304 - Math.sin((x / 520) * Math.PI) * 28;
        return (
          <g key={i} transform={`translate(${x.toFixed(1)}, ${y.toFixed(1)})`}>
            <ellipse cx="-24" cy="0" rx="16" ry="12" fill="#B91C1C" stroke="#0F172A" strokeWidth="4" />
            <ellipse cx="0" cy="-2" rx="12" ry="9" fill="#DC2626" stroke="#0F172A" strokeWidth="4" />
            <circle cx="18" cy="-4" r="11" fill="#EF4444" stroke="#0F172A" strokeWidth="4" />
            <line x1="25" y1="-12" x2="36" y2="-24" stroke="#0F172A" strokeWidth="3" strokeLinecap="round" />
          </g>
        );
      })}
    </svg>
  );
};

export const ClockTimeArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const minAng = t * 120;
  const hourAng = t * 18;
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="260" r="180" fill={theme.accentPrimary} stroke="#0F172A" strokeWidth="8" />
      <circle cx="260" cy="260" r="152" fill="#F8FAFC" stroke="#0F172A" strokeWidth="5" />
      {[0, 30, 60, 90, 120, 150, 180, 210, 240, 270, 300, 330].map((a) => (
        <line key={a} x1="260" y1="122" x2="260" y2="136" stroke="#334155" strokeWidth="5" strokeLinecap="round" transform={`rotate(${a} 260 260)`} />
      ))}
      <line x1="260" y1="260" x2="260" y2="175" stroke="#0F172A" strokeWidth="10" strokeLinecap="round" transform={`rotate(${hourAng.toFixed(1)} 260 260)`} />
      <line x1="260" y1="260" x2="260" y2="140" stroke={theme.danger} strokeWidth="7" strokeLinecap="round" transform={`rotate(${minAng.toFixed(1)} 260 260)`} />
      <circle cx="260" cy="260" r="14" fill={theme.accentWarm} stroke="#0F172A" strokeWidth="4" />
    </svg>
  );
};

export const FireHeatArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const flicker = 1 + 0.06 * Math.sin(t * 9.5);
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="285" r={175 * flicker} fill="#F97316" opacity="0.24" />
      <g transform={`translate(260, 390) scale(1, ${flicker.toFixed(3)}) translate(-260, -390)`}>
        <path
          d="M 260 95 C 330 165, 376 238, 366 312 C 356 382, 304 416, 260 416 C 206 416, 154 378, 154 306 C 154 242, 194 188, 224 148 C 228 184, 248 192, 260 95 Z"
          fill="#F97316"
          stroke="#0F172A"
          strokeWidth="6"
        />
        <path
          d="M 260 198 C 296 244, 316 286, 310 332 C 304 374, 276 392, 260 392 C 234 392, 210 368, 210 326 C 210 282, 236 246, 260 198 Z"
          fill={theme.accentWarm}
        />
      </g>
    </svg>
  );
};
