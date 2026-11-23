import React from "react";
import { interpolate } from "remotion";
import { IllustrationRenderer } from "../illustrations";
import { MomoMascotArt } from "../illustrations/MascotArt";
import { springPop } from "../motion";
import { BeatSpec, ThemeSpec } from "../types";
import { CinemaTitle, MomoHostCorner, SectionPill, StageBox, TopCinemaHeader } from "./shared";

export const LoopOutroLayout: React.FC<{
  beat: BeatSpec;
  frame: number;
  fps: number;
  theme: ThemeSpec;
  isSpeaking?: boolean;
  speechEnergy?: number;
}> = ({ beat, frame, fps, theme, isSpeaking = false, speechEnergy = 0 }) => {
  const heroPop = springPop(frame, fps, 1);
  const showMomoMain = beat.illustration.startsWith("character_") || beat.illustration === "lightbulb_idea";

  if (beat.actionScene) {
    return (
      <>
        <TopCinemaHeader
          pillText="🔁 SAMPAI KETEMU LAGI!"
          pillColor={theme.success}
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
          mood="happy"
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
        <SectionPill text="🔁 SAMPAI KETEMU LAGI!" color={theme.success} textColor="#FFFFFF" inkColor={theme.inkColor} frame={frame} fps={fps} delay={0} />
        <CinemaTitle text={beat.headline} frame={frame} fps={fps} delay={4} size={50} />
        <div
          style={{
            width: 580,
            height: 580,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            transform: `scale(${interpolate(heroPop, [0, 1], [0.75, 1]).toFixed(3)})`,
            opacity: heroPop,
          }}
        >
          {showMomoMain ? (
            <MomoMascotArt frame={frame} fps={fps} theme={theme} mood="happy" isSpeaking={isSpeaking} speechEnergy={speechEnergy} />
          ) : (
            <IllustrationRenderer id={beat.illustration} frame={frame} fps={fps} theme={theme} mood="happy" />
          )}
        </div>
      </StageBox>

      {!showMomoMain && (
        <MomoHostCorner
          frame={frame}
          fps={fps}
          theme={theme}
          mood="happy"
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
          beatId={beat.beatId}
          isMomoSpeaker={beat.speaker === "momo"}
          actionScene={beat.actionScene}
        />
      )}
    </>
  );
};
