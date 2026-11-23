import fs from "node:fs";
import path from "node:path";
import { bundle } from "@remotion/bundler";
import { renderMedia, selectComposition } from "@remotion/renderer";

const args = process.argv.slice(2);
const outputFile = args[0] || "output.mp4";
const startFrameStr = args[1];
const endFrameStr = args[2];
const scaleStr = args[3] || "1.0";

const browserExecutable = "C:/Program Files/Google/Chrome/Application/chrome.exe";
const chromiumOptions = { gl: "angle" };

console.log(`[Remotion Engine] Bundling project...`);
const serveUrl = await bundle({
  entryPoint: path.resolve("src/index.ts"),
  publicDir: path.resolve("public"),
});

console.log(`[Remotion Engine] Selecting composition BridgeShort...`);
const composition = await selectComposition({
  serveUrl,
  id: "BridgeShort",
  browserExecutable,
  chromiumOptions,
});

const frameRange = (startFrameStr !== undefined && endFrameStr !== undefined && startFrameStr !== "" && endFrameStr !== "")
  ? [Number(startFrameStr), Number(endFrameStr)]
  : null;

console.log(`[Remotion Engine] Rendering video to: ${outputFile} (Scale: ${scaleStr}, Range: ${frameRange ? frameRange.join('-') : 'FULL'})...`);
const t0 = Date.now();

await renderMedia({
  composition,
  serveUrl,
  codec: "h264",
  outputLocation: path.resolve(outputFile),
  scale: Number(scaleStr),
  frameRange,
  browserExecutable,
  chromiumOptions,
  timeoutInMilliseconds: 600000,
  onProgress: ({ progress }) => {
    process.stdout.write(`\r[Remotion Progress]: ${(progress * 100).toFixed(1)}%`);
  },
});

console.log(`\n[Remotion Engine] Video rendered in ${((Date.now() - t0) / 1000).toFixed(1)}s!`);
process.exit(0);
