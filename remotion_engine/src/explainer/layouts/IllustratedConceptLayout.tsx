import React from "react";
import { interpolate } from "remotion";
import { IllustrationRenderer } from "../illustrations";
import { springPop } from "../motion";
import { BeatSpec, ThemeSpec } from "../types";
import { CinemaTitle, MomoHostCorner, SectionPill, StageBox, TopCinemaHeader } from "./shared";

export const IllustratedConceptLayout: React.FC<{
  beat: BeatSpec;
  frame: number;
  fps: number;
  theme: ThemeSpec;
  isSpeaking?: boolean;
  speechEnergy?: number;
}> = ({ beat, frame, fps, theme, isSpeaking = false, speechEnergy = 0 }) => {
  const heroPop = springPop(frame, fps, 2);
  const callouts = beat.callouts.slice(0, 3);
  const usesChar = beat.illustration.startsWith("character_");
  const pill = beat.countryTag ? `🔍 FAKTA ${beat.countryTag}` : "🔬 KONSEP UTAMA";

  const chipRow = callouts.length > 0 && (
    <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "center", gap: 12, maxWidth: 960 }}>
      {callouts.map((label, idx) => {
        const cp = springPop(frame, fps, 8 + idx * 5);
        return (
          <div
            key={idx}
            style={{
              padding: "9px 20px",
              borderRadius: 999,
              backgroundColor: idx === 1 ? "#FFE135" : "rgba(255, 253, 247, 0.94)",
              border: `3.5px solid ${theme.inkColor}`,
              color: "#2C2220",
              fontSize: 22,
              fontWeight: 800,
              boxShadow: "0 4px 0 rgba(44,34,32,0.22)",
              transform: `scale(${interpolate(cp, [0, 1], [0.6, 1]).toFixed(3)})`,
              opacity: cp,
            }}
          >
            ✦ {label}
          </div>
        );
      })}
    </div>
  );

  if (beat.actionScene) {
    return (
      <>
        <TopCinemaHeader
          pillText={pill}
          pillColor={theme.accentPrimary}
          pillTextColor="#FFFFFF"
          headline={beat.headline}
          frame={frame}
          fps={fps}
          titleSize={48}
        />
        <div
          style={{
            position: "absolute",
            top: 282,
            left: 50,
            right: 50,
            display: "flex",
            justifyContent: "center",
            pointerEvents: "none",
            zIndex: 7,
          }}
        >
          {chipRow}
        </div>
        {!usesChar && (
          <MomoHostCorner
            frame={frame}
            fps={fps}
            theme={theme}
            mood={beat.characterMood || "explaining"}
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
        <SectionPill text={pill} color={theme.accentPrimary} textColor="#FFFFFF" inkColor={theme.inkColor} frame={frame} fps={fps} delay={0} />
        <CinemaTitle text={beat.headline} frame={frame} fps={fps} delay={3} size={48} />
        <div
          style={{
            width: 560,
            height: 540,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            transform: `scale(${interpolate(heroPop, [0, 1], [0.72, 1]).toFixed(3)})`,
            opacity: heroPop,
          }}
        >
          <IllustrationRenderer
            id={beat.illustration}
            frame={frame}
            fps={fps}
            theme={theme}
            mood={beat.characterMood}
            isSpeaking={isSpeaking}
            speechEnergy={speechEnergy}
          />
        </div>
        {chipRow}
      </StageBox>

      {!usesChar && (
        <MomoHostCorner
          frame={frame}
          fps={fps}
          theme={theme}
          mood={beat.characterMood || "explaining"}
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
          beatId={beat.beatId}
          isMomoSpeaker={beat.speaker === "momo"}
        />
      )}
    </>
  );
};
