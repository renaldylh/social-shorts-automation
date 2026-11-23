import React from "react";
import { interpolate, spring } from "remotion";
import { CaptionBurst, ThemeSpec } from "../types";

export const KineticCaptions: React.FC<{
  frame: number;
  fps: number;
  captions: CaptionBurst[];
  theme: ThemeSpec;
}> = ({ frame, fps, captions, theme }) => {
  const t = frame / fps;
  const active = captions.find((c) => t >= c.start && t <= c.end);
  if (!active) return null;

  const burstEnter = spring({
    frame: Math.max(0, Math.round((t - active.start) * fps)),
    fps,
    config: { damping: 14, stiffness: 240, mass: 0.5 },
  });
  const burstScale = interpolate(burstEnter, [0, 1], [0.88, 1]);

  return (
    <div
      style={{
        position: "absolute",
        bottom: 150,
        left: 58,
        right: 58,
        display: "flex",
        justifyContent: "center",
        pointerEvents: "none",
        zIndex: 20,
      }}
    >
      <div
        style={{
          display: "inline-flex",
          flexWrap: "wrap",
          alignItems: "center",
          justifyContent: "center",
          gap: "12px 28px",
          maxWidth: 940,
          padding: "16px 38px",
          borderRadius: 28,
          backgroundColor: "rgba(44, 34, 32, 0.90)",
          border: "4px solid #FFFDF7",
          boxShadow: "0 10px 0 rgba(44, 34, 32, 0.30), 0 18px 34px rgba(0, 0, 0, 0.25)",
          transform: `scale(${burstScale.toFixed(3)})`,
          fontFamily: "'Plus Jakarta Sans', 'Bahnschrift', 'Segoe UI', sans-serif",
        }}
      >
        {active.words.map((w, idx) => {
          const isSpoken = t >= w.start && t <= w.end;
          const wordAgeFrames = Math.max(0, Math.round((t - w.start) * fps));
          // Clamp spring so active word pops up cleanly without overshooting into neighbors
          const pop = isSpoken
            ? Math.min(
                1,
                spring({
                  frame: wordAgeFrames,
                  fps,
                  config: { damping: 18, stiffness: 280, mass: 0.45 },
                })
              )
            : 0;
          const wScale = isSpoken ? interpolate(pop, [0, 1], [1.0, 1.05]) : 1.0;
          const liftY = isSpoken ? interpolate(pop, [0, 1], [0, -6]) : 0;

          return (
            <span
              key={idx}
              style={{
                display: "inline-block",
                padding: "2px 6px",
                fontSize: 52,
                fontWeight: 800,
                lineHeight: 1.15,
                textTransform: "uppercase",
                letterSpacing: "0.01em",
                color: isSpoken ? "#FFE135" : "#FFFFFF",
                textShadow: isSpoken
                  ? "0 4px 18px rgba(255, 225, 53, 0.45), 0 3px 0 #090D1C"
                  : "0 3px 0 #090D1C, 0 5px 14px rgba(0,0,0,0.65)",
                transform: `translateY(${liftY.toFixed(1)}px) scale(${wScale.toFixed(3)})`,
                transformOrigin: "center bottom",
              }}
            >
              {w.word}
            </span>
          );
        })}
      </div>
    </div>
  );
};
