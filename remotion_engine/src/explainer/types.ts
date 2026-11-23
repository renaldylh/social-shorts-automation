export type ThemeName =
  | "doraemon_day"
  | "world_atlas"
  | "storybook_warm"
  | "cosmos"
  | "bio_lab"
  | "engineering"
  | "vox_editorial"
  | "sunset_pop"
  | "nature_earth";

export type LayoutType =
  | "hook_burst"
  | "illustrated_concept"
  | "cutaway_diagram"
  | "split_comparison"
  | "big_stat"
  | "process_steps"
  | "character_reaction"
  | "twist_reveal"
  | "loop_outro"
  | "world_spotlight"
  | "story_panel";

export type SceneSetting =
  | "sunny_neighborhood"
  | "cozy_home_room"
  | "kitchen_day"
  | "world_sky_map"
  | "country_japan"
  | "country_indonesia"
  | "country_europe"
  | "country_egypt"
  | "country_city"
  | "story_parchment"
  | "nature_meadow"
  | "science_atelier"
  | "sunset_hill"
  | "starry_night";

export type IllustrationId =
  | "brain_network"
  | "doorway_portal"
  | "memory_folders"
  | "character_curious"
  | "character_eureka"
  | "character_shocked"
  | "character_thinking"
  | "character_happy"
  | "water_pipe_trap"
  | "asphalt_road"
  | "airplane_sky"
  | "ac_airflow"
  | "ice_sublimation"
  | "cat_water"
  | "owl_rotate"
  | "ant_colony"
  | "clock_time"
  | "fire_heat"
  | "microscope_cells"
  | "dna_helix"
  | "heart_pulse"
  | "eye_lens"
  | "water_molecule"
  | "atom_energy"
  | "lightbulb_idea"
  | "planet_cosmos"
  | "lightning_storm"
  | "battery_energy"
  | "money_chart"
  | "magnifier_clue"
  | "warning_shield"
  | "gear_mechanism"
  | "smartphone_signal"
  | "sound_wave"
  | "rocket_launch"
  | "world_globe_travel"
  | "country_flag_card"
  | "japan_landmark"
  | "indonesia_archipelago"
  | "europe_landmark"
  | "egypt_pyramid"
  | "ancient_history_scroll"
  | "storybook_castle"
  | "ocean_ship_voyage"
  | "city_street_life"
  | "mountain_volcano"
  | "magic_pocket_gadget";

export type TransitionType =
  | "zoom_in"
  | "slide_left"
  | "wipe_up"
  | "flash_cut"
  | "scale_pop";

export type CharacterMood =
  | "curious"
  | "shocked"
  | "eureka"
  | "thinking"
  | "happy"
  | "explaining"
  | "travel";

export interface CompareCard {
  label: string;
  text: string;
}

export interface BeatSpec {
  beatId: number;
  startSec: number;
  endSec: number;
  narrationSegment: string;
  layout: LayoutType;
  illustration: IllustrationId;
  sceneSetting?: SceneSetting;
  countryTag?: string;
  headline: string;
  subtext: string;
  callouts: string[];
  flowNodes: string[];
  steps: string[];
  compareLeft: CompareCard;
  compareRight: CompareCard;
  statValue: string;
  statUnit: string;
  characterMood: CharacterMood;
  transition: TransitionType;
  sfx: string;
  actionScene?: string;
  speaker?: "narrator" | "momo";
}

export interface WordTiming {
  word: string;
  start: number;
  end: number;
}

export interface CaptionBurst {
  start: number;
  end: number;
  words: WordTiming[];
}

export interface SfxEvent {
  timeSec: number;
  type: string;
}

export type ExplainerProps = {
  title: string;
  topic: string;
  theme: ThemeName;
  fps: number;
  width: number;
  height: number;
  durationSec: number;
  beats: BeatSpec[];
  captions: CaptionBurst[];
  sfxEvents: SfxEvent[];
};

export interface ThemeSpec {
  name: ThemeName;
  isDark?: boolean;
  inkColor: string;
  cardShadow: string;
  bgTop: string;
  bgMid: string;
  bgBottom: string;
  glowPrimary: string;
  glowSecondary: string;
  cardBg: string;
  cardBorder: string;
  accentPrimary: string;
  accentSecondary: string;
  accentWarm: string;
  danger: string;
  success: string;
  textPrimary: string;
  textMuted: string;
  gridColor: string;
  gridStyle: "dots" | "blueprint" | "stars" | "halftone";
}
