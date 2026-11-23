import React from "react";
import { IllustrationProps } from "./CharacterArt";

export const PlanetCosmosArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const rot = t * 18;
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="260" r="195" fill={theme.accentPrimary} opacity="0.16" />
      <circle cx="260" cy="260" r="122" fill={theme.accentPrimary} stroke="#0F172A" strokeWidth="6" />
      <path d="M 190 210 Q 245 190 280 238 T 330 288 Q 270 326 218 296 Z" fill={theme.success} opacity="0.9" />
      <ellipse cx="260" cy="260" rx="205" ry="52" fill="none" stroke={theme.accentWarm} strokeWidth="9" transform="rotate(-18 260 260)" />
      <circle
        cx={260 + Math.cos((rot * Math.PI) / 180) * 195}
        cy={260 + Math.sin((rot * Math.PI) / 180) * 52}
        r="16"
        fill="#FFFFFF"
        stroke="#0F172A"
        strokeWidth="4"
      />
    </svg>
  );
};

export const LightningStormArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const pulse = 0.85 + 0.25 * Math.abs(Math.sin(t * 6));
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="260" r={175 * pulse} fill={theme.accentWarm} opacity="0.2" />
      <path
        d="M 135 215 C 102 215, 92 162, 134 150 C 154 96, 232 92, 260 132 C 296 98, 366 116, 376 158 C 420 162, 422 218, 376 218 Z"
        fill="#64748B"
        stroke="#0F172A"
        strokeWidth="6"
      />
      <polygon points="282,212 204,316 254,316 226,422 332,294 276,294" fill={theme.accentWarm} stroke="#0F172A" strokeWidth="6" strokeLinejoin="round" />
    </svg>
  );
};

export const BatteryEnergyArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const fillRatio = 0.35 + 0.65 * (0.5 + 0.5 * Math.sin(t * 2.2));
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <rect x="218" y="88" width="84" height="28" rx="8" fill="#94A3B8" stroke="#0F172A" strokeWidth="5" />
      <rect x="155" y="116" width="210" height="304" rx="28" fill="#1E293B" stroke="#0F172A" strokeWidth="7" />
      <rect x="175" y={136 + (264 * (1 - fillRatio))} width="170" height={264 * fillRatio} rx="18" fill={theme.success} />
      <polygon points="274,195 224,274 260,274 244,344 302,258 264,258" fill={theme.accentWarm} stroke="#0F172A" strokeWidth="4" />
    </svg>
  );
};

export const MoneyChartArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const growth = Math.min(1, 0.3 + (t * 0.6));
  const bars = [90, 145, 200, 275];
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <rect x="78" y="102" width="364" height="310" rx="26" fill="#0F172A" fillOpacity="0.65" stroke={theme.accentPrimary} strokeWidth="4" />
      {bars.map((h, i) => {
        const bh = h * growth;
        return (
          <rect
            key={i}
            x={116 + i * 74}
            y={370 - bh}
            width="48"
            height={bh}
            rx="10"
            fill={i === 3 ? theme.accentWarm : theme.accentPrimary}
            stroke="#0F172A"
            strokeWidth="3.5"
          />
        );
      })}
      <polyline points="122,290 212,240 288,185 366,132" fill="none" stroke={theme.success} strokeWidth="9" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
};

export const MagnifierClueArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const scanX = Math.sin(t * 2.2) * 26;
  const scanY = Math.cos(t * 1.8) * 16;
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <rect x="96" y="128" width="328" height="264" rx="24" fill="#1E293B" stroke={theme.accentPrimary} strokeWidth="4" />
      <line x1="138" y1="194" x2="342" y2="194" stroke="#64748B" strokeWidth="14" strokeLinecap="round" />
      <line x1="138" y1="240" x2="380" y2="240" stroke="#475569" strokeWidth="14" strokeLinecap="round" />
      <line x1="138" y1="286" x2="300" y2="286" stroke="#475569" strokeWidth="14" strokeLinecap="round" />
      <g transform={`translate(${scanX.toFixed(1)}, ${scanY.toFixed(1)})`}>
        <line x1="305" y1="295" x2="395" y2="395" stroke={theme.accentWarm} strokeWidth="26" strokeLinecap="round" />
        <circle cx="245" cy="235" r="88" fill={theme.accentPrimary} fillOpacity="0.28" stroke={theme.accentWarm} strokeWidth="12" />
        <path d="M 198 206 Q 222 178 258 184" fill="none" stroke="#FFFFFF" strokeOpacity="0.7" strokeWidth="8" strokeLinecap="round" />
      </g>
    </svg>
  );
};

export const WarningShieldArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const pulse = 1 + 0.04 * Math.sin(t * 3.8);
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="260" r={185 * pulse} fill={theme.accentPrimary} opacity="0.16" />
      <path
        d="M 260 96 L 392 146 L 392 256 C 392 342, 332 398, 260 426 C 188 398, 128 342, 128 256 L 128 146 Z"
        fill={theme.accentPrimary}
        stroke="#0F172A"
        strokeWidth="7"
        strokeLinejoin="round"
      />
      <path d="M 212 262 L 248 298 L 318 214" fill="none" stroke="#0F172A" strokeWidth="20" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M 212 262 L 248 298 L 318 214" fill="none" stroke="#FFFFFF" strokeWidth="10" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
};

export const GearMechanismArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const rot1 = t * 48;
  const rot2 = -t * 64;
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <g transform={`rotate(${rot1.toFixed(1)} 200 225)`}>
        {[0, 45, 90, 135, 180, 225, 270, 315].map((a) => (
          <rect key={a} x="184" y="114" width="32" height="36" rx="6" fill={theme.accentPrimary} stroke="#0F172A" strokeWidth="4" transform={`rotate(${a} 200 225)`} />
        ))}
        <circle cx="200" cy="225" r="84" fill={theme.accentPrimary} stroke="#0F172A" strokeWidth="6" />
        <circle cx="200" cy="225" r="34" fill="#0F172A" />
      </g>
      <g transform={`rotate(${rot2.toFixed(1)} 336 318)`}>
        {[0, 60, 120, 180, 240, 300].map((a) => (
          <rect key={a} x="322" y="232" width="28" height="30" rx="5" fill={theme.accentWarm} stroke="#0F172A" strokeWidth="4" transform={`rotate(${a} 336 318)`} />
        ))}
        <circle cx="336" cy="318" r="64" fill={theme.accentWarm} stroke="#0F172A" strokeWidth="6" />
        <circle cx="336" cy="318" r="24" fill="#0F172A" />
      </g>
    </svg>
  );
};

export const SmartphoneSignalArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const ring = (t * 1.4) % 1;
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      {[0, 1, 2].map((i) => {
        const prog = (ring + i * 0.33) % 1;
        return (
          <circle
            key={i}
            cx="260"
            cy="155"
            r={45 + prog * 135}
            fill="none"
            stroke={theme.accentPrimary}
            strokeWidth="6"
            opacity={(1 - prog) * 0.75}
          />
        );
      })}
      <rect x="172" y="146" width="176" height="288" rx="28" fill="#1E293B" stroke="#0F172A" strokeWidth="7" />
      <rect x="190" y="176" width="140" height="220" rx="14" fill={theme.accentPrimary} opacity="0.88" />
      <circle cx="260" cy="414" r="10" fill="#94A3B8" />
    </svg>
  );
};

export const SoundWaveArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const heights = [60, 120, 190, 240, 160, 220, 130, 80];
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="260" r="188" fill={theme.accentPrimary} opacity="0.14" />
      {heights.map((baseH, idx) => {
        const h = baseH * (0.65 + 0.4 * Math.abs(Math.sin(t * 5.2 + idx * 0.7)));
        return (
          <rect
            key={idx}
            x={108 + idx * 40}
            y={260 - h / 2}
            width="24"
            height={h}
            rx="12"
            fill={idx % 2 === 0 ? theme.accentPrimary : theme.accentWarm}
          />
        );
      })}
    </svg>
  );
};

export const RocketLaunchArt: React.FC<IllustrationProps> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const bob = Math.sin(t * 5.5) * 6;
  const flame = 0.85 + 0.25 * Math.sin(t * 14);
  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <circle cx="260" cy="260" r="192" fill={theme.accentSecondary} opacity="0.16" />
      <g transform={`translate(0, ${bob.toFixed(1)}) rotate(-25 260 260)`}>
        {/* Api pendorong */}
        <path
          d={`M 232 340 L 260 ${415 + flame * 30} L 288 340 Z`}
          fill={theme.accentWarm}
          stroke="#EF4444"
          strokeWidth="5"
        />
        {/* Sirip */}
        <polygon points="205,270 164,334 218,324" fill={theme.danger} stroke="#0F172A" strokeWidth="5" />
        <polygon points="315,270 356,334 302,324" fill={theme.danger} stroke="#0F172A" strokeWidth="5" />
        {/* Badan roket */}
        <path
          d="M 260 96 C 304 148, 316 244, 304 340 L 216 340 C 204 244, 216 148, 260 96 Z"
          fill="#F8FAFC"
          stroke="#0F172A"
          strokeWidth="6"
        />
        <circle cx="260" cy="215" r="32" fill={theme.accentPrimary} stroke="#0F172A" strokeWidth="6" />
      </g>
    </svg>
  );
};
