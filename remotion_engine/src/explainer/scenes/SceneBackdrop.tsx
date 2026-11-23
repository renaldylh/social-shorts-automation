import React from "react";
import { AbsoluteFill } from "remotion";
import { SceneSetting, ThemeSpec } from "../types";
import { PaintedAnimeWorld, PanMode } from "./AnimeStageFX";

const SETTING_BG_MAP: Record<
  SceneSetting,
  { file: string; pan: PanMode; clouds: boolean; sunbeams: boolean; nightGlow?: boolean; tint?: string }
> = {
  sunny_neighborhood: {
    file: "bg_kampung_indo.jpg",
    pan: "pan_right",
    clouds: true,
    sunbeams: true,
  },
  country_indonesia: {
    file: "bg_kampung_indo.jpg",
    pan: "pan_left",
    clouds: true,
    sunbeams: true,
  },
  country_city: {
    file: "bg_kota_indo.jpg",
    pan: "pan_right",
    clouds: true,
    sunbeams: true,
  },
  country_japan: {
    file: "bg_anime_living_room.jpg",
    pan: "gentle_breathe",
    clouds: false,
    sunbeams: true,
  },
  country_europe: {
    file: "bg_kota_indo.jpg",
    pan: "pan_left",
    clouds: true,
    sunbeams: true,
  },
  cozy_home_room: {
    file: "bg_anime_living_room.jpg",
    pan: "gentle_breathe",
    clouds: false,
    sunbeams: true,
  },
  kitchen_day: {
    file: "bg_anime_bathroom.jpg",
    pan: "zoom_in",
    clouds: false,
    sunbeams: true,
  },
  science_atelier: {
    file: "bg_anime_science_lab.jpg",
    pan: "zoom_out",
    clouds: false,
    sunbeams: true,
  },
  story_parchment: {
    file: "bg_anime_desert_sunset.jpg",
    pan: "pan_right",
    clouds: true,
    sunbeams: false,
    tint: "rgba(255, 240, 210, 0.12)",
  },
  country_egypt: {
    file: "bg_anime_giza_construction.jpg",
    pan: "pan_right",
    clouds: true,
    sunbeams: true,
  },
  nature_meadow: {
    file: "bg_anime_tropical_lagoon.jpg",
    pan: "pan_left",
    clouds: true,
    sunbeams: true,
  },
  world_sky_map: {
    file: "bg_anime_tropical_lagoon.jpg",
    pan: "zoom_out",
    clouds: true,
    sunbeams: true,
  },
  starry_night: {
    file: "bg_anime_owl_forest_night.jpg",
    pan: "gentle_breathe",
    clouds: false,
    sunbeams: false,
    nightGlow: true,
  },
  sunset_hill: {
    file: "bg_anime_sunset_hill.jpg",
    pan: "drift_up",
    clouds: true,
    sunbeams: false,
    tint: "rgba(255, 166, 94, 0.08)",
  },
};

export const SceneBackdrop: React.FC<{
  setting: SceneSetting;
  frame: number;
  fps: number;
  theme: ThemeSpec;
}> = ({ setting, frame, fps, theme }) => {
  const effectiveSetting: SceneSetting =
    setting === "sunny_neighborhood" && theme.isDark ? "starry_night" : setting;
  const spec = SETTING_BG_MAP[effectiveSetting] ?? SETTING_BG_MAP.sunny_neighborhood;

  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <PaintedAnimeWorld
        file={spec.file}
        frame={frame}
        fps={fps}
        panMode={spec.pan}
        clouds={spec.clouds}
        sunbeams={spec.sunbeams}
        nightGlow={Boolean(spec.nightGlow)}
        warmTint={spec.tint}
      />
    </AbsoluteFill>
  );
};
