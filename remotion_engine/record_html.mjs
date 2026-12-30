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

async function waitForDevToolsPort(proc, timeoutMs = 20000) {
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

async function main() {
  const cli = parseArgs(process.argv.slice(2));
  const htmlPath = path.resolve(String(cli.html || ""));
  const outMp4 = path.resolve(String(cli.out || ""));
  const coverPath = cli.cover ? path.resolve(String(cli.cover)) : "";
  const width = Number(cli.width || 720);
  const height = Number(cli.height || 1280);
  const fps = Number(cli.fps || 24);
  const duration = Number(cli.duration || 15);
  const coverTime = Number(cli["cover-time"] || Math.min(1.8, Math.max(0.4, duration * 0.12)));

  if (!htmlPath || !fs.existsSync(htmlPath)) {
    throw new Error(`File HTML tidak ditemukan: ${htmlPath}`);
  }
  if (!outMp4) {
    throw new Error("Argumen --out wajib diisi.");
  }
  fs.mkdirSync(path.dirname(outMp4), { recursive: true });
  if (coverPath) fs.mkdirSync(path.dirname(coverPath), { recursive: true });

  const browser = await resolveBrowserExecutable();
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
    "--enable-webgl",
    "--ignore-gpu-blocklist",
    "--use-gl=angle",
    "--use-angle=swiftshader",
    "--enable-unsafe-swiftshader",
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

    const targetUrl = `${pathToFileURL(htmlPath).href}?record=1`;
    await cdp.send("Page.navigate", { url: targetUrl });

    // Tunggu sinyal siap dari HTML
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

    // Pastikan ukuran DOM stage penuh tepat width x height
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

    const totalFrames = Math.max(fps, Math.round(duration * fps));
    const coverFrame = Math.min(totalFrames - 1, Math.max(0, Math.round(coverTime * fps)));

    ffmpeg = spawn(
      "ffmpeg",
      [
        "-y",
        "-v", "error",
        "-f", "image2pipe",
        "-vcodec", "mjpeg",
        "-framerate", String(fps),
        "-i", "pipe:0",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "19",
        "-pix_fmt", "yuv420p",
        "-colorspace", "bt709",
        "-color_primaries", "bt709",
        "-color_trc", "bt709",
        "-an",
        outMp4,
      ],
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

    console.log(`[HTML Recorder] Merekam ${totalFrames} frame (${width}x${height} @ ${fps}fps, ${duration.toFixed(2)}s)...`);
    const tRec = Date.now();
    for (let f = 0; f < totalFrames; f++) {
      const t = (f / fps).toFixed(4);
      await cdp.send("Runtime.evaluate", {
        expression: `new Promise((res) => { window.seek(${t}); requestAnimationFrame(() => res(true)); })`,
        awaitPromise: true,
        returnByValue: true,
      });
      const shot = await cdp.send("Page.captureScreenshot", {
        format: "jpeg",
        quality: 88,
        optimizeForSpeed: true,
      });
      const buf = Buffer.from(shot.data, "base64");
      if (coverPath && f === coverFrame) {
        fs.writeFileSync(coverPath, buf);
      }
      await writePipe(ffmpeg.stdin, buf);
      if (f > 0 && (f % (fps * 5) === 0 || f === totalFrames - 1)) {
        const pct = Math.round(((f + 1) / totalFrames) * 100);
        console.log(`[HTML Recorder] Progres ${pct}% (${f + 1}/${totalFrames}) - ${((Date.now() - tRec) / 1000).toFixed(1)}s`);
      }
    }

    ffmpeg.stdin.end();
    await ffDone;
    console.log(`[HTML Recorder] Selesai -> ${outMp4} (${((Date.now() - tRec) / 1000).toFixed(1)}s)`);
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

main().catch((err) => {
  console.error("[HTML Recorder Error]", err?.message || err);
  process.exit(1);
});
