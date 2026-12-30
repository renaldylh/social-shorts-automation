import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { bundle } from "@remotion/bundler";
import { renderMedia, renderStill, selectComposition } from "@remotion/renderer";

// Flag boolean (tanpa nilai) yang didukung CLI.
const BOOLEAN_FLAGS = new Set(["no-cache", "skip-still", "bundle-only"]);

function parseArgs(argv) {
  const out = {};
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (!a.startsWith("--")) continue;
    const key = a.slice(2);
    if (BOOLEAN_FLAGS.has(key)) {
      out[key] = true;
    } else if (i + 1 < argv.length) {
      out[key] = argv[++i];
    }
  }
  return out;
}

function findBrowserExecutable() {
  if (process.env.CHROME_EXECUTABLE && fs.existsSync(process.env.CHROME_EXECUTABLE)) {
    return process.env.CHROME_EXECUTABLE;
  }
  // Di Linux (Docker / GitHub Actions), gunakan chrome-headless-shell bawaan Remotion
  // agar tidak bentrok dengan flag --headless=old pada Google Chrome terbaru.
  if (process.platform === "linux") {
    return undefined;
  }
  const candidates = [
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  ];

  for (const p of candidates) {
    if (fs.existsSync(p)) return p;
  }
  return undefined;
}

/** Hash cepat (path relatif + ukuran + mtime) seluruh file sumber untuk cache bundle. */
function computeSourceHash(dirs) {
  const h = crypto.createHash("sha256");
  const walk = (dir) => {
    if (!fs.existsSync(dir)) return;
    const entries = fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name));
    for (const e of entries) {
      const full = path.join(dir, e.name);
      if (e.isDirectory()) {
        walk(full);
      } else {
        const st = fs.statSync(full);
        h.update(`${path.relative(process.cwd(), full)}|${st.size}|${Math.floor(st.mtimeMs)}\n`);
      }
    }
  };
  dirs.forEach(walk);
  // Versi Remotion juga memengaruhi bundle.
  try {
    h.update(fs.readFileSync(path.resolve("package.json"), "utf-8"));
  } catch {}
  return h.digest("hex");
}

async function getServeUrl(noCache) {
  const cacheDir = path.resolve(".remotion_bundle_cache");
  const hashFile = path.join(cacheDir, ".cache_hash");
  const hash = computeSourceHash([path.resolve("src"), path.resolve("public")]);

  if (!noCache && fs.existsSync(path.join(cacheDir, "index.html")) && fs.existsSync(hashFile)) {
    const saved = fs.readFileSync(hashFile, "utf-8").trim();
    if (saved === hash) {
      console.log(`[Explainer Engine] Reusing cached Remotion bundle!`);
      return cacheDir;
    }
  }

  console.log(`[Explainer Engine] Bundling Remotion project (cache miss)...`);
  const tb = Date.now();
  try {
    fs.rmSync(cacheDir, { recursive: true, force: true });
  } catch {}
  const serveUrl = await bundle({
    entryPoint: path.resolve("src/index.ts"),
    publicDir: path.resolve("public"),
    outDir: cacheDir,
  });
  try {
    fs.writeFileSync(hashFile, hash, "utf-8");
  } catch (e) {
    console.warn(`[Explainer Engine] Gagal menulis cache hash: ${e}`);
  }
  console.log(`[Explainer Engine] Bundle selesai dalam ${((Date.now() - tb) / 1000).toFixed(1)}s`);
  return serveUrl;
}

const cli = parseArgs(process.argv.slice(2));
const propsPath = cli.props;
const outputMp4 = cli.out || "explainer_output.mp4";
const stillOut = cli["skip-still"] ? undefined : cli.still;
const stillFrame = Number(cli["still-frame"] || 36);
const rawScale = Number(cli.scale || 1.0);
const scale = Math.abs(rawScale - 2 / 3) < 0.002 ? 2 / 3 : rawScale;
const preset = ["fast", "balanced", "ultra"].includes(cli.preset) ? cli.preset : "balanced";

const cpuCount = os.cpus().length || 2;
const concurrency = Number(
  cli.concurrency ||
    process.env.REMOTION_CONCURRENCY ||
    Math.max(2, Math.min(cpuCount, preset === "fast" ? 4 : 3))
);

const ENCODE = {
  fast: { jpegQuality: 82, x264Preset: "superfast", crf: 23 },
  balanced: { jpegQuality: 86, x264Preset: "veryfast", crf: 21 },
  ultra: { jpegQuality: 94, x264Preset: "medium", crf: 18 },
}[preset];

let inputProps = {};
if (propsPath) {
  const raw = fs.readFileSync(path.resolve(propsPath), "utf-8");
  inputProps = JSON.parse(raw);
}

const browserExecutable = findBrowserExecutable();
const defaultGl = process.platform === "linux" ? "swangle" : "angle";
const chromiumOptions = { gl: process.env.REMOTION_GL || defaultGl };

const tStart = Date.now();
const serveUrl = await getServeUrl(Boolean(cli["no-cache"]));
if (cli["bundle-only"]) {
  console.log(`[Explainer Engine] Bundle-only selesai: ${serveUrl}`);
  process.exit(0);
}

const compId = cli.comp || "ExplainerShort";
console.log(`[Explainer Engine] Selecting ${compId} composition...`);
const composition = await selectComposition({
  serveUrl,
  id: compId,
  inputProps,
  browserExecutable,
  chromiumOptions,
});

const t0 = Date.now();
console.log(
  `[Explainer Engine] Rendering ${composition.width}x${composition.height} @ ${composition.fps}fps ` +
    `(${composition.durationInFrames} frames, scale=${scale}, preset=${preset}, concurrency=${concurrency})...`
);

await renderMedia({
  composition,
  serveUrl,
  codec: "h264",
  crf: ENCODE.crf,
  x264Preset: ENCODE.x264Preset,
  imageFormat: "jpeg",
  jpegQuality: ENCODE.jpegQuality,
  pixelFormat: "yuv420p",
  muted: true, // audio dimix terpisah oleh Python (mastering -14 LUFS)
  hardwareAcceleration: "if-possible",
  concurrency,
  outputLocation: path.resolve(outputMp4),
  inputProps,
  scale,
  browserExecutable,
  chromiumOptions,
  timeoutInMilliseconds: 600000,
  onProgress: ({ progress }) => {
    process.stdout.write(`\r[Explainer Progress]: ${(progress * 100).toFixed(1)}%`);
  },
});

if (stillOut) {
  const safeFrame = Math.min(Math.max(0, stillFrame), Math.max(0, composition.durationInFrames - 1));
  console.log(`\n[Explainer Engine] Capturing cover thumbnail at frame ${safeFrame}...`);
  await renderStill({
    composition,
    serveUrl,
    frame: safeFrame,
    output: path.resolve(stillOut),
    imageFormat: "jpeg",
    jpegQuality: 92,
    inputProps,
    scale,
    browserExecutable,
    chromiumOptions,
    timeoutInMilliseconds: 60000,
  });
}

console.log(
  `\n[Explainer Engine] Done! render=${((Date.now() - t0) / 1000).toFixed(1)}s total=${((Date.now() - tStart) / 1000).toFixed(1)}s`
);
process.exit(0);
