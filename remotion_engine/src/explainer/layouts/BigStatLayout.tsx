import React from "react";
import { interpolate } from "remotion";
import { IllustrationRenderer } from "../illustrations";
import { formatStatCounter, springPop, springSlide } from "../motion";
import { BeatSpec, ThemeSpec } from "../types";
import { CinemaTitle, MomoHostCorner, SectionPill, StageBox, TopCinemaHeader } from "./shared";

export const BigStatLayout: React.FC<{
  beat: BeatSpec;
  frame: number;
  fps: number;
  theme: ThemeSpec;
  isSpeaking?: boolean;
  speechEnergy?: number;
}> = ({ beat, frame, fps, theme, isSpeaking = false, speechEnergy = 0 }) => {
  const countP = interpolate(frame, [3, 24], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const easedCount = 1 - Math.pow(1 - countP, 3);
  const displayStat = formatStatCounter(beat.statValue, easedCount);
  const statPop = springPop(frame, fps, 2);
  const unitSlide = springSlide(frame, fps, 8);
  const usesChar = beat.illustration.startsWith("character_");

  if (beat.actionScene) {
    return (
      <>
        <TopCinemaHeader
          pillText="📊 DATA MENGEJUTKAN"
          pillColor={theme.accentWarm}
          headline={beat.headline}
          frame={frame}
          fps={fps}
          titleSize={46}
        />

        {/* Angka raksasa melayang bersih di zona atas-tengah agar animasi utama tetap lega */}
        <div
          style={{
            position: "absolute",
            top: 280,
            left: 60,
            right: 60,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            pointerEvents: "none",
            transform: `scale(${interpolate(statPop, [0, 1], [0.65, 1]).toFixed(3)})`,
            opacity: statPop,
            zIndex: 7,
          }}
        >
          <div
            style={{
              fontFamily: "'Space Grotesk', 'Plus Jakarta Sans', sans-serif",
              fontSize: displayStat.length > 5 ? 112 : 148,
              fontWeight: 900,
              color: "#FFE135",
              WebkitTextStroke: "4px #2C2220",
              paintOrder: "stroke fill",
              textShadow: "0 8px 0 #2C2220, 0 16px 28px rgba(0,0,0,0.45)",
              letterSpacing: "-0.03em",
              lineHeight: 1.0,
            }}
          >
            {displayStat}
          </div>
          {beat.statUnit && (
            <div
              style={{
                marginTop: 8,
                padding: "6px 20px",
                borderRadius: 999,
                backgroundColor: "rgba(44, 34, 32, 0.86)",
                border: "3px solid #FFFDF7",
                color: "#FFFDF7",
                fontSize: 23,
                fontWeight: 800,
                opacity: unitSlide,
              }}
            >
              {beat.statUnit}
            </div>
          )}
        </div>

        {!usesChar && (
          <MomoHostCorner
            frame={frame}
            fps={fps}
            theme={theme}
            mood={beat.characterMood || "shocked"}
            isSpeaking={isSpeaking}
            speechEnergy={speechEnergy}
            beatId={beat.beatId}
            isMomoSpeaker={beat.speaker === "momo"}
            actionScene={beat.actionScene}
          />
        )}
      </>
    );
  }

  return (
    <>
      <StageBox>
        <SectionPill text="📊 DATA & FAKTA" color={theme.accentWarm} inkColor={theme.inkColor} frame={frame} fps={fps} delay={0} />
        <CinemaTitle text={beat.headline} frame={frame} fps={fps} delay={2} size={46} />
        <div
          style={{
            fontFamily: "'Space Grotesk', 'Plus Jakarta Sans', sans-serif",
            fontSize: displayStat.length > 5 ? 116 : 154,
            fontWeight: 900,
            color: "#FFE135",
            WebkitTextStroke: "4px #2C2220",
            paintOrder: "stroke fill",
            textShadow: "0 8px 0 #2C2220",
            transform: `scale(${interpolate(statPop, [0, 1], [0.65, 1]).toFixed(3)})`,
            opacity: statPop,
          }}
        >
          {displayStat}
        </div>
        <div style={{ width: 420, height: 420 }}>
          <IllustrationRenderer id={beat.illustration} frame={frame} fps={fps} theme={theme} mood={beat.characterMood} />
        </div>
        <div
          style={{
            padding: "8px 24px",
            borderRadius: 999,
            backgroundColor: "rgba(44, 34, 32, 0.88)",
            border: "3px solid #FFFDF7",
            color: "#FFFDF7",
            fontSize: 26,
            fontWeight: 800,
            opacity: unitSlide,
          }}
        >
          {beat.statUnit}
        </div>
      </StageBox>

      {!usesChar && (
        <MomoHostCorner
          frame={frame}
          fps={fps}
          theme={theme}
          mood={beat.characterMood || "shocked"}
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
          beatId={beat.beatId}
          isMomoSpeaker={beat.speaker === "momo"}
        />
      )}
    </>
  );
};
