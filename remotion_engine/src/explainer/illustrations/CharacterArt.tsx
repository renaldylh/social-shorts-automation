import React from "react";
import { CharacterMood, ThemeSpec } from "../types";
import { MomoMascotArt } from "./MascotArt";

export interface IllustrationProps {
  frame: number;
  fps: number;
  theme: ThemeSpec;
  mood?: CharacterMood;
  isSpeaking?: boolean;
  speechEnergy?: number;
}

export const CharacterArt: React.FC<IllustrationProps> = ({
  frame,
  fps,
  theme,
  mood = "curious",
  isSpeaking = false,
  speechEnergy = 0,
}) => {
  return (
    <MomoMascotArt
      frame={frame}
      fps={fps}
      theme={theme}
      mood={mood}
      isSpeaking={isSpeaking}
      speechEnergy={speechEnergy}
      showGadget={mood === "eureka"}
      sizeVariant="hero"
    />
  );
};
