import React from "react";
import { ThreeCanvas } from "@remotion/three";
import { useThree } from "@react-three/fiber";
import {
  AbsoluteFill,
  CalculateMetadataFunction,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { CutawayModelRouter } from "./CutawayModels";
import { Engineering3DProps, EngineeringCue } from "./types";

export const DEFAULT_ENGINEERING_3D_PROPS: Engineering3DProps = {
  width: 1080,
  height: 1920,
  fps: 30,
  durationSec: 6,
  title: "Cara Kerja Sistem Cutaway 3D",
  archetype: "engine_piston_turbo",
  categoryLabel: "MESIN & MEKANIKA",
  bgHex: "#111827",
  accentHex: "#f97316",
  highlightHex: "#facc15",
  cues: [
    {
      id: "S01",
      index: 0,
      startSec: 0,
      endSec: 3,
      headline: "PISTON NAIK TURUN",
      subtext: "Mengubah ledakan jadi putaran",
      layout: "hook_burst",
      activeTag: "LANGKAH KOMPRESI",
      revealStage: 0.4,
      flowSpeed: 1.8,
      camera: { azimuth: 0.2, elevation: 0.2, distance: 6.5, targetY: 0.12, cut: true },
    },
    {
      id: "S02",
      index: 1,
      startSec: 3,
      endSec: 6,
      headline: "TURBO BERPUTAR CEPAT",
      subtext: "Menyuplai udara ekstra ke ruang bakar",
      layout: "cutaway_diagram",
      activeTag: "TURBOCHARGER",
      revealStage: 1.0,
      flowSpeed: 2.3,
      camera: { azimuth: -0.45, elevation: 0.24, distance: 5.8, targetY: 0.1, cut: false },
    },
  ],
  captions: [
    {
      start: 0.2,
      end: 1.2,
      words: [
        { word: "Piston", start: 0.2, end: 0.7, isKey: true },
        { word: "bergerak", start: 0.7, end: 1.2, isKey: false },
      ],
    },
  ],
};

export const calculateEngineering3DMetadata: CalculateMetadataFunction<Engineering3DProps> = ({
  props,
}) => {
  const fps = props.fps || 30;
  const totalFrames = Math.max(60, Math.ceil((props.durationSec || 6) * fps));
  return {
    durationInFrames: totalFrames,
    fps,
    width: props.width || 1080,
    height: props.height || 1920,
  };
};

const CameraRig3D: React.FC<{
  cue: EngineeringCue;
  prevCue: EngineeringCue;
  localSec: number;
  globalSec: number;
}> = ({ cue, prevCue, localSec, globalSec }) => {
  const { camera } = useThree();
  const dur = Math.max(0.4, cue.endSec - cue.startSec);
  const blend = cue.camera.cut ? 1 : Math.min(1, localSec / Math.min(0.9, dur * 0.45));
  const ease = 1 - Math.pow(1 - blend, 3);

  const azBase = prevCue.camera.azimuth + (cue.camera.azimuth - prevCue.camera.azimuth) * ease;
  const elBase = prevCue.camera.elevation + (cue.camera.elevation - prevCue.camera.elevation) * ease;
  const distBase = prevCue.camera.distance + (cue.camera.distance - prevCue.camera.distance) * ease;
  const tyBase = prevCue.camera.targetY + (cue.camera.targetY - prevCue.camera.targetY) * ease;

  const az = azBase + Math.sin(globalSec * 0.45) * 0.10;
  const el = elBase + Math.cos(globalSec * 0.35) * 0.04;
  const dist = distBase - (localSec / dur) * 0.25;

  camera.position.set(
    Math.sin(az) * Math.cos(el) * dist,
    tyBase + Math.sin(el) * dist,
    Math.cos(az) * Math.cos(el) * dist
  );
  camera.lookAt(0, tyBase, 0);
  return null;
};

export const Engineering3DShort: React.FC<Engineering3DProps> = (props) => {
  const frame = useCurrentFrame();
  const { fps, width, height, durationInFrames } = useVideoConfig();
  const curSec = frame / fps;

  const cues = props.cues?.length ? props.cues : DEFAULT_ENGINEERING_3D_PROPS.cues;
  let cueIdx = 0;
  for (let i = 0; i < cues.length; i++) {
    if (curSec >= cues[i].startSec) cueIdx = i;
  }
  const cue = cues[cueIdx];
  const prevCue = cues[Math.max(0, cueIdx - 1)];
  const localSec = Math.max(0, curSec - cue.startSec);
  const localFrame = Math.floor(localSec * fps);

  const tagSpring = spring({
    frame: localFrame,
    fps,
    config: { damping: 14, stiffness: 160, mass: 0.7 },
  });
  const tagScale = interpolate(tagSpring, [0, 1], [0.75, 1]);

  const activeCard = props.captions?.find((c) => curSec >= c.start && curSec <= c.end + 0.12);
  const capAgeFrames = activeCard ? Math.max(0, (curSec - activeCard.start) * fps) : 0;
  const capScale = activeCard ? interpolate(capAgeFrames, [0, 3], [0.82, 1], { extrapolateRight: "clamp" }) : 1;

  const progressPct = Math.min(100, (frame / Math.max(1, durationInFrames - 1)) * 100);
  const isDaylight = Boolean(props.isDaylight);
  const useRoadSign = props.bannerStyle === "roadsign_green" && (cueIdx === 0 || props.archetype === "street_3d_sim_id");

  const variantPalette = {
    red: { bg: "#ef4444", fg: "#ffffff", border: "#ffffff" },
    yellow: { bg: "#facc15", fg: "#0f172a", border: "#0f172a" },
    blue: { bg: "#2563eb", fg: "#ffffff", border: "#ffffff" },
    green: { bg: "#14532d", fg: "#ffffff", border: "#ffffff" },
  }[cue.badgeVariant || (isDaylight ? "yellow" : "red")];

  const bgGradient = isDaylight
    ? "linear-gradient(180deg, #bae6fd 0%, #e0f2fe 38%, #86efac 100%)"
    : props.archetype === "street_3d_sim_id"
      ? "linear-gradient(180deg, #2e1f3a 0%, #7c3e45 36%, #1e293b 70%, #0f172a 100%)"
      : `radial-gradient(circle at 50% 38%, ${props.accentHex}30 0%, ${props.bgHex} 58%, #020617 100%)`;

  return (
    <AbsoluteFill
      style={{
        background: bgGradient,
        fontFamily: "'Plus Jakarta Sans', 'Space Grotesk', system-ui, sans-serif",
      }}
    >
      {/* Layer 1: True 3D Procedural Diorama / Cutaway Stage */}
      <ThreeCanvas
        linear
        width={width}
        height={height}
        camera={{ fov: 40, near: 0.1, far: 100, position: [0, 1.4, 6.8] }}
      >
        <hemisphereLight
          args={[isDaylight ? "#f0f9ff" : "#cbd5e1", isDaylight ? "#4ade80" : "#334155", isDaylight ? 1.35 : 1.05]}
        />
        <ambientLight intensity={isDaylight ? 0.6 : 0.72} />
        <directionalLight position={[4.5, 7.5, 5.5]} intensity={isDaylight ? 2.1 : 2.1} color={isDaylight ? "#fffbeb" : "#fde68a"} />
        <directionalLight position={[-5, 3.0, 4.5]} intensity={isDaylight ? 0.8 : 1.15} color={isDaylight ? "#bae6fd" : "#fed7aa"} />
        <pointLight position={[0, 1.5, 4.5]} intensity={isDaylight ? 0.35 : 0.95} color="#f8fafc" />
        <CameraRig3D cue={cue} prevCue={prevCue} localSec={localSec} globalSec={curSec} />
        <CutawayModelRouter
          archetype={props.archetype}
          t={curSec}
          revealStage={cue.revealStage}
          flowSpeed={cue.flowSpeed}
          accentHex={props.accentHex}
          highlightHex={props.highlightHex}
        />
      </ThreeCanvas>

      {/* Progress Bar tipis di paling atas */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          height: 8,
          width: `${progressPct}%`,
          backgroundColor: isDaylight ? "#2563eb" : props.highlightHex,
        }}
      />

      {/* Top Banner — gaya Rambu Jalan Hijau (kilas60detik) atau Pill Warna Tebal (Kalau Boleh Tau) */}
      <div
        style={{
          position: "absolute",
          top: 90,
          left: 44,
          right: 44,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 14,
          transform: `scale(${tagScale})`,
        }}
      >
        {useRoadSign ? (
          <div
            style={{
              backgroundColor: "#14532d",
              border: "6px solid #ffffff",
              borderRadius: 24,
              padding: "20px 36px",
              boxShadow: "0 14px 36px rgba(0,0,0,0.45)",
              textAlign: "center",
              maxWidth: 880,
            }}
          >
            <div style={{ fontSize: 52, fontWeight: 800, color: "#ffffff", lineHeight: 1.12, letterSpacing: "0.01em" }}>
              {cue.headline}
            </div>
            {cue.subtext && (
              <div style={{ fontSize: 32, fontWeight: 800, color: "#facc15", marginTop: 8 }}>
                {cue.subtext}
              </div>
            )}
          </div>
        ) : (
          <div
            style={{
              backgroundColor: variantPalette.bg,
              color: variantPalette.fg,
              border: `4px solid ${variantPalette.border}`,
              borderRadius: 999,
              padding: "16px 40px",
              fontSize: 44,
              fontWeight: 800,
              lineHeight: 1.08,
              boxShadow: "0 12px 28px rgba(0,0,0,0.28)",
              textAlign: "center",
              maxWidth: 920,
            }}
          >
            {cue.headline}
          </div>
        )}
      </div>

      {/* Badge statistik kecil di pojok atas bila tersedia (tidak menutupi dunia 3D di tengah!) */}
      {cue.activeTag && (
        <div
          style={{
            position: "absolute",
            top: 235,
            right: 48,
            backgroundColor: "rgba(15, 23, 42, 0.85)",
            color: "#facc15",
            border: "2px solid #facc15",
            borderRadius: 12,
            padding: "8px 18px",
            fontSize: 26,
            fontWeight: 800,
            boxShadow: "0 8px 20px rgba(0,0,0,0.3)",
          }}
        >
          {cue.activeTag}
        </div>
      )}

      {/* Sleek Inline Active-Word Pill Subtitles di 72% tinggi layar (bebas area tombol UI bawah 20%) */}
      {activeCard && (
        <div
          style={{
            position: "absolute",
            top: "72%",
            left: 44,
            right: 44,
            display: "flex",
            justifyContent: "center",
            transform: `translateY(-50%) scale(${capScale})`,
          }}
        >
          <div
            style={{
              display: "inline-flex",
              alignItems: "center",
              flexWrap: "wrap",
              justifyContent: "center",
              gap: 12,
              backgroundColor: isDaylight ? "transparent" : "rgba(15, 23, 42, 0.82)",
              borderRadius: 20,
              padding: isDaylight ? "6px 12px" : "12px 26px",
              boxShadow: isDaylight ? "none" : "0 10px 26px rgba(0,0,0,0.45)",
            }}
          >
            {activeCard.words.map((w, idx) => {
              const isActive = curSec >= w.start && curSec <= w.end + 0.08;
              return (
                <span
                  key={idx}
                  style={{
                    fontSize: 46,
                    fontWeight: 800,
                    padding: isActive ? "4px 16px" : "4px 2px",
                    borderRadius: 12,
                    backgroundColor: isActive ? (isDaylight ? "#2563eb" : "#facc15") : "transparent",
                    color: isActive ? (isDaylight ? "#ffffff" : "#0f172a") : "#ffffff",
                    textShadow: isActive ? "none" : "0 4px 12px rgba(0,0,0,0.85), 0 0 4px rgba(0,0,0,0.95)",
                    letterSpacing: "-0.01em",
                  }}
                >
                  {w.word}
                </span>
              );
            })}
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};
