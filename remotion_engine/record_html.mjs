import { spawn } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { ensureBrowser } from "@remotion/renderer";
import WebSocket from "ws";

function parseArgs(argv) {
  const out = {};
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (!a.startsWith("--")) continue;
    const key = a.slice(2);
    if (i + 1 < argv.length && !argv[i + 1].startsWith("--")) {
      out[key] = argv[++i];
    } else {
      out[key] = true;
    }
  }
  return out;
}

async function resolveBrowserExecutable() {
  if (process.env.CHROME_EXECUTABLE && fs.existsSync(process.env.CHROME_EXECUTABLE)) {
    return { path: process.env.CHROME_EXECUTABLE, isShell: process.env.CHROME_EXECUTABLE.includes("headless-shell") };
  }
  if (process.platform === "linux") {
    const info = await ensureBrowser();
    return { path: info.path, isShell: info.path.includes("headless-shell") };
  }
  const candidates = [
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  ];
  for (const p of candidates) {
    if (fs.existsSync(p)) return { path: p, isShell: false };
  }
  const info = await ensureBrowser();
  return { path: info.path, isShell: info.path.includes("headless-shell") };
}

function fetchJson(url) {
  return new Promise((resolve, reject) => {
    http.get(url, (res) => {
      let data = "";
      res.on("data", (c) => (data += c));
      res.on("end", () => {
        try {
          resolve(JSON.parse(data));
        } catch (err) {
          reject(err);
        }
      });
    }).on("error", reject);
  });
}

function createCdpClient(wsUrl) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(wsUrl, { perMessageDeflate: false });
    let nextId = 1;
    const pending = new Map();

    ws.on("open", () => {
      resolve({
        send(method, params = {}) {
          const id = nextId++;
          return new Promise((res, rej) => {
            pending.set(id, { res, rej });
            ws.send(JSON.stringify({ id, method, params }));
          });
        },
        close() {
          try {
            ws.close();
          } catch {}
        },
      });
    });

    ws.on("message", (buf) => {
      try {
        const msg = JSON.parse(buf.toString("utf-8"));
        if (msg.id && pending.has(msg.id)) {
          const { res, rej } = pending.get(msg.id);
          pending.delete(msg.id);
          if (msg.error) rej(new Error(msg.error.message || JSON.stringify(msg.error)));
          else res(msg.result);
        }
      } catch {}
    });

    ws.on("error", (err) => reject(err));
    ws.on("close", () => {
      for (const { rej } of pending.values()) {
        rej(new Error("CDP connection closed"));
      }
      pending.clear();
    });
  });
}

async function waitForDevToolsPort(proc, timeoutMs = 25000) {
  return new Promise((resolve, reject) => {
    let stderrBuf = "";
    const timer = setTimeout(() => {
      reject(new Error(`Timeout menunggu DevTools port. stderr: ${stderrBuf.slice(-400)}`));
    }, timeoutMs);

    const onData = (chunk) => {
      stderrBuf += chunk.toString("utf-8");
      const m = stderrBuf.match(/DevTools listening on ws:\/\/127\.0\.0\.1:(\d+)\//);
      if (m) {
        clearTimeout(timer);
        resolve(Number(m[1]));
      }
    };
    proc.stderr.on("data", onData);
    proc.stdout.on("data", onData);
    proc.once("exit", (code) => {
      clearTimeout(timer);
      reject(new Error(`Browser berhenti lebih awal (code=${code}). ${stderrBuf.slice(-400)}`));
    });
  });
}

function writePipe(stream, buf) {
  return new Promise((resolve, reject) => {
    if (!stream.writable) return reject(new Error("FFmpeg stdin tidak writable"));
    const ok = stream.write(buf);
    if (ok) return resolve();
    const onDrain = () => {
      stream.removeListener("error", onError);
      resolve();
    };
    const onError = (err) => {
      stream.removeListener("drain", onDrain);
      reject(err);
    };
    stream.once("drain", onDrain);
    stream.once("error", onError);
  });
}

function buildBrowserGlFlags(renderMode) {
  if (renderMode === "2d") {
    return ["--disable-gpu"];
  }
  if (process.platform === "linux") {
    return [
      "--enable-webgl",
      "--ignore-gpu-blocklist",
      "--use-gl=angle",
      "--use-angle=swiftshader",
      "--enable-unsafe-swiftshader",
    ];
  }
  return ["--enable-webgl", "--ignore-gpu-blocklist"];
}

function buildFfmpegArgs({ fps, width, height, outWidth, outHeight, outFps, outMp4, crf = 19 }) {
  const args = [
    "-y",
    "-v", "error",
    "-f", "image2pipe",
    "-vcodec", "mjpeg",
    "-framerate", String(fps),
    "-i", "pipe:0",
  ];
  const filters = [];
  if (outWidth !== width || outHeight !== height) {
    filters.push(`scale=${outWidth}:${outHeight}:flags=lanczos,unsharp=3:3:0.30`);
  }
  if (filters.length) {
    args.push("-vf", filters.join(","));
  }
  if (outFps !== fps) {
    args.push("-r", String(outFps));
  }
  args.push(
    "-c:v", "libx264",
    "-preset", "veryfast",
    "-crf", String(crf),
    "-maxrate", "8M",
    "-bufsize", "16M",
    "-pix_fmt", "yuv420p",
    "-colorspace", "bt709",
    "-color_primaries", "bt709",
    "-color_trc", "bt709",
    "-an",
    outMp4,
  );
  return args;
}

async function renderChunk({
  browser,
  targetUrl,
  width,
  height,
  fps,
  outWidth,
  outHeight,
  outFps,
  jpegQuality = 92,
  crf = 19,
  startFrame,
  endFrame,
  captureCleanCover,
  coverTime,
  coverPath,
  renderMode,
  chunkMp4,
  onFrameDone,
}) {
  const userDataDir = fs.mkdtempSync(path.join(os.tmpdir(), "html-studio-"));
  const headlessFlag = browser.isShell ? "--headless" : "--headless=new";

  const browserArgs = [
    headlessFlag,
    "--remote-debugging-port=0",
    `--user-data-dir=${userDataDir}`,
    "--no-sandbox",
    "--disable-setuid-sandbox",
    "--disable-dev-shm-usage",
    "--disable-gpu-sandbox",
    ...buildBrowserGlFlags(renderMode),
    "--hide-scrollbars",
    "--mute-audio",
    "--no-first-run",
    "--no-default-browser-check",
    `--window-size=${width},${height}`,
    "--force-device-scale-factor=1",
    "--allow-file-access-from-files",
    "about:blank",
  ];

  const proc = spawn(browser.path, browserArgs, { stdio: ["ignore", "pipe", "pipe"] });
  let cdp = null;
  let ffmpeg = null;

  try {
    const port = await waitForDevToolsPort(proc, 25000);
    let targets = [];
    for (let i = 0; i < 20; i++) {
      try {
        targets = await fetchJson(`http://127.0.0.1:${port}/json`);
        if (targets.some((t) => t.type === "page" && t.webSocketDebuggerUrl)) break;
      } catch {}
      await new Promise((r) => setTimeout(r, 150));
    }
    const pageTarget = targets.find((t) => t.type === "page" && t.webSocketDebuggerUrl);
    if (!pageTarget) throw new Error("Tab CDP page tidak ditemukan.");

    cdp = await createCdpClient(pageTarget.webSocketDebuggerUrl);
    await cdp.send("Page.enable");
    await cdp.send("Runtime.enable");
    await cdp.send("Emulation.setDeviceMetricsOverride", {
      width,
      height,
      deviceScaleFactor: 1,
      mobile: false,
    });

    await cdp.send("Page.navigate", { url: targetUrl });

    const tWait = Date.now();
    let ready = false;
    while (Date.now() - tWait < 30000) {
      const evalRes = await cdp.send("Runtime.evaluate", {
        expression: "Boolean(window.__animReady || window.__dioramaReady)",
        returnByValue: true,
      });
      if (evalRes?.result?.value === true) {
        ready = true;
        break;
      }
      await new Promise((r) => setTimeout(r, 120));
    }
    if (!ready) throw new Error("Timeout menunggu window.__animReady / window.__dioramaReady di HTML.");

    await cdp.send("Runtime.evaluate", {
      expression: `(() => {
        document.body.classList.add('record');
        const st = document.getElementById('stage');
        if (st) { st.style.width = '${width}px'; st.style.height = '${height}px'; st.style.boxShadow = 'none'; }
        window.dispatchEvent(new Event('resize'));
        if (typeof window.pause === 'function') window.pause();
        return true;
      })()`,
      returnByValue: true,
    });

    // Warmup 1 frame agar font & WebGL pipeline siap sebelum loop
    await cdp.send("Runtime.evaluate", {
      expression: `window.seek(${(startFrame / fps).toFixed(4)});`,
      returnByValue: true,
    });

    ffmpeg = spawn(
      "ffmpeg",
      buildFfmpegArgs({ fps, width, height, outWidth, outHeight, outFps, outMp4: chunkMp4, crf }),
      { stdio: ["pipe", "pipe", "pipe"] }
    );

    let ffErr = "";
    ffmpeg.stderr.on("data", (d) => (ffErr += d.toString("utf-8")));
    const ffDone = new Promise((resolve, reject) => {
      ffmpeg.once("error", reject);
      ffmpeg.once("close", (code) => {
        if (code === 0) resolve();
        else reject(new Error(`FFmpeg keluar dengan kode ${code}: ${ffErr.slice(-500)}`));
      });
    });

    for (let f = startFrame; f < endFrame; f++) {
      const t = (f / fps).toFixed(4);
      await cdp.send("Runtime.evaluate", {
        expression: `window.seek(${t});`,
        returnByValue: true,
      });
      const shot = await cdp.send("Page.captureScreenshot", {
        format: "jpeg",
        quality: Math.max(60, Math.min(98, Number(jpegQuality) || 92)),
        optimizeForSpeed: true,
      });
      const buf = Buffer.from(shot.data, "base64");
      await writePipe(ffmpeg.stdin, buf);
      if (onFrameDone) onFrameDone();
    }

    ffmpeg.stdin.end();
    await ffDone;

    if (captureCleanCover && coverPath) {
      await cdp.send("Runtime.evaluate", {
        expression: `(() => {
          document.body.classList.add('thumb-clean');
          window.seek(${Number(coverTime || 0).toFixed(4)});
          return true;
        })()`,
        returnByValue: true,
      });
      const cleanShot = await cdp.send("Page.captureScreenshot", {
        format: "jpeg",
        quality: 92,
      });
      fs.writeFileSync(coverPath, Buffer.from(cleanShot.data, "base64"));
    }
  } finally {
    if (cdp) cdp.close();
    try {
      proc.kill("SIGKILL");
    } catch {}
    try {
      fs.rmSync(userDataDir, { recursive: true, force: true });
    } catch {}
  }
}

function concatChunks(chunkFiles, outMp4) {
  return new Promise((resolve, reject) => {
    const tmpDir = path.dirname(chunkFiles[0]);
    const listFile = path.join(tmpDir, "concat_list.txt");
    const lines = chunkFiles.map((f) => `file '${f.replace(/\\/g, "/").replace(/'/g, "'\\''")}'`);
    fs.writeFileSync(listFile, lines.join("\n"), "utf-8");
    const ff = spawn(
      "ffmpeg",
      ["-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", listFile, "-c", "copy", outMp4],
      { stdio: ["ignore", "pipe", "pipe"] }
    );
    let err = "";
    ff.stderr.on("data", (d) => (err += d.toString("utf-8")));
    ff.once("error", reject);
    ff.once("close", (code) => {
      if (code === 0) resolve();
      else reject(new Error(`FFmpeg concat gagal (code=${code}): ${err.slice(-500)}`));
    });
  });
}

async function main() {
  const cli = parseArgs(process.argv.slice(2));
  const htmlPath = path.resolve(String(cli.html || ""));
  const outMp4 = path.resolve(String(cli.out || ""));
  const coverPath = cli.cover ? path.resolve(String(cli.cover)) : "";
  const width = Math.max(320, Number(cli.width || 720));
  const height = Math.max(480, Number(cli.height || 1280));
  const fps = Math.max(10, Number(cli.fps || 30));
  const outWidth = Math.max(320, Number(cli["out-width"] || width));
  const outHeight = Math.max(480, Number(cli["out-height"] || height));
  const outFps = Math.max(10, Number(cli["out-fps"] || fps));
  const duration = Math.max(1, Number(cli.duration || 15));
  const renderMode = String(cli["render-mode"] || "3d").toLowerCase() === "2d" ? "2d" : "3d";
  const jpegQuality = Math.max(60, Math.min(98, Number(cli["jpeg-quality"] || 92)));
  const crf = Math.max(15, Math.min(30, Number(cli.crf || 19)));
  const fast = Boolean(cli.fast);
  const pr = cli.pr ? String(cli.pr) : "";
  const coverTime = Number(cli["cover-time"] || Math.min(1.8, Math.max(0.4, duration * 0.12)));

  if (!htmlPath || !fs.existsSync(htmlPath)) {
    throw new Error(`File HTML tidak ditemukan: ${htmlPath}`);
  }
  if (!outMp4) {
    throw new Error("Argumen --out wajib diisi.");
  }
  fs.mkdirSync(path.dirname(outMp4), { recursive: true });
  if (coverPath) fs.mkdirSync(path.dirname(coverPath), { recursive: true });

  const totalFrames = Math.max(fps, Math.round(duration * fps));
  const reqWorkers = Math.max(1, Math.min(4, Number(cli.workers || 1)));
  const workers = totalFrames >= 60 ? reqWorkers : 1;

  const qs = ["record=1"];
  if (fast) qs.push("fast=1");
  if (pr) qs.push(`pr=${encodeURIComponent(pr)}`);
  const targetUrl = `${pathToFileURL(htmlPath).href}?${qs.join("&")}`;

  const browser = await resolveBrowserExecutable();
  console.log(
    `[HTML Recorder] Merekam ${totalFrames} frame (${width}x${height}@${fps} -> ${outWidth}x${outHeight}@${outFps}, mode=${renderMode}, workers=${workers}, ${duration.toFixed(2)}s)...`
  );

  const tRec = Date.now();
  let doneCount = 0;
  let lastLogAt = 0;
  let lastPct = -1;
  const onFrameDone = () => {
    doneCount++;
    const now = Date.now();
    const pct = Math.round((doneCount / totalFrames) * 100);
    if (doneCount === totalFrames || (pct >= lastPct + 10 && now - lastLogAt >= 2500) || now - lastLogAt >= 5000) {
      lastLogAt = now;
      lastPct = pct;
      const elapsed = (now - tRec) / 1000;
      const msPerF = elapsed * 1000 / Math.max(1, doneCount);
      console.log(`[HTML Recorder] Progres ${pct}% (${doneCount}/${totalFrames}) - ${elapsed.toFixed(1)}s (${msPerF.toFixed(0)}ms/f)`);
    }
  };

  if (workers === 1) {
    await renderChunk({
      browser,
      targetUrl,
      width,
      height,
      fps,
      outWidth,
      outHeight,
      outFps,
      jpegQuality,
      crf,
      startFrame: 0,
      endFrame: totalFrames,
      captureCleanCover: Boolean(coverPath),
      coverTime,
      coverPath,
      renderMode,
      chunkMp4: outMp4,
      onFrameDone,
    });
  } else {
    const chunkDir = fs.mkdtempSync(path.join(os.tmpdir(), "html-chunks-"));
    try {
      const chunkFiles = [];
      const tasks = [];
      const per = Math.ceil(totalFrames / workers);
      for (let w = 0; w < workers; w++) {
        const startFrame = w * per;
        const endFrame = Math.min(totalFrames, (w + 1) * per);
        if (startFrame >= endFrame) continue;
        const chunkMp4 = path.join(chunkDir, `chunk_${w}.mp4`);
        chunkFiles.push(chunkMp4);
        tasks.push(
          renderChunk({
            browser,
            targetUrl,
            width,
            height,
            fps,
            outWidth,
            outHeight,
            outFps,
            jpegQuality,
            crf,
            startFrame,
            endFrame,
            captureCleanCover: w === 0 && Boolean(coverPath),
            coverTime,
            coverPath,
            renderMode,
            chunkMp4,
            onFrameDone,
          })
        );
      }
      await Promise.all(tasks);
      await concatChunks(chunkFiles, outMp4);
    } finally {
      try {
        fs.rmSync(chunkDir, { recursive: true, force: true });
      } catch {}
    }
  }

  console.log(`[HTML Recorder] Selesai -> ${outMp4} (${((Date.now() - tRec) / 1000).toFixed(1)}s)`);
}

main().catch((err) => {
  console.error("[HTML Recorder Error]", err?.message || err);
  process.exit(1);
});
