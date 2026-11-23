import React from "react";
import { AbsoluteFill, interpolate, spring } from "remotion";
import { LayoutType, ThemeSpec, TransitionType } from "./types";

export function springPop(frame: number, fps: number, delayFrames = 0): number {
  return spring({
    frame: Math.max(0, frame - delayFrames),
    fps,
    config: { damping: 14, stiffness: 170, mass: 0.7 },
  });
}

export function springSlide(frame: number, fps: number, delayFrames = 0): number {
  return spring({
    frame: Math.max(0, frame - delayFrames),
    fps,
    config: { damping: 17, stiffness: 135, mass: 0.85 },
  });
}

export function parseStatDisplay(raw: string): {
  prefix: string;
  target: number;
  decimals: number;
  suffix: string;
  hasThousandsDot: boolean;
} {
  const clean = (raw || "100%").trim();
  const match = clean.match(/^([^\d]*)(\d+(?:[.,]\d+)?)(.*)$/);
  if (!match) {
    return { prefix: "", target: 100, decimals: 0, suffix: clean, hasThousandsDot: false };
  }
  const prefix = match[1] ?? "";
  let numStr = match[2] ?? "100";
  const suffix = match[3] ?? "";

  const isThousands = /^\d{1,3}(?:\.\d{3})+$/.test(numStr);
  let decimals = 0;
  if (isThousands) {
    numStr = numStr.replace(/\./g, "");
  } else {
    const normalized = numStr.replace(",", ".");
    const dotIdx = normalized.indexOf(".");
    if (dotIdx !== -1) {
      decimals = normalized.length - dotIdx - 1;
    }
    numStr = normalized;
  }

  return {
    prefix,
    target: Number.parseFloat(numStr) || 0,
    decimals,
    suffix,
    hasThousandsDot: isThousands,
  };
}

export function formatStatCounter(raw: string, progress01: number): string {
  const parsed = parseStatDisplay(raw);
  const current = parsed.target * Math.max(0, Math.min(1, progress01));
  let formatted: string;
  if (parsed.hasThousandsDot) {
    formatted = Math.round(current)
      .toString()
      .replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  } else if (parsed.decimals > 0) {
    formatted = current.toFixed(parsed.decimals);
  } else {
    formatted = Math.round(current).toString();
  }
  return `${parsed.prefix}${formatted}${parsed.suffix}`;
}

const PARTICLE_SEEDS = Array.from({ length: 24 }, (_, i) => {
  const a = (i * 137.508) % 360;
  return {
    xPct: ((i * 37 + 13) % 94) + 3,
    yPct: ((i * 53 + 7) % 92) + 4,
    size: 4 + (i % 5) * 2.5,
    speed: 0.4 + (i % 4) * 0.22,
    phase: (a * Math.PI) / 180,
    alpha: 0.16 + (i % 4) * 0.08,
  };
});

export const AnimatedBackground: React.FC<{
  frame: number;
  fps: number;
  theme: ThemeSpec;
}> = ({ frame, fps, theme }) => {
  const t = frame / fps;
  const orb1X = 18 + Math.sin(t * 0.35) * 10;
  const orb1Y = 24 + Math.cos(t * 0.28) * 8;
  const orb2X = 80 + Math.cos(t * 0.31) * 10;
  const orb2Y = 66 + Math.sin(t * 0.24) * 9;
  const gridDriftX = (t * 14) % 72;
  const gridDriftY = (t * 10) % 72;

  return (
    <AbsoluteFill
      style={{
        background: `linear-gradient(170deg, ${theme.bgTop} 0%, ${theme.bgMid} 52%, ${theme.bgBottom} 100%)`,
        overflow: "hidden",
      }}
    >
      {/* Orbs parallax cahaya lembut */}
      <div
        style={{
          position: "absolute",
          left: `${orb1X}%`,
          top: `${orb1Y}%`,
          width: 920,
          height: 920,
          transform: "translate(-50%, -50%)",
          borderRadius: "50%",
          background: `radial-gradient(circle, ${theme.glowPrimary} 0%, rgba(0,0,0,0) 68%)`,
        }}
      />
      <div
        style={{
          position: "absolute",
          left: `${orb2X}%`,
          top: `${orb2Y}%`,
          width: 860,
          height: 860,
          transform: "translate(-50%, -50%)",
          borderRadius: "50%",
          background: `radial-gradient(circle, ${theme.glowSecondary} 0%, rgba(0,0,0,0) 68%)`,
        }}
      />

      {/* Pattern grid bergerak */}
      <svg
        width="1080"
        height="1920"
        viewBox="0 0 1080 1920"
        style={{ position: "absolute", inset: 0, opacity: 0.72 }}
      >
        <defs>
          <pattern
            id="bgPattern"
            width="72"
            height="72"
            patternUnits="userSpaceOnUse"
            patternTransform={`translate(${gridDriftX.toFixed(1)}, ${gridDriftY.toFixed(1)})`}
          >
            {theme.gridStyle === "blueprint" ? (
              <>
                <path
                  d="M 72 0 L 0 0 0 72"
                  fill="none"
                  stroke={theme.gridColor}
                  strokeWidth="1.2"
                />
                <circle cx="0" cy="0" r="2.2" fill={theme.gridColor} />
              </>
            ) : theme.gridStyle === "halftone" ? (
              <circle cx="18" cy="18" r="2.6" fill={theme.gridColor} />
            ) : (
              <>
                <circle cx="16" cy="16" r="2.2" fill={theme.gridColor} />
                <circle cx="52" cy="48" r="1.4" fill={theme.gridColor} />
              </>
            )}
          </pattern>
        </defs>
        <rect width="1080" height="1920" fill="url(#bgPattern)" />
      </svg>

      {/* Partikel bokeh melayang deterministik */}
      <svg
        width="1080"
        height="1920"
        viewBox="0 0 1080 1920"
        style={{ position: "absolute", inset: 0 }}
      >
        {PARTICLE_SEEDS.map((p, idx) => {
          const yOffset = ((t * 28 * p.speed + idx * 90) % 2100) - 90;
          const xWobble = Math.sin(t * p.speed + p.phase) * 18;
          const cx = (p.xPct / 100) * 1080 + xWobble;
          const cy = 1960 - yOffset;
          const pulse = 0.75 + 0.25 * Math.sin(t * 2.0 + p.phase);
          return (
            <circle
              key={idx}
              cx={cx}
              cy={cy}
              r={p.size * pulse}
              fill={idx % 2 === 0 ? theme.accentPrimary : theme.accentWarm}
              opacity={p.alpha}
            />
          );
        })}
      </svg>

      {/* Edge cinematic vignette */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "radial-gradient(ellipse at center, rgba(0,0,0,0) 54%, rgba(3,6,16,0.58) 100%)",
        }}
      />
    </AbsoluteFill>
  );
};

export const CameraRig: React.FC<{
  beatFrame: number;
  fps: number;
  layout: LayoutType;
  beatIndex?: number;
  children: React.ReactNode;
}> = ({ beatFrame, fps, layout, beatIndex = 0, children }) => {
  const sec = beatFrame / fps;
  const mode = Math.abs(beatIndex) % 6;
  let camScale = 1.0 + Math.min(0.075, sec * 0.013);
  let camX = 0;
  let camY = 0;

  if (mode === 1) {
    // Pan horizontal halus kiri -> kanan
    camScale = 1.045;
    camX = interpolate(sec, [0, 5.5], [-24, 24], { extrapolateRight: "clamp" });
  } else if (mode === 2) {
    // Crane vertikal naik halus
    camScale = 1.045;
    camY = interpolate(sec, [0, 5.5], [22, -20], { extrapolateRight: "clamp" });
  } else if (mode === 3) {
    // Zoom-out reveal sinematik
    camScale = interpolate(sec, [0, 5.5], [1.085, 1.01], { extrapolateRight: "clamp" });
  } else if (mode === 4) {
    // Pan kanan -> kiri
    camScale = 1.045;
    camX = interpolate(sec, [0, 5.5], [24, -24], { extrapolateRight: "clamp" });
  } else if (mode === 5) {
    // Punch-in energik + napas lembut
    camScale = 1.025 + 0.016 * Math.sin(sec * 2.1);
    camX = Math.sin(sec * 1.2) * 9;
    camY = Math.cos(sec * 1.1) * 6;
  }

  const entryPunch = interpolate(beatFrame, [0, 7], [1.045, 1.0], {
    extrapolateRight: "clamp",
  });
  const isImpactBeat = layout === "hook_burst" || layout === "twist_reveal" || layout === "big_stat";
  const shakeDecay = isImpactBeat ? Math.max(0, 1 - beatFrame / 10) : 0;
  const shakeX = shakeDecay * Math.sin(beatFrame * 3.1) * 9;
  const shakeY = shakeDecay * Math.cos(beatFrame * 3.9) * 7;

  return (
    <AbsoluteFill
      style={{
        transform: `translate3d(${(shakeX + camX).toFixed(1)}px, ${(shakeY + camY).toFixed(1)}px, 0) scale(${(
          camScale * entryPunch
        ).toFixed(4)})`,
        transformOrigin: "50% 45%",
      }}
    >
      {children}
    </AbsoluteFill>
  );
};

export const AnimeSpeedLines: React.FC<{
  frame: number;
  fps: number;
  color?: string;
  opacity?: number;
}> = ({ frame, fps, color = "#FFFFFF", opacity = 0.22 }) => {
  const pulse = 0.85 + 0.15 * Math.sin((frame / fps) * 14);
  const rot = (frame * 0.9) % 360;
  return (
    <svg
      width="1080"
      height="1920"
      viewBox="0 0 1080 1920"
      style={{ position: "absolute", inset: 0, pointerEvents: "none", opacity: opacity * pulse }}
    >
      <g transform={`rotate(${rot.toFixed(1)} 540 900)`}>
        {Array.from({ length: 24 }, (_, i) => (
          <polygon
            key={i}
            points="540,900 526,0 554,0"
            fill={color}
            opacity={i % 2 === 0 ? 0.55 : 0.3}
            transform={`rotate(${i * 15} 540 900)`}
          />
        ))}
      </g>
    </svg>
  );
};

export const AtmosphericParticles: React.FC<{
  frame: number;
  fps: number;
  setting?: string;
}> = ({ frame, fps, setting = "sunny_neighborhood" }) => {
  const t = frame / fps;
  const isNight = setting === "starry_night";
  const isEgypt = setting === "country_egypt" || setting === "story_parchment";
  const isJapan = setting === "country_japan";
  const col = isNight ? "#FEF08A" : isEgypt ? "#FDE047" : isJapan ? "#FFB7CE" : "#FFFFFF";

  return (
    <svg
      width="1080"
      height="1920"
      viewBox="0 0 1080 1920"
      style={{ position: "absolute", inset: 0, pointerEvents: "none" }}
    >
      {PARTICLE_SEEDS.slice(0, 14).map((p, idx) => {
        const yOff = ((t * 42 * p.speed + idx * 120) % 1920);
        const cx = (p.xPct / 100) * 1080 + Math.sin(t * p.speed + p.phase) * 22;
        const cy = isJapan ? (yOff % 1920) : (1920 - yOff);
        return (
          <circle
            key={idx}
            cx={cx}
            cy={cy}
            r={p.size * (0.8 + 0.3 * Math.sin(t * 2.5 + p.phase))}
            fill={col}
            opacity={isNight ? 0.55 : 0.32}
          />
        );
      })}
    </svg>
  );
};

export const BeatTransition: React.FC<{
  beatFrame: number;
  durationFrames: number;
  fps: number;
  transition: TransitionType;
  children: React.ReactNode;
}> = ({ beatFrame, durationFrames, fps, transition, children }) => {
  const enter = spring({
    frame: beatFrame,
    fps,
    config: { damping: 15, stiffness: 220, mass: 0.62 },
  });
  const exitFrames = 3;
  const exitOpacity =
    durationFrames > 14
      ? interpolate(
          beatFrame,
          [durationFrames - exitFrames, durationFrames],
          [1, 0],
          { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
        )
      : 1;

  let transform = "none";
  let clipPath: string | undefined = undefined;
  let opacity = enter * exitOpacity;

  if (transition === "zoom_in") {
    // Classic Doraemon Iris Circle Wipe dari tengah + micro zoom overshoot
    const radiusPct = interpolate(enter, [0, 1], [14, 125]);
    const sc = interpolate(enter, [0, 1], [0.91, 1]);
    clipPath = beatFrame < 14 ? `circle(${radiusPct.toFixed(1)}% at 50% 48%)` : undefined;
    transform = `scale(${sc.toFixed(4)})`;
    opacity = exitOpacity;
  } else if (transition === "slide_left") {
    // Snappy Anime Whip-Pan
    const tx = interpolate(enter, [0, 1], [220, 0]);
    transform = `translateX(${tx.toFixed(1)}px)`;
  } else if (transition === "wipe_up") {
    // Magic Door / Curtain Reveal membuka dari tengah
    const insetX = Math.max(0, interpolate(enter, [0, 1], [44, 0]));
    clipPath = beatFrame < 14 ? `inset(0% ${insetX.toFixed(1)}% 0% ${insetX.toFixed(1)}%)` : undefined;
    transform = `scale(${interpolate(enter, [0, 1], [0.96, 1]).toFixed(4)})`;
    opacity = exitOpacity;
  } else if (transition === "scale_pop") {
    // Comic Panel Zoom-Snap + micro-tilt
    const sc = interpolate(enter, [0, 1], [0.80, 1]);
    const rot = interpolate(enter, [0, 1], [-2.2, 0]);
    transform = `scale(${sc.toFixed(4)}) rotate(${rot.toFixed(2)}deg)`;
  } else if (transition === "flash_cut") {
    opacity = exitOpacity;
  }

  const flashAlpha =
    transition === "flash_cut"
      ? interpolate(beatFrame, [0, 6], [0.78, 0], { extrapolateRight: "clamp" })
      : 0;
  const showWhipStreaks = transition === "slide_left" && beatFrame < 7;

  return (
    <AbsoluteFill style={{ opacity, transform, clipPath }}>
      {children}
      {showWhipStreaks && (
        <svg
          width="1080"
          height="1920"
          viewBox="0 0 1080 1920"
          style={{
            position: "absolute",
            inset: 0,
            pointerEvents: "none",
            opacity: interpolate(beatFrame, [0, 6], [0.42, 0], { extrapolateRight: "clamp" }),
          }}
        >
          {[220, 460, 740, 1020, 1320, 1580].map((sy, i) => (
            <rect key={i} x={i % 2 === 0 ? 0 : 180} y={sy} width={920 - i * 40} height="18" rx="9" fill="#FFFFFF" />
          ))}
        </svg>
      )}
      {flashAlpha > 0.01 && (
        <AbsoluteFill
          style={{
            background: "radial-gradient(circle, #FFF9DB 0%, #FFE066 55%, #FFFFFF 100%)",
            opacity: flashAlpha,
            pointerEvents: "none",
          }}
        />
      )}
    </AbsoluteFill>
  );
};
