import React from "react";
import { interpolate } from "remotion";
import { MomoMascotArt } from "../illustrations/MascotArt";
import { IllustrationRenderer } from "../illustrations";
import { springPop } from "../motion";
import { BeatSpec, ThemeSpec } from "../types";
import { CinemaTitle, MomoHostCorner, SectionPill, StageBox, TopCinemaHeader } from "./shared";

export const CharacterReactionLayout: React.FC<{
  beat: BeatSpec;
  frame: number;
  fps: number;
  theme: ThemeSpec;
  isSpeaking?: boolean;
  speechEnergy?: number;
}> = ({ beat, frame, fps, theme, isSpeaking = false, speechEnergy = 0 }) => {
  const charPop = springPop(frame, fps, 1);
  const usesCharIllus = beat.illustration.startsWith("character_");

  if (beat.actionScene) {
    return (
      <>
        <TopCinemaHeader
          pillText="💬 KATA MOMO"
          pillColor={theme.accentSecondary}
          pillTextColor="#FFFFFF"
          headline={beat.headline}
          frame={frame}
          fps={fps}
          titleSize={52}
        />
        <MomoHostCorner
          frame={frame}
          fps={fps}
          theme={theme}
          mood={beat.characterMood || "curious"}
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
    <StageBox>
      <SectionPill text="💬 FAKTA SERU" color={theme.accentSecondary} textColor="#FFFFFF" inkColor={theme.inkColor} frame={frame} fps={fps} delay={0} />
      <CinemaTitle text={beat.headline} frame={frame} fps={fps} delay={3} size={52} />
      <div
        style={{
          position: "relative",
          width: 660,
          height: 580,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          transform: `scale(${interpolate(charPop, [0, 1], [0.7, 1]).toFixed(3)})`,
          opacity: charPop,
        }}
      >
        <div style={{ width: 540, height: 540 }}>
          <MomoMascotArt
            frame={frame}
            fps={fps}
            theme={theme}
            mood={beat.characterMood}
            isSpeaking={isSpeaking}
            speechEnergy={speechEnergy}
            showGadget={beat.characterMood === "eureka"}
          />
        </div>
        {!usesCharIllus && (
          <div style={{ position: "absolute", right: 0, top: 20, width: 210, height: 210 }}>
            <IllustrationRenderer id={beat.illustration} frame={frame} fps={fps} theme={theme} />
          </div>
        )}
      </div>
    </StageBox>
  );
};
