import React from "react";
import { BeatSpec, ThemeSpec } from "../types";
import { HookBurstLayout } from "./HookBurstLayout";
import { IllustratedConceptLayout } from "./IllustratedConceptLayout";
import { CutawayDiagramLayout } from "./CutawayDiagramLayout";
import { SplitComparisonLayout } from "./SplitComparisonLayout";
import { BigStatLayout } from "./BigStatLayout";
import { ProcessStepsLayout } from "./ProcessStepsLayout";
import { CharacterReactionLayout } from "./CharacterReactionLayout";
import { TwistRevealLayout } from "./TwistRevealLayout";
import { LoopOutroLayout } from "./LoopOutroLayout";
import { WorldSpotlightLayout } from "./WorldSpotlightLayout";
import { StoryPanelLayout } from "./StoryPanelLayout";

export const BeatLayoutRenderer: React.FC<{
  beat: BeatSpec;
  beatFrame: number;
  fps: number;
  theme: ThemeSpec;
  isSpeaking?: boolean;
  speechEnergy?: number;
}> = ({ beat, beatFrame, fps, theme, isSpeaking = false, speechEnergy = 0 }) => {
  switch (beat.layout) {
    case "hook_burst":
      return (
        <HookBurstLayout
          beat={beat}
          frame={beatFrame}
          fps={fps}
          theme={theme}
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
        />
      );
    case "illustrated_concept":
      return (
        <IllustratedConceptLayout
          beat={beat}
          frame={beatFrame}
          fps={fps}
          theme={theme}
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
        />
      );
    case "cutaway_diagram":
      return (
        <CutawayDiagramLayout
          beat={beat}
          frame={beatFrame}
          fps={fps}
          theme={theme}
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
        />
      );
    case "split_comparison":
      return (
        <SplitComparisonLayout
          beat={beat}
          frame={beatFrame}
          fps={fps}
          theme={theme}
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
        />
      );
    case "big_stat":
      return (
        <BigStatLayout
          beat={beat}
          frame={beatFrame}
          fps={fps}
          theme={theme}
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
        />
      );
    case "process_steps":
      return (
        <ProcessStepsLayout
          beat={beat}
          frame={beatFrame}
          fps={fps}
          theme={theme}
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
        />
      );
    case "character_reaction":
      return (
        <CharacterReactionLayout
          beat={beat}
          frame={beatFrame}
          fps={fps}
          theme={theme}
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
        />
      );
    case "twist_reveal":
      return (
        <TwistRevealLayout
          beat={beat}
          frame={beatFrame}
          fps={fps}
          theme={theme}
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
        />
      );
    case "loop_outro":
      return (
        <LoopOutroLayout
          beat={beat}
          frame={beatFrame}
          fps={fps}
          theme={theme}
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
        />
      );
    case "world_spotlight":
      return (
        <WorldSpotlightLayout
          beat={beat}
          frame={beatFrame}
          fps={fps}
          theme={theme}
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
        />
      );
    case "story_panel":
      return (
        <StoryPanelLayout
          beat={beat}
          frame={beatFrame}
          fps={fps}
          theme={theme}
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
        />
      );
    default:
      return (
        <IllustratedConceptLayout
          beat={beat}
          frame={beatFrame}
          fps={fps}
          theme={theme}
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
        />
      );
  }
};
