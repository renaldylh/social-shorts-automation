import React from "react";
import { interpolate } from "remotion";
import { IllustrationRenderer } from "../illustrations";
import { springPop, springSlide } from "../motion";
import { BeatSpec, ThemeSpec } from "../types";
import { CinemaTitle, MomoHostCorner, SectionPill, StageBox, TopCinemaHeader } from "./shared";

export const CutawayDiagramLayout: React.FC<{
  beat: BeatSpec;
  frame: number;
  fps: number;
  theme: ThemeSpec;
  isSpeaking?: boolean;
  speechEnergy?: number;
}> = ({ beat, frame, fps, theme, isSpeaking = false, speechEnergy = 0 }) => {
  const t = frame / fps;
  const heroPop = springPop(frame, fps, 2);
  const nodes = beat.flowNodes.slice(0, 3);
  const usesChar = beat.illustration.startsWith("character_");

  const flowBar = (
    <div style={{ width: 950, display: "flex", alignItems: "center", justifyContent: "center", gap: 10 }}>
      {nodes.map((nodeLabel, idx) => {
        const np = springSlide(frame, fps, 6 + idx * 6);
        const isLit = Math.floor(t * 1.4) % nodes.length === idx;
        return (
          <React.Fragment key={idx}>
            <div
              style={{
                flex: 1,
                padding: "10px 12px",
                borderRadius: 18,
                backgroundColor: isLit ? "#FFE135" : "rgba(255, 253, 247, 0.94)",
                border: `3.5px solid ${theme.inkColor}`,
                textAlign: "center",
                boxShadow: "0 4px 0 rgba(44,34,32,0.22)",
                transform: `translateY(${interpolate(np, [0, 1], [16, 0]).toFixed(1)}px)`,
                opacity: np,
              }}
            >
              <div style={{ fontSize: 15, fontWeight: 900, color: "#B45309" }}>TAHAP {idx + 1}</div>
              <div style={{ fontSize: 21, fontWeight: 800, color: "#2C2220", lineHeight: 1.15 }}>{nodeLabel}</div>
            </div>
            {idx < nodes.length - 1 && (
              <div style={{ fontSize: 28, fontWeight: 900, color: "#FFE135", WebkitTextStroke: "2px #2C2220" }}>➜</div>
            )}
          </React.Fragment>
        );
      })}
    </div>
  );

  if (beat.actionScene) {
    return (
      <>
        <TopCinemaHeader
          pillText="⚙️ CARA KERJANYA"
          pillColor={theme.accentSecondary}
          pillTextColor="#FFFFFF"
          headline={beat.headline}
          frame={frame}
          fps={fps}
          titleSize={46}
        />
        <div
          style={{
            position: "absolute",
            top: 284,
            left: 55,
            right: 55,
            display: "flex",
            justifyContent: "center",
            pointerEvents: "none",
            zIndex: 7,
          }}
        >
          {flowBar}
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
        <SectionPill text="⚙️ CARA KERJANYA" color={theme.accentSecondary} textColor="#FFFFFF" inkColor={theme.inkColor} frame={frame} fps={fps} delay={0} />
        <CinemaTitle text={beat.headline} frame={frame} fps={fps} delay={3} size={46} />
        <div
          style={{
            width: 520,
            height: 500,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            transform: `scale(${interpolate(heroPop, [0, 1], [0.75, 1]).toFixed(3)})`,
            opacity: heroPop,
          }}
        >
          <IllustrationRenderer id={beat.illustration} frame={frame} fps={fps} theme={theme} mood={beat.characterMood} />
        </div>
        {flowBar}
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
