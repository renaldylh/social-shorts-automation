import React from "react";
import { interpolate } from "remotion";
import { MomoMascotArt } from "../illustrations/MascotArt";
import { springPop, springSlide } from "../motion";
import { HERO_SCENES_HIDE_CORNER_MOMO } from "../scenes/ActionScenes";
import { AnimeManpu, ManpuType } from "../scenes/AnimeStageFX";
import { CharacterMood, ThemeSpec } from "../types";

export const StageBox: React.FC<{
  children: React.ReactNode;
}> = ({ children }) => (
  <div
    style={{
      position: "absolute",
      top: 108,
      left: 54,
      right: 54,
      height: 1180,
      display: "flex",
      flexDirection: "column",
      alignItems: "center",
      justifyContent: "center",
      gap: 22,
      fontFamily: "'Plus Jakarta Sans', 'Bahnschrift', 'Segoe UI', sans-serif",
    }}
  >
    {children}
  </div>
);

export const SectionPill: React.FC<{
  text: string;
  color: string;
  textColor?: string;
  inkColor?: string;
  frame: number;
  fps: number;
  delay?: number;
}> = ({ text, color, textColor = "#2C2220", inkColor = "#2C2220", frame, fps, delay = 0 }) => {
  const s = springPop(frame, fps, delay);
  return (
    <div
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 10,
        padding: "10px 26px",
        borderRadius: 999,
        backgroundColor: color,
        color: textColor,
        border: `3.5px solid ${inkColor}`,
        fontSize: 22,
        fontWeight: 800,
        letterSpacing: "0.06em",
        textTransform: "uppercase",
        transform: `scale(${interpolate(s, [0, 1], [0.7, 1]).toFixed(3)})`,
        opacity: s,
        boxShadow: "0 6px 0 rgba(44, 34, 32, 0.22)",
      }}
    >
      {text}
    </div>
  );
};

export const HeroHeadline: React.FC<{
  text: string;
  theme: ThemeSpec;
  frame: number;
  fps: number;
  delay?: number;
  size?: number;
  accentBar?: boolean;
  boxed?: boolean;
}> = ({ text, theme, frame, fps, delay = 3, size = 54, accentBar = true, boxed = true }) => {
  const p = springSlide(frame, fps, delay);
  const ty = interpolate(p, [0, 1], [30, 0]);
  const barW = interpolate(p, [0, 1], [0, 210]);
  const showBanner = boxed && !theme.isDark;

  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        textAlign: "center",
        maxWidth: 920,
        transform: `translateY(${ty.toFixed(1)}px)`,
        opacity: p,
        ...(showBanner
          ? {
              padding: "14px 32px",
              borderRadius: 24,
              backgroundColor: "rgba(255, 253, 247, 0.94)",
              border: `4px solid ${theme.inkColor}`,
              boxShadow: theme.cardShadow,
            }
          : {}),
      }}
    >
      <div
        style={{
          fontFamily: "'Space Grotesk', 'Plus Jakarta Sans', 'Bahnschrift', sans-serif",
          fontSize: size,
          fontWeight: 800,
          lineHeight: 1.12,
          color: theme.textPrimary,
          textShadow: theme.isDark ? "0 6px 20px rgba(0,0,0,0.45)" : "none",
          letterSpacing: "-0.02em",
        }}
      >
        {text}
      </div>
      {accentBar && (
        <div
          style={{
            marginTop: 12,
            height: 7,
            width: barW,
            borderRadius: 999,
            background: `linear-gradient(90deg, ${theme.accentPrimary}, ${theme.accentWarm})`,
          }}
        />
      )}
    </div>
  );
};

export const SubtextLine: React.FC<{
  text: string;
  theme: ThemeSpec;
  frame: number;
  fps: number;
  delay?: number;
  boxed?: boolean;
}> = ({ text, theme, frame, fps, delay = 7, boxed = true }) => {
  if (!text) return null;
  const p = springSlide(frame, fps, delay);
  const usePill = boxed && !theme.isDark;

  return (
    <div
      style={{
        fontSize: 28,
        fontWeight: 700,
        lineHeight: 1.32,
        color: usePill ? theme.inkColor : theme.textMuted,
        textAlign: "center",
        maxWidth: 850,
        opacity: p,
        transform: `translateY(${interpolate(p, [0, 1], [18, 0]).toFixed(1)}px)`,
        ...(usePill
          ? {
              padding: "10px 26px",
              borderRadius: 18,
              backgroundColor: "rgba(255, 253, 247, 0.92)",
              border: `3px solid ${theme.inkColor}`,
              boxShadow: "0 5px 0 rgba(44, 34, 32, 0.16)",
            }
          : {}),
      }}
    >
      {text}
    </div>
  );
};

export const CinemaTitle: React.FC<{
  text: string;
  frame: number;
  fps: number;
  delay?: number;
  size?: number;
  color?: string;
}> = ({ text, frame, fps, delay = 2, size = 56, color = "#FFFDF7" }) => {
  if (!text) return null;
  const p = springSlide(frame, fps, delay);
  const ty = interpolate(p, [0, 1], [24, 0]);
  return (
    <div
      style={{
        fontFamily: "'Space Grotesk', 'Plus Jakarta Sans', 'Bahnschrift', sans-serif",
        fontSize: size,
        fontWeight: 800,
        lineHeight: 1.08,
        textAlign: "center",
        maxWidth: 940,
        color,
        WebkitTextStroke: "3px #2C2220",
        paintOrder: "stroke fill",
        textShadow: "0 6px 0 #2C2220, 0 12px 24px rgba(15, 23, 42, 0.45)",
        letterSpacing: "-0.02em",
        opacity: p,
        transform: `translateY(${ty.toFixed(1)}px)`,
      }}
    >
      {text}
    </div>
  );
};

export const TopCinemaHeader: React.FC<{
  pillText: string;
  pillColor: string;
  pillTextColor?: string;
  headline: string;
  frame: number;
  fps: number;
  titleColor?: string;
  titleSize?: number;
}> = ({
  pillText,
  pillColor,
  pillTextColor = "#2C2220",
  headline,
  frame,
  fps,
  titleColor = "#FFFDF7",
  titleSize = 54,
}) => (
  <div
    style={{
      position: "absolute",
      top: 96,
      left: 48,
      right: 48,
      display: "flex",
      flexDirection: "column",
      alignItems: "center",
      gap: 14,
      pointerEvents: "none",
      zIndex: 6,
    }}
  >
    <SectionPill text={pillText} color={pillColor} textColor={pillTextColor} frame={frame} fps={fps} delay={0} />
    <CinemaTitle text={headline} frame={frame} fps={fps} delay={2} size={titleSize} color={titleColor} />
  </div>
);

export const MomoHostCorner: React.FC<{
  frame: number;
  fps: number;
  theme: ThemeSpec;
  mood?: CharacterMood;
  isSpeaking?: boolean;
  speechEnergy?: number;
  side?: "left" | "right";
  beatId?: number;
  isMomoSpeaker?: boolean;
  actionScene?: string;
}> = ({
  frame,
  fps,
  theme,
  mood = "explaining",
  isSpeaking = false,
  speechEnergy = 0,
  side,
  beatId,
  isMomoSpeaker = false,
  actionScene,
}) => {
  if (actionScene && HERO_SCENES_HIDE_CORNER_MOMO.has(actionScene)) {
    return null;
  }

  const resolvedSide: "left" | "right" = side ?? (beatId && beatId % 2 === 0 ? "left" : "right");
  const enter = springPop(frame, fps, 4);
  const t = frame / fps;
  const activeTalking = isSpeaking && isMomoSpeaker;
  const bounceWave = activeTalking ? Math.abs(Math.sin(t * 12)) : 0;
  const bounceY = activeTalking ? -bounceWave * 20 : Math.sin(t * 3) * 4;
  const sx = activeTalking ? 1.08 - bounceWave * 0.1 : 1.0 + Math.sin(t * 3) * 0.02;
  const sy = activeTalking ? 0.94 + bounceWave * 0.12 : 1.0 - Math.sin(t * 3) * 0.02;
  const tx = resolvedSide === "right" ? interpolate(enter, [0, 1], [70, 0]) : interpolate(enter, [0, 1], [-70, 0]);
  const manpuType: ManpuType | null =
    mood === "eureka"
      ? "bulb"
      : mood === "shocked"
      ? "shock"
      : mood === "happy"
      ? "sparkle"
      : mood === "thinking"
      ? "sweat"
      : null;

  return (
    <div
      style={{
        position: "absolute",
        bottom: 340,
        ...(resolvedSide === "right" ? { right: 20 } : { left: 20 }),
        width: 284,
        height: 284,
        opacity: enter,
        transform: `translate(${tx.toFixed(1)}px, ${bounceY.toFixed(1)}px) scale(${sx.toFixed(3)}, ${sy.toFixed(3)})`,
        pointerEvents: "none",
        zIndex: 8,
      }}
    >
      {manpuType && (
        <svg
          width="120"
          height="120"
          viewBox="-60 -60 120 120"
          style={{
            position: "absolute",
            top: -54,
            ...(resolvedSide === "right" ? { left: -12 } : { right: -12 }),
            pointerEvents: "none",
            zIndex: 10,
          }}
        >
          <AnimeManpu type={manpuType} x={0} y={0} frame={frame} fps={fps} scale={0.72} />
        </svg>
      )}
      {activeTalking && (
        <div
          style={{
            position: "absolute",
            inset: 14,
            borderRadius: "50%",
            background: "radial-gradient(circle, rgba(255, 225, 53, 0.52) 0%, rgba(255, 225, 53, 0) 70%)",
          }}
        />
      )}
      {isMomoSpeaker && (
        <div
          style={{
            position: "absolute",
            top: -4,
            left: "50%",
            transform: "translateX(-50%)",
            padding: "4px 14px",
            borderRadius: 999,
            backgroundColor: activeTalking ? "#FFE135" : "#FFFDF7",
            border: "3px solid #2C2220",
            color: "#2C2220",
            fontSize: 16,
            fontWeight: 900,
            letterSpacing: "0.08em",
            boxShadow: "0 3px 0 rgba(44,34,32,0.28)",
            zIndex: 9,
          }}
        >
          MOMO
        </div>
      )}
      <MomoMascotArt
        frame={frame}
        fps={fps}
        theme={theme}
        mood={mood}
        isSpeaking={isSpeaking}
        speechEnergy={speechEnergy}
        showGadget={mood === "eureka"}
        sizeVariant="corner"
      />
    </div>
  );
};
