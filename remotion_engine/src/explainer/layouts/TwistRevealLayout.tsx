import React from "react";
import { interpolate } from "remotion";
import { IllustrationRenderer } from "../illustrations";
import { MomoMascotArt } from "../illustrations/MascotArt";
import { springPop } from "../motion";
import { BeatSpec, ThemeSpec } from "../types";
import { CinemaTitle, MomoHostCorner, SectionPill, StageBox, TopCinemaHeader } from "./shared";

export const TwistRevealLayout: React.FC<{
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

  if (beat.actionScene) {
    return (
      <>
        <TopCinemaHeader
          pillText="✨ RAHASIA TERUNGKAP!"
          pillColor="#FFD43B"
          headline={beat.headline}
          frame={frame}
          fps={fps}
          titleColor="#FFE135"
          titleSize={54}
        />
        {!usesChar && (
          <MomoHostCorner
            frame={frame}
            fps={fps}
            theme={theme}
            mood="eureka"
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
        <SectionPill text="✨ RAHASIA TERUNGKAP!" color="#FFD43B" inkColor={theme.inkColor} frame={frame} fps={fps} delay={0} />
        <CinemaTitle text={beat.headline} frame={frame} fps={fps} delay={3} size={52} color="#FFE135" />
        <div
          style={{
            position: "relative",
            width: 580,
            height: 580,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            transform: `scale(${interpolate(heroPop, [0, 1], [0.65, 1]).toFixed(3)})`,
            opacity: heroPop,
          }}
        >
          <svg
            width="580"
            height="580"
            viewBox="0 0 540 540"
            style={{ position: "absolute", transform: `rotate(${(t * 20).toFixed(1)}deg)`, opacity: 0.34 }}
          >
            {Array.from({ length: 12 }, (_, i) => (
              <polygon key={i} points="270,270 245,10 295,10" fill={theme.accentWarm} transform={`rotate(${i * 30} 270 270)`} />
            ))}
          </svg>
          <div style={{ width: 500, height: 500, position: "relative" }}>
            {usesChar ? (
              <MomoMascotArt frame={frame} fps={fps} theme={theme} mood="eureka" isSpeaking={isSpeaking} speechEnergy={speechEnergy} showGadget={true} />
            ) : (
              <IllustrationRenderer id={beat.illustration} frame={frame} fps={fps} theme={theme} mood="eureka" />
            )}
          </div>
        </div>
      </StageBox>

      {!usesChar && (
        <MomoHostCorner
          frame={frame}
          fps={fps}
          theme={theme}
          mood="eureka"
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
          beatId={beat.beatId}
          isMomoSpeaker={beat.speaker === "momo"}
        />
      )}
    </>
  );
};
