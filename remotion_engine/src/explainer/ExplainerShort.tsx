import React from "react";
import {
  AbsoluteFill,
  CalculateMetadataFunction,
  Sequence,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { KineticCaptions } from "./components/KineticCaptions";
import { TopHud } from "./components/TopHud";
import { BeatLayoutRenderer } from "./layouts";
import { AnimatedBackground, AnimeSpeedLines, AtmosphericParticles, BeatTransition, CameraRig } from "./motion";
import { FullScreenActionStage } from "./scenes/ActionScenes";
import { SceneBackdrop } from "./scenes/SceneBackdrop";
import { getTheme } from "./themes";
import { BeatSpec, ExplainerProps } from "./types";

export const calculateExplainerMetadata: CalculateMetadataFunction<ExplainerProps> = ({
  props,
}) => {
  const fps = props.fps || 30;
  const totalFrames = Math.max(90, Math.ceil((props.durationSec || 8) * fps));
  return {
    durationInFrames: totalFrames,
    fps,
    width: props.width || 1080,
    height: props.height || 1920,
  };
};

const BeatSequenceStage: React.FC<{
  beat: BeatSpec;
  beatIndex: number;
  durationFrames: number;
  fps: number;
  globalFrame: number;
  themeName: ExplainerProps["theme"];
  isSpeaking: boolean;
  speechEnergy: number;
}> = ({ beat, beatIndex, durationFrames, fps, globalFrame, themeName, isSpeaking, speechEnergy }) => {
  const beatFrame = useCurrentFrame();
  const theme = getTheme(themeName);
  const showSpeed =
    beat.layout === "hook_burst" || beat.layout === "twist_reveal" || beat.layout === "big_stat";

  return (
    <AbsoluteFill>
      <CameraRig beatFrame={beatFrame} fps={fps} layout={beat.layout} beatIndex={beatIndex}>
        {beat.actionScene ? (
          <FullScreenActionStage actionScene={beat.actionScene} frame={globalFrame} beatFrame={beatFrame} fps={fps} />
        ) : (
          <SceneBackdrop
            setting={beat.sceneSetting ?? "sunny_neighborhood"}
            frame={globalFrame}
            fps={fps}
            theme={theme}
          />
        )}
      </CameraRig>

      <AtmosphericParticles frame={globalFrame} fps={fps} setting={beat.sceneSetting} />
      {showSpeed && <AnimeSpeedLines frame={globalFrame} fps={fps} opacity={beat.actionScene ? 0.16 : 0.12} />}

      <BeatTransition
        beatFrame={beatFrame}
        durationFrames={durationFrames}
        fps={fps}
        transition={beat.transition}
      >
        <BeatLayoutRenderer
          beat={beat}
          beatFrame={beatFrame}
          fps={fps}
          theme={theme}
          isSpeaking={isSpeaking}
          speechEnergy={speechEnergy}
        />
      </BeatTransition>
    </AbsoluteFill>
  );
};

export const ExplainerShort: React.FC<ExplainerProps> = (props) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const theme = getTheme(props.theme);

  // Sinkronkan gerak bibir maskot dengan WordBoundary captions saat narator berbicara
  const curSec = frame / fps;
  const activeBurst = props.captions.find((c) => curSec >= c.start && curSec <= c.end);
  const activeWordIdx = activeBurst
    ? activeBurst.words.findIndex((w) => curSec >= w.start && curSec <= w.end)
    : -1;
  const isSpeaking = activeWordIdx >= 0;
  const speechEnergy =
    activeBurst && activeWordIdx >= 0
      ? activeWordIdx * 1.7 + (curSec - activeBurst.words[activeWordIdx].start) * 14
      : 0;

  const fontCss = `
    @font-face {
      font-family: 'Plus Jakarta Sans';
      src: url('${staticFile("fonts/PlusJakartaSans-Bold.ttf")}') format('truetype');
      font-weight: 700;
      font-style: normal;
    }
    @font-face {
      font-family: 'Plus Jakarta Sans';
      src: url('${staticFile("fonts/PlusJakartaSans-ExtraBold.ttf")}') format('truetype');
      font-weight: 800;
      font-style: normal;
    }
    @font-face {
      font-family: 'Space Grotesk';
      src: url('${staticFile("fonts/SpaceGrotesk-Bold.ttf")}') format('truetype');
      font-weight: 700 800;
      font-style: normal;
    }
  `;

  return (
    <AbsoluteFill style={{ backgroundColor: theme.bgTop }}>
      <style>{fontCss}</style>

      {/* Lapisan latar animasi berkelanjutan */}
      <AnimatedBackground frame={frame} fps={fps} theme={theme} />

      {/* Urutan beat motion graphics tersinkronisasi */}
      {props.beats.map((beat, idx) => {
        const startF = Math.max(0, Math.round(beat.startSec * fps));
        const nextBeat = props.beats[idx + 1];
        const endF = nextBeat
          ? Math.max(startF + 15, Math.round(nextBeat.startSec * fps))
          : durationInFrames;
        const durF = Math.max(15, endF - startF);

        return (
          <Sequence
            key={beat.beatId || idx}
            from={startF}
            durationInFrames={durF}
            layout="none"
          >
            <BeatSequenceStage
              beat={beat}
              beatIndex={idx}
              durationFrames={durF}
              fps={fps}
              globalFrame={frame}
              themeName={props.theme}
              isSpeaking={isSpeaking}
              speechEnergy={speechEnergy}
            />
          </Sequence>
        );
      })}

      {/* Tekstur hangat kertas cel-anime super halus */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage:
            "radial-gradient(rgba(44, 34, 32, 0.25) 1px, transparent 0)",
          backgroundSize: "14px 14px",
          opacity: 0.03,
          pointerEvents: "none",
        }}
      />

      {/* HUD progress bar & segmented beat bar di atas */}
      <TopHud
        frame={frame}
        durationInFrames={durationInFrames}
        fps={fps}
        beats={props.beats}
        theme={theme}
      />

      {/* Subtitle kinetic word-by-word bebas typo di zona aman bawah */}
      <KineticCaptions
        frame={frame}
        fps={fps}
        captions={props.captions}
        theme={theme}
      />
    </AbsoluteFill>
  );
};
