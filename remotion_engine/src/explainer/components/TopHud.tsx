import React from "react";
import { BeatSpec, ThemeSpec } from "../types";

export const TopHud: React.FC<{
  frame: number;
  durationInFrames: number;
  fps: number;
  beats: BeatSpec[];
  theme: ThemeSpec;
}> = ({ frame, durationInFrames, fps, beats, theme }) => {
  const totalSec = durationInFrames / fps;
  const curSec = frame / fps;
  const progressPct = Math.min(100, Math.max(0, (frame / Math.max(1, durationInFrames - 1)) * 100));

  return (
    <div
      style={{
        position: "absolute",
        top: 0,
        left: 0,
        right: 0,
        pointerEvents: "none",
      }}
    >
      {/* Retention progress bar di sisi paling atas */}
      <div
        style={{
          width: "100%",
          height: 12,
          backgroundColor: "rgba(44, 34, 32, 0.28)",
        }}
      >
        <div
          style={{
            width: `${progressPct.toFixed(2)}%`,
            height: "100%",
            background: `linear-gradient(90deg, ${theme.accentPrimary}, ${theme.accentWarm})`,
            boxShadow: "0 2px 10px rgba(255, 212, 59, 0.65)",
          }}
        />
      </div>

      {/* Segmented Beat Bars ala Storybook */}
      <div
        style={{
          display: "flex",
          gap: 8,
          padding: "24px 54px 0 54px",
        }}
      >
        {beats.map((b, idx) => {
          const span = Math.max(0.1, b.endSec - b.startSec);
          const ratio = Math.min(1, Math.max(0, (curSec - b.startSec) / span));
          return (
            <div
              key={b.beatId || idx}
              style={{
                flex: Math.max(1, Math.round((span / Math.max(1, totalSec)) * 100)),
                height: 8,
                borderRadius: 99,
                backgroundColor: "rgba(44, 34, 32, 0.24)",
                border: "1.5px solid rgba(255, 253, 247, 0.65)",
                overflow: "hidden",
              }}
            >
              <div
                style={{
                  width: `${(ratio * 100).toFixed(1)}%`,
                  height: "100%",
                  borderRadius: 99,
                  backgroundColor: ratio > 0 && ratio < 1 ? "#FFD43B" : "#FFFDF7",
                }}
              />
            </div>
          );
        })}
      </div>
    </div>
  );
};
