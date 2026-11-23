import React from "react";
import { AbsoluteFill, interpolate } from "remotion";
import {
  AnimeDesertWildcat,
  AnimeEgyptEngineer,
  AnimeHornedOwl,
  AnimeSwimmingCats,
  AnimeTabbyCat,
  AnimeUfoAlien,
} from "./AnimeCharacters";
import {
  AnimeManpu,
  ComicPopBadge,
  DiagonalMangaSplit,
  PaintedAnimeWorld,
  TimeTunnelVortex,
} from "./AnimeStageFX";

const INK = "#2C2220";

/** Adegan yang sudah menampilkan Momo besar / duel karakter di tengah sehingga sudut Momo tidak perlu dobel */
export const HERO_SCENES_HIDE_CORNER_MOMO = new Set<string>([
  "cat_myth_comic_split",
  "cat_cozy_outro_chat",
  "egypt_alien_vs_engineer_split",
  "egypt_sunset_outro",
  "owl_dawn_outro",
]);

/* ============================================================================
 * SERI 1 (1–8): KENAPA KUCING TAKUT AIR? (8 SHOT UNIK)
 * ========================================================================== */

/** 1. Kamar mandi Doraemon cerah: Kucing melompat kaget kena semprotan shower! */
const CatBathPanicHookScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => {
  const sprayOffset = (t * 260) % 150;
  return (
    <AbsoluteFill>
      <PaintedAnimeWorld file="bg_anime_bathroom.jpg" frame={bf} fps={fps} panMode="zoom_in" sunbeams={true} />
      <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
        {/* Semburan tetes air biru berkilau dari shower kiri atas */}
        {[0, 1, 2, 3, 4, 5, 6].map((i) => {
          const prog = (sprayOffset + i * 24) % 150;
          const sx = 290 + prog * 1.65 + (i % 3) * 16;
          const sy = 435 + prog * 2.1 + (i % 2) * 18;
          return (
            <path
              key={i}
              d={`M ${sx} ${sy} C ${sx - 12} ${sy + 26}, ${sx + 12} ${sy + 26}, ${sx} ${sy} Z`}
              fill="#38BDF8"
              stroke="#0284C7"
              strokeWidth="3"
            />
          );
        })}

        {/* Percikan air putih kartun di pinggir bak mandi bawah */}
        <ellipse cx="560" cy="1195" rx={220 + Math.sin(t * 9) * 18} ry="28" fill="#E0F2FE" stroke="#0EA5E9" strokeWidth="5" opacity="0.88" />

        {/* Kucing melompat tinggi kaget cel-shaded */}
        <AnimeTabbyCat mode="panic_jump" t={t} x={565} y={880} scale={1.06} />
        <AnimeManpu type="shock" x={565} y={580} frame={bf} fps={fps} scale={1.15} />
        <AnimeManpu type="sweat" x={760} y={710} frame={bf} fps={fps} scale={1.05} />
        <ComicPopBadge text="BYURR!!" x={265} y={620} rotate={-10} bg="#38BDF8" textColor="#FFFFFF" frame={bf} fps={fps} />
      </svg>
    </AbsoluteFill>
  );
};

/** 2. Panel komik diagonal Mitos vs Fakta: Kucing handuk menggigil vs Kucing kuyup berat */
const CatMythComicSplitScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => (
  <AbsoluteFill>
    <PaintedAnimeWorld file="bg_anime_living_room.jpg" frame={bf} fps={fps} panMode="gentle_breathe" sunbeams={true} />
    <DiagonalMangaSplit frame={bf} fps={fps} leftTint="rgba(254, 215, 170, 0.44)" rightTint="rgba(186, 230, 253, 0.46)" />
    <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
      {/* KIRI: Mitos manja & menggigil pakai handuk */}
      <AnimeTabbyCat mode="shiver_towel" t={t} x={275} y={975} scale={0.86} />
      <AnimeManpu type="sweat" x={150} y={775} frame={bf} fps={fps} scale={0.95} />
      <ComicPopBadge text="CUMA MANJA?" x={270} y={670} rotate={-6} bg="#FB7185" textColor="#FFFFFF" frame={bf} fps={fps} fontSize={30} />

      {/* KANAN: Fakta bulu kuyup menyerap air berat */}
      <AnimeTabbyCat mode="soaked_droopy" t={t} x={805} y={975} scale={0.86} />
      <AnimeManpu type="shock" x={810} y={730} frame={bf} fps={fps} scale={0.95} />
      <ComicPopBadge text="SERAP AIR!" x={805} y={670} rotate={5} bg="#0EA5E9" textColor="#FFFFFF" frame={bf} fps={fps} delay={7} fontSize={30} />
    </svg>
  </AbsoluteFill>
);

/** 3. Kaca Pembesar Gadget: Bulu Bebek Berlapis Minyak vs Bulu Kucing Berpori */
const CatFurMicroscopeGadgetScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => {
  const dropBounce = Math.abs(Math.sin(t * 4.5)) * 45;
  const lensScan = Math.sin(t * 1.9) * 28;
  return (
    <AbsoluteFill>
      <PaintedAnimeWorld file="bg_anime_science_lab.jpg" frame={bf} fps={fps} panMode="zoom_out" sunbeams={true} />
      <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
        {/* KIRI: Lapisan Minyak Bebek — Air Terpental! */}
        <g transform="translate(290, 915)">
          <circle cx="0" cy="0" r="195" fill="#FFFBEB" stroke={INK} strokeWidth="7" />
          <path d="M -110 35 Q 0 -30 110 35 L 95 95 L -95 95 Z" fill="#FCD34D" stroke={INK} strokeWidth="5" />
          <path d="M -118 28 Q 0 -36 118 28" fill="none" stroke="#F59E0B" strokeWidth="14" strokeLinecap="round" />
          {/* Tetes air terpental memantul ke atas */}
          <path
            d={`M -35 ${-40 - dropBounce} C -50 ${-12 - dropBounce}, -20 ${-12 - dropBounce}, -35 ${-40 - dropBounce} Z`}
            fill="#38BDF8"
            stroke="#0284C7"
            strokeWidth="3.5"
          />
          <path
            d={`M 45 ${-55 - dropBounce * 0.7} C 30 ${-27 - dropBounce * 0.7}, 60 ${-27 - dropBounce * 0.7}, 45 ${-55 - dropBounce * 0.7} Z`}
            fill="#38BDF8"
            stroke="#0284C7"
            strokeWidth="3.5"
          />
          <rect x="-150" y="160" width="300" height="60" rx="20" fill="#22C55E" stroke={INK} strokeWidth="5" />
          <text x="0" y="200" textAnchor="middle" fontSize="28" fontWeight="900" fill="#FFFFFF">
            🛡️ LAPISAN MINYAK
          </text>
        </g>

        {/* KANAN: Bulu Kucing Tanpa Minyak — Langsung Meresap! */}
        <g transform="translate(790, 915)">
          <circle cx="0" cy="0" r="195" fill="#E0F2FE" stroke={INK} strokeWidth="7" />
          <path d="M -78 -80 C -98 30, -48 110, -28 110 C -8 110, 4 30, -8 -80 Z" fill="#C2410C" stroke={INK} strokeWidth="5" />
          <path d="M 18 -85 C -4 35, 38 118, 62 118 C 86 118, 102 35, 82 -85 Z" fill="#EA580C" stroke={INK} strokeWidth="5" />
          {/* Tetes air meresap ke dalam helai bulu */}
          <ellipse cx="-42" cy="18" rx="18" ry="28" fill="#0EA5E9" opacity={0.55 + 0.35 * Math.sin(t * 4)} />
          <ellipse cx="48" cy="24" rx="20" ry="30" fill="#0EA5E9" opacity={0.55 + 0.35 * Math.cos(t * 4)} />
          <rect x="-155" y="160" width="310" height="60" rx="20" fill="#EF4444" stroke={INK} strokeWidth="5" />
          <text x="0" y="200" textAnchor="middle" fontSize="28" fontWeight="900" fill="#FFFFFF">
            🧽 NYERAP AIR!
          </text>
        </g>

        {/* Bingkai Lensa Pembesar Gadget di tengah */}
        <g transform={`translate(${(540 + lensScan).toFixed(1)}, 790) rotate(-14)`}>
          <circle cx="0" cy="0" r="95" fill="rgba(255, 255, 255, 0.22)" stroke="#FACC15" strokeWidth="14" />
          <circle cx="0" cy="0" r="95" fill="none" stroke={INK} strokeWidth="5" />
          <rect x="-16" y="92" width="32" height="125" rx="14" fill="#B45309" stroke={INK} strokeWidth="5" />
        </g>
        <AnimeManpu type="bulb" x={540} y={595} frame={bf} fps={fps} scale={1.05} />
      </svg>
    </AbsoluteFill>
  );
};

/** 4. Gag Timbangan Kuningan: Kering Ringan Melambung vs Basah 2x Lipat Berat Jatuh! */
const CatWeightScaleGagScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => {
  const tilt = 13 + Math.sin(t * 3.8) * 3.5;
  const rad = (tilt * Math.PI) / 180;
  const armW = 295;
  const leftDx = -Math.cos(rad) * armW;
  const leftDy = -Math.sin(rad) * armW;
  const rightDx = Math.cos(rad) * armW;
  const rightDy = Math.sin(rad) * armW;

  return (
    <AbsoluteFill>
      <PaintedAnimeWorld file="bg_anime_living_room.jpg" frame={bf} fps={fps} panMode="pan_right" sunbeams={true} />
      <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
        <g transform="translate(540, 860)">
          {/* Tiang penyangga timbangan kuningan */}
          <rect x="-95" y="250" width="190" height="44" rx="14" fill="#B45309" stroke={INK} strokeWidth="6" />
          <rect x="-18" y="-120" width="36" height="375" rx="12" fill="#D97706" stroke={INK} strokeWidth="6" />
          {/* Batang jungkat-jungkit */}
          <g transform={`translate(0, -110) rotate(${tilt.toFixed(1)})`}>
            <rect x="-320" y="-12" width="640" height="24" rx="12" fill="#FACC15" stroke={INK} strokeWidth="6" />
            <circle cx="0" cy="0" r="24" fill="#EF4444" stroke={INK} strokeWidth="5" />
          </g>

          {/* Piring kiri (RINGAN — melambung ke atas) */}
          <g transform={`translate(${leftDx.toFixed(1)}, ${(-110 + leftDy).toFixed(1)})`}>
            <line x1="0" y1="0" x2="-78" y2="120" stroke={INK} strokeWidth="4.5" />
            <line x1="0" y1="0" x2="78" y2="120" stroke={INK} strokeWidth="4.5" />
            <path d="M -95 120 Q 0 170 95 120 Z" fill="#FDE047" stroke={INK} strokeWidth="5.5" />
            <circle cx="0" cy="78" r="56" fill="#FED7AA" stroke={INK} strokeWidth="5" />
            <text x="0" y="90" textAnchor="middle" fontSize="28" fontWeight="900" fill={INK}>
              KERING
            </text>
          </g>

          {/* Piring kanan (BASAH — turun berat & menetes!) */}
          <g transform={`translate(${rightDx.toFixed(1)}, ${(-110 + rightDy).toFixed(1)})`}>
            <line x1="0" y1="0" x2="-88" y2="125" stroke={INK} strokeWidth="4.5" />
            <line x1="0" y1="0" x2="88" y2="125" stroke={INK} strokeWidth="4.5" />
            <path d="M -112 125 Q 0 185 112 125 Z" fill="#38BDF8" stroke={INK} strokeWidth="5.5" />
            <g transform="translate(0, 62) scale(0.46)">
              <AnimeTabbyCat mode="soaked_droopy" t={t} x={0} y={0} />
            </g>
          </g>
        </g>
        <ComicPopBadge text="2× BERAT!" x={800} y={645} rotate={6} bg="#EF4444" textColor="#FFFFFF" frame={bf} fps={fps} />
        <AnimeManpu type="sweat" x={895} y={765} frame={bf} fps={fps} scale={1.0} />
      </svg>
    </AbsoluteFill>
  );
};

/** 5. Portal Mesin Waktu Terbuka: Kucing Gurun Felis lybica Berlarian di Padang Pasir 10.000 Thn Lalu */
const CatTimePortalDesertScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => {
  const catX = 280 + ((t * 165) % 560);
  return (
    <AbsoluteFill>
      <PaintedAnimeWorld file="bg_anime_desert_sunset.jpg" frame={bf} fps={fps} panMode="pan_left" clouds={true} />
      <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
        <TimeTunnelVortex frame={bf} fps={fps} cx={540} cy={790} />
        <AnimeDesertWildcat t={t} x={catX} y={1085} scale={1.06} />
        <AnimeManpu type="dust" x={catX - 110} y={1145} frame={bf} fps={fps} scale={1.1} />
        <ComicPopBadge text="GURUN 10.000 THN" x={540} y={1285} rotate={-2} bg="#FACC15" frame={bf} fps={fps} fontSize={30} />
      </svg>
    </AbsoluteFill>
  );
};

/** 6. Close-Up Gelombang Suara Keran & Awan Bau Sabun Menyerang Telinga + Hidung Kucing */
const CatSensoryOverloadCloseupScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => (
  <AbsoluteFill>
    <PaintedAnimeWorld file="bg_anime_bathroom.jpg" frame={bf} fps={fps} panMode="pan_left" sunbeams={true} />
    <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
      {/* Gelombang suara merah dari kiri */}
      {[0, 1, 2].map((i) => {
        const r = 75 + ((t * 190 + i * 75) % 210);
        const op = Math.max(0, 1 - r / 290);
        return (
          <path
            key={i}
            d={`M ${250 + r * 0.7} ${750 - r * 0.45} A ${r} ${r} 0 0 1 ${250 + r * 0.7} ${750 + r * 0.45}`}
            fill="none"
            stroke="#EF4444"
            strokeWidth="10"
            strokeLinecap="round"
            opacity={op}
          />
        );
      })}
      {/* Gelembung aroma sabun naik dari kanan */}
      {[0, 1, 2, 3].map((i) => {
        const by = 1120 - ((t * 115 + i * 85) % 340);
        const bx = 835 + Math.sin(t * 4 + i) * 32;
        return (
          <circle
            key={i}
            cx={bx}
            cy={by}
            r={24 + (i % 2) * 10}
            fill="rgba(216, 180, 254, 0.72)"
            stroke="#9333EA"
            strokeWidth="4"
          />
        );
      })}

      {/* Kucing close-up telinga berkedut */}
      <AnimeTabbyCat mode="ear_twitch_closeup" t={t} x={540} y={965} scale={1.2} />
      <AnimeManpu type="shock" x={540} y={595} frame={bf} fps={fps} scale={1.15} />
      <ComicPopBadge text="PSSSHHH!!" x={240} y={645} rotate={-8} bg="#EF4444" textColor="#FFFFFF" frame={bf} fps={fps} />
      <ComicPopBadge text="MENYENGAT!" x={820} y={665} rotate={7} bg="#A855F7" textColor="#FFFFFF" frame={bf} fps={fps} delay={6} fontSize={30} />
    </svg>
  </AbsoluteFill>
);

/** 7. Laguna Tropis Biru Cerah: Kucing Turkish Van Berkacamata Renang & Anak Harimau Berenang Bebas! */
const CatLagoonSwimTwistScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => (
  <AbsoluteFill>
    <PaintedAnimeWorld file="bg_anime_tropical_lagoon.jpg" frame={bf} fps={fps} panMode="pan_right" clouds={true} sunbeams={true} />
    <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
      {/* Bola pantai ceria mengapung di sisi kiri atas air */}
      <g transform={`translate(220, ${(795 + Math.sin(t * 3.1) * 14).toFixed(1)}) rotate(${(t * 24).toFixed(1)})`}>
        <circle cx="0" cy="0" r="46" fill="#FFFFFF" stroke={INK} strokeWidth="5" />
        <path d="M -32 -32 L 32 32 M -32 32 L 32 -32" stroke="#EF4444" strokeWidth="14" />
      </g>
      <AnimeSwimmingCats t={t} />
      <AnimeManpu type="sparkle" x={760} y={740} frame={bf} fps={fps} scale={1.25} />
      <ComicPopBadge text="JAGO RENANG!" x={540} y={635} rotate={-3} bg="#22C55E" textColor="#FFFFFF" frame={bf} fps={fps} />
    </svg>
  </AbsoluteFill>
);

/** 8. Bukit Senja Doraemon: Kucing & Pemirsa Bersantai Bahagia di Rumput Keemasan */
const CatCozyOutroChatScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => (
  <AbsoluteFill>
    <PaintedAnimeWorld file="bg_anime_sunset_hill.jpg" frame={bf} fps={fps} panMode="drift_up" clouds={true} warmTint="rgba(255,176,94,0.08)" />
    <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
      <AnimeTabbyCat mode="cozy_purr" t={t} x={540} y={1020} scale={1.2} />
      <AnimeManpu type="hearts" x={540} y={725} frame={bf} fps={fps} scale={1.35} />
      <AnimeManpu type="sparkle" x={290} y={845} frame={bf} fps={fps} scale={1.0} />
      <ComicPopBadge text="CERITA DI KOMENTAR!" x={540} y={595} rotate={-2} bg="#FFE135" frame={bf} fps={fps} fontSize={32} />
    </svg>
  </AbsoluteFill>
);

/* ============================================================================
 * SERI 2 (9–16): PIRAMIDA MESIR KUNO (8 SHOT UNIK)
 * ========================================================================== */

/** 9. Giza Agung Siang Terik: Burung Elang, Katrol Batu Raksasa, Puncak Berkilau */
const EgyptGizaHeroHookScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => {
  const bird1X = ((t * 145) % 1300) - 120;
  const blockProg = (t * 0.48) % 1;
  const bx = interpolate(blockProg, [0, 1], [180, 680]);
  const by = interpolate(blockProg, [0, 1], [1230, 1020]);
  return (
    <AbsoluteFill>
      <PaintedAnimeWorld file="bg_anime_giza_construction.jpg" frame={bf} fps={fps} panMode="zoom_in" clouds={true} sunbeams={true} />
      <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
        {/* Elang gurun melintas */}
        <path
          d={`M ${bird1X - 34} ${490 + Math.sin(t * 9) * 16} Q ${bird1X - 12} ${470} ${bird1X} ${490} Q ${bird1X + 12} ${470} ${bird1X + 34} ${490 + Math.sin(t * 9) * 16}`}
          fill="none"
          stroke={INK}
          strokeWidth="6"
          strokeLinecap="round"
        />
        {/* Blok batu raksasa meluncur di jalan konstruksi */}
        <g transform={`translate(${bx.toFixed(1)}, ${by.toFixed(1)}) rotate(-19)`}>
          <rect x="-56" y="-44" width="112" height="88" rx="10" fill="#FDE68A" stroke={INK} strokeWidth="6" />
          <line x1="-56" y1="0" x2="56" y2="0" stroke="#92400E" strokeWidth="6" />
          <line x1="56" y1="0" x2="185" y2="-10" stroke="#78350F" strokeWidth="6" strokeDasharray="10 6" />
        </g>
        <AnimeManpu type="sparkle" x={540} y={660} frame={bf} fps={fps} scale={1.2} />
        <ComicPopBadge text="TANPA MESIN?!" x={315} y={565} rotate={-7} bg="#FFE135" frame={bf} fps={fps} />
      </svg>
    </AbsoluteFill>
  );
};

/** 10. Jam Waktu Raksasa & Piramida Berdiri Kokoh 4.500+ Tahun */
const EgyptTimeScale4500Scene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => {
  const handRot = (t * 90) % 360;
  return (
    <AbsoluteFill>
      <PaintedAnimeWorld file="bg_anime_desert_sunset.jpg" frame={bf} fps={fps} panMode="pan_left" clouds={true} />
      <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
        {/* Piramida Giza siluet keemasan megah */}
        <polygon points="150,1260 540,680 930,1260" fill="#F59E0B" stroke={INK} strokeWidth="7" strokeLinejoin="round" />
        <polygon points="540,680 930,1260 640,1260" fill="#B45309" opacity="0.65" />
        {/* Cincin jam sejarah 4.500 tahun berputar di atas piramida */}
        <g transform="translate(540, 740)">
          <circle cx="0" cy="0" r="195" fill="rgba(255, 253, 247, 0.25)" stroke="#FACC15" strokeWidth="10" strokeDasharray="24 14" />
          <circle cx="0" cy="0" r="130" fill="#FFFDF7" stroke={INK} strokeWidth="6.5" />
          <line x1="0" y1="0" x2="0" y2="-82" stroke="#EF4444" strokeWidth="8" strokeLinecap="round" transform={`rotate(${handRot})`} />
          <line x1="0" y1="0" x2="54" y2="0" stroke={INK} strokeWidth="8" strokeLinecap="round" transform={`rotate(${handRot * 0.25})`} />
          <circle cx="0" cy="0" r="12" fill={INK} />
        </g>
        <AnimeManpu type="sparkle" x={765} y={620} frame={bf} fps={fps} scale={1.15} />
        <ComicPopBadge text="4.500+ TAHUN KOKOH!" x={540} y={1020} rotate={-2} bg="#FFE135" frame={bf} fps={fps} fontSize={32} />
      </svg>
    </AbsoluteFill>
  );
};

/** 11. Gag Berat Blok Batu 2,5 Ton Menghantam Timbangan vs Tumpukan Beban Ringan */
const EgyptGiantBlockScaleScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => {
  const drop = Math.abs(Math.sin(t * 2.8)) * 22;
  return (
    <AbsoluteFill>
      <PaintedAnimeWorld file="bg_anime_giza_construction.jpg" frame={bf} fps={fps} panMode="pan_right" clouds={true} />
      <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
        {/* Papan jungkat-jungkit raksasa */}
        <g transform="translate(540, 1080)">
          <polygon points="-70,130 0,25 70,130" fill="#78350F" stroke={INK} strokeWidth="6" />
          <g transform="rotate(-14)">
            <rect x="-340" y="-14" width="680" height="28" rx="12" fill="#D97706" stroke={INK} strokeWidth="6" />
            {/* Blok Batu 2,5 Ton raksasa menghantam sisi kiri */}
            <g transform={`translate(-225, ${(-115 - drop * 0.4).toFixed(1)})`}>
              <rect x="-110" y="-95" width="220" height="190" rx="16" fill="#FDE68A" stroke={INK} strokeWidth="7" />
              <line x1="-110" y1="0" x2="110" y2="0" stroke="#B45309" strokeWidth="6" />
              <text x="0" y="14" textAnchor="middle" fontSize="38" fontWeight="900" fill={INK}>
                2,5 TON
              </text>
            </g>
            {/* Beban mobil kecil melambung di kanan */}
            <g transform="translate(230, -85)">
              <rect x="-80" y="-42" width="160" height="62" rx="22" fill="#38BDF8" stroke={INK} strokeWidth="5.5" />
              <circle cx="-46" cy="24" r="20" fill={INK} />
              <circle cx="46" cy="24" r="20" fill={INK} />
            </g>
          </g>
        </g>
        <AnimeManpu type="dust" x={280} y={1185} frame={bf} fps={fps} scale={1.15} />
        <ComicPopBadge text="× 2.300.000 BLOK!" x={540} y={675} rotate={-4} bg="#F97316" textColor="#FFFFFF" frame={bf} fps={fps} fontSize={32} />
      </svg>
    </AbsoluteFill>
  );
};

/** 12. Sungai Nil & Perahu Pengangkut Batu + Catatan Papirus Terbuka */
const EgyptPapyrusNileVoyageScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => {
  const boatX = 480 + Math.sin(t * 1.3) * 115;
  const bob = Math.sin(t * 3.1) * 11;
  return (
    <AbsoluteFill>
      <PaintedAnimeWorld file="bg_anime_nile_river.jpg" frame={bf} fps={fps} panMode="pan_right" clouds={true} sunbeams={true} />
      <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
        {/* Perahu kayu Mesir besar berlayar halus */}
        <g transform={`translate(${boatX.toFixed(1)}, ${(1155 + bob).toFixed(1)}) rotate(${(Math.sin(t * 2) * 2.5).toFixed(1)})`}>
          <line x1="-20" y1="10" x2="-20" y2="-310" stroke="#78350F" strokeWidth="16" strokeLinecap="round" />
          <path d="M -16 -295 Q 165 -245 145 -80 L -16 -86 Z" fill="#FFFDF7" stroke={INK} strokeWidth="6" />
          <path d="M -16 -215 L 142 -205 M -16 -145 L 144 -138" stroke="#EF4444" strokeWidth="12" />
          <rect x="-180" y="-76" width="135" height="98" rx="10" fill="#FDE68A" stroke={INK} strokeWidth="6" />
          <path d="M -280 -10 Q -240 90 0 90 Q 240 90 290 -35 Q 230 18 175 20 L -185 20 Q -240 18 -280 -10 Z" fill="#B45309" stroke={INK} strokeWidth="6.5" />
        </g>

        {/* Gulungan papirus cetak biru kanal Sungai Nil di atas kanan */}
        <g transform={`translate(785, ${(625 + Math.sin(t * 2.3) * 11).toFixed(1)}) rotate(-5)`}>
          <rect x="-125" y="-95" width="250" height="190" rx="16" fill="#FEF3C7" stroke={INK} strokeWidth="6" />
          <rect x="-140" y="-110" width="280" height="28" rx="14" fill="#D97706" stroke={INK} strokeWidth="4.5" />
          <rect x="-140" y="82" width="280" height="28" rx="14" fill="#D97706" stroke={INK} strokeWidth="4.5" />
          <polygon points="-50,-6 0,-60 50,-6" fill="#F59E0B" stroke={INK} strokeWidth="4" />
          <path d="M -85 40 Q -30 16 15 40 T 90 36" fill="none" stroke="#0EA5E9" strokeWidth="8" strokeLinecap="round" />
        </g>
        <ComicPopBadge text="KANAL SUNGAI NIL!" x={285} y={625} rotate={-7} bg="#0EA5E9" textColor="#FFFFFF" frame={bf} fps={fps} fontSize={28} />
      </svg>
    </AbsoluteFill>
  );
};

/** 13. Diagram Animasi Kereta Luncur Kayu Naik Tanjakan Landai dgn Roda & Tali Tambang */
const EgyptRampPulleyDiagramScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => {
  const step = (t * 0.52) % 1;
  const sledX = interpolate(step, [0, 1], [160, 720]);
  const sledY = interpolate(step, [0, 1], [1145, 795]);
  const gearRot = t * 110;
  return (
    <AbsoluteFill>
      <PaintedAnimeWorld file="bg_anime_giza_construction.jpg" frame={bf} fps={fps} panMode="drift_up" clouds={true} />
      <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
        {/* Tanjakan batu miring */}
        <polygon points="85,1235 880,750 930,835 125,1325" fill="#D99B4E" stroke={INK} strokeWidth="7" strokeLinejoin="round" />
        {/* Panah vektor gaya tarik bersinar */}
        <line x1="210" y1="1080" x2="740" y2="765" stroke="#FFE135" strokeWidth="10" strokeDasharray="24 14" strokeLinecap="round" />

        {/* Katrol berputar di puncak tanjakan */}
        <g transform={`translate(835, 740) rotate(${gearRot.toFixed(1)})`}>
          <circle cx="0" cy="0" r="46" fill="#F59E0B" stroke={INK} strokeWidth="6" />
          <line x1="-38" y1="0" x2="38" y2="0" stroke={INK} strokeWidth="6" />
          <line x1="0" y1="-38" x2="0" y2="38" stroke={INK} strokeWidth="6" />
        </g>

        {/* Kereta luncur kayu & blok batu naik terus */}
        <g transform={`translate(${sledX.toFixed(1)}, ${sledY.toFixed(1)}) rotate(-31)`}>
          <rect x="-78" y="18" width="156" height="22" rx="10" fill="#78350F" stroke={INK} strokeWidth="5" />
          <rect x="-56" y="-68" width="112" height="86" rx="10" fill="#FDE68A" stroke={INK} strokeWidth="6" />
          <line x1="56" y1="-15" x2="210" y2="-15" stroke="#78350F" strokeWidth="6" strokeDasharray="10 6" />
        </g>
        <AnimeManpu type="bulb" x={540} y={565} frame={bf} fps={fps} scale={1.1} />
      </svg>
    </AbsoluteFill>
  );
};

/** 14. Split Komik Diagonal: UFO Alien HOAKS vs Insinyur Mesir Bergaji Negara */
const EgyptAlienVsEngineerSplitScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => (
  <AbsoluteFill>
    <PaintedAnimeWorld file="bg_anime_science_lab.jpg" frame={bf} fps={fps} panMode="gentle_breathe" sunbeams={true} />
    <DiagonalMangaSplit frame={bf} fps={fps} leftTint="rgba(254, 202, 202, 0.44)" rightTint="rgba(187, 247, 208, 0.46)" />
    <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
      {/* KIRI: UFO Alien Mitos + stempel HOAKS */}
      <AnimeUfoAlien t={t} x={275} y={920} scale={0.95} />
      <ComicPopBadge text="HOAKS!" x={270} y={670} rotate={-10} bg="#EF4444" textColor="#FFFFFF" frame={bf} fps={fps} fontSize={36} />

      {/* KANAN: Insinyur Mesir bergaji negara dengan gulungan cetak biru */}
      <AnimeEgyptEngineer t={t} x={805} y={965} scale={1.1} />
      <AnimeManpu type="sparkle" x={810} y={715} frame={bf} fps={fps} scale={1.05} />
      <ComicPopBadge text="DIGAJI RESMI!" x={805} y={665} rotate={5} bg="#22C55E" textColor="#FFFFFF" frame={bf} fps={fps} delay={7} fontSize={28} />
    </svg>
  </AbsoluteFill>
);

/** 15. Fisika Malam Gurun: Siram Air ke Pasir -> Gesekan Turun -50%! */
const EgyptWetSandPhysicsTwistScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => {
  const cyc = (t * 0.5) % 1;
  const sledX = interpolate(cyc, [0, 0.35, 1], [190, 290, 680]);
  return (
    <AbsoluteFill>
      <PaintedAnimeWorld file="bg_anime_desert_twilight.jpg" frame={bf} fps={fps} panMode="zoom_in" sunbeams={false} />
      <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
        {/* Jejak pasir basah mengilap di depan kereta luncur */}
        <ellipse cx="640" cy="1175" rx="280" ry="44" fill="#0EA5E9" opacity="0.58" />
        <ellipse cx="640" cy="1175" rx="220" ry="28" fill="#7DD3FC" opacity="0.62" />

        {/* Kendi Mesir miring menyiram aliran air */}
        <g transform={`translate(790, 895) rotate(${(-32 + Math.sin(t * 7) * 5).toFixed(1)})`}>
          <ellipse cx="0" cy="0" rx="52" ry="70" fill="#C2410C" stroke={INK} strokeWidth="6" />
          <rect x="-24" y="-82" width="48" height="24" rx="8" fill="#EA580C" stroke={INK} strokeWidth="5" />
        </g>
        <path
          d={`M 738 925 Q 690 1045 645 1170`}
          fill="none"
          stroke="#38BDF8"
          strokeWidth="24"
          strokeLinecap="round"
        />

        {/* Kereta luncur batu raksasa meluncur super mulus */}
        <g transform={`translate(${sledX.toFixed(1)}, 1045)`}>
          <path d="M -115 88 L 130 88 Q 168 88 182 54 L 155 44 L -115 62 Z" fill="#92400E" stroke={INK} strokeWidth="6" />
          <rect x="-82" y="-70" width="170" height="134" rx="14" fill="#FDE68A" stroke={INK} strokeWidth="7" />
        </g>
        <AnimeManpu type="sparkle" x={620} y={880} frame={bf} fps={fps} scale={1.25} />
        <ComicPopBadge text="-50% GESEKAN!" x={540} y={625} rotate={-3} bg="#22C55E" textColor="#FFFFFF" frame={bf} fps={fps} fontSize={36} />
      </svg>
    </AbsoluteFill>
  );
};

/** 16. Bukit Senja Outro Mesir */
const EgyptSunsetOutroScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => (
  <AbsoluteFill>
    <PaintedAnimeWorld file="bg_anime_sunset_hill.jpg" frame={bf} fps={fps} panMode="pan_left" clouds={true} />
    <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
      {/* Globe miniatur & miniatur piramida keemasan berkilau di atas bukit */}
      <polygon points="350,1150 540,775 730,1150" fill="#F59E0B" stroke={INK} strokeWidth="7" strokeLinejoin="round" />
      <polygon points="540,775 730,1150 610,1150" fill="#B45309" opacity="0.6" />
      <AnimeManpu type="sparkle" x={540} y={685} frame={bf} fps={fps} scale={1.3} />
      <AnimeManpu type="hearts" x={765} y={865} frame={bf} fps={fps} scale={1.1} />
      <ComicPopBadge text="NEGARA MANA LAGI?" x={540} y={595} rotate={-2} bg="#FFE135" frame={bf} fps={fps} fontSize={32} />
    </svg>
  </AbsoluteFill>
);

/* ============================================================================
 * SERI 3 (17–24): BURUNG HANTU PUTAR LEHER 270° (8 SHOT UNIK)
 * ========================================================================== */

/** 17. Hutan Malam Bulan Purnama: Burung Hantu Memutar Kepala Ekstrem di Dahan Ek! */
const OwlMoonlitRotateHookScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => (
  <AbsoluteFill>
    <PaintedAnimeWorld file="bg_anime_owl_forest_night.jpg" frame={bf} fps={fps} panMode="gentle_breathe" nightGlow={true} sunbeams={false} />
    <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
      <AnimeHornedOwl mode="rotate_270" t={t} x={540} y={965} scale={1.08} />
      <AnimeManpu type="shock" x={335} y={640} frame={bf} fps={fps} scale={1.15} />
      <ComicPopBadge text="KREK?! 270°" x={775} y={635} rotate={7} bg="#FACC15" frame={bf} fps={fps} />
    </svg>
  </AbsoluteFill>
);

/** 18. Pengukur Busur Sudut Live 270° Mengelilingi Kepala Burung Hantu */
const OwlAngle270GaugeScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => {
  const phase = (Math.sin(t * 1.6 - Math.PI / 2) + 1) / 2;
  const deg = Math.round(phase * 270);
  return (
    <AbsoluteFill>
      <PaintedAnimeWorld file="bg_anime_owl_forest_night.jpg" frame={bf} fps={fps} panMode="zoom_in" nightGlow={true} sunbeams={false} />
      <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
        {/* Busur hologram pengukur sudut 270° */}
        <g transform="translate(540, 815)">
          <circle cx="0" cy="0" r="260" fill="none" stroke="#38BDF8" strokeWidth="14" strokeDasharray="1225 500" opacity="0.72" transform="rotate(-90)" />
          <circle cx="0" cy="0" r="228" fill="none" stroke="#FACC15" strokeWidth="10" strokeDasharray={`${(phase * 1075).toFixed(1)} 1600`} strokeLinecap="round" transform="rotate(-90)" />
        </g>
        <AnimeHornedOwl mode="rotate_270" t={t} x={540} y={1025} scale={1.0} headDeg={deg} />
        <g transform="translate(540, 1275)">
          <rect x="-155" y="-34" width="310" height="64" rx="22" fill="#FACC15" stroke={INK} strokeWidth="5.5" />
          <text x="0" y="10" textAnchor="middle" fontSize="34" fontWeight="900" fill={INK}>
            🔄 {deg}° / 270°
          </text>
        </g>
      </svg>
    </AbsoluteFill>
  );
};

/** 19. Gadget Pemindai Bola Mata Manusia vs Mata Teropong Tabung Burung Hantu */
const OwlBinocularEyesGadgetScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => {
  const glance = Math.sin(t * 3.8) * 24;
  const scanY = 670 + ((t * 150) % 410);
  return (
    <AbsoluteFill>
      <PaintedAnimeWorld file="bg_anime_science_lab.jpg" frame={bf} fps={fps} panMode="pan_right" sunbeams={true} />
      <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
        <g transform="translate(285, 895)">
          <rect x="-195" y="-225" width="390" height="450" rx="34" fill="#0F172A" stroke="#38BDF8" strokeWidth="6" />
          <text x="0" y="-162" textAnchor="middle" fontSize="28" fontWeight="900" fill="#7DD3FC">MATA MANUSIA</text>
          <circle cx="0" cy="-10" r="108" fill="#FFFFFF" stroke={INK} strokeWidth="6" />
          <circle cx={glance} cy="-10" r="46" fill="#0EA5E9" stroke={INK} strokeWidth="4" />
          <circle cx={glance} cy="-10" r="22" fill={INK} />
          <circle cx={glance - 10} cy="-22" r="9" fill="#FFFFFF" />
          <text x="0" y="165" textAnchor="middle" fontSize="28" fontWeight="800" fill="#4ADE80">✅ BEBAS MELIRIK</text>
        </g>

        <g transform="translate(795, 895)">
          <rect x="-195" y="-225" width="390" height="450" rx="34" fill="#0F172A" stroke="#FACC15" strokeWidth="6" />
          <text x="0" y="-162" textAnchor="middle" fontSize="28" fontWeight="900" fill="#FDE047">MATA TABUNG OWL</text>
          <path d="M -90 -82 L 62 -52 L 62 38 L -90 68 Z" fill="#FEF08A" stroke={INK} strokeWidth="6" />
          <ellipse cx="-90" cy="-10" rx="32" ry="74" fill="#FDE047" stroke={INK} strokeWidth="6" />
          <ellipse cx="-90" cy="-10" rx="18" ry="44" fill={INK} />
          <rect x="76" y="-36" width="54" height="46" rx="10" fill="#EF4444" stroke="#FFFFFF" strokeWidth="3.5" />
          <text x="103" y="-4" textAnchor="middle" fontSize="28">🔒</text>
          <text x="0" y="165" textAnchor="middle" fontSize="28" fontWeight="800" fill="#FCA5A5">❌ TERKUNCI TULANG</text>
        </g>
        <line x1="75" y1={scanY} x2="1005" y2={scanY} stroke="#38BDF8" strokeWidth="6" opacity="0.72" />
        <AnimeManpu type="bulb" x={540} y={595} frame={bf} fps={fps} scale={1.1} />
      </svg>
    </AbsoluteFill>
  );
};

/** 20. Split Komik: 7 Ruas Tulang Kaku Manusia vs 14 Ruas Super Lentur Burung Hantu */
const OwlNeckBonesSplitScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => (
  <AbsoluteFill>
    <PaintedAnimeWorld file="bg_anime_science_lab.jpg" frame={bf} fps={fps} panMode="gentle_breathe" sunbeams={true} />
    <DiagonalMangaSplit frame={bf} fps={fps} leftTint="rgba(219, 234, 254, 0.44)" rightTint="rgba(254, 240, 138, 0.44)" />
    <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
      {/* Kiri: 7 Ruas Kaku */}
      <g transform="translate(275, 745)">
        <rect x="-155" y="-45" width="310" height="535" rx="28" fill="#0F172A" stroke="#38BDF8" strokeWidth="5.5" />
        <text x="0" y="2" textAnchor="middle" fontSize="28" fontWeight="900" fill="#7DD3FC">MANUSIA: 7 RUAS</text>
        {Array.from({ length: 7 }, (_, i) => (
          <rect key={i} x="-38" y={36 + i * 56} width="76" height="36" rx="12" fill="#E0F2FE" stroke="#0284C7" strokeWidth="3.5" />
        ))}
        <text x="0" y="458" textAnchor="middle" fontSize="26" fontWeight="800" fill="#FCA5A5">MAKS 90°</text>
      </g>

      {/* Kanan: 14 Ruas S-Wave */}
      <g transform="translate(805, 745)">
        <rect x="-155" y="-45" width="310" height="535" rx="28" fill="#0F172A" stroke="#FACC15" strokeWidth="6" />
        <text x="0" y="2" textAnchor="middle" fontSize="28" fontWeight="900" fill="#FDE047">OWL: 14 RUAS!</text>
        {Array.from({ length: 14 }, (_, i) => {
          const offset = Math.sin((i / 13) * Math.PI * 1.5 + t * 2.8) * 44;
          return (
            <rect key={i} x={-30 + offset} y={28 + i * 28} width="60" height="20" rx="9" fill="#FEF08A" stroke="#CA8A04" strokeWidth="3" />
          );
        })}
        <text x="0" y="458" textAnchor="middle" fontSize="28" fontWeight="900" fill="#4ADE80">LENTUR 270°!</text>
      </g>
      <ComicPopBadge text="2× LEBIH LENTUR!" x={800} y={615} rotate={5} bg="#22C55E" textColor="#FFFFFF" frame={bf} fps={fps} fontSize={28} />
    </svg>
  </AbsoluteFill>
);

/** 21. Zoom Terowongan Tulang Leher: Rongga 10x Lebar Cegah Arteri Terjepit */
const OwlArteryTunnelZoomScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => (
  <AbsoluteFill>
    <PaintedAnimeWorld file="bg_anime_science_lab.jpg" frame={bf} fps={fps} panMode="zoom_in" sunbeams={false} warmTint="rgba(15,23,42,0.45)" />
    <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
      {/* Penampang tulang leher & ruang luas 10x */}
      <ellipse cx="540" cy="895" rx="260" ry="260" fill="#FEF3C7" stroke={INK} strokeWidth="8" />
      <ellipse cx="540" cy="895" rx="205" ry="205" fill="#1E293B" stroke="#94A3B8" strokeWidth="6" />
      {/* Pembuluh arteri merah longgar tepat di sumbu pusat */}
      <path d="M 540 540 L 540 1245" stroke="#EF4444" strokeWidth="36" strokeLinecap="round" />
      {[0, 1, 2, 3, 4].map((i) => {
        const y = 1210 - ((t * 175 + i * 130) % 640);
        return <circle key={i} cx={540 + Math.sin(t * 4 + i) * 7} cy={y} r="14" fill="#FCA5A5" />;
      })}
      <ComicPopBadge text="RONGGA 10× LEBAR!" x={540} y={595} rotate={-3} bg="#FACC15" frame={bf} fps={fps} fontSize={32} />
    </svg>
  </AbsoluteFill>
);

/** 22. Cutaway Aliran Darah & Kantung Cadangan Menuju Otak Burung Hantu */
const OwlBloodReservoirFlowScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => {
  const pulse = 1 + 0.09 * Math.sin(t * 5.2);
  return (
    <AbsoluteFill>
      <PaintedAnimeWorld file="bg_anime_owl_forest_night.jpg" frame={bf} fps={fps} panMode="pan_left" nightGlow={true} sunbeams={false} />
      <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
        {/* Otak bercahaya biru-emas di atas */}
        <ellipse cx="540" cy="685" rx="145" ry="96" fill="#38BDF8" stroke="#FFFFFF" strokeWidth="6" opacity="0.92" />
        <text x="540" y="695" textAnchor="middle" fontSize="30" fontWeight="900" fill="#FFFFFF">🧠 OTAK AMAN</text>
        {/* Pembuluh arteri menuju otak */}
        <path d="M 540 780 L 540 1060" stroke="#EF4444" strokeWidth="32" strokeLinecap="round" />
        {/* Kantung cadangan darah berdenyut */}
        <g transform={`translate(540, 1085) scale(${pulse.toFixed(3)})`}>
          <ellipse cx="0" cy="0" rx="150" ry="84" fill="#DC2626" stroke="#FFFFFF" strokeWidth="6" />
          <text x="0" y="10" textAnchor="middle" fontSize="28" fontWeight="900" fill="#FFFFFF">KANTUNG CADANGAN</text>
        </g>
        {/* Gelembung oksigen mengalir lancar ke atas */}
        {[0, 1, 2, 3].map((i) => {
          const y = 1040 - ((t * 160 + i * 70) % 260);
          return <circle key={i} cx={540 + Math.cos(t * 5 + i) * 6} cy={y} r="13" fill="#FEF08A" />;
        })}
        <AnimeManpu type="sparkle" x={765} y={665} frame={bf} fps={fps} scale={1.15} />
      </svg>
    </AbsoluteFill>
  );
};

/** 23. Hero Twist: Burung Hantu Mengepakkan Sayap + Blueprint Hidrolik Anti-Pingsan */
const OwlHydraulicTwistHeroScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => (
  <AbsoluteFill>
    <PaintedAnimeWorld file="bg_anime_owl_forest_night.jpg" frame={bf} fps={fps} panMode="zoom_out" nightGlow={true} sunbeams={false} />
    <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
      {/* Lingkaran blueprint hidrolik bersinar di balik sayap */}
      <circle cx="540" cy="915" r="290" fill="none" stroke="#38BDF8" strokeWidth="6" strokeDasharray="18 14" opacity="0.65" />
      <AnimeHornedOwl mode="wings_spread" t={t} x={540} y={965} scale={1.08} />
      <AnimeManpu type="bulb" x={540} y={560} frame={bf} fps={fps} scale={1.2} />
      <ComicPopBadge text="ANTI PINGSAN!" x={540} y={1240} rotate={-3} bg="#22C55E" textColor="#FFFFFF" frame={bf} fps={fps} fontSize={34} />
    </svg>
  </AbsoluteFill>
);

/** 24. Penutup Fajar Hangat: Burung Hantu Mengedip Manis di Bukit Senja */
const OwlDawnOutroScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => (
  <AbsoluteFill>
    <PaintedAnimeWorld file="bg_anime_sunset_hill.jpg" frame={bf} fps={fps} panMode="drift_up" clouds={true} />
    <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
      <AnimeHornedOwl mode="sleepy_happy" t={t} x={540} y={1025} scale={1.06} />
      <AnimeManpu type="hearts" x={540} y={660} frame={bf} fps={fps} scale={1.3} />
      <AnimeManpu type="sparkle" x={295} y={825} frame={bf} fps={fps} scale={1.05} />
      <ComicPopBadge text="HEWAN APA LAGI?" x={540} y={575} rotate={-2} bg="#FFE135" frame={bf} fps={fps} fontSize={32} />
    </svg>
  </AbsoluteFill>
);

/* ============================================================================
 * 4 ADEGAN UMUM / NEGARA / OTAK (DIPERKUAT DENGAN PAINTED ANIME WORLD)
 * ========================================================================== */

const WorldFlightHeroScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => {
  const shift = ((t * 46) % 260) - 130;
  const planeAngle = (t * 48) % 360;
  return (
    <AbsoluteFill>
      <PaintedAnimeWorld file="bg_anime_tropical_lagoon.jpg" frame={bf} fps={fps} panMode="pan_right" clouds={true} />
      <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
        <defs>
          <clipPath id="as_world_globe_clip">
            <circle cx="540" cy="860" r="270" />
          </clipPath>
        </defs>
        <circle cx="540" cy="860" r="270" fill="#0EA5E9" stroke={INK} strokeWidth="8" />
        <g clipPath="url(#as_world_globe_clip)">
          <g transform={`translate(${shift.toFixed(1)}, 0)`}>
            <path d="M 320 750 C 390 700, 490 750, 460 840 C 430 910, 330 900, 310 830 Z" fill="#67CA6E" stroke={INK} strokeWidth="5" />
            <path d="M 550 700 C 660 670, 750 750, 720 860 C 690 960, 580 980, 550 880 Z" fill="#82D87C" stroke={INK} strokeWidth="5" />
          </g>
        </g>
        <circle cx="540" cy="860" r="270" fill="none" stroke={INK} strokeWidth="8" />
        <ellipse cx="540" cy="860" rx="355" ry="135" fill="none" stroke="#FFFFFF" strokeWidth="6" strokeDasharray="16 12" transform="rotate(-16 540 860)" />
        <g transform={`rotate(${planeAngle.toFixed(1)} 540 860) translate(0, -330)`}>
          <path d="M -36 0 L 28 -10 L 46 0 L 28 10 Z" fill="#EF4444" stroke={INK} strokeWidth="5" />
          <polygon points="-8,-6 14,-34 24,-34 10,-6" fill="#FDE047" stroke={INK} strokeWidth="4" />
        </g>
      </svg>
    </AbsoluteFill>
  );
};

const JapanShinkansenScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => {
  const trainX = ((t * 280) % 1450) - 260;
  return (
    <AbsoluteFill>
      <PaintedAnimeWorld file="bg_anime_sunset_hill.jpg" frame={bf} fps={fps} panMode="pan_right" clouds={true} />
      <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
        <path d="M 90 1080 L 450 580 L 630 580 L 990 1080 Z" fill="#5D87C9" stroke={INK} strokeWidth="7" strokeLinejoin="round" />
        <path d="M 450 580 L 630 580 L 705 695 L 620 672 L 540 715 L 460 672 L 375 695 Z" fill="#FFFFFF" stroke={INK} strokeWidth="5" />
        <g transform="translate(220, 880)">
          <rect x="-45" y="25" width="22" height="175" fill="#EF4444" stroke={INK} strokeWidth="5" />
          <rect x="23" y="25" width="22" height="175" fill="#EF4444" stroke={INK} strokeWidth="5" />
          <path d="M -85 15 Q 0 38 85 15 L 74 38 Q 0 48 -74 38 Z" fill="#EF4444" stroke={INK} strokeWidth="5" />
          <rect x="-64" y="65" width="128" height="18" fill="#EF4444" stroke={INK} strokeWidth="4" />
        </g>
        <rect x="0" y="1080" width="1080" height="36" fill="#64748B" stroke={INK} strokeWidth="5" />
        <g transform={`translate(${trainX.toFixed(1)}, 1015)`}>
          <path d="M 0 18 L 250 18 Q 320 18 340 65 L 0 65 Z" fill="#FFFFFF" stroke={INK} strokeWidth="6" />
          <rect x="0" y="42" width="318" height="13" fill="#0EA5E9" />
        </g>
        {[0, 1, 2, 3, 4, 5, 6].map((i) => (
          <ellipse key={i} cx={(i * 155 + t * 80) % 1080} cy={320 + ((i * 120 + t * 90) % 720)} rx="14" ry="8" fill="#FFB7CE" stroke="#EC4899" strokeWidth="2" />
        ))}
      </svg>
    </AbsoluteFill>
  );
};

const IndonesiaNusantaraScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => {
  const wave = Math.sin(t * 2.8) * 14;
  const shipX = 520 + Math.sin(t * 1.1) * 120;
  return (
    <AbsoluteFill>
      <PaintedAnimeWorld file="bg_anime_tropical_lagoon.jpg" frame={bf} fps={fps} panMode="pan_left" clouds={true} />
      <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
        <path d="M 40 1030 L 210 790 L 380 1030 Z" fill="#16A34A" stroke={INK} strokeWidth="6" strokeLinejoin="round" />
        <path d="M 650 1030 C 740 870, 900 880, 1020 1030 Z" fill="#22C55E" stroke={INK} strokeWidth="6" />
        <g transform={`translate(${shipX.toFixed(1)}, ${(985 + wave * 0.7).toFixed(1)})`}>
          <line x1="0" y1="0" x2="0" y2="-220" stroke="#78350F" strokeWidth="14" />
          <polygon points="8,-200 135,-65 8,-45" fill="#FFFDF7" stroke={INK} strokeWidth="5" />
          <polygon points="-8,-175 -115,-55 -8,-45" fill="#FEF3C7" stroke={INK} strokeWidth="5" />
          <rect x="0" y="-220" width="66" height="22" fill="#EF4444" stroke={INK} strokeWidth="3.5" />
          <rect x="0" y="-198" width="66" height="22" fill="#FFFFFF" stroke={INK} strokeWidth="3.5" />
          <path d="M -165 0 L 165 0 L 125 68 L -125 68 Z" fill="#B45309" stroke={INK} strokeWidth="6" />
        </g>
      </svg>
    </AbsoluteFill>
  );
};

const BrainDoorwayPortalScene: React.FC<{ t: number; bf: number; fps: number }> = ({ t, bf, fps }) => {
  const glow = 1 + 0.05 * Math.sin(t * 3.5);
  return (
    <AbsoluteFill>
      <PaintedAnimeWorld file="bg_anime_living_room.jpg" frame={bf} fps={fps} panMode="zoom_in" />
      <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 2 }}>
        <g transform="translate(540, 865)">
          <rect x="-175" y="-295" width="350" height="585" rx="22" fill="#FB7185" stroke={INK} strokeWidth="7" />
          <rect x="-140" y="-260" width="280" height="545" rx="14" fill="#38BDF8" stroke={INK} strokeWidth="5" />
          <ellipse cx="0" cy="10" rx={110 * glow} ry={175 * glow} fill="#BAE6FD" opacity="0.72" />
          {[[-230, -140, "#FACC15"], [240, -90, "#4ADE80"], [-215, 110, "#FB7185"]].map(([fx, fy, col], i) => (
            <g key={i} transform={`translate(${Number(fx) + Math.sin(t * 3 + i) * 14}, ${Number(fy) + Math.cos(t * 2.5 + i) * 16})`}>
              <rect x="-52" y="-36" width="104" height="72" rx="14" fill={String(col)} stroke={INK} strokeWidth="4.5" />
              <rect x="-52" y="-48" width="48" height="18" rx="6" fill={String(col)} stroke={INK} strokeWidth="4" />
            </g>
          ))}
        </g>
      </svg>
    </AbsoluteFill>
  );
};

export const FullScreenActionStage: React.FC<{
  actionScene: string;
  frame: number;
  beatFrame?: number;
  fps: number;
}> = ({ actionScene, frame, beatFrame, fps }) => {
  const t = frame / fps;
  const bf = beatFrame ?? frame;

  let sceneEl: React.ReactNode = null;
  switch (actionScene) {
    // 24 Shot Unik Kucing / Mesir / Burung Hantu + alias lama
    case "cat_bath_panic_hook":
    case "cat_splash_panic":
      sceneEl = <CatBathPanicHookScene t={t} bf={bf} fps={fps} />;
      break;
    case "cat_myth_comic_split":
      sceneEl = <CatMythComicSplitScene t={t} bf={bf} fps={fps} />;
      break;
    case "cat_fur_microscope_gadget":
    case "cat_heavy_fur":
      sceneEl = <CatFurMicroscopeGadgetScene t={t} bf={bf} fps={fps} />;
      break;
    case "cat_weight_scale_gag":
      sceneEl = <CatWeightScaleGagScene t={t} bf={bf} fps={fps} />;
      break;
    case "cat_time_portal_desert":
    case "cat_desert_origin":
      sceneEl = <CatTimePortalDesertScene t={t} bf={bf} fps={fps} />;
      break;
    case "cat_sensory_overload_closeup":
      sceneEl = <CatSensoryOverloadCloseupScene t={t} bf={bf} fps={fps} />;
      break;
    case "cat_lagoon_swim_twist":
    case "cat_swim_happy":
      sceneEl = <CatLagoonSwimTwistScene t={t} bf={bf} fps={fps} />;
      break;
    case "cat_cozy_outro_chat":
      sceneEl = <CatCozyOutroChatScene t={t} bf={bf} fps={fps} />;
      break;

    case "egypt_giza_hero_hook":
    case "egypt_pyramid_build":
      sceneEl = <EgyptGizaHeroHookScene t={t} bf={bf} fps={fps} />;
      break;
    case "egypt_time_scale_4500":
      sceneEl = <EgyptTimeScale4500Scene t={t} bf={bf} fps={fps} />;
      break;
    case "egypt_giant_block_scale":
      sceneEl = <EgyptGiantBlockScaleScene t={t} bf={bf} fps={fps} />;
      break;
    case "egypt_papyrus_nile_voyage":
    case "egypt_nile_boat":
      sceneEl = <EgyptPapyrusNileVoyageScene t={t} bf={bf} fps={fps} />;
      break;
    case "egypt_ramp_pulley_diagram":
      sceneEl = <EgyptRampPulleyDiagramScene t={t} bf={bf} fps={fps} />;
      break;
    case "egypt_alien_vs_engineer_split":
    case "egypt_workers_compare":
      sceneEl = <EgyptAlienVsEngineerSplitScene t={t} bf={bf} fps={fps} />;
      break;
    case "egypt_wet_sand_physics_twist":
    case "egypt_wet_sand":
      sceneEl = <EgyptWetSandPhysicsTwistScene t={t} bf={bf} fps={fps} />;
      break;
    case "egypt_sunset_outro":
      sceneEl = <EgyptSunsetOutroScene t={t} bf={bf} fps={fps} />;
      break;

    case "owl_moonlit_rotate_hook":
    case "owl_night_rotate":
      sceneEl = <OwlMoonlitRotateHookScene t={t} bf={bf} fps={fps} />;
      break;
    case "owl_angle_270_gauge":
      sceneEl = <OwlAngle270GaugeScene t={t} bf={bf} fps={fps} />;
      break;
    case "owl_binocular_eyes_gadget":
    case "owl_tube_eyes":
      sceneEl = <OwlBinocularEyesGadgetScene t={t} bf={bf} fps={fps} />;
      break;
    case "owl_neck_bones_split":
    case "owl_vertebrae_xray":
      sceneEl = <OwlNeckBonesSplitScene t={t} bf={bf} fps={fps} />;
      break;
    case "owl_artery_tunnel_zoom":
      sceneEl = <OwlArteryTunnelZoomScene t={t} bf={bf} fps={fps} />;
      break;
    case "owl_blood_reservoir_flow":
    case "owl_blood_reservoir":
      sceneEl = <OwlBloodReservoirFlowScene t={t} bf={bf} fps={fps} />;
      break;
    case "owl_hydraulic_twist_hero":
      sceneEl = <OwlHydraulicTwistHeroScene t={t} bf={bf} fps={fps} />;
      break;
    case "owl_dawn_outro":
      sceneEl = <OwlDawnOutroScene t={t} bf={bf} fps={fps} />;
      break;

    case "world_flight_hero":
      sceneEl = <WorldFlightHeroScene t={t} bf={bf} fps={fps} />;
      break;
    case "japan_shinkansen_street":
      sceneEl = <JapanShinkansenScene t={t} bf={bf} fps={fps} />;
      break;
    case "indonesia_nusantara_voyage":
      sceneEl = <IndonesiaNusantaraScene t={t} bf={bf} fps={fps} />;
      break;
    case "brain_doorway_portal":
      sceneEl = <BrainDoorwayPortalScene t={t} bf={bf} fps={fps} />;
      break;
    default:
      return null;
  }

  return (
    <AbsoluteFill
      style={{
        pointerEvents: "none",
        fontFamily: "'Space Grotesk', 'Plus Jakarta Sans', 'Bahnschrift', 'Segoe UI', sans-serif",
      }}
    >
      {sceneEl}
    </AbsoluteFill>
  );
};
