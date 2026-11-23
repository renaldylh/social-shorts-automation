import React from "react";
import { interpolate } from "remotion";
import { IllustrationRenderer } from "../illustrations";
import { springPop, springSlide } from "../motion";
import { BeatSpec, ThemeSpec } from "../types";
import { CinemaTitle, MomoHostCorner, SectionPill, StageBox, TopCinemaHeader } from "./shared";

export const SplitComparisonLayout: React.FC<{
  beat: BeatSpec;
  frame: number;
  fps: number;
  theme: ThemeSpec;
  isSpeaking?: boolean;
  speechEnergy?: number;
}> = ({ beat, frame, fps, theme, isSpeaking = false, speechEnergy = 0 }) => {
  const heroPop = springPop(frame, fps, 1);
  const leftP = springSlide(frame, fps, 5);
  const rightP = springSlide(frame, fps, 11);

  const twoCards = (
    <div style={{ width: 950, display: "flex", gap: 18 }}>
      <div
        style={{
          flex: 1,
          padding: "12px 18px",
          borderRadius: 20,
          backgroundColor: "rgba(255, 228, 230, 0.94)",
          border: `3.5px solid ${theme.inkColor}`,
          boxShadow: "0 5px 0 rgba(44,34,32,0.22)",
          opacity: leftP,
          transform: `translateX(${interpolate(leftP, [0, 1], [-30, 0]).toFixed(1)}px)`,
        }}
      >
        <div style={{ fontSize: 18, fontWeight: 900, color: "#DC2626" }}>❌ {beat.compareLeft.label}</div>
        <div style={{ fontSize: 22, fontWeight: 800, color: "#881337", lineHeight: 1.2 }}>
          {beat.compareLeft.text}
        </div>
      </div>

      <div
        style={{
          flex: 1,
          padding: "12px 18px",
          borderRadius: 20,
          backgroundColor: "rgba(220, 252, 231, 0.96)",
          border: `3.5px solid ${theme.inkColor}`,
          boxShadow: "0 5px 0 rgba(44,34,32,0.22)",
          opacity: rightP,
          transform: `translateX(${interpolate(rightP, [0, 1], [30, 0]).toFixed(1)}px)`,
        }}
      >
        <div style={{ fontSize: 18, fontWeight: 900, color: "#16A34A" }}>✅ {beat.compareRight.label}</div>
        <div style={{ fontSize: 22, fontWeight: 800, color: "#14532D", lineHeight: 1.2 }}>
          {beat.compareRight.text}
        </div>
      </div>
    </div>
  );

  if (beat.actionScene) {
    return (
      <>
        <TopCinemaHeader
          pillText="⚖️ MITOS VS FAKTA"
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
            top: 286,
            left: 65,
            right: 65,
            display: "flex",
            justifyContent: "center",
            pointerEvents: "none",
            zIndex: 7,
          }}
        >
          {twoCards}
        </div>
        <MomoHostCorner
          frame={frame}
          fps={fps}
          theme={theme}
          mood={beat.characterMood || "thinking"}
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
      <SectionPill text="⚖️ MITOS VS FAKTA" color={theme.accentPrimary} textColor="#FFFFFF" inkColor={theme.inkColor} frame={frame} fps={fps} delay={0} />
      <CinemaTitle text={beat.headline} frame={frame} fps={fps} delay={3} size={46} />
      <div
        style={{
          width: 440,
          height: 440,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          transform: `scale(${interpolate(heroPop, [0, 1], [0.75, 1]).toFixed(3)})`,
          opacity: heroPop,
        }}
      >
        <IllustrationRenderer id={beat.illustration} frame={frame} fps={fps} theme={theme} mood={beat.characterMood} />
      </div>
      {twoCards}
    </StageBox>
  );
};
