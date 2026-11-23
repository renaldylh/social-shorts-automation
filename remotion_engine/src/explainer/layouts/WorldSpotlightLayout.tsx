import React from "react";
import { interpolate } from "remotion";
import { IllustrationRenderer } from "../illustrations";
import { springPop } from "../motion";
import { BeatSpec, ThemeSpec } from "../types";
import { CinemaTitle, MomoHostCorner, SectionPill, StageBox, TopCinemaHeader } from "./shared";

export const WorldSpotlightLayout: React.FC<{
  beat: BeatSpec;
  frame: number;
  fps: number;
  theme: ThemeSpec;
  isSpeaking?: boolean;
  speechEnergy?: number;
}> = ({ beat, frame, fps, theme, isSpeaking = false, speechEnergy = 0 }) => {
  const cardPop = springPop(frame, fps, 2);
  const pinLabel = `📍 ${beat.countryTag || "JELAJAH DUNIA"}`;

  if (beat.actionScene) {
    return (
      <>
        <TopCinemaHeader
          pillText={pinLabel}
          pillColor={theme.accentWarm}
          headline={beat.headline}
          frame={frame}
          fps={fps}
          titleSize={52}
        />
        <MomoHostCorner
          frame={frame}
          fps={fps}
          theme={theme}
          mood={beat.characterMood || "travel"}
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
          beatId={beat.beatId}
          isMomoSpeaker={beat.speaker === "momo"}
          actionScene={beat.actionScene}
        />
      </>
    );
  }

  return (
    <>
      <StageBox>
        <SectionPill text={pinLabel} color={theme.accentWarm} inkColor={theme.inkColor} frame={frame} fps={fps} delay={0} />
        <CinemaTitle text={beat.headline} frame={frame} fps={fps} delay={2} size={50} />
        <div
          style={{
            width: 660,
            height: 620,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            transform: `scale(${interpolate(cardPop, [0, 1], [0.72, 1]).toFixed(3)})`,
            opacity: cardPop,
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
      </StageBox>

      <MomoHostCorner
        frame={frame}
        fps={fps}
        theme={theme}
        mood={beat.characterMood || "travel"}
        isSpeaking={isSpeaking}
        speechEnergy={speechEnergy}
        beatId={beat.beatId}
        isMomoSpeaker={beat.speaker === "momo"}
      />
    </>
  );
};
