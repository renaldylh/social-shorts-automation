import React from "react";
import { interpolate } from "remotion";
import { IllustrationRenderer } from "../illustrations";
import { springPop } from "../motion";
import { BeatSpec, ThemeSpec } from "../types";
import { CinemaTitle, MomoHostCorner, SectionPill, StageBox, TopCinemaHeader } from "./shared";

export const HookBurstLayout: React.FC<{
  beat: BeatSpec;
  frame: number;
  fps: number;
  theme: ThemeSpec;
  isSpeaking?: boolean;
  speechEnergy?: number;
}> = ({ beat, frame, fps, theme, isSpeaking = false, speechEnergy = 0 }) => {
  const t = frame / fps;
  const heroPop = springPop(frame, fps, 2);
  const usesChar = beat.illustration.startsWith("character_");
  const pill = beat.countryTag ? `🌍 ${beat.countryTag}` : "⚡ TAHUKAH KAMU?";

  if (beat.actionScene) {
    return (
      <>
        <TopCinemaHeader
          pillText={pill}
          pillColor={theme.accentWarm}
          headline={beat.headline}
          frame={frame}
          fps={fps}
          titleSize={58}
        />
        {!usesChar && (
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
        )}
      </>
    );
  }

  return (
    <>
      <StageBox>
        <SectionPill text={pill} color={theme.accentWarm} inkColor={theme.inkColor} frame={frame} fps={fps} delay={0} />
        <CinemaTitle text={beat.headline} frame={frame} fps={fps} delay={3} size={56} />
        <div
          style={{
            width: 640,
            height: 640,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            transform: `scale(${interpolate(heroPop, [0, 1], [0.62, 1]).toFixed(3)}) translateY(${(Math.sin(t * 2.4) * 10).toFixed(1)}px)`,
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
      </StageBox>

      {!usesChar && (
        <MomoHostCorner
          frame={frame}
          fps={fps}
          theme={theme}
          mood={beat.characterMood || "curious"}
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
          beatId={beat.beatId}
          isMomoSpeaker={beat.speaker === "momo"}
        />
      )}
    </>
  );
};
