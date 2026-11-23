import React from "react";
import { interpolate } from "remotion";
import { IllustrationRenderer } from "../illustrations";
import { springPop, springSlide } from "../motion";
import { BeatSpec, ThemeSpec } from "../types";
import { CinemaTitle, MomoHostCorner, SectionPill, StageBox, TopCinemaHeader } from "./shared";

export const ProcessStepsLayout: React.FC<{
  beat: BeatSpec;
  frame: number;
  fps: number;
  theme: ThemeSpec;
  isSpeaking?: boolean;
  speechEnergy?: number;
}> = ({ beat, frame, fps, theme, isSpeaking = false, speechEnergy = 0 }) => {
  const heroPop = springPop(frame, fps, 1);
  const steps = beat.steps.slice(0, 3);
  const usesChar = beat.illustration.startsWith("character_");

  const compactSteps = (
    <div style={{ width: 950, display: "flex", gap: 12 }}>
      {steps.map((stepText, idx) => {
        const sp = springSlide(frame, fps, 5 + idx * 7);
        return (
          <div
            key={idx}
            style={{
              flex: 1,
              padding: "12px 14px",
              borderRadius: 18,
              backgroundColor: idx === 2 ? "#FEF08A" : "rgba(255, 253, 247, 0.94)",
              border: `3.5px solid ${theme.inkColor}`,
              boxShadow: "0 4px 0 rgba(44,34,32,0.22)",
              opacity: sp,
              transform: `translateY(${interpolate(sp, [0, 1], [16, 0]).toFixed(1)}px)`,
            }}
          >
            <div style={{ fontSize: 16, fontWeight: 900, color: theme.accentPrimary, marginBottom: 4 }}>0{idx + 1}</div>
            <div style={{ fontSize: 20, fontWeight: 800, color: "#2C2220", lineHeight: 1.2 }}>{stepText}</div>
          </div>
        );
      })}
    </div>
  );

  if (beat.actionScene) {
    return (
      <>
        <TopCinemaHeader
          pillText="🪜 URUTAN PROSES"
          pillColor={theme.accentPrimary}
          pillTextColor="#FFFFFF"
          headline={beat.headline}
          frame={frame}
          fps={fps}
          titleSize={46}
        />
        <div
          style={{
            position: "absolute",
            top: 282,
            left: 55,
            right: 55,
            display: "flex",
            justifyContent: "center",
            pointerEvents: "none",
            zIndex: 7,
          }}
        >
          {compactSteps}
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
        <SectionPill text="🪜 URUTAN PROSES" color={theme.accentPrimary} textColor="#FFFFFF" inkColor={theme.inkColor} frame={frame} fps={fps} delay={0} />
        <CinemaTitle text={beat.headline} frame={frame} fps={fps} delay={2} size={46} />
        <div
          style={{
            width: 480,
            height: 460,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            transform: `scale(${interpolate(heroPop, [0, 1], [0.75, 1]).toFixed(3)})`,
            opacity: heroPop,
          }}
        >
          <IllustrationRenderer id={beat.illustration} frame={frame} fps={fps} theme={theme} mood={beat.characterMood} />
        </div>
        {compactSteps}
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
