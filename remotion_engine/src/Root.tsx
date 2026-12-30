import React from "react";
import { Composition } from "remotion";
import { BridgeShort, BRIDGE_FRAMES } from "./videos/bridge/Bridge";
import { ExplainerShort, calculateExplainerMetadata } from "./explainer/ExplainerShort";
import { DEFAULT_EXPLAINER_PROPS } from "./explainer/themes";
import {
  Engineering3DShort,
  DEFAULT_ENGINEERING_3D_PROPS,
  calculateEngineering3DMetadata,
} from "./engineering/Engineering3DShort";

export const Root: React.FC = () => {
  return (
    <>
      <Composition
        id="ExplainerShort"
        component={ExplainerShort}
        calculateMetadata={calculateExplainerMetadata}
        durationInFrames={240}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={DEFAULT_EXPLAINER_PROPS}
      />
      <Composition
        id="Engineering3DShort"
        component={Engineering3DShort}
        calculateMetadata={calculateEngineering3DMetadata}
        durationInFrames={180}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={DEFAULT_ENGINEERING_3D_PROPS}
      />
      <Composition
        id="BridgeShort"
        component={BridgeShort}
        durationInFrames={BRIDGE_FRAMES}
        fps={30}
        width={1080}
        height={1920}
      />
    </>
  );
};
