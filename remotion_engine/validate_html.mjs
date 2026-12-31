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
        try { resolve(JSON.parse(data)); } catch (err) { reject(err); }
      });
    }).on("error", reject);
  });
}

function createCdpClient(wsUrl, onEvent) {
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
        close() { try { ws.close(); } catch {} },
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
        } else if (msg.method && onEvent) {
          onEvent(msg.method, msg.params || {});
        }
      } catch {}
    });
    ws.on("error", reject);
    ws.on("close", () => {
      for (const { rej } of pending.values()) rej(new Error("CDP connection closed"));
      pending.clear();
    });
  });
}

async function waitForDevToolsPort(proc, timeoutMs = 20000) {
  return new Promise((resolve, reject) => {
    let stderrBuf = "";
    const timer = setTimeout(() => {
      reject(new Error(`Timeout menunggu DevTools port. stderr: ${stderrBuf.slice(-300)}`));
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
      reject(new Error(`Browser berhenti lebih awal (code=${code}). ${stderrBuf.slice(-300)}`));
    });
  });
}

function buildGlFlags(renderMode) {
  if (renderMode === "2d") return ["--disable-gpu"];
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

function failOut(errorMsg) {
  console.log(JSON.stringify({ ok: false, error: String(errorMsg || "Validasi gagal").slice(0, 600) }));
  process.exit(1);
}

async function main() {
  const cli = parseArgs(process.argv.slice(2));
  const htmlPath = path.resolve(String(cli.html || ""));
  const renderMode = String(cli["render-mode"] || "3d").toLowerCase() === "2d" ? "2d" : "3d";
  const duration = Math.max(1.5, Number(cli.duration || 14));
  if (!htmlPath || !fs.existsSync(htmlPath)) return failOut(`File HTML tidak ditemukan: ${htmlPath}`);

  const browser = await resolveBrowserExecutable();
  const userDataDir = fs.mkdtempSync(path.join(os.tmpdir(), "val-html-"));
  const headlessFlag = browser.isShell ? "--headless" : "--headless=new";
  const proc = spawn(browser.path, [
    headlessFlag,
    "--remote-debugging-port=0",
    `--user-data-dir=${userDataDir}`,
    "--no-sandbox",
    "--disable-setuid-sandbox",
    "--disable-dev-shm-usage",
    "--disable-gpu-sandbox",
    ...buildGlFlags(renderMode),
    "--hide-scrollbars",
    "--mute-audio",
    "--no-first-run",
    "--no-default-browser-check",
    "--window-size=540,960",
    "--force-device-scale-factor=1",
    "--allow-file-access-from-files",
    "about:blank",
  ], { stdio: ["ignore", "pipe", "pipe"] });

  let cdp = null;
  const errors = [];
  try {
    const port = await waitForDevToolsPort(proc, 20000);
    let targets = [];
    for (let i = 0; i < 20; i++) {
      try {
        targets = await fetchJson(`http://127.0.0.1:${port}/json`);
        if (targets.some((t) => t.type === "page" && t.webSocketDebuggerUrl)) break;
      } catch {}
      await new Promise((r) => setTimeout(r, 120));
    }
    const pageTarget = targets.find((t) => t.type === "page" && t.webSocketDebuggerUrl);
    if (!pageTarget) return failOut("Tab CDP page tidak ditemukan.");

    cdp = await createCdpClient(pageTarget.webSocketDebuggerUrl, (method, params) => {
      if (method === "Runtime.exceptionThrown") {
        const d = params.exceptionDetails || {};
        const txt = d.exception?.description || d.text || "Runtime exception";
        errors.push(`JS Exception (line ${d.lineNumber ?? "?"}): ${txt}`);
      } else if (method === "Runtime.consoleAPICalled" && params.type === "error") {
        const msg = (params.args || []).map((a) => a.value ?? a.description ?? "").join(" ");
        if (msg) errors.push(`Console error: ${msg}`);
      }
    });

    await cdp.send("Page.enable");
    await cdp.send("Runtime.enable");
    await cdp.send("Log.enable");
    await cdp.send("Emulation.setDeviceMetricsOverride", { width: 540, height: 960, deviceScaleFactor: 1, mobile: false });
    await cdp.send("Page.navigate", { url: `${pathToFileURL(htmlPath).href}?record=1&fast=1&pr=0.6` });

    const t0 = Date.now();
    let ready = false;
    while (Date.now() - t0 < 12000) {
      if (errors.length) break;
      const res = await cdp.send("Runtime.evaluate", {
        expression: "Boolean(window.__animReady)",
        returnByValue: true,
      });
      if (res?.result?.value === true) {
        ready = true;
        break;
      }
      await new Promise((r) => setTimeout(r, 120));
    }
    if (errors.length) return failOut(errors[0]);
    if (!ready) return failOut("Timeout menunggu window.__animReady (kode JS tidak selesai inisialisasi atau syntax error).");

    const sbRes = await cdp.send("Runtime.evaluate", {
      expression: `(() => {
        const sb = (typeof DATA !== 'undefined' && DATA && Array.isArray(DATA.storyboard)) ? DATA.storyboard : [];
        return sb.slice(0, 12).map((s) => ({
          start: Number(s && s.start_sec),
          end: Number(s && s.end_sec),
        }));
      })()`,
      returnByValue: true,
    });
    const sbList = Array.isArray(sbRes?.result?.value) ? sbRes.result.value : [];
    const fallbackTs = [
      Math.max(0.25, duration * 0.08),
      duration * 0.24,
      duration * 0.42,
      duration * 0.60,
      duration * 0.78,
      Math.min(duration - 0.1, duration * 0.92),
    ];
    let sampleTs = [];
    if (sbList.length >= 2) {
      for (const s of sbList) {
        if (Number.isFinite(s.start) && Number.isFinite(s.end) && s.end > s.start) {
          const midT = (s.start + s.end) * 0.5;
          sampleTs.push(Math.max(0.05, Math.min(duration - 0.05, midT)));
        }
      }
    }
    if (sampleTs.length < 2) sampleTs = fallbackTs;

    const camSamples = [];
    const gridSamples = [];
    for (let i = 0; i < sampleTs.length; i++) {
      const ts = sampleTs[i];
      const evalRes = await cdp.send("Runtime.evaluate", {
        expression: `(() => {
          window.seek(${ts.toFixed(3)});
          const out = { mode: ${JSON.stringify(renderMode)} };
          const topicStr = String((typeof DATA !== 'undefined' && DATA && (DATA.topic + ' ' + DATA.title)) || '');
          out.expectedShots = (typeof DATA !== 'undefined' && DATA && Array.isArray(DATA.storyboard)) ? DATA.storyboard.length : 0;
          out.isSpace = /\\b(antariksa|luar angkasa|lubang hitam|black hole|galaksi|tata surya|kosmos|astronot|meteor|planet)\\b/i.test(topicStr);
          if (out.mode === '3d' && window.__H && window.__H.camera && window.__H.scene) {
            const H3 = window.__H;
            const THREE3 = H3.THREE;
            H3.camera.updateMatrixWorld(true);
            const p = H3.camera.position;
            const d = H3.camera.getWorldDirection(new THREE3.Vector3());
            out.children = H3.scene.children.length;
            const actKeys = H3._acts ? Object.keys(H3._acts) : [];
            out.actCount = actKeys.length;
            out.activeAct = H3._activeAct != null ? String(H3._activeAct) : '';
            let meshCount = 0;
            if (H3.world && typeof H3.world.traverse === 'function') {
              H3.world.traverse((obj) => { if (obj && obj.isMesh) meshCount++; });
            }
            out.worldChildren = H3.world ? H3.world.children.length : 0;
            out.worldMeshes = meshCount;
            out.cam = [p.x, p.y, p.z, d.x, d.y, d.z];
            out.camPos = [p.x, p.y, p.z];
            if (out.actCount > 0 && H3._acts && H3._acts[out.activeAct]) {
              const actObj = H3._acts[out.activeAct];
              actObj.updateWorldMatrix(true, true);
              let visMeshes = 0;
              let inView = false;
              const vTmp = new THREE3.Vector3();
              const checkPt = (pt) => {
                vTmp.copy(pt).project(H3.camera);
                if (Number.isFinite(vTmp.x) && Number.isFinite(vTmp.y) && Number.isFinite(vTmp.z) &&
                    vTmp.z >= -1 && vTmp.z <= 1 && Math.abs(vTmp.x) <= 1.15 && Math.abs(vTmp.y) <= 1.15) {
                  inView = true;
                }
              };
              const isActuallyVisible = (obj) => {
                let cur = obj;
                while (cur) { if (cur.visible === false) return false; cur = cur.parent; }
                return true;
              };
              const actBox = new THREE3.Box3();
              actObj.traverse((obj) => {
                if (obj && obj.isMesh && isActuallyVisible(obj)) {
                  visMeshes++;
                  const wp = new THREE3.Vector3();
                  obj.getWorldPosition(wp);
                  checkPt(wp);
                  try { actBox.expandByObject(obj); } catch (_e) {}
                }
              });
              if (!inView && !actBox.isEmpty()) {
                const bc = new THREE3.Vector3();
                actBox.getCenter(bc);
                checkPt(bc);
                if (!inView) {
                  const mn = actBox.min, mx = actBox.max;
                  [
                    [mn.x, mn.y, mn.z], [mx.x, mn.y, mn.z], [mn.x, mx.y, mn.z], [mx.x, mx.y, mn.z],
                    [mn.x, mn.y, mx.z], [mx.x, mn.y, mx.z], [mn.x, mx.y, mx.z], [mx.x, mx.y, mx.z],
                  ].forEach((c) => checkPt(new THREE3.Vector3(c[0], c[1], c[2])));
                }
              }
              out.activeVisibleMeshes = visMeshes;
              out.activeInView = inView;
            }
            const bg = H3.scene.background;
            if (bg && typeof bg.r === 'number') {
              out.bgLum = 0.2126 * bg.r + 0.7152 * bg.g + 0.0722 * bg.b;
            }
            try {
              H3.renderer.render(H3.scene, H3.camera);
              const sCv = document.createElement('canvas');
              sCv.width = 10; sCv.height = 10;
              const sCtx = sCv.getContext('2d');
              sCtx.drawImage(H3.renderer.domElement, 0, 0, 10, 10);
              const img = sCtx.getImageData(0, 0, 10, 10).data;
              let dark = 0;
              const buckets = new Set();
              const bucketSum = new Map();
              const pixels = [];
              const lumas = [];
              const pts = [];
              for (let k = 0; k < img.length; k += 4) {
                const r = img[k], g = img[k + 1], b = img[k + 2];
                if (r + g + b < 95) dark++;
                const bk = Math.floor(r / 32) + ',' + Math.floor(g / 32) + ',' + Math.floor(b / 32);
                buckets.add(bk);
                const cur = bucketSum.get(bk) || { n: 0, r: 0, g: 0, b: 0 };
                cur.n++; cur.r += r; cur.g += g; cur.b += b;
                bucketSum.set(bk, cur);
                pixels.push([r, g, b]);
                lumas.push(0.2126 * r + 0.7152 * g + 0.0722 * b);
                pts.push(r + ',' + g + ',' + b);
              }
              let topBk = null;
              for (const val of bucketSum.values()) {
                if (!topBk || val.n > topBk.n) topBk = val;
              }
              let domCount = 0;
              if (topBk) {
                const mr = topBk.r / topBk.n, mg = topBk.g / topBk.n, mb = topBk.b / topBk.n;
                for (let pi = 0; pi < pixels.length; pi++) {
                  const px = pixels[pi];
                  if (Math.abs(px[0] - mr) + Math.abs(px[1] - mg) + Math.abs(px[2] - mb) <= 28) domCount++;
                }
              }
              const meanL = lumas.reduce((a, b) => a + b, 0) / Math.max(1, lumas.length);
              const varL = lumas.reduce((a, b) => a + (b - meanL) * (b - meanL), 0) / Math.max(1, lumas.length);
              out.dominantRatio = domCount / Math.max(1, pixels.length);
              out.lumaStd = Math.sqrt(varL);
              out.darkRatio = dark / 100;
              out.buckets = buckets.size;
              out.grid = pts;
            } catch (_e) {
              out.darkRatio = 0;
              out.buckets = 5;
              out.dominantRatio = 0;
              out.lumaStd = 20;
            }
          } else {
            const cv = document.getElementById('cv');
            if (cv) {
              const cctx = cv.getContext('2d');
              const pts = [];
              const pixels = [];
              const lumas = [];
              const bucketSum = new Map();
              let dark = 0;
              const buckets = new Set();
              for (let gy = 0; gy < 18; gy++) {
                for (let gx = 0; gx < 14; gx++) {
                  const px = Math.floor(cv.width * (0.10 + (gx / 13) * 0.80));
                  const py = Math.floor(cv.height * (0.18 + (gy / 17) * 0.60));
                  const d = cctx.getImageData(px, py, 1, 1).data;
                  const r = d[0], g = d[1], b = d[2];
                  if (r + g + b < 95) dark++;
                  const bk = Math.floor(r / 32) + ',' + Math.floor(g / 32) + ',' + Math.floor(b / 32);
                  buckets.add(bk);
                  const cur = bucketSum.get(bk) || { n: 0, r: 0, g: 0, b: 0 };
                  cur.n++; cur.r += r; cur.g += g; cur.b += b;
                  bucketSum.set(bk, cur);
                  pixels.push([r, g, b]);
                  lumas.push(0.2126 * r + 0.7152 * g + 0.0722 * b);
                  pts.push(r + ',' + g + ',' + b);
                }
              }
              let topBk = null;
              for (const val of bucketSum.values()) {
                if (!topBk || val.n > topBk.n) topBk = val;
              }
              let domCount = 0;
              if (topBk) {
                const mr = topBk.r / topBk.n, mg = topBk.g / topBk.n, mb = topBk.b / topBk.n;
                for (let pi = 0; pi < pixels.length; pi++) {
                  const p0 = pixels[pi];
                  if (Math.abs(p0[0] - mr) + Math.abs(p0[1] - mg) + Math.abs(p0[2] - mb) <= 28) domCount++;
                }
              }
              const meanL = lumas.reduce((a, b) => a + b, 0) / Math.max(1, lumas.length);
              const varL = lumas.reduce((a, b) => a + (b - meanL) * (b - meanL), 0) / Math.max(1, lumas.length);
              out.dominantRatio = domCount / Math.max(1, pixels.length);
              out.lumaStd = Math.sqrt(varL);
              out.grid = pts;
              out.darkRatio = dark / Math.max(1, pixels.length);
              out.buckets = buckets.size;
            }
          }
          return out;
        })()`,
        returnByValue: true,
      });
      if (errors.length) return failOut(errors[0]);
      if (evalRes?.exceptionDetails) {
        return failOut(evalRes.exceptionDetails.exception?.description || evalRes.exceptionDetails.text);
      }
      const val = evalRes?.result?.value || {};
      camSamples.push(val);
      gridSamples.push(val.grid || []);
    }

    function gridSimilarity(a, b) {
      if (!a || !b || !a.length || a.length !== b.length) return 0;
      let match = 0;
      for (let k = 0; k < a.length; k++) {
        const pa = String(a[k]).split(",").map(Number);
        const pb = String(b[k]).split(",").map(Number);
        if (Math.abs(pa[0] - pb[0]) + Math.abs(pa[1] - pb[1]) + Math.abs(pa[2] - pb[2]) <= 36) match++;
      }
      return match / a.length;
    }

    let identicalPairs = 0;
    const simThreshold = renderMode === "2d" ? 0.94 : 0.96;
    for (let i = 0; i < gridSamples.length; i++) {
      for (let j = i + 1; j < gridSamples.length; j++) {
        if (gridSimilarity(gridSamples[i], gridSamples[j]) >= simThreshold) identicalPairs++;
      }
    }
    const maxIdentical = Math.max(3, Math.floor(sampleTs.length * 0.45));

    if (renderMode === "3d") {
      const first = camSamples[0] || {};
      const mid = camSamples[1] || first;
      if ((first.children || 0) < 4) {
        return failOut("Scene 3D kosong: H.scene.children.length < 4.");
      }
      if (!Array.isArray(first.cam) || first.cam.some((v) => !Number.isFinite(v))) {
        return failOut("Kamera 3D bernilai NaN/tidak valid!");
      }
      if ((first.expectedShots || 0) >= 6 && (first.actCount || 0) > 0 && (first.actCount || 0) < 6) {
        return failOut(`Babak 3D terlalu sedikit (hanya ${first.actCount} act, wajib >= 6 sesuai storyboard)!`);
      }
      if (identicalPairs >= maxIdentical) {
        return failOut(`Terlalu banyak adegan 3D yang berulang/sama antar segmen (${identicalPairs} pasangan mirip). Wajib buat adegan visual unik berbeda untuk setiap shot storyboard!`);
      }
      const meshTotal = first.worldMeshes || 0;
      if (meshTotal < 12) {
        return failOut(`Dunia 3D terlalu sederhana/abstrak (hanya ${meshTotal} mesh, wajib >= 12 mesh). Gunakan H.env(...) serta objek/karakter nyata multi-bagian seperti H.person, H.flag, H.island, H.mountain, H.fruit, H.building, H.car!`);
      }
      if (!first.isSpace) {
        const bgLum = typeof first.bgLum === "number" ? first.bgLum : 1;
        const darkR = Math.max(first.darkRatio || 0, mid.darkRatio || 0);
        if (bgLum < 0.35 || darkR > 0.48) {
          return failOut(`Latar 3D terlalu gelap/hitam (bgLum=${bgLum.toFixed(2)}, darkRatio=${darkR.toFixed(2)})! Wajib gunakan langit cerah (#aee2ff / #7dd3fc) dan H.env(...) berwarna cerah.`);
        }
      }
      const maxBuckets = Math.max(...camSamples.map((s) => s.buckets || 0));
      if (maxBuckets < 4) {
        return failOut(`Visual 3D terlalu monoton (${maxBuckets} kelompok warna, wajib >= 4). Tambahkan variasi warna objek nyata & lingkungan diorama!`);
      }
      for (let i = 0; i < camSamples.length; i++) {
        const s = camSamples[i] || {};
        if (!Array.isArray(s.camPos) || s.camPos.some((v) => !Number.isFinite(v) || Math.abs(v) > 95)) {
          return failOut(`Kamera 3D pada shot ke-${i + 1} keluar batas/NaN (camPos=${JSON.stringify(s.camPos)})! Pastikan kamera tetap berada di dalam panggung.`);
        }
        const tooFlatWhite = (typeof s.dominantRatio === "number" && s.dominantRatio > 0.88) && (typeof s.lumaStd === "number" && s.lumaStd < 10);
        if ((typeof s.buckets === "number" && s.buckets < 3) || tooFlatWhite) {
          return failOut(`Shot ke-${i + 1} kosong / latar putih polos (buckets=${s.buckets}, dominant=${((s.dominantRatio || 0) * 100).toFixed(0)}%, lumaStd=${(s.lumaStd || 0).toFixed(1)})! Pastikan kamera selalu mengarah ke objek nyata di panggung, bukan langit/dinding kosong.`);
        }
        if ((s.actCount || 0) > 0 && ((s.activeVisibleMeshes || 0) === 0 || s.activeInView === false)) {
          return failOut(`Shot ke-${i + 1} (act=${s.activeAct}): objek hero babak aktif tidak terlihat/di luar kamera (visibleMeshes=${s.activeVisibleMeshes || 0}, inView=${s.activeInView})!`);
        }
      }
      let maxCamDelta = 0;
      for (let i = 0; i < camSamples.length; i++) {
        for (let j = i + 1; j < camSamples.length; j++) {
          const a = camSamples[i].cam || [0, 0, 0, 0, 0, 0];
          const b = camSamples[j].cam || [0, 0, 0, 0, 0, 0];
          const posDist = Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
          const dirDist = Math.hypot(a[3] - b[3], a[4] - b[4], a[5] - b[5]) * 10;
          maxCamDelta = Math.max(maxCamDelta, posDist, dirDist);
        }
      }
      if (maxCamDelta <= 1.0) {
        return failOut(`Kamera 3D tidak bergerak/zoom antar adegan (maxCamDelta=${maxCamDelta.toFixed(2)} <= 1.0).`);
      }
    } else {
      const s1 = camSamples[1] || {};
      const s2 = camSamples[2] || s1;
      const g1 = gridSamples[1] || [];
      const g2 = gridSamples[2] || [];
      if (!s1.isSpace && Math.max(s1.darkRatio || 0, s2.darkRatio || 0) > 0.48) {
        return failOut("Latar Canvas 2D terlalu gelap/hitam! Gunakan latar cerah seperti H2.skyGround(...).");
      }
      const maxBuckets = Math.max(...camSamples.map((s) => s.buckets || 0));
      const maxLumaStd = Math.max(...camSamples.map((s) => s.lumaStd || 0));
      if (maxBuckets < 2 || (maxBuckets < 3 && maxLumaStd < 12)) {
        return failOut(`Ilustrasi Canvas 2D terlalu kosong/monoton (${maxBuckets} warna di area tengah, wajib >= 3). Gambar objek nyata penuh warna (H2.skyGround, H2.person2D, H2.flagID, H2.archipelago2D, H2.mountain2D, H2.fruit2D) — bukan kotak teks polos!`);
      }
      for (let i = 0; i < camSamples.length; i++) {
        const s = camSamples[i] || {};
        const tooFlat2d = (typeof s.dominantRatio === "number" && s.dominantRatio > 0.94) && (typeof s.lumaStd === "number" && s.lumaStd < 6);
        const tooFewColors = (typeof s.buckets === "number" && (s.buckets < 2 || (s.buckets < 3 && (s.lumaStd || 0) < 10)));
        if (tooFewColors || tooFlat2d) {
          return failOut(`Frame 2D ke-${i + 1} kosong/latar polos (buckets=${s.buckets}, dominant=${((s.dominantRatio || 0) * 100).toFixed(0)}%, lumaStd=${(s.lumaStd || 0).toFixed(1)})! Wajib gambar objek nyata & ilustrasi SVG/H2 di setiap shot.`);
        }
      }
      if (g1.length && g2.length && g1.join("|") === g2.join("|")) {
        return failOut("Canvas 2D tampak statis (tidak berubah antara t=24% dan t=42%).");
      }
      if (identicalPairs >= maxIdentical) {
        return failOut(`Terlalu banyak adegan 2D yang berulang/sama antar segmen (${identicalPairs} pasangan mirip). Wajib buat adegan visual unik berbeda untuk setiap shot storyboard sesuai narasi!`);
      }
    }

    const metaRes = await cdp.send("Runtime.evaluate", {
      expression: `JSON.stringify({ thumbMeta: window.THUMB_META || null, sceneMeta: Array.isArray(window.SCENE_META) ? window.SCENE_META : null })`,
      returnByValue: true,
    });
    let parsedMeta = { thumbMeta: null, sceneMeta: null };
    try { parsedMeta = JSON.parse(metaRes?.result?.value || "{}"); } catch {}
    console.log(JSON.stringify({ ok: true, thumbMeta: parsedMeta.thumbMeta || null, sceneMeta: parsedMeta.sceneMeta || null }));
    process.exit(0);
  } catch (err) {
    return failOut(err?.message || String(err));
  } finally {
    if (cdp) cdp.close();
    try { proc.kill("SIGKILL"); } catch {}
    try { fs.rmSync(userDataDir, { recursive: true, force: true }); } catch {}
  }
}

main().catch((err) => failOut(err?.message || String(err)));
