import React from "react";
import { IllustrationProps } from "./CharacterArt";

export const BrainNetworkArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const pulse = 1 + 0.03 * Math.sin(t * 3.0);
  const sigOffset = -((t * 90) % 160);

  const nodes = [
    { x: 185, y: 205 },
    { x: 255, y: 170 },
    { x: 325, y: 200 },
    { x: 215, y: 265 },
    { x: 295, y: 258 },
    { x: 355, y: 270 },
  ];
  const edges = [
    [0, 1],
    [1, 2],
    [0, 3],
    [1, 3],
    [1, 4],
    [2, 4],
    [2, 5],
    [3, 4],
    [4, 5],
  ];

  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <defs>
        <radialGradient id="brainGlow" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor={theme.accentSecondary} stopOpacity="0.35" />
          <stop offset="100%" stopColor={theme.accentSecondary} stopOpacity="0" />
        </radialGradient>
        <linearGradient id="brainBody" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#F472B6" />
          <stop offset="100%" stopColor="#A855F7" />
        </linearGradient>
      </defs>
      <circle cx="260" cy="255" r={195 * pulse} fill="url(#brainGlow)" />
      <ellipse cx="260" cy="435" rx="135" ry="18" fill="#020617" opacity="0.45" />

      {/* Batang otak */}
      <path
        d="M 244 330 L 244 402 C 244 415, 286 415, 286 402 L 286 330 Z"
        fill="#DB2777"
        stroke="#0F172A"
        strokeWidth="5"
      />
      {/* Lobus utama otak */}
      <path
        d="M 140 250 C 120 180, 178 118, 255 122 C 336 122, 398 178, 386 248 C 402 292, 368 345, 310 342 C 282 356, 232 356, 206 338 C 154 342, 122 296, 140 250 Z"
        fill="url(#brainBody)"
        stroke="#0F172A"
        strokeWidth="6"
      />
      {/* Lipatan korteks */}
      <path
        d="M 168 232 Q 198 186 242 206 M 266 154 Q 294 188 264 222 M 310 162 Q 354 186 340 232 M 182 298 Q 222 276 254 306 M 286 302 Q 332 288 352 260"
        fill="none"
        stroke="#831843"
        strokeOpacity="0.45"
        strokeWidth="6"
        strokeLinecap="round"
      />
      {/* Koneksi saraf bercahaya */}
      {edges.map(([a, b], i) => (
        <g key={i}>
          <line
            x1={nodes[a].x}
            y1={nodes[a].y}
            x2={nodes[b].x}
            y2={nodes[b].y}
            stroke={theme.accentPrimary}
            strokeOpacity="0.35"
            strokeWidth="3.5"
          />
          <line
            x1={nodes[a].x}
            y1={nodes[a].y}
            x2={nodes[b].x}
            y2={nodes[b].y}
            stroke={theme.accentWarm}
            strokeWidth="3.5"
            strokeDasharray="12 28"
            strokeDashoffset={sigOffset + i * 16}
            strokeLinecap="round"
          />
        </g>
      ))}
      {nodes.map((n, idx) => {
        const nr = 8 + 2.5 * Math.sin(t * 5 + idx);
        return (
          <g key={idx}>
            <circle cx={n.x} cy={n.y} r={nr + 5} fill={theme.accentPrimary} opacity="0.3" />
            <circle cx={n.x} cy={n.y} r={nr} fill={theme.accentWarm} stroke="#0F172A" strokeWidth="3" />
          </g>
        );
      })}
    </svg>
  );
};

export const DoorwayPortalArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const walkX = 112 + ((t * 55) % 290);
  const crossRatio = Math.max(0, Math.min(1, (walkX - 220) / 80));
  const bubbleRise = (t * 42) % 90;

  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <defs>
        <linearGradient id="doorLeft" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#1E3A8A" />
          <stop offset="100%" stopColor="#0F172A" />
        </linearGradient>
        <linearGradient id="doorRight" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#0F766E" />
          <stop offset="100%" stopColor="#064E3B" />
        </linearGradient>
        <linearGradient id="portalLight" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor={theme.accentWarm} stopOpacity="0.9" />
          <stop offset="100%" stopColor={theme.accentPrimary} stopOpacity="0.4" />
        </linearGradient>
      </defs>

      {/* Latar dua ruangan kontras */}
      <rect x="44" y="100" width="216" height="310" rx="22" fill="url(#doorLeft)" stroke={theme.accentPrimary} strokeWidth="3" strokeOpacity="0.5" />
      <rect x="260" y="100" width="216" height="310" rx="22" fill="url(#doorRight)" stroke={theme.success} strokeWidth="3" strokeOpacity="0.5" />

      {/* Label ruang */}
      <text x="128" y="140" textAnchor="middle" fontSize="19" fontWeight="800" fill="#93C5FD">
        RUANG A
      </text>
      <text x="412" y="140" textAnchor="middle" fontSize="19" fontWeight="800" fill="#6EE7B7">
        RUANG B
      </text>

      {/* Lantai */}
      <line x1="44" y1="395" x2="476" y2="395" stroke="#F8FAFC" strokeOpacity="0.3" strokeWidth="4" />

      {/* Kusen Pintu Bercahaya (Event Boundary) */}
      <rect x="218" y="114" width="84" height="282" rx="10" fill="url(#portalLight)" opacity="0.22" />
      <path d="M 222 395 L 222 122 L 298 122 L 298 395" fill="none" stroke={theme.accentWarm} strokeWidth="10" strokeLinejoin="round" />
      {/* Daun pintu terbuka perspektif */}
      <polygon points="298,122 346,144 346,374 298,395" fill="#FDE047" fillOpacity="0.28" stroke={theme.accentWarm} strokeWidth="4" />

      {/* Siluet orang berjalan menembus pintu */}
      <g transform={`translate(${walkX.toFixed(1)}, 304)`}>
        <circle cx="0" cy="-28" r="22" fill="#F8FAFC" stroke="#0F172A" strokeWidth="4" />
        <rect x="-18" y="-4" width="36" height="58" rx="14" fill={theme.accentPrimary} stroke="#0F172A" strokeWidth="4" />
        <line
          x1="-6"
          y1="54"
          x2={-12 + Math.sin(t * 10) * 14}
          y2="88"
          stroke="#F8FAFC"
          strokeWidth="10"
          strokeLinecap="round"
        />
        <line
          x1="6"
          y1="54"
          x2={12 - Math.sin(t * 10) * 14}
          y2="88"
          stroke="#CBD5E1"
          strokeWidth="10"
          strokeLinecap="round"
        />
        {/* Gelembung memori memudar setelah lewat pintu */}
        <g opacity={(1 - crossRatio * 0.7).toFixed(2)} transform={`translate(0, ${(-68 - bubbleRise * 0.4).toFixed(1)})`}>
          <circle cx="0" cy="0" r="20" fill={theme.accentWarm} stroke="#0F172A" strokeWidth="3.5" />
          <text x="0" y="7" textAnchor="middle" fontSize="22" fontWeight="900" fill="#0F172A">
            {crossRatio > 0.45 ? "?" : "💡"}
          </text>
        </g>
      </g>

      {/* Badge batas peristiwa */}
      <rect x="165" y="426" width="190" height="38" rx="19" fill={theme.accentWarm} />
      <text x="260" y="451" textAnchor="middle" fontSize="18" fontWeight="900" fill="#0F172A">
        EVENT BOUNDARY
      </text>
    </svg>
  );
};

export const MemoryFoldersArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const slideShift = Math.sin(t * 2.2) * 14;
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <defs>
        <linearGradient id="fold1" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor={theme.accentPrimary} />
          <stop offset="100%" stopColor="#1D4ED8" />
        </linearGradient>
        <linearGradient id="fold2" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor={theme.accentWarm} />
          <stop offset="100%" stopColor="#D97706" />
        </linearGradient>
      </defs>
      <ellipse cx="260" cy="452" rx="140" ry="18" fill="#020617" opacity="0.45" />
      {/* Folder lama diarsipkan ke belakang (terlihat jelas di kiri atas) */}
      <g transform={`translate(${(-46 - slideShift * 0.35).toFixed(1)}, -62) scale(0.92)`} opacity="0.82">
        <path d="M 100 180 L 185 180 L 210 205 L 360 205 L 360 365 L 100 365 Z" fill="#475569" stroke="#0F172A" strokeWidth="5" />
        <text x="212" y="242" textAnchor="middle" fontSize="19" fontWeight="800" fill="#E2E8F0">
          ARSIP RUANG A
        </text>
      </g>
      {/* Folder aktif di depan */}
      <g transform={`translate(${(22 + slideShift * 0.7).toFixed(1)}, 42)`}>
        <path d="M 110 190 L 210 190 L 236 218 L 410 218 L 410 385 L 110 385 Z" fill="url(#fold1)" stroke="#0F172A" strokeWidth="6" />
        {/* Kartu file keluar masuk */}
        <rect x="148" y={144 + Math.sin(t * 3.5) * 7} width="220" height="72" rx="14" fill="url(#fold2)" stroke="#0F172A" strokeWidth="5" />
        <text x="258" y={188 + Math.sin(t * 3.5) * 7} textAnchor="middle" fontSize="22" fontWeight="900" fill="#0F172A">
          MEMORI BARU
        </text>
        <rect x="132" y="246" width="256" height="114" rx="14" fill="#0F172A" fillOpacity="0.28" />
        <text x="260" y="312" textAnchor="middle" fontSize="24" fontWeight="800" fill="#FFFFFF">
          FOLDER RUANG B
        </text>
      </g>
    </svg>
  );
};

export const MicroscopeCellsArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="260" r="196" fill="#0F172A" stroke={theme.accentPrimary} strokeWidth="10" />
      <circle cx="260" cy="260" r="176" fill="#064E3B" fillOpacity="0.55" />
      {[
        { cx: 210, cy: 210, r: 44, c: theme.accentPrimary, s: 1.8 },
        { cx: 315, cy: 230, r: 36, c: theme.accentSecondary, s: 2.3 },
        { cx: 250, cy: 318, r: 48, c: theme.accentWarm, s: 1.5 },
        { cx: 175, cy: 300, r: 24, c: theme.success, s: 2.7 },
        { cx: 335, cy: 325, r: 28, c: theme.danger, s: 2.1 },
      ].map((cell, i) => {
        const dx = Math.sin(t * cell.s + i) * 10;
        const dy = Math.cos(t * cell.s + i * 2) * 10;
        return (
          <g key={i} transform={`translate(${dx.toFixed(1)}, ${dy.toFixed(1)})`}>
            <circle cx={cell.cx} cy={cell.cy} r={cell.r} fill={cell.c} fillOpacity="0.82" stroke="#0F172A" strokeWidth="4" />
            <circle cx={cell.cx - cell.r * 0.2} cy={cell.cy - cell.r * 0.2} r={cell.r * 0.34} fill="#FFFFFF" fillOpacity="0.45" />
          </g>
        );
      })}
      {/* Crosshair lensa */}
      <line x1="84" y1="260" x2="436" y2="260" stroke="#FFFFFF" strokeOpacity="0.2" strokeWidth="2" />
      <line x1="260" y1="84" x2="260" y2="436" stroke="#FFFFFF" strokeOpacity="0.2" strokeWidth="2" />
    </svg>
  );
};

export const DnaHelixArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const rungs = Array.from({ length: 10 }, (_, i) => i);
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="260" r="190" fill={theme.accentPrimary} opacity="0.12" />
      {rungs.map((i) => {
        const y = 100 + i * 36;
        const phase = t * 3.2 + i * 0.58;
        const x1 = 260 + Math.sin(phase) * 95;
        const x2 = 260 - Math.sin(phase) * 95;
        return (
          <g key={i}>
            <line x1={x1} y1={y} x2={x2} y2={y} stroke={i % 2 === 0 ? theme.accentWarm : theme.accentSecondary} strokeWidth="8" strokeLinecap="round" opacity="0.85" />
            <circle cx={x1} cy={y} r="14" fill={theme.accentPrimary} stroke="#0F172A" strokeWidth="4" />
            <circle cx={x2} cy={y} r="14" fill={theme.danger} stroke="#0F172A" strokeWidth="4" />
          </g>
        );
      })}
    </svg>
  );
};

export const HeartPulseArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const beat = 1 + 0.08 * Math.pow(Math.max(0, Math.sin(t * 5.2)), 4);
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="255" r={175 * beat} fill={theme.danger} opacity="0.18" />
      <g transform={`translate(260, 260) scale(${beat.toFixed(3)}) translate(-260, -260)`}>
        <path
          d="M 260 404 C 260 404, 114 316, 114 206 C 114 146, 162 112, 212 122 C 238 128, 252 146, 260 162 C 268 146, 282 128, 308 122 C 358 112, 406 146, 406 206 C 406 316, 260 404, 260 404 Z"
          fill="#E11D48"
          stroke="#0F172A"
          strokeWidth="7"
        />
        <path d="M 154 185 Q 172 152 204 152" fill="none" stroke="#FFFFFF" strokeOpacity="0.45" strokeWidth="10" strokeLinecap="round" />
      </g>
      {/* Garis ECG */}
      <polyline
        points="68,265 160,265 190,265 215,205 245,320 278,185 305,285 328,265 452,265"
        fill="none"
        stroke={theme.accentWarm}
        strokeWidth="8"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeDasharray="360"
        strokeDashoffset={-((t * 220) % 360)}
      />
    </svg>
  );
};

export const EyeLensArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const lookX = Math.sin(t * 2.1) * 20;
  const pupilR = 28 + Math.sin(t * 3.4) * 6;
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <ellipse cx="260" cy="260" rx="196" ry="118" fill="#FFFFFF" stroke="#0F172A" strokeWidth="8" />
      <g transform={`translate(${lookX.toFixed(1)}, 0)`}>
        <circle cx="260" cy="260" r="78" fill={theme.accentPrimary} stroke="#0F172A" strokeWidth="6" />
        <circle cx="260" cy="260" r={pupilR} fill="#0F172A" />
        <circle cx="236" cy="232" r="18" fill="#FFFFFF" opacity="0.88" />
        <circle cx="282" cy="284" r="8" fill="#FFFFFF" opacity="0.65" />
      </g>
      <path d="M 64 260 Q 260 130 456 260" fill="none" stroke="#0F172A" strokeWidth="9" strokeLinecap="round" />
    </svg>
  );
};

export const WaterMoleculeArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const floatY = Math.sin(t * 2.5) * 10;
  const rot = Math.sin(t * 1.4) * 8;
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="260" r="190" fill={theme.accentPrimary} opacity="0.14" />
      <g transform={`translate(0, ${floatY.toFixed(1)}) rotate(${rot.toFixed(1)} 260 260)`}>
        <line x1="260" y1="265" x2="150" y2="178" stroke="#CBD5E1" strokeWidth="18" strokeLinecap="round" />
        <line x1="260" y1="265" x2="370" y2="178" stroke="#CBD5E1" strokeWidth="18" strokeLinecap="round" />
        <circle cx="260" cy="276" r="82" fill={theme.accentPrimary} stroke="#0F172A" strokeWidth="6" />
        <circle cx="232" cy="244" r="22" fill="#FFFFFF" opacity="0.35" />
        <text x="260" y="290" textAnchor="middle" fontSize="42" fontWeight="900" fill="#0F172A">O</text>
        <circle cx="145" cy="172" r="48" fill="#F8FAFC" stroke="#0F172A" strokeWidth="6" />
        <text x="145" y="185" textAnchor="middle" fontSize="30" fontWeight="900" fill="#0F172A">H</text>
        <circle cx="375" cy="172" r="48" fill="#F8FAFC" stroke="#0F172A" strokeWidth="6" />
        <text x="375" y="185" textAnchor="middle" fontSize="30" fontWeight="900" fill="#0F172A">H</text>
      </g>
    </svg>
  );
};

export const AtomEnergyArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const angles = [0, 60, 120];
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="260" r="188" fill={theme.accentSecondary} opacity="0.15" />
      {angles.map((a, idx) => {
        const phase = t * 2.8 + idx * 2.1;
        const ex = 260 + Math.cos(phase) * 165;
        const ey = 260 + Math.sin(phase) * 62;
        return (
          <g key={idx} transform={`rotate(${a} 260 260)`}>
            <ellipse cx="260" cy="260" rx="165" ry="62" fill="none" stroke={theme.accentPrimary} strokeWidth="5" strokeOpacity="0.65" />
            <circle cx={ex} cy={ey} r="14" fill={theme.accentWarm} stroke="#0F172A" strokeWidth="3.5" />
          </g>
        );
      })}
      <circle cx="260" cy="260" r="38" fill={theme.danger} stroke="#0F172A" strokeWidth="5" />
      <circle cx="248" cy="248" r="12" fill="#FFFFFF" opacity="0.45" />
    </svg>
  );
};

export const LightbulbIdeaArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const glow = 1 + 0.08 * Math.sin(t * 4.5);
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="215" r={168 * glow} fill={theme.accentWarm} opacity="0.22" />
      {[0, 35, 70, -35, -70, 110, -110].map((a, i) => (
        <line
          key={i}
          x1="260"
          y1="62"
          x2="260"
          y2="34"
          stroke={theme.accentWarm}
          strokeWidth="8"
          strokeLinecap="round"
          transform={`rotate(${a} 260 215)`}
        />
      ))}
      <path
        d="M 180 218 C 180 156, 218 118, 260 118 C 302 118, 340 156, 340 218 C 340 262, 312 284, 304 324 L 216 324 C 208 284, 180 262, 180 218 Z"
        fill={theme.accentWarm}
        stroke="#0F172A"
        strokeWidth="6"
      />
      <path d="M 232 280 L 232 228 Q 260 202 288 228 L 288 280" fill="none" stroke="#FFFFFF" strokeWidth="7" strokeLinecap="round" />
      <rect x="218" y="324" width="84" height="24" rx="8" fill="#94A3B8" stroke="#0F172A" strokeWidth="5" />
      <rect x="224" y="348" width="72" height="22" rx="8" fill="#64748B" stroke="#0F172A" strokeWidth="5" />
      <path d="M 240 370 L 280 370 L 270 392 L 250 392 Z" fill="#475569" stroke="#0F172A" strokeWidth="4" />
    </svg>
  );
};
