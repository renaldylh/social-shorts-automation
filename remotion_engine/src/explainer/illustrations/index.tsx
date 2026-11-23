import React from "react";
import { CharacterMood, IllustrationId, ThemeSpec } from "../types";
import { CharacterArt } from "./CharacterArt";
import {
  AtomEnergyArt,
  BrainNetworkArt,
  DnaHelixArt,
  DoorwayPortalArt,
  EyeLensArt,
  HeartPulseArt,
  LightbulbIdeaArt,
  MemoryFoldersArt,
  MicroscopeCellsArt,
  WaterMoleculeArt,
} from "./ScienceArt";
import {
  AcAirflowArt,
  AntColonyArt,
  AsphaltRoadArt,
  AirplaneSkyArt,
  CatWaterArt,
  ClockTimeArt,
  FireHeatArt,
  IceSublimationArt,
  OwlRotateArt,
  WaterPipeTrapArt,
} from "./EverydayArt";
import {
  BatteryEnergyArt,
  GearMechanismArt,
  LightningStormArt,
  MagnifierClueArt,
  MoneyChartArt,
  PlanetCosmosArt,
  RocketLaunchArt,
  SmartphoneSignalArt,
  SoundWaveArt,
  WarningShieldArt,
} from "./ConceptArt";
import {
  AncientHistoryScrollArt,
  CityStreetLifeArt,
  CountryFlagCardArt,
  EgyptPyramidArt,
  EuropeLandmarkArt,
  IndonesiaArchipelagoArt,
  JapanLandmarkArt,
  MagicPocketGadgetArt,
  MountainVolcanoArt,
  OceanShipVoyageArt,
  StorybookCastleArt,
  WorldGlobeTravelArt,
} from "./WorldStoryArt";

export const IllustrationRenderer: React.FC<{
  id: IllustrationId;
  frame: number;
  fps: number;
  theme: ThemeSpec;
  mood?: CharacterMood;
  isSpeaking?: boolean;
  speechEnergy?: number;
}> = ({ id, frame, fps, theme, mood, isSpeaking = false, speechEnergy = 0 }) => {
  switch (id) {
    case "character_curious":
      return (
        <CharacterArt
          frame={frame}
          fps={fps}
          theme={theme}
          mood={mood ?? "curious"}
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
        />
      );
    case "character_eureka":
      return (
        <CharacterArt
          frame={frame}
          fps={fps}
          theme={theme}
          mood={mood ?? "eureka"}
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
        />
      );
    case "character_shocked":
      return (
        <CharacterArt
          frame={frame}
          fps={fps}
          theme={theme}
          mood={mood ?? "shocked"}
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
        />
      );
    case "character_thinking":
      return (
        <CharacterArt
          frame={frame}
          fps={fps}
          theme={theme}
          mood={mood ?? "thinking"}
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
        />
      );
    case "character_happy":
      return (
        <CharacterArt
          frame={frame}
          fps={fps}
          theme={theme}
          mood={mood ?? "happy"}
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
        />
      );
    case "world_globe_travel":
      return <WorldGlobeTravelArt frame={frame} fps={fps} theme={theme} />;
    case "country_flag_card":
      return <CountryFlagCardArt frame={frame} fps={fps} theme={theme} />;
    case "japan_landmark":
      return <JapanLandmarkArt frame={frame} fps={fps} theme={theme} />;
    case "indonesia_archipelago":
      return <IndonesiaArchipelagoArt frame={frame} fps={fps} theme={theme} />;
    case "europe_landmark":
      return <EuropeLandmarkArt frame={frame} fps={fps} theme={theme} />;
    case "egypt_pyramid":
      return <EgyptPyramidArt frame={frame} fps={fps} theme={theme} />;
    case "ancient_history_scroll":
      return <AncientHistoryScrollArt frame={frame} fps={fps} theme={theme} />;
    case "storybook_castle":
      return <StorybookCastleArt frame={frame} fps={fps} theme={theme} />;
    case "ocean_ship_voyage":
      return <OceanShipVoyageArt frame={frame} fps={fps} theme={theme} />;
    case "city_street_life":
      return <CityStreetLifeArt frame={frame} fps={fps} theme={theme} />;
    case "mountain_volcano":
      return <MountainVolcanoArt frame={frame} fps={fps} theme={theme} />;
    case "magic_pocket_gadget":
      return <MagicPocketGadgetArt frame={frame} fps={fps} theme={theme} />;
    case "brain_network":
      return <BrainNetworkArt frame={frame} fps={fps} theme={theme} />;
    case "doorway_portal":
      return <DoorwayPortalArt frame={frame} fps={fps} theme={theme} />;
    case "memory_folders":
      return <MemoryFoldersArt frame={frame} fps={fps} theme={theme} />;
    case "microscope_cells":
      return <MicroscopeCellsArt frame={frame} fps={fps} theme={theme} />;
    case "dna_helix":
      return <DnaHelixArt frame={frame} fps={fps} theme={theme} />;
    case "heart_pulse":
      return <HeartPulseArt frame={frame} fps={fps} theme={theme} />;
    case "eye_lens":
      return <EyeLensArt frame={frame} fps={fps} theme={theme} />;
    case "water_molecule":
      return <WaterMoleculeArt frame={frame} fps={fps} theme={theme} />;
    case "atom_energy":
      return <AtomEnergyArt frame={frame} fps={fps} theme={theme} />;
    case "lightbulb_idea":
      return <LightbulbIdeaArt frame={frame} fps={fps} theme={theme} />;
    case "water_pipe_trap":
      return <WaterPipeTrapArt frame={frame} fps={fps} theme={theme} />;
    case "asphalt_road":
      return <AsphaltRoadArt frame={frame} fps={fps} theme={theme} />;
    case "airplane_sky":
      return <AirplaneSkyArt frame={frame} fps={fps} theme={theme} />;
    case "ac_airflow":
      return <AcAirflowArt frame={frame} fps={fps} theme={theme} />;
    case "ice_sublimation":
      return <IceSublimationArt frame={frame} fps={fps} theme={theme} />;
    case "cat_water":
      return <CatWaterArt frame={frame} fps={fps} theme={theme} />;
    case "owl_rotate":
      return <OwlRotateArt frame={frame} fps={fps} theme={theme} />;
    case "ant_colony":
      return <AntColonyArt frame={frame} fps={fps} theme={theme} />;
    case "clock_time":
      return <ClockTimeArt frame={frame} fps={fps} theme={theme} />;
    case "fire_heat":
      return <FireHeatArt frame={frame} fps={fps} theme={theme} />;
    case "planet_cosmos":
      return <PlanetCosmosArt frame={frame} fps={fps} theme={theme} />;
    case "lightning_storm":
      return <LightningStormArt frame={frame} fps={fps} theme={theme} />;
    case "battery_energy":
      return <BatteryEnergyArt frame={frame} fps={fps} theme={theme} />;
    case "money_chart":
      return <MoneyChartArt frame={frame} fps={fps} theme={theme} />;
    case "magnifier_clue":
      return <MagnifierClueArt frame={frame} fps={fps} theme={theme} />;
    case "warning_shield":
      return <WarningShieldArt frame={frame} fps={fps} theme={theme} />;
    case "gear_mechanism":
      return <GearMechanismArt frame={frame} fps={fps} theme={theme} />;
    case "smartphone_signal":
      return <SmartphoneSignalArt frame={frame} fps={fps} theme={theme} />;
    case "sound_wave":
      return <SoundWaveArt frame={frame} fps={fps} theme={theme} />;
    case "rocket_launch":
      return <RocketLaunchArt frame={frame} fps={fps} theme={theme} />;
    default:
      return <LightbulbIdeaArt frame={frame} fps={fps} theme={theme} />;
  }
};
