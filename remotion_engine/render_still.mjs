import fs from "node:fs";
import path from "node:path";
import { bundle } from "@remotion/bundler";
import { renderStill, selectComposition } from "@remotion/renderer";

const browserExecutable = "C:/Program Files/Google/Chrome/Application/chrome.exe";
const chromiumOptions = { gl: "angle" };

console.log("Bundling Remotion project...");
const serveUrl = await bundle({
  entryPoint: path.resolve("src/index.ts"),
  publicDir: path.resolve("public"),
});

console.log("Selecting composition BridgeShort...");
const onBrowserLog = (l) => {
  console.log(`[Browser ${l.type}]:`, l.text);
};

const composition = await selectComposition({
  serveUrl,
  id: "BridgeShort",
  browserExecutable,
  chromiumOptions,
});

console.log("Rendering still frame 100...");
const t0 = Date.now();
await renderStill({
  composition,
  serveUrl,
  frame: 100,
  output: "test_frame_100.jpg",
  imageFormat: "jpeg",
  jpegQuality: 88,
  scale: 0.5,
  browserExecutable,
  chromiumOptions,
  timeoutInMilliseconds: 60000,
  onBrowserLog,
});

console.log("Rendered successfully in", ((Date.now() - t0) / 1000).toFixed(1) + "s");
process.exit(0);
