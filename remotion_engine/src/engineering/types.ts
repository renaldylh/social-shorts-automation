export type EngineeringArchetype =
  | "diorama_architecture_id"
  | "street_3d_sim_id"
  | "fluid_pipe_system"
  | "engine_piston_turbo"
  | "battery_circuit_chip"
  | "bio_organ_cutaway"
  | "earth_tectonic_cutaway";

export interface EngineeringCameraPose {
  azimuth: number;
  elevation: number;
  distance: number;
  targetY: number;
  cut: boolean;
}

export interface EngineeringCue {
  id: string;
  index: number;
  startSec: number;
  endSec: number;
  headline: string;
  subtext: string;
  layout: string;
  activeTag: string;
  badgeVariant?: "red" | "yellow" | "blue" | "green";
  revealStage: number;
  flowSpeed: number;
  camera: EngineeringCameraPose;
}

export interface CardCaptionWord {
  word: string;
  start: number;
  end: number;
  isKey?: boolean;
}

export interface CardCaptionBurst {
  start: number;
  end: number;
  words: CardCaptionWord[];
}

export interface Engineering3DProps {
  width: number;
  height: number;
  fps: number;
  durationSec: number;
  title: string;
  archetype: EngineeringArchetype;
  categoryLabel: string;
  bgHex: string;
  accentHex: string;
  highlightHex: string;
  isDaylight?: boolean;
  bannerStyle?: string;
  cues: EngineeringCue[];
  captions: CardCaptionBurst[];
}
