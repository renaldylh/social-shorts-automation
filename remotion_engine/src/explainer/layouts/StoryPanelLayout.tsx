import React from "react";
import { interpolate } from "remotion";
import { IllustrationRenderer } from "../illustrations";
import { springPop } from "../motion";
import { BeatSpec, ThemeSpec } from "../types";
import { CinemaTitle, MomoHostCorner, SectionPill, StageBox, TopCinemaHeader } from "./shared";

export const StoryPanelLayout: React.FC<{
  beat: BeatSpec;
  frame: number;
  fps: number;
  theme: ThemeSpec;
  isSpeaking?: boolean;
  speechEnergy?: number;
}> = ({ beat, frame, fps, theme, isSpeaking = false, speechEnergy = 0 }) => {
  const panelPop = springPop(frame, fps, 2);
  const pill = beat.countryTag ? `📖 KISAH ${beat.countryTag}` : "📖 CERITA & FAKTA";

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
          titleSize={50}
        />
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
      </>
    );
  }

  return (
    <>
      <StageBox>
        <SectionPill text={pill} color={theme.accentPrimary} textColor="#FFFFFF" inkColor={theme.inkColor} frame={frame} fps={fps} delay={0} />
        <CinemaTitle text={beat.headline} frame={frame} fps={fps} delay={3} size={50} />
        <div
          style={{
            width: 620,
            height: 600,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            transform: `scale(${interpolate(panelPop, [0, 1], [0.76, 1]).toFixed(3)})`,
            opacity: panelPop,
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
        mood={beat.characterMood || "explaining"}
        isSpeaking={isSpeaking}
        speechEnergy={speechEnergy}
        beatId={beat.beatId}
        isMomoSpeaker={beat.speaker === "momo"}
      />
    </>
  );
};
