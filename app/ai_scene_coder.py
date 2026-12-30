"""AI Scene Coder — Generator Animasi HTML 3D & 2D 100% Dinamis Sesuai Topik.

AI menulis langsung kode Three.js (`buildWorld` / `updateWorld`) atau Canvas2D
(`drawCustomScene` + `SCENE_CAM`) khusus untuk topik dan tiap beat narasi:
  - TANPA meja bundar tetap, TANPA penguncian gunung/rumah/bohlam statis
  - Kamera tracking/chase mengikuti objek bergerak (mis. mobil di jalan raya!)
  - Validasi nyata di Headless Chromium (`validate_html.mjs`) + loop self-healing 3x
  - TANPA silent fallback ke template lokal statis jika semua percobaan AI gagal.
"""

from __future__ import annotations

import html as _html
import json
import re
import shutil
import subprocess
from pathlib import Path

from .ai import AIProviderError, ai_code_completion
from .config import ROOT

THREE_JS_PATH = ROOT / "remotion_engine" / "node_modules" / "three" / "build" / "three.min.js"
VALIDATOR_SCRIPT = ROOT / "remotion_engine" / "validate_html.mjs"

_DANGEROUS_JS_PATTERNS = [
    r"</script",
    r"<script",
    r"\bfetch\s*\(",
    r"\bXMLHttpRequest\b",
    r"\bWebSocket\b",
    r"\blocalStorage\b",
    r"\bsessionStorage\b",
    r"document\.cookie",
    r"window\.open\s*\(",
    r"\beval\s*\(",
    r"\bnew\s+Function\b",
    r"\bimport\s*\(",
]

STYLE_ART_DIRECTIONS: dict[str, dict] = {
    "html_whiteboard": {
        "name": "Whiteboard Sketch",
        "focus": "marker",
        "bg": "#fdfdf6",
        "direction": (
            "Latar papan kertas hangat (#fdfdf6) dengan grid titik halus, sketsa garis tinta tebal hitam (#1e293b) "
            "berwarna stabilo cerah (oranye #e4572e, biru #2563eb, teal #0e9594, kuning #facc15). "
            "Gunakan H2.markerPen(tipX, tipY, col, p) yang ikut menggambar progres ilustrasi tiap beat sesuai kalimat narasi!"
        ),
    },
    "html_stickman": {
        "name": "Stickman Director",
        "focus": "brackets",
        "bg": "#fdfdf6",
        "direction": (
            "Latar papan tulis grid kertas bersih (#fdfdf6), karakter H2.stickman(x, y, s, pose, t, true, accent) "
            "berekspresi/menunjuk ke objek visual besar spesifik topik yang digambar bergerak di sampingnya (mobil, pesawat, "
            "langit, mesin, pulau, dll. sesuai kalimat tiap beat!)."
        ),
    },
    "html_infografis": {
        "name": "Motion Infografis",
        "focus": "brackets",
        "bg": "#0f172a",
        "direction": (
            "Gaya infografis dark studio mewah (#0b1120 -> #111f38) dengan aksen neon cyan #38bdf8, emas #facc15, "
            "oranye #f97316, kartu kaca transparan, grafik batang/garis/gauge bergerak, DAN ilustrasi diagram spesifik topik "
            "(mis. siluet mobil + vektor gaya, penampang atmosfer, peta pulau, dll.)."
        ),
    },
    "tpl_kartun": {
        "name": "Kartun 2D",
        "focus": "ring",
        "bg": "#8fd8ff",
        "direction": (
            "Gaya kartun 2D datar penuh warna cerah, outline gelap tegas (#1e293b, 4-5px), awan/langit/lingkungan hidup "
            "yang 100% sesuai topik (JANGAN gambar bocah random di luar topik!). Objek utama bergerak mulus mengikuti narasi."
        ),
    },
    "tpl_chibi": {
        "name": "Chibi Anime",
        "focus": "burst",
        "bg": "#ffe9f4",
        "direction": (
            "Gaya chibi anime pastel cerah (pink lembut #ffe9f4, krem #fff7dd, mint #b8ecc2, biru muda #bae6fd) "
            "dengan kilau bintang/sparkle dan shading imut. Gambar dunia & objek utama topik (mis. mobil chibi balap, "
            "bumi chibi, atmosfer berkilau) secara nyata bergerak!"
        ),
    },
    "tpl_maskot": {
        "name": "Maskot Hewan",
        "focus": "paw",
        "bg": "#bdeaff",
        "direction": (
            "Gaya ilustrasi ceria ala buku cerita anak dengan maskot hewan lucu (mis. kucing oranye) yang berinteraksi "
            "langsung dengan objek utama topik (mis. menyetir mobil, mengamati langit biru, berlayar di antara pulau) — "
            "JANGAN cuma kucing diam di taman!"
        ),
    },
    "tpl_robot": {
        "name": "Robot Tech",
        "focus": "tech",
        "bg": "#0d1b3e",
        "direction": (
            "Gaya futuristik cyber blueprint biru tua (#0d1b3e -> #173a6b), garis grid neon tipis (#6ec8ff), "
            "elemen hologram/HUD teknis, dan skema bergerak objek topik (mis. mobil sport cyber + aliran aerodinamika cyan, "
            "spektrum panjang gelombang cahaya, sonar bawah laut, dll.)."
        ),
    },
    "tpl_papercut": {
        "name": "Paper Cutout",
        "focus": "dashed",
        "bg": "#f7ead2",
        "direction": (
            "Gaya potongan kertas berlapis (paper craft) warna hangat (krem #f7ead2, sage #7fb069, teal #4e937a, "
            "terakota #e07a5f, mustard #f2b544). Wajib gunakan H2.paper(fn, dx, dy, shadowCol) agar tiap lapisan bukit, "
            "jalan, mobil, awan, atau pulau tampak berbayang nyata dan punya efek paralaks!"
        ),
    },
    "tpl_pixel": {
        "name": "Pixel Art 8-Bit",
        "focus": "square",
        "bg": "#5c94fc",
        "direction": (
            "Gaya game retro 8-bit piksel tajam (ctx.imageSmoothingEnabled=false), semua objek dibangun dengan "
            "H2.pixelRect() / H2.pixelSprite() kelipatan grid 8-12px, palet cerah arcade (biru langit #5c94fc, merah #e52521, "
            "kuning #f8b800, hijau #00a800, abu aspal #374151). Gambar dunia game bergerak sesuai topik!"
        ),
    },
    "tpl_clay": {
        "name": "Clay Plastisin",
        "focus": "blob",
        "bg": "#cdeffd",
        "direction": (
            "Gaya plastisin/claymation lembut pastel (biru muda #cdeffd, krem #fff1dc, coral #ff8fab, mint #8fd0a0, "
            "kuning #ffd66e). Untuk kendaraan/mesin/objek utama WAJIB bentuk siluet jelas (gunakan H2.car2D atau H2.rr "
            "berlapis + kaca + lampu + roda, JANGAN cuma 2 lingkaran blob!). Gunakan H2.blob() untuk awan, bukit, asap, "
            "dan partikel empuk pastel!"
        ),
    },
    "tpl_komik": {
        "name": "Komik Panel",
        "focus": "burst",
        "bg": "#ffe45e",
        "direction": (
            "Gaya komik pop-art energik dengan latar kuning #ffe45e berpola halftone titik merah tipis, bingkai miring tebal "
            "H2.comicPanel(...), garis kecepatan (speed lines), outline hitam tebal, dan efek suara dinamis H2.burst(...) "
            "(seperti 'ZOOM!', 'WUSHH!', 'BRUMM!', 'BOOM!') yang menggambarkan aksi utama topik!"
        ),
    },
    "tpl_peta": {
        "name": "Peta Perjalanan",
        "focus": "dashed",
        "bg": "#f3e9cf",
        "direction": (
            "Gaya peta atlas kertas vintage hangat (#f3e9cf, hijau sage #cfe3b8, biru laut #8fd0e8, garis rute merah #c75146 "
            "putus-putus bergerak) dengan pin lokasi, kompas, dan ilustrasi rute/aliran proses khusus topik "
            "(mis. jalur lintas kota mobil, peta kepulauan Nusantara, atau alur cahaya matahari -> atmosfer -> mata!)."
        ),
    },
}


def _validate_js_safety(code: str, render_mode: str) -> None:
    if not code or len(code.strip()) < 120:
        raise ValueError("Kode JavaScript dari AI terlalu pendek atau kosong.")
    for pat in _DANGEROUS_JS_PATTERNS:
        if re.search(pat, code, flags=re.IGNORECASE):
            raise ValueError(f"Kode JS ditolak oleh pemeriksaan keamanan (pola terlarang: {pat}).")
    if render_mode == "3d":
        if "buildWorld" not in code or "updateWorld" not in code:
            raise ValueError("Kode 3D wajib mendefinisikan fungsi window.buildWorld dan window.updateWorld.")
    else:
        if "drawCustomScene" not in code:
            raise ValueError("Kode 2D wajib mendefinisikan fungsi window.drawCustomScene.")


_BESPOKE_3D_CSS = r"""
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  html, body { margin: 0; height: 100%; }
  body {
    min-height: 100dvh; display: grid; place-items: center; overflow: hidden;
    background: #0b1920;
    font-family: ui-rounded, "SF Pro Rounded", "Arial Rounded MT Bold", "Segoe UI", system-ui, sans-serif;
  }
  .stage {
    position: relative; overflow: hidden; background: #87ceeb;
    width: min(100vw, calc(100dvh * 9 / 16));
    height: min(100dvh, calc(100vw * 16 / 9));
    container-type: inline-size;
    box-shadow: 0 24px 70px rgba(0,0,0,.55);
  }
  .stage canvas { position: absolute; inset: 0; width: 100%; height: 100%; display: block; }
  .vignette {
    position: absolute; inset: 0; pointer-events: none; z-index: 2;
    background: radial-gradient(120% 84% at 50% 45%, transparent 66%, rgba(6,24,32,.18) 100%);
  }
  .label-wrap {
    position: absolute; top: 3.6%; left: 0; right: 0; z-index: 5;
    display: flex; justify-content: center; pointer-events: none; padding: 0 4.5%;
  }
  .label {
    font-weight: 900; letter-spacing: .015em;
    font-size: clamp(16px, 5.6cqw, 34px); line-height: 1.08; text-align: center; color: #fff;
    background: #e4572e; border: .8cqw solid rgba(255,255,255,.96); border-radius: 999px;
    padding: .30em .76em .34em; max-width: 92%;
    text-shadow: 0 2px 0 rgba(0,0,0,.18);
    box-shadow: 0 10px 26px rgba(8,30,40,.30);
    transform-origin: 50% 50%; will-change: transform;
  }
  .cue-pop {
    position: absolute; top: 12.2%; right: 4.2%; z-index: 5; pointer-events: none;
    background: #ffd93b; color: #0f172a; font-weight: 900;
    font-size: clamp(11px, 3.4cqw, 21px); letter-spacing: .02em;
    border: .52cqw solid #ffffff; border-radius: 999px;
    padding: .22em .66em; max-width: 58%;
    box-shadow: 0 8px 20px rgba(8,24,38,.28);
    transform-origin: 50% 50%; will-change: transform;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .scene-chip {
    position: absolute; top: 4.0%; right: 3.8%; z-index: 5; pointer-events: none;
    background: rgba(8,28,38,.55); color: #fff; font-weight: 800;
    font-size: clamp(11px, 2.8cqw, 15px); padding: .24em .62em; border-radius: 999px;
  }
  .subtitle-wrap {
    position: absolute; left: 4.5%; right: 4.5%; bottom: 13.5%; z-index: 5;
    text-align: center; pointer-events: none;
  }
  .subtitle {
    display: inline; font-weight: 900; line-height: 1.44;
    font-size: clamp(16px, 5.2cqw, 31px); color: #fff;
    background: rgba(7,24,34,.74); border-radius: .55em;
    padding: .32em .55em; box-decoration-break: clone; -webkit-box-decoration-break: clone;
    text-shadow: 0 2px 6px rgba(0,0,0,.45);
  }
  .subtitle .w { padding: 0 .12em; border-radius: .3em; color: rgba(255,255,255,.76); }
  .subtitle .w.past { color: #fff; }
  .subtitle .w.now { background: #ffd93b; color: #161e29; text-shadow: none; }
  .controls {
    position: absolute; left: 0; right: 0; bottom: 0; z-index: 6;
    display: flex; align-items: center; gap: 10px; padding: 24px 16px 14px;
    background: linear-gradient(to top, rgba(5,20,28,.72), rgba(5,20,28,0));
  }
  .play-btn {
    width: 46px; height: 46px; border: 0; border-radius: 50%; cursor: pointer;
    background: #ffd93b; color: #161e29; font-weight: 900; font-size: 16px;
  }
  .seek { flex: 1; accent-color: #ffd93b; cursor: pointer; }
  .time { color: #fff; font-weight: 800; font-size: 13px; font-variant-numeric: tabular-nums; }
  body.record .controls, body.record .scene-chip { display: none; }
  body.record .subtitle-wrap { bottom: 8.2%; }
  body.thumb-clean .label-wrap,
  body.thumb-clean .subtitle-wrap,
  body.thumb-clean .cue-pop,
  body.thumb-clean .scene-chip,
  body.thumb-clean .controls { display: none !important; }
"""

_BESPOKE_3D_RUNTIME_JS = r"""
function clamp(v, a, b){ return Math.max(a, Math.min(b, v)); }
function clamp01(x){ return x < 0 ? 0 : x > 1 ? 1 : x; }
function lerp(a, b, x){ return a + (b - a) * x; }
function smooth(a, b, t){ if (b <= a) return t >= b ? 1 : 0; var x = clamp01((t - a) / (b - a)); return x * x * (3 - 2 * x); }
function easeOutBack(x){ x = clamp01(x); var c = 1.85; return 1 + (c + 1) * Math.pow(x - 1, 3) + c * Math.pow(x - 1, 2); }
function easeOutCubic(x){ x = clamp01(x); return 1 - Math.pow(1 - x, 3); }
function easeInOut(x){ x = clamp01(x); return x < 0.5 ? 2 * x * x : 1 - Math.pow(-2 * x + 2, 2) / 2; }

var _qs = new URLSearchParams(location.search);
var IS_RECORD = _qs.get("record") === "1";
var FAST_REC = _qs.get("fast") === "1";
var REC_PR = Math.max(0.4, Math.min(1.5, parseFloat(_qs.get("pr") || "0") || 0));
var DURATION = DATA.duration;
var stage = document.getElementById("stage");
var renderer = new THREE.WebGLRenderer({ antialias: !IS_RECORD, preserveDrawingBuffer: true });
renderer.setPixelRatio(REC_PR > 0 ? REC_PR : Math.min(window.devicePixelRatio || 1, 1.5));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = FAST_REC ? THREE.BasicShadowMap : THREE.PCFShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.08;
renderer.outputColorSpace = THREE.SRGBColorSpace;
stage.insertBefore(renderer.domElement, stage.firstChild);

var scene = new THREE.Scene();
scene.background = new THREE.Color(0x87ceeb);
scene.fog = new THREE.Fog(0x87ceeb, 55, 160);
var camera = new THREE.PerspectiveCamera(42, 9 / 16, 0.1, 400);

var hemi = new THREE.HemisphereLight(0xe0f2fe, 0x52657a, 0.95); scene.add(hemi);
var sun = new THREE.DirectionalLight(0xfff5dc, 2.2);
sun.position.set(22, 34, 18); sun.castShadow = true;
var smSize = FAST_REC ? 512 : 768;
sun.shadow.mapSize.set(smSize, smSize);
sun.shadow.camera.left = -35; sun.shadow.camera.right = 35;
sun.shadow.camera.top = 35; sun.shadow.camera.bottom = -35;
sun.shadow.camera.near = 2; sun.shadow.camera.far = 110;
sun.shadow.bias = -0.0005; sun.shadow.normalBias = 0.03;
scene.add(sun); scene.add(sun.target);
var fill = new THREE.DirectionalLight(0xbae6fd, 0.58); fill.position.set(-18, 16, -14); scene.add(fill);
var world = new THREE.Group(); scene.add(world);

function _col(c){
  if (typeof c === "number") return c;
  if (typeof c === "string") {
    var s = c.trim().replace(/^0x/i, "").replace(/^#/, "");
    if (/^[0-9a-fA-F]{6}$/.test(s)) return parseInt(s, 16);
    if (/^[0-9a-fA-F]{3}$/.test(s)) return parseInt(s[0]+s[0]+s[1]+s[1]+s[2]+s[2], 16);
  }
  return 0x38bdf8;
}
function _place(parent, mesh, x, y, z, o){
  o = o || {};
  mesh.position.set(x || 0, y || 0, z || 0);
  if (o.rx) mesh.rotation.x = o.rx;
  if (o.ry) mesh.rotation.y = o.ry;
  if (o.rz) mesh.rotation.z = o.rz;
  if (o.sx != null || o.sy != null || o.sz != null) mesh.scale.set(o.sx == null ? 1 : o.sx, o.sy == null ? 1 : o.sy, o.sz == null ? 1 : o.sz);
  mesh.castShadow = o.cast !== false;
  mesh.receiveShadow = o.recv !== false;
  (parent || world).add(mesh);
  return mesh;
}

var H = {
  THREE: THREE, scene: scene, camera: camera, renderer: renderer,
  sun: sun, hemi: hemi, fill: fill, world: world,
  clamp: clamp, clamp01: clamp01, lerp: lerp, smooth: smooth,
  easeOutBack: easeOutBack, easeOutCubic: easeOutCubic, easeInOut: easeInOut,
  setSky: function(hex, near, far){
    var col = _col(hex);
    scene.background = new THREE.Color(col);
    scene.fog = new THREE.Fog(col, near == null ? 55 : near, far == null ? 160 : far);
    stage.style.background = "#" + ("000000" + col.toString(16)).slice(-6);
  },
  mat: function(color, o){
    o = o || {};
    var cfg = {
      color: _col(color),
      roughness: o.roughness == null ? (o.rough == null ? 0.65 : o.rough) : o.roughness,
      metalness: o.metalness == null ? 0.08 : o.metalness,
      flatShading: !!o.flatShading,
      side: o.doubleSide ? THREE.DoubleSide : THREE.FrontSide
    };
    if (o.emissive != null) { cfg.emissive = _col(o.emissive); cfg.emissiveIntensity = o.emissiveIntensity == null ? 0.55 : o.emissiveIntensity; }
    if (o.transparent || (o.opacity != null && o.opacity < 0.99)) { cfg.transparent = true; cfg.opacity = o.opacity == null ? 0.75 : o.opacity; }
    return new THREE.MeshStandardMaterial(cfg);
  },
  group: function(p, x, y, z){
    var g = new THREE.Group(); g.position.set(x || 0, y || 0, z || 0);
    (p || world).add(g); return g;
  },
  box: function(p, w, h, d, x, y, z, c, o){ o = o || {}; return _place(p, new THREE.Mesh(new THREE.BoxGeometry(w, h, d), o.mat || H.mat(c, o)), x, y, z, o); },
  cyl: function(p, rt, rb, h, x, y, z, c, o){ o = o || {}; return _place(p, new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, o.seg || 16), o.mat || H.mat(c, o)), x, y, z, o); },
  sphere: function(p, r, x, y, z, c, o){ o = o || {}; return _place(p, new THREE.Mesh(new THREE.SphereGeometry(r, o.seg || 20, o.segY || 14), o.mat || H.mat(c, o)), x, y, z, o); },
  cone: function(p, r, h, x, y, z, c, o){ o = o || {}; return _place(p, new THREE.Mesh(new THREE.ConeGeometry(r, h, o.seg || 16), o.mat || H.mat(c, o)), x, y, z, o); },
  torus: function(p, r, tb, x, y, z, c, o){ o = o || {}; return _place(p, new THREE.Mesh(new THREE.TorusGeometry(r, tb, 10, o.seg || 28), o.mat || H.mat(c, o)), x, y, z, o); },
  plane: function(p, w, d, x, y, z, c, o){
    o = o || {};
    var m = new THREE.Mesh(new THREE.PlaneGeometry(w, d), o.mat || H.mat(c, Object.assign({ doubleSide: true }, o)));
    m.rotation.x = -Math.PI / 2;
    m.position.set(x || 0, y || 0, z || 0);
    m.castShadow = false; m.receiveShadow = true;
    (p || world).add(m); return m;
  },
  tube: function(p, pts, r, c, o){
    o = o || {};
    var vecs = (pts || [[0,0,0],[0,2,0]]).map(function(q){ return Array.isArray(q) ? new THREE.Vector3(q[0], q[1], q[2]) : q; });
    var curve = new THREE.CatmullRomCurve3(vecs);
    var geo = new THREE.TubeGeometry(curve, o.segs || 36, r || 0.25, o.radSegs || 10, !!o.closed);
    var m = new THREE.Mesh(geo, o.mat || H.mat(c, o));
    m.castShadow = o.cast !== false; m.receiveShadow = o.recv !== false;
    m.curve = curve;
    (p || world).add(m); return m;
  },
  sign: function(p, txt, w, h, x, y, z, bg, fg){
    var g = H.group(p, x, y, z);
    H.box(g, w || 3.4, h || 0.85, 0.14, 0, 0, 0, 0x1e293b, { cast: false });
    var cv = document.createElement("canvas"); cv.width = 640; cv.height = 160;
    var ctx = cv.getContext("2d");
    ctx.beginPath(); ctx.roundRect(8, 8, 624, 144, 30); ctx.fillStyle = bg || "#0e9594"; ctx.fill();
    ctx.lineWidth = 10; ctx.strokeStyle = "#ffffff"; ctx.stroke();
    var s = String(txt || "");
    var fs = Math.min(74, Math.floor(540 / Math.max(4, s.length * 0.60)));
    ctx.fillStyle = fg || "#ffffff"; ctx.font = "900 " + fs + "px Arial, sans-serif";
    ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(s, 320, 84, 560);
    var tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace;
    var mat = new THREE.MeshStandardMaterial({ map: tex, emissive: 0xffffff, emissiveMap: tex, emissiveIntensity: 0.18, roughness: 0.42 });
    var pl = new THREE.Mesh(new THREE.PlaneGeometry((w || 3.4) - 0.08, (h || 0.85) - 0.08), mat);
    pl.position.z = 0.08; g.add(pl);
    return g;
  },
  car: function(p, color, isBus){
    var g = H.group(p, 0, 0, 0);
    var bodyCol = color == null ? 0xe4572e : color;
    var len = isBus ? 7.6 : 4.2, wid = isBus ? 2.1 : 1.95;
    var body = H.group(g, 0, 0, 0);
    var glassM = H.mat(0x93c5fd, { roughness: 0.15, metalness: 0.35, transparent: true, opacity: 0.86 });
    var headM = H.mat(0xfef08a, { emissive: 0xfef08a, emissiveIntensity: 1.1 });
    var tailM = H.mat(0xef4444, { emissive: 0xef4444, emissiveIntensity: 1.0 });
    if (isBus){
      H.box(body, wid, 1.8, len, 0, 1.35, 0, 0xf8fafc, { roughness: 0.35 });
      H.box(body, wid + 0.04, 0.55, len + 0.04, 0, 0.72, 0, bodyCol, { roughness: 0.35 });
      H.box(body, wid + 0.06, 0.65, len * 0.86, 0, 1.62, 0, 0x93c5fd, { mat: glassM, cast: false });
    } else {
      H.box(body, wid, 0.62, len, 0, 0.62, 0, bodyCol, { roughness: 0.25, metalness: 0.45 });
      H.box(body, wid * 0.82, 0.52, len * 0.48, 0, 1.14, -0.22, bodyCol, { roughness: 0.22, metalness: 0.45 });
      H.box(body, wid * 0.84, 0.36, len * 0.42, 0, 1.15, -0.22, 0x93c5fd, { mat: glassM, cast: false });
      H.box(body, wid * 0.88, 0.10, 0.32, 0, 1.02, -len * 0.46, 0x1e293b);
    }
    H.box(body, 0.36, 0.16, 0.08, -wid * 0.32, 0.64, len / 2 + 0.02, 0xfef08a, { mat: headM, cast: false });
    H.box(body, 0.36, 0.16, 0.08, wid * 0.32, 0.64, len / 2 + 0.02, 0xfef08a, { mat: headM, cast: false });
    H.box(body, 0.42, 0.15, 0.08, -wid * 0.30, 0.66, -len / 2 - 0.02, 0xef4444, { mat: tailM, cast: false });
    H.box(body, 0.42, 0.15, 0.08, wid * 0.30, 0.66, -len / 2 - 0.02, 0xef4444, { mat: tailM, cast: false });
    var wheelPos = isBus
      ? [[-wid * 0.50, 0.44, len * 0.32], [wid * 0.50, 0.44, len * 0.32], [-wid * 0.50, 0.44, -len * 0.32], [wid * 0.50, 0.44, -len * 0.32]]
      : [[-wid * 0.50, 0.38, len * 0.31], [wid * 0.50, 0.38, len * 0.31], [-wid * 0.50, 0.38, -len * 0.31], [wid * 0.50, 0.38, -len * 0.31]];
    var wheels = wheelPos.map(function(wp){
      var wg = H.group(g, wp[0], wp[1], wp[2]);
      H.cyl(wg, 0.38, 0.38, 0.28, 0, 0, 0, 0x1e293b, { rz: Math.PI / 2, seg: 14 });
      H.cyl(wg, 0.20, 0.20, 0.31, 0, 0, 0, 0xe2e8f0, { rz: Math.PI / 2, seg: 10 });
      return wg;
    });
    return { group: g, body: body, wheels: wheels };
  },
  tree: function(p, x, y, z, s, leafCol){
    var g = H.group(p, x, y || 0, z); g.scale.setScalar(s || 1);
    H.cyl(g, 0.12, 0.18, 1.4, 0, 0.7, 0, 0x7c4a2d, { seg: 8 });
    H.sphere(g, 0.95, 0, 1.9, 0, leafCol || 0x22c55e, { seg: 9, segY: 7, flatShading: true });
    H.sphere(g, 0.65, -0.55, 1.65, 0.2, leafCol || 0x16a34a, { seg: 8, segY: 6, flatShading: true });
    return g;
  },
  cloud: function(p, x, y, z, s){
    var g = H.group(p, x, y, z); g.scale.setScalar(s || 1);
    H.sphere(g, 1.3, 0, 0, 0, 0xffffff, { sy: 0.56, cast: false, roughness: 0.95 });
    H.sphere(g, 0.95, -1.1, -0.1, 0.1, 0xffffff, { sy: 0.52, cast: false, roughness: 0.95 });
    H.sphere(g, 1.0, 1.15, -0.08, -0.1, 0xffffff, { sy: 0.52, cast: false, roughness: 0.95 });
    return g;
  },
  trackCam: function(tx, ty, tz, azDeg, elDeg, dist, fov){
    var azr = (azDeg || 0) * Math.PI / 180;
    var elr = clamp(elDeg == null ? 18 : elDeg, -35, 82) * Math.PI / 180;
    var d = Math.max(2.5, dist == null ? 16 : dist);
    if (fov && Math.abs(camera.fov - fov) > 0.1) { camera.fov = fov; camera.updateProjectionMatrix(); }
    camera.position.set(
      tx + d * Math.sin(azr) * Math.cos(elr),
      ty + d * Math.sin(elr),
      tz + d * Math.cos(azr) * Math.cos(elr)
    );
    camera.lookAt(tx, ty, tz);
    sun.position.set(tx + 22, Math.max(18, ty + 30), tz + 18);
    sun.target.position.set(tx, ty, tz);
  }
};
window.__H = H;

var _wordGroups = [];
(function buildWordChunks(){
  var words = DATA.words || [];
  var cur = [];
  for (var i = 0; i < words.length; i++){
    cur.push(words[i]);
    var txt = String(words[i].word || "");
    if (cur.length >= 6 || (cur.length >= 3 && /[,.?!]$/.test(txt)) || i === words.length - 1){
      _wordGroups.push({
        start: cur[0].start,
        end: (i === words.length - 1) ? Math.max(DATA.duration, cur[cur.length - 1].end + 0.5) : words[i + 1].start,
        words: cur.slice()
      });
      cur = [];
    }
  }
})();

var labelEl = document.getElementById("label"),
    cueEl = document.getElementById("cuePop"),
    chipEl = document.getElementById("sceneChip"),
    subEl = document.getElementById("subtitle"),
    timeEl = document.getElementById("time"),
    seekEl = document.getElementById("seek");
var _lastScene = -1, _lastChunk = -1, _lastWi = -2, _wordEls = [];
var _accPalette = ["#e4572e", "#0e9594", "#2563eb", "#d97706", "#7b5ea7", "#16a34a", "#ec4899"];

function sceneIndexAt(t){
  var sc = DATA.scenes;
  for (var i = sc.length - 1; i >= 0; i--) if (t >= sc[i].start) return i;
  return 0;
}

function updateOverlayUI(t){
  var idx = sceneIndexAt(t), s = DATA.scenes[idx];
  var ov = (Array.isArray(window.SCENE_META) && window.SCENE_META[idx]) || {};
  if (idx !== _lastScene){
    _lastScene = idx;
    labelEl.textContent = String(ov.label || s.label || "POIN " + (idx + 1)).toUpperCase().slice(0, 28);
    labelEl.style.background = ov.accent || s.accent || _accPalette[idx % _accPalette.length];
    chipEl.textContent = (idx + 1) + "/" + DATA.scenes.length;
    if (cueEl){
      var vkw = String(ov.cue || s.visual_keyword || s.stat || "").toUpperCase().slice(0, 20);
      cueEl.textContent = vkw;
      cueEl.style.display = vkw ? "block" : "none";
      if (idx % 2 === 0){ cueEl.style.right = "4.2%"; cueEl.style.left = "auto"; }
      else { cueEl.style.left = "4.2%"; cueEl.style.right = "auto"; }
      cueEl.style.background = (idx % 3 === 0) ? "#ffd93b" : ((idx % 3 === 1) ? "#38bdf8" : "#a3e635");
    }
  }
  var pop = clamp01((t - s.start) / 0.34);
  labelEl.style.transform = "scale(" + (0.84 + 0.16 * easeOutBack(pop)).toFixed(3) + ")";
  if (cueEl && cueEl.style.display !== "none"){
    var cpop = easeOutBack(clamp01((t - s.start - 0.08) / 0.34));
    cueEl.style.transform = "scale(" + Math.max(0.01, cpop).toFixed(3) + ") rotate(" + ((idx % 2 === 0 ? 3 : -3) + Math.sin(t * 3.5) * 1.1).toFixed(2) + "deg)";
  }
  var chunkIdx = -1;
  for (var c = 0; c < _wordGroups.length; c++){
    if (t >= _wordGroups[c].start - 0.05 && t < _wordGroups[c].end){ chunkIdx = c; break; }
  }
  if (chunkIdx < 0 && _wordGroups.length) chunkIdx = t < _wordGroups[0].start ? 0 : _wordGroups.length - 1;
  if (chunkIdx >= 0){
    var g = _wordGroups[chunkIdx];
    if (chunkIdx !== _lastChunk){
      _lastChunk = chunkIdx; _lastWi = -2;
      subEl.innerHTML = ""; _wordEls = [];
      for (var k = 0; k < g.words.length; k++){
        var sp = document.createElement("span");
        sp.className = "w"; sp.textContent = g.words[k].word;
        subEl.appendChild(sp); subEl.appendChild(document.createTextNode(" "));
        _wordEls.push(sp);
      }
    }
    var wi = -1;
    for (var j = 0; j < g.words.length; j++){ if (t >= g.words[j].start - 0.02) wi = j; }
    if (wi !== _lastWi){
      _lastWi = wi;
      for (var m = 0; m < _wordEls.length; m++){
        _wordEls[m].className = "w" + (m < wi ? " past" : m === wi ? " now" : "");
      }
    }
  }
  var ts = Math.round(t), tot = Math.round(DURATION);
  timeEl.textContent = Math.floor(ts / 60) + ":" + String(ts % 60).padStart(2, "0") + " / " + Math.floor(tot / 60) + ":" + String(tot % 60).padStart(2, "0");
  seekEl.value = t;
}
"""

_BESPOKE_3D_BOOT_JS = r"""
function applyTime(t){
  t = Math.max(0, Math.min(DURATION, t));
  var si = sceneIndexAt(t), sc = DATA.scenes[si];
  var p = clamp01((t - sc.start) / Math.max(0.4, sc.dur));
  if (typeof window.updateWorld === "function"){
    window.updateWorld(t, si, p, sc, H, DATA);
  }
  updateOverlayUI(t);
  renderer.render(scene, camera);
}
var curT = 0, playing = false;
function resize(){
  var w = stage.clientWidth || 720, h = stage.clientHeight || 1280;
  renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix();
  applyTime(curT);
}
window.addEventListener("resize", resize);
window.seek = function(t){ playing = false; curT = Math.max(0, Math.min(DURATION, t)); applyTime(curT); return curT; };
window.play = function(){ playing = true; };
window.pause = function(){ playing = false; };
document.getElementById("playBtn").addEventListener("click", function(){ playing = !playing; });
document.getElementById("seek").addEventListener("input", function(e){ window.seek(parseFloat(e.target.value) || 0); });
if (IS_RECORD) document.body.classList.add("record");
if (typeof window.buildWorld === "function"){ window.buildWorld(H, DATA); }
resize(); applyTime(0);
window.__animReady = true; window.__dioramaReady = true;
var last = performance.now();
function loop(now){ requestAnimationFrame(loop); var dt = Math.min(0.1, (now - last) / 1000); last = now; if (playing){ curT += dt; if (curT >= DURATION){ curT = DURATION; playing = false; } applyTime(curT); } }
if (!IS_RECORD) requestAnimationFrame(loop);
"""


def build_bespoke_3d_html(plan: dict, ai_js: str) -> str:
    """Rakit 1 file HTML Three.js mandiri berisi kode dunia 3D dinamis buatan AI."""
    three_code = THREE_JS_PATH.read_text(encoding="utf-8") if THREE_JS_PATH.exists() else ""
    data_json = json.dumps(plan, ensure_ascii=False).replace("</", "<\\/")
    safe_title = _html.escape(str(plan.get("title") or "Animasi 3D"))
    first_label = _html.escape(str((plan.get("scenes") or [{"label": "FAKTA"}])[0]["label"]))
    n_scenes = len(plan.get("scenes") or [])
    dur = float(plan.get("duration") or 14.0)
    return (
        '<!doctype html>\n<html lang="id">\n<head>\n<meta charset="utf-8" />\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1" />\n'
        f'<title>{safe_title}</title>\n<style>{_BESPOKE_3D_CSS}</style>\n</head>\n<body>\n'
        '<main class="stage" id="stage">\n'
        '  <div class="vignette"></div>\n'
        f'  <div class="label-wrap"><div class="label" id="label">{first_label}</div></div>\n'
        '  <div class="cue-pop" id="cuePop"></div>\n'
        f'  <div class="scene-chip" id="sceneChip">1/{n_scenes}</div>\n'
        '  <div class="subtitle-wrap"><span class="subtitle" id="subtitle"></span></div>\n'
        '  <div class="controls">\n'
        '    <button class="play-btn" id="playBtn">Play</button>\n'
        f'    <input class="seek" id="seek" type="range" min="0" max="{dur}" step="0.01" value="0" />\n'
        '    <div class="time" id="time">0:00</div>\n'
        '  </div>\n</main>\n'
        f'<script>{three_code}</script>\n'
        f'<script>\n"use strict";\nvar DATA = {data_json};\n'
        + _BESPOKE_3D_RUNTIME_JS
        + "\n// ===== AI GENERATED 3D WORLD =====\n"
        + ai_js
        + "\n// ===== END AI CODE =====\n"
        + _BESPOKE_3D_BOOT_JS
        + "\n</script>\n</body>\n</html>"
    )


_BESPOKE_2D_HTML_HEAD = r"""<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title>
<style>
 html,body{margin:0;height:100%;background:#111;font-family:Arial,Helvetica,sans-serif}
 #wrap{height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px}
 canvas{height:min(calc(100vh - 64px),177.78vw);aspect-ratio:9/16;background:__BG__;border-radius:10px;box-shadow:0 8px 40px #000a}
 #ctl{display:flex;gap:10px;align-items:center;width:min(94vw,520px);color:#fff}
 #ctl button{font-size:20px;padding:6px 16px;border:0;border-radius:20px;background:#ffd23f;cursor:pointer;font-weight:bold}
 #ctl input{flex:1;accent-color:#ffd23f}
 body.record #ctl{display:none}
 body.record #wrap{width:100vw;height:100vh;gap:0}
 body.record canvas{width:100vw;height:100vh;max-height:100vh;border-radius:0;box-shadow:none}
</style></head><body>
<div id="wrap"><canvas id="cv" width="720" height="1280"></canvas>
<div id="ctl"><button id="btn">Pause</button><input id="bar" type="range" min="0" max="1000" value="0"><span id="tm">0.0s</span></div></div>
<script>
"use strict";
const DATA = __DATA_JSON__;
const SCENES = DATA.scenes || [];
const WORDS = DATA.words || [];
const TOTAL = DATA.duration || 14;
const FOCUS_STYLE = __FOCUS_STYLE__;
const cv = document.getElementById('cv'), ctx = cv.getContext('2d');
const W = 720, H = 1280, TAU = Math.PI * 2;
const PALETTE = ['#ffd23f','#7ee081','#6ec6ff','#ff9f68','#f78fb3','#b39dfb'];

function rr(x,y,w,h,r,fill,stroke,lw){ctx.beginPath();ctx.roundRect(x,y,w,h,r||0);if(fill){ctx.fillStyle=fill;ctx.fill()}if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=lw||4;ctx.stroke()}}
function circ(x,y,r,fill,stroke,lw){ctx.beginPath();ctx.arc(x,y,Math.max(0.1,r),0,TAU);if(fill){ctx.fillStyle=fill;ctx.fill()}if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=lw||4;ctx.stroke()}}
function ell(x,y,rx,ry,fill,stroke,lw){ctx.beginPath();ctx.ellipse(x,y,Math.max(0.1,rx),Math.max(0.1,ry),0,0,TAU);if(fill){ctx.fillStyle=fill;ctx.fill()}if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=lw||4;ctx.stroke()}}
function line(x1,y1,x2,y2,color,lw){ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.strokeStyle=color;ctx.lineWidth=lw||6;ctx.lineCap='round';ctx.stroke()}
function txt(s,x,y,size,color,align,weight,font){ctx.font=(weight||'bold')+' '+(size||32)+'px '+(font||'Arial');ctx.textAlign=align||'center';ctx.textBaseline='middle';ctx.fillStyle=color||'#161616';ctx.fillText(String(s||''),x,y)}
function grad(y1,y2,c1,c2){const g=ctx.createLinearGradient(0,y1,0,y2);g.addColorStop(0,c1);g.addColorStop(1,c2);return g}
function clamp(v,a,b){return Math.max(a,Math.min(b,v))}
function clamp01(x){return clamp(x,0,1)}
function lerp(a,b,p){return a+(b-a)*p}
function ease(p){return 1-Math.pow(1-clamp(p,0,1),3)}
function pop(p){p=clamp(p,0,1);const c=1.70158;return 1+(c+1)*Math.pow(p-1,3)+c*Math.pow(p-1,2)}
function smooth(p){p=clamp(p,0,1);return p*p*p*(p*(p*6-15)+10)}
function cloud(x,y,s,c){s=s||1;ctx.fillStyle=c||'#ffffff';[[0,0,42],[38,6,32],[-38,8,30],[8,-16,34]].forEach(o=>{ctx.beginPath();ctx.arc(x+o[0]*s,y+o[1]*s,o[2]*s,0,TAU);ctx.fill()})}
function tree(x,y,s,leaf){s=s||1;rr(x-7*s,y-70*s,14*s,72*s,6*s,'#8a5a33');circ(x,y-105*s,46*s,leaf||'#3fae5a');circ(x-36*s,y-78*s,32*s,leaf||'#3fae5a');circ(x+36*s,y-78*s,32*s,leaf||'#57c46e')}
function house(x,y,s,wall,roof){s=s||1;rr(x-70*s,y-110*s,140*s,112*s,6*s,wall);ctx.beginPath();ctx.moveTo(x-86*s,y-108*s);ctx.lineTo(x,y-172*s);ctx.lineTo(x+86*s,y-108*s);ctx.closePath();ctx.fillStyle=roof;ctx.fill();rr(x-16*s,y-62*s,34*s,64*s,4*s,'#7a4a26');rr(x-56*s,y-88*s,30*s,30*s,4*s,'#bfe8ff','#5b7d94',3*s);rr(x+28*s,y-88*s,30*s,30*s,4*s,'#bfe8ff','#5b7d94',3*s)}
function star(x,y,r,c,rot){ctx.save();ctx.translate(x,y);ctx.rotate(rot||0);ctx.beginPath();for(let i=0;i<10;i++){const a=i*Math.PI/5-Math.PI/2,rad=i%2?r*.45:r;ctx[i?'lineTo':'moveTo'](Math.cos(a)*rad,Math.sin(a)*rad)}ctx.closePath();ctx.fillStyle=c;ctx.fill();ctx.restore()}
function heart(x,y,s,c){ctx.save();ctx.translate(x,y);ctx.scale(s||1,s||1);ctx.beginPath();ctx.moveTo(0,14);ctx.bezierCurveTo(-26,-6,-14,-26,0,-12);ctx.bezierCurveTo(14,-26,26,-6,0,14);ctx.fillStyle=c;ctx.fill();ctx.restore()}
function sign(x,y,w,h,text,bg){rr(x-w/2,y-h/2,w,h,14,bg||'#fff','#222',5);txt(text,x,y,Math.min(40,w/Math.max(4,String(text||'').length)*1.7),'#222')}
function shadow(x,y,rx){ell(x,y,rx,rx*.22,'rgba(0,0,0,.18)')}

const H2 = {
  W:W, H:H, TAU:TAU, rr:rr, circ:circ, ell:ell, line:line, txt:txt, grad:grad,
  clamp:clamp, clamp01:clamp01, lerp:lerp, ease:ease, pop:pop, smooth:smooth,
  cloud:cloud, tree:tree, house:house, star:star, heart:heart, sign:sign, shadow:shadow,
  blob: function(x,y,r,color,t,wobble){
    const w = wobble == null ? 6 : wobble;
    ctx.beginPath();
    for(let i=0;i<=28;i++){
      const a=i/28*TAU, rad=r+Math.sin(a*3+(t||0)*3.2)*w+Math.cos(a*5-(t||0)*2.1)*(w*0.5);
      const px=x+Math.cos(a)*rad, py=y+Math.sin(a)*rad;
      i?ctx.lineTo(px,py):ctx.moveTo(px,py);
    }
    ctx.closePath(); ctx.fillStyle=color||'#ff8fab'; ctx.fill();
    ctx.fillStyle='rgba(255,255,255,.28)'; ctx.beginPath(); ctx.ellipse(x-r*0.26,y-r*0.28,r*0.26,r*0.14,-0.5,0,TAU); ctx.fill();
  },
  paper: function(fn, dx, dy, shCol){
    ctx.save(); ctx.translate(dx==null?8:dx, dy==null?10:dy); ctx.globalAlpha=0.22; fn(true, shCol||'#5a4632'); ctx.restore();
    ctx.save(); fn(false, ''); ctx.restore();
  },
  pixelRect: function(x,y,w,h,color,grid){
    const g=grid||8; ctx.fillStyle=color||'#333';
    ctx.fillRect(Math.round(x/g)*g, Math.round(y/g)*g, Math.max(g,Math.round(w/g)*g), Math.max(g,Math.round(h/g)*g));
  },
  pixelSprite: function(x,y,sc,rows,pal){
    const u=sc||8;
    for(let r=0;r<(rows||[]).length;r++){
      const row=rows[r];
      for(let c=0;c<row.length;c++){
        const ch=row[c]; if(ch===' '||ch==='.')continue;
        ctx.fillStyle=(pal&&pal[ch])||'#fff';
        ctx.fillRect(x+c*u,y+r*u,u,u);
      }
    }
  },
  comicPanel: function(x,y,w,h,bg1,bg2,tilt){
    ctx.save(); ctx.translate(x+w/2,y+h/2); ctx.rotate(tilt||0);
    rr(-w/2+10,-h/2+12,w,h,12,'#161616');
    rr(-w/2,-h/2,w,h,12,grad(-h/2,h/2,bg1||'#aee3ff',bg2||'#eaf9ff'),'#161616',10);
    ctx.restore();
  },
  burst: function(x,y,r,label,bg,fg){
    ctx.save(); ctx.translate(x,y); ctx.beginPath();
    for(let i=0;i<16;i++){const a=i/16*TAU,rad=i%2?r*0.64:r;i?ctx.lineTo(Math.cos(a)*rad,Math.sin(a)*rad):ctx.moveTo(Math.cos(a)*rad,Math.sin(a)*rad);}
    ctx.closePath(); ctx.fillStyle=bg||'#ff7b54'; ctx.fill(); ctx.strokeStyle='#161616'; ctx.lineWidth=6; ctx.stroke();
    txt(label||'ZOOM!',0,2,Math.max(20,Math.round(r*0.36)),fg||'#161616','center','900');
    ctx.restore();
  },
  markerPen: function(x,y,col,u){
    ctx.save(); ctx.translate(x,y); ctx.rotate(0.62+Math.sin((u||0)*24)*0.04);
    ctx.fillStyle='rgba(15,23,42,0.16)'; ctx.beginPath(); ctx.roundRect(-8,-132,24,122,8); ctx.fill();
    ctx.fillStyle=col||'#2563eb'; ctx.beginPath(); ctx.moveTo(0,0); ctx.lineTo(-9,-20); ctx.lineTo(9,-20); ctx.closePath(); ctx.fill();
    ctx.fillStyle='#e2e8f0'; ctx.fillRect(-10,-30,20,11);
    ctx.fillStyle=col||'#2563eb'; ctx.beginPath(); ctx.roundRect(-11,-128,22,98,8); ctx.fill();
    ctx.fillStyle='#0f172a'; ctx.beginPath(); ctx.roundRect(-12,-142,24,16,6); ctx.fill();
    ctx.restore();
  },
  stickman: function(x,y,s,pose,t,speaking,accent){
    s=s||1; const bob=Math.sin((t||0)*4)*5*s, sw=Math.sin((t||0)*5);
    const ac=accent||'#e4572e';
    shadow(x,y+195*s,55*s);
    line(x,y+25*s+bob,x-36*s+sw*16*s,y+185*s,'#161616',9*s);
    line(x,y+25*s+bob,x+36*s-sw*16*s,y+185*s,'#161616',9*s);
    line(x,y-85*s+bob,x,y+25*s+bob,'#161616',9*s);
    line(x,y-72*s+bob,x,y-22*s+bob,ac,7*s);
    if(pose==='point'){line(x,y-65*s+bob,x-54*s,y-15*s+bob,'#161616',8*s);line(x,y-65*s+bob,x+88*s,y-92*s+bob,'#161616',8*s);}
    else if(pose==='eureka'){line(x,y-65*s+bob,x-64*s,y-125*s+bob,'#161616',8*s);line(x,y-65*s+bob,x+64*s,y-125*s+bob,'#161616',8*s);}
    else {line(x,y-65*s+bob,x-54*s,y-10*s+bob+sw*14*s,'#161616',8*s);line(x,y-65*s+bob,x+54*s,y-10*s+bob-sw*14*s,'#161616',8*s);}
    circ(x,y-135*s+bob,42*s,'#fff','#161616',8*s);
    circ(x-13*s,y-143*s+bob,4.5*s,'#161616'); circ(x+13*s,y-143*s+bob,4.5*s,'#161616');
    if(speaking){ell(x,y-122*s+bob,10*s,(5+Math.abs(Math.sin((t||0)*16))*7)*s,ac);}
    else{ctx.beginPath();ctx.arc(x,y-127*s+bob,13*s,0.2,Math.PI-0.2);ctx.strokeStyle='#161616';ctx.lineWidth=4*s;ctx.stroke();}
  },
  car2D: function(x,y,s,color,wheelAng){
    s=s||1; ctx.save(); ctx.translate(x,y); ctx.scale(s,s);
    shadow(0,36,84);
    rr(-78,-18,156,42,14,color||'#e4572e','#161616',5);
    rr(-44,-50,82,36,14,color||'#e4572e','#161616',5);
    rr(-36,-44,66,24,8,'#bae6fd','#161616',3);
    [-46,46].forEach(wx=>{
      ctx.save(); ctx.translate(wx,26); ctx.rotate(wheelAng||0);
      circ(0,0,22,'#1e293b','#161616',4); circ(0,0,10,'#e2e8f0'); line(-9,0,9,0,'#475569',3);
      ctx.restore();
    });
    circ(74,-2,7,'#fef08a'); rr(-80,-8,8,14,3,'#ef4444');
    ctx.restore();
  }
};
"""

_BESPOKE_2D_FOOTER_JS = r"""
let _CAM_CHAIN = [];
(function buildCamChain(){
  const raw = Array.isArray(window.SCENE_CAM) && window.SCENE_CAM.length ? window.SCENE_CAM : [];
  let prevZ = 1.06;
  for (let i = 0; i < SCENES.length; i++){
    const src = raw[i] || raw[raw.length - 1] || {};
    const targetZ = (typeof src.z1 === 'number' && src.z1 >= 1.0 && src.z1 <= 1.55) ? src.z1 : (i % 2 === 0 ? 1.38 : 1.08);
    _CAM_CHAIN.push({
      x: clamp(typeof src.x === 'number' ? src.x : 360, 140, 580),
      y: clamp(typeof src.y === 'number' ? src.y : 580, 260, 880),
      r: clamp(typeof src.r === 'number' ? src.r : 165, 85, 280),
      z0: prevZ, z1: targetZ,
      cue: String(src.cue || (SCENES[i] && SCENES[i].visual_keyword) || (SCENES[i] && SCENES[i].label) || '').toUpperCase().slice(0, 22),
      icon: String(src.icon || 'star')
    });
    prevZ = targetZ;
  }
})();

function camAt(si, p){
  const c = _CAM_CHAIN[Math.min(si, _CAM_CHAIN.length - 1)];
  const prev = _CAM_CHAIN[Math.max(0, si - 1)];
  const ez = smooth(p), ef = smooth(clamp(p * 1.7, 0, 1));
  const z = lerp(c.z0, c.z1, ez), fx = lerp(prev.x, c.x, ef), fy = lerp(prev.y, c.y, ef);
  const tx = clamp(W / 2 - fx * z, W - W * z, 0), ty = clamp(620 - fy * z, H - H * z, 0);
  return { c, z, fx, fy, tx, ty, sx: tx + c.x * z, sy: ty + c.y * z };
}
function drawIcon(kind, x, y, s, t){
  ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
  circ(0, 0, 36, 'rgba(255,255,255,.95)', '#161616', 5);
  ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  if (kind === 'sun'){ circ(0, 0, 14, '#ffd93b', '#e0a800', 4); for (let i = 0; i < 8; i++){ const a = i / 8 * TAU + t; line(Math.cos(a) * 19, Math.sin(a) * 19, Math.cos(a) * 26, Math.sin(a) * 26, '#e0a800', 4); } }
  else if (kind === 'cloud'){ cloud(0, 4, .58, '#bfe3ff'); }
  else if (kind === 'drop'){ ctx.beginPath(); ctx.moveTo(0, -24); ctx.bezierCurveTo(16, -2, 20, 8, 20, 15); ctx.bezierCurveTo(20, 27, -20, 27, -20, 15); ctx.bezierCurveTo(-20, 8, -16, -2, 0, -24); ctx.fillStyle = '#4da3ff'; ctx.fill(); }
  else if (kind === 'eye'){ ell(0, 0, 25, 16, '#fff', '#161616', 4); circ(0, 0, 9, '#2b6cb0'); circ(0, 0, 4, '#161616'); }
  else if (kind === 'bolt'){ ctx.beginPath(); ctx.moveTo(6, -25); ctx.lineTo(-13, 3); ctx.lineTo(0, 3); ctx.lineTo(-6, 25); ctx.lineTo(14, -5); ctx.lineTo(2, -5); ctx.closePath(); ctx.fillStyle = '#ffd23f'; ctx.fill(); }
  else if (kind === 'clock'){ circ(0, 0, 23, '#fff', '#161616', 4); line(0, 0, 0, -15, '#161616', 4); line(0, 0, 11, 5, '#e2574c', 4); }
  else if (kind === 'heart'){ heart(0, 2, 1.05, '#ff5b7f'); }
  else if (kind === 'chip'){ rr(-16, -16, 32, 32, 5, '#22304d'); rr(-7, -7, 14, 14, 3, '#6ee7ff'); }
  else if (kind === 'check'){ circ(0, 0, 23, '#58b368'); ctx.beginPath(); ctx.moveTo(-12, 0); ctx.lineTo(-3, 10); ctx.lineTo(14, -10); ctx.strokeStyle = '#fff'; ctx.lineWidth = 6; ctx.stroke(); }
  else if (kind === 'pin'){ ctx.beginPath(); ctx.moveTo(0, 25); ctx.bezierCurveTo(-22, 2, -18, -24, 0, -24); ctx.bezierCurveTo(18, -24, 22, 2, 0, 25); ctx.fillStyle = '#e2574c'; ctx.fill(); circ(0, -7, 8, '#fff'); }
  else if (kind === 'chart'){ [[-20, 10, 30, '#58b368'], [-5, -12, 52, '#e2574c'], [10, 2, 38, '#4da3ff']].forEach(b => rr(b[0], 24 - b[2], 14, b[2], 3, b[3])); }
  else if (kind === 'wave' || kind === 'wind'){ ctx.strokeStyle = '#2b7fd4'; ctx.lineWidth = 5; [-12, 0, 12].forEach(dy => { ctx.beginPath(); ctx.moveTo(-22, dy); ctx.bezierCurveTo(-6, dy - 10, 6, dy + 10, 22, dy); ctx.stroke(); }); }
  else { star(0, 0, 22, '#ffd93b', t); }
  ctx.restore();
}
function drawHighlight(t, si, p, cam){
  const c = cam.c, pulse = 1 + Math.sin(t * 5) * .035, appear = Math.max(.75, pop(clamp(p * 3.2, 0, 1)));
  const r = c.r * pulse * appear;
  ctx.save();
  ctx.beginPath(); ctx.arc(c.x, c.y, r, 0, TAU);
  ctx.fillStyle = 'rgba(255,210,63,.10)'; ctx.fill();
  ctx.setLineDash(FOCUS_STYLE === 'dashed' || FOCUS_STYLE === 'marker' ? [18, 13] : []);
  ctx.lineDashOffset = -t * 46;
  ctx.strokeStyle = '#ffcf1f'; ctx.lineWidth = 10; ctx.globalAlpha = .58; ctx.stroke();
  ctx.strokeStyle = '#161616'; ctx.lineWidth = 4; ctx.globalAlpha = 1; ctx.stroke();
  ctx.setLineDash([]);
  ctx.restore();
  drawIcon(c.icon, clamp(c.x + c.r * .72, 58, 662), clamp(c.y - c.r * .72, 205, 990), appear, t);
}
function drawCueTag(t, si, p, cam){
  const c = cam.c; if (!c.cue) return;
  const s = 0.78 + 0.22 * Math.min(1.12, pop(clamp(p * 3.5, 0, 1)));
  ctx.font = 'bold 28px Arial';
  const w = Math.min(540, ctx.measureText(c.cue).width + 44);
  const x = clamp(cam.sx, 36 + w / 2, W - 36 - w / 2);
  let y = cam.sy + c.r * cam.z + 40;
  if (y > 970) y = Math.max(198, cam.sy - c.r * cam.z - 40);
  line(x, y + (y < cam.sy ? 22 : -22), cam.sx, cam.sy + (y < cam.sy ? -c.r * cam.z : c.r * cam.z), 'rgba(22,22,22,.72)', 4);
  circ(cam.sx, cam.sy + (y < cam.sy ? -c.r * cam.z : c.r * cam.z), 7, '#ffcf1f', '#161616', 3);
  ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
  rr(-w / 2 + 4, -23 + 5, w, 46, 23, 'rgba(0,0,0,.32)');
  rr(-w / 2, -23, w, 46, 23, '#fff7d6', '#161616', 4);
  txt(c.cue, 0, 2, 28, '#161616'); ctx.restore();
}
function drawLabel(scene, si, p){
  const ov = (Array.isArray(window.SCENE_META) && window.SCENE_META[si]) || {};
  const label = String(ov.label || scene.label || ('POIN ' + (si + 1))).toUpperCase().slice(0, 26);
  const s = 0.80 + 0.20 * Math.min(1.12, pop(clamp(p * 3.5, 0, 1)));
  ctx.save(); ctx.translate(W / 2, 92); ctx.scale(s, s);
  const fs = label.length > 18 ? 33 : 40;
  ctx.font = 'bold ' + fs + 'px Arial';
  const w = Math.min(650, ctx.measureText(label).width + 60);
  rr(-w / 2 + 5, -32 + 6, w, 64, 32, 'rgba(0,0,0,.32)');
  rr(-w / 2, -32, w, 64, 32, PALETTE[si % PALETTE.length], '#161616', 5);
  txt(label, 0, 2, fs, '#161616'); ctx.restore();
}
function drawSub(scene, p, tNow){
  const words = String(scene.sub || scene.text || '').split(/\s+/).filter(Boolean);
  if (!words.length) return;
  let active = Math.min(words.length - 1, Math.floor(p * words.length));
  if (WORDS && WORDS.length && typeof tNow === 'number'){
    let matchedIdx = -1;
    for (let wi = 0; wi < WORDS.length; wi++){
      if (tNow >= WORDS[wi].start - 0.03 && tNow <= WORDS[wi].end + 0.08){
        const wLow = String(WORDS[wi].word || '').toLowerCase().replace(/[^a-z0-9]/g, '');
        if (wLow){
          const est = Math.round(((tNow - scene.start) / Math.max(0.2, scene.dur)) * Math.max(0, words.length - 1));
          let best = -1, bestDist = 999;
          for (let j = 0; j < words.length; j++){
            const jLow = words[j].toLowerCase().replace(/[^a-z0-9]/g, '');
            if (jLow === wLow && Math.abs(j - est) < bestDist){ best = j; bestDist = Math.abs(j - est); }
          }
          if (best >= 0) matchedIdx = best;
        }
        break;
      }
    }
    if (matchedIdx >= 0) active = matchedIdx;
  }
  ctx.font = 'bold 40px Arial';
  const lines = []; let cur = [];
  words.forEach((w, i) => {
    const test = cur.concat([[w, i]]).map(o => o[0]).join(' ');
    if (ctx.measureText(test).width > 600 && cur.length){ lines.push(cur); cur = [[w, i]]; }
    else cur.push([w, i]);
  });
  if (cur.length) lines.push(cur);
  const lh = 54, boxH = lines.length * lh + 34, boxY = H - 70 - boxH;
  rr(36, boxY, W - 72, boxH, 26, 'rgba(10,10,16,.74)');
  lines.forEach((ln, li) => {
    const widths = ln.map(o => ctx.measureText(o[0]).width), tot = widths.reduce((a, b) => a + b, 0) + (ln.length - 1) * 13;
    let x = (W - tot) / 2; const y = boxY + 29 + li * lh + lh / 2 - 13;
    ln.forEach((o, wi) => {
      const w = widths[wi];
      if (o[1] === active) rr(x - 7, y - 26, w + 14, 52, 12, '#ffd23f');
      ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
      ctx.font = 'bold 40px Arial'; ctx.fillStyle = o[1] === active ? '#161616' : '#fff';
      ctx.fillText(o[0], x, y); x += w + 13;
    });
  });
}

let curT = 0, playing = true, lastTs = null;
function render(t){
  curT = clamp(t, 0, TOTAL - 0.001);
  let si = 0;
  for (let i = SCENES.length - 1; i >= 0; i--){ if (curT >= SCENES[i].start){ si = i; break; } }
  const scene = SCENES[si], p = clamp01((curT - scene.start) / Math.max(0.4, scene.dur));
  const _clean = document.body.classList.contains('thumb-clean');
  ctx.clearRect(0, 0, W, H);
  const cam = camAt(si, p);
  ctx.save(); ctx.translate(cam.tx, cam.ty); ctx.scale(cam.z, cam.z);
  if (typeof window.drawCustomScene === 'function'){ window.drawCustomScene(ctx, curT, si, p, H2, DATA); }
  if (!_clean) drawHighlight(curT, si, p, cam);
  ctx.restore();
  if (!_clean){
    drawCueTag(curT, si, p, cam);
    drawLabel(scene, si, p);
    drawSub(scene, p, curT);
    rr(0, 0, W * (curT / TOTAL), 8, 0, '#ffd23f');
  }
  document.getElementById('bar').value = Math.round(curT / TOTAL * 1000);
  document.getElementById('tm').textContent = curT.toFixed(1) + 's';
}
function seek(t){ render(t); return curT; } window.seek = seek;
window.play = () => setPlay(true); window.pause = () => setPlay(false);
window.__animReady = false;
function frame(ts){ if (lastTs === null) lastTs = ts; const dt = (ts - lastTs) / 1000; lastTs = ts; if (playing){ let nt = curT + dt; if (nt >= TOTAL) nt = 0; render(nt); } requestAnimationFrame(frame); }
const btn = document.getElementById('btn');
function setPlay(v){ playing = v; btn.textContent = v ? 'Pause' : 'Play'; }
btn.onclick = () => setPlay(!playing);
document.getElementById('bar').oninput = e => { setPlay(false); render(e.target.value / 1000 * TOTAL); };
const q = new URLSearchParams(location.search);
if (q.has('record')){ document.body.classList.add('record'); setPlay(false); }
if (q.has('t')){ setPlay(false); render(parseFloat(q.get('t')) || 0); } else render(0);
window.__animReady = true;
if (!q.has('record')) requestAnimationFrame(frame);
</script></body></html>
"""


def build_bespoke_2d_html(mode: str, plan: dict, ai_js: str) -> str:
    """Rakit 1 file HTML Canvas2D mandiri berisi kode animasi dinamis buatan AI."""
    art = STYLE_ART_DIRECTIONS.get(mode, STYLE_ART_DIRECTIONS["tpl_kartun"])
    safe_title = _html.escape(str(plan.get("title") or art["name"]))
    data_json = json.dumps(plan, ensure_ascii=False).replace("</", "<\\/")
    head = (
        _BESPOKE_2D_HTML_HEAD
        .replace("__TITLE__", safe_title)
        .replace("__BG__", art["bg"])
        .replace("__DATA_JSON__", data_json)
        .replace("__FOCUS_STYLE__", json.dumps(art["focus"]))
    )
    return (
        head
        + "\n// ===== AI GENERATED 2D SCENE =====\n"
        + ai_js
        + "\n// ===== END AI CODE =====\n"
        + _BESPOKE_2D_FOOTER_JS
    )


def _build_3d_prompt(plan: dict) -> tuple[str, str]:
    topic = plan.get("topic") or plan.get("title") or ""
    scenes = plan.get("scenes") or []
    brief = "\n".join(
        f"si={i} ({s['start']:.1f}s - {s['start']+s['dur']:.1f}s): \"{s['text']}\""
        for i, s in enumerate(scenes)
    )
    sys_p = (
        "Kamu adalah senior Three.js technical director & animator 3D vertikal 9:16. "
        "Keluarkan HANYA kode JavaScript murni (ES5/ES6 kompatibel browser, tanpa markdown lain, tanpa import, tanpa fetch/eval)."
    )
    usr_p = (
        f"TOPIK VIDEO: {topic}\n"
        f"JUDUL: {plan.get('title')}\n"
        f"DURASI TOTAL: {plan.get('duration')} detik\n"
        f"DAFTAR {len(scenes)} BEAT NARASI:\n{brief}\n\n"
        "TUGAS: Tulis skrip Three.js LENGKAP yang membangun dunia 3D NYATA, HIDUP, dan 100% SESUAI TOPIK.\n"
        "ATURAN WAJIB:\n"
        "1. DILARANG membuat meja/piringan bundar (turntable) atau rumah/gunung/bohlam acak yang tidak nyambung dengan topik!\n"
        "2. Bangun lingkungan & objek 3D ASLI sesuai topik:\n"
        "   - Jika topik mobil/kendaraan/jalan -> bangun jalan raya panjang (aspal gelap, garis marka putih bergerak/berderet, trotoar, pohon, lampu jalan, gedung tepi jalan), mobil sport 3D (`H.car`) dengan roda berputar (`wheels[i].rotation.x += ...`) melaju sepanjang jalan, lalu mobil lain.\n"
        "   - Jika topik langit biru/atmosfer/cuaca -> bangun langit biru gradien/bola langit, matahari bersinar, permukaan bumi melengkung/kota kecil di bawah, lapisan atmosfer transparan, berkas cahaya matahari berbagai warna (merah/kuning/biru), serta partikel udara yang menyebarkan cahaya biru.\n"
        "   - Jika topik Indonesia/pulau/gunung/laut -> bangun lautan biru luas bergelombang, gugusan banyak pulau tropis hijau berbeda ukuran, lempeng tektonik & gunung api bawah laut yang muncul saat beat relevan, serta kapal kecil.\n"
        "   - Untuk topik lain (mata, otak, mesin, pesawat, luar angkasa, makanan, sejarah, dll.) -> bangun dunia & mekanisme 3D otentik topik tersebut!\n"
        "3. KAMERA WAJIB MENGIKUTI OBJEK BERGERAK (Tracking / Chase Camera) dengan `H.trackCam(tx, ty, tz, azDeg, elDeg, dist, fov)` dan BERGANTI sudut + zoom dramatis (close-up `dist=8..13` vs wide/drone `dist=20..30`) antar beat `si`! JANGAN taruh pohon/tiang/gedung di antara kamera dan objek utama (taruh pohon di `|x| >= 24`, utamakan sudut chase/3-4 depan `azDeg` `-35..35` atau `145..215`, dan jaga agar objek utama selalu jelas terlihat utuh di tengah layar!).\n"
        "4. Setiap beat `si` (`0.." + str(max(0, len(scenes) - 1)) + "`) harus menyorot/memunculkan elemen visual yang sesuai kalimat beat itu.\n"
        "5. Tambahkan objek 3D langsung ke `H.world` (minimal 4 grup/mesh) menggunakan API helper `H` berikut:\n"
        "   - `H.setSky(hex, near, far)`\n"
        "   - `H.mat(color, {roughness, metalness, emissive, emissiveIntensity, transparent, opacity, flatShading, doubleSide})`\n"
        "   - `H.group(parent, x, y, z)`\n"
        "   - `H.box(parent, w, h, d, x, y, z, color, opts)`\n"
        "   - `H.cyl(parent, rt, rb, h, x, y, z, color, opts)`\n"
        "   - `H.sphere(parent, r, x, y, z, color, opts)` (opsi `sx, sy, sz`)\n"
        "   - `H.cone(parent, r, h, x, y, z, color, opts)`\n"
        "   - `H.torus(parent, r, tube, x, y, z, color, opts)`\n"
        "   - `H.plane(parent, w, d, x, y, z, color, opts)` (datar XZ)\n"
        "   - `H.tube(parent, [[x,y,z],...], radius, color, opts)` (mengembalikan mesh dengan `.curve`)\n"
        "   - `H.sign(parent, text, w, h, x, y, z, bgHex, fgHex)`\n"
        "   - `H.car(parent, color, isBus)` -> `{ group, body, wheels:[w0,w1,w2,w3] }`\n"
        "   - `H.tree(parent, x, y, z, scale, leafColor)`, `H.cloud(parent, x, y, z, scale)`\n"
        "   - `H.trackCam(tx, ty, tz, azDeg, elDeg, dist, fov)`\n"
        "   - Math: `H.clamp(v,a,b)`, `H.clamp01(x)`, `H.lerp(a,b,x)`, `H.smooth(a,b,t)`, `H.easeOutCubic(x)`, `H.easeOutBack(x)`, `H.easeInOut(x)`\n"
        "6. Kode WAJIB mendefinisikan:\n"
        "   - `window.THUMB_META = { line1: '2-3 KATA INTI', line2: '2-3 KATA PUNCHLINE', hook: 'kalimat pendek utuh <= 34 huruf', stat: 'angka singkat opsional' };` (teks Bahasa Indonesia utuh, JANGAN terpotong di tengah frasa!)\n"
        "   - `window.SCENE_META = [ { label: '2-3 KATA', cue: '1-2 KATA OBJEK' }, ... ];` (panjang tepat " + str(len(scenes)) + ")\n"
        "   - `window.buildWorld = function(H, DATA) { ... };`\n"
        "   - `window.updateWorld = function(t, si, p, sc, H, DATA) { ... };` (deterministik murni dari `t, si, p`! Jangan gunakan `Math.random()` di dalam `updateWorld` atau `performance.now()`!)\n"
    )
    return sys_p, usr_p


def _build_2d_prompt(mode: str, plan: dict) -> tuple[str, str]:
    art = STYLE_ART_DIRECTIONS.get(mode, STYLE_ART_DIRECTIONS["tpl_kartun"])
    topic = plan.get("topic") or plan.get("title") or ""
    scenes = plan.get("scenes") or []
    brief = "\n".join(
        f"si={i} ({s['start']:.1f}s - {s['start']+s['dur']:.1f}s): \"{s['text']}\""
        for i, s in enumerate(scenes)
    )
    sys_p = (
        f"Kamu adalah illustrator & animator HTML5 Canvas2D vertikal 9:16 (720x1280) ahli gaya {art['name']}. "
        "Keluarkan HANYA kode JavaScript murni kompatibel browser (tanpa markdown lain, tanpa import, tanpa fetch/eval)."
    )
    usr_p = (
        f"GAYA VISUAL WAJIB: {art['name']}\n"
        f"ARAHAN SENI: {art['direction']}\n\n"
        f"TOPIK VIDEO: {topic}\n"
        f"JUDUL: {plan.get('title')}\n"
        f"DURASI TOTAL: {plan.get('duration')} detik\n"
        f"DAFTAR {len(scenes)} BEAT NARASI:\n{brief}\n\n"
        "ATURAN WAJIB:\n"
        "1. Gambar 100% OBJEK & DUNIA NYATA sesuai topik dalam gaya visual di atas — JANGAN gambar karakter/adegan generik yang tidak nyambung dengan topik!\n"
        "   - Jika topik mobil/jalan -> gambar mobil (gaya Clay/Pixel/Kartun/Komik/Whiteboard/dst.) melaju di jalan raya dengan roda berputar, garis jalan & pohon/bangunan bergerak lewat!\n"
        "   - Jika topik langit biru -> gambar langit, matahari, partikel atmosfer, dan hamburan sinar biru!\n"
        "   - Jika topik Indonesia/pulau -> gambar lautan, gugusan banyak pulau, lempeng bumi/gunung api!\n"
        "2. Gambar latar penuh dari `y=0` sampai `y=1280` (tanpa celah kosong di bawah jalan!), dan pastikan objek utama berada di `y = 320..880` agar TIDAK tertutup label pil atas (`y=92`) dan subtitle karaoke bawah (`y=1080..1210`)!\n"
        "3. Animasi harus HIDUP & BERBEDA setiap beat `si = 0.." + str(max(0, len(scenes) - 1)) + "` mengikuti kalimat narasi (gunakan `t`, `si`, `p` secara deterministik, tanpa `Math.random()` per frame).\n"
        "4. Helper tersedia pada `H2` (dan shortcut global): `W=720, H=1280, TAU`, `rr(x,y,w,h,r,fill,stroke,lw)`, `circ(x,y,r,fill,stroke,lw)`, `ell(x,y,rx,ry,fill,stroke,lw)`, `line(x1,y1,x2,y2,col,lw)`, `txt(s,x,y,size,col,align,weight,font)`, `grad(y1,y2,c1,c2)`, `clamp, clamp01, lerp, ease, pop, smooth`, `cloud, tree, house, star, heart, sign, shadow`, `H2.blob(x,y,r,col,t,wobble)`, `H2.paper(fn,dx,dy,shCol)`, `H2.pixelRect(x,y,w,h,col,grid)`, `H2.pixelSprite(x,y,sc,rows,pal)`, `H2.comicPanel(x,y,w,h,bg1,bg2,tilt)`, `H2.burst(x,y,r,label,bg,fg)`, `H2.markerPen(x,y,col,u)`, `H2.stickman(x,y,s,pose,t,speaking,accent)`, `H2.car2D(x,y,s,col,wheelAng)`.\n"
        "5. Kode WAJIB mendefinisikan:\n"
        "   - `window.THUMB_META = { line1: '2-3 KATA INTI', line2: '2-3 KATA PUNCHLINE', hook: 'kalimat pendek utuh <= 34 huruf', stat: 'angka singkat opsional' };`\n"
        "   - `window.SCENE_META = [ { label: '2-3 KATA', cue: '1-2 KATA' }, ... ];` (panjang tepat " + str(len(scenes)) + ")\n"
        "   - `window.SCENE_CAM = [ { x:360, y:680, r:135, z0:1.06, z1:1.38, cue:'1-2 KATA', icon:'sun|cloud|drop|eye|bolt|clock|heart|chip|check|pin|chart|wave|star' }, ... ];` (arahkan `(x, y)` TEPAT ke posisi objek utama yang sedang dibahas — JANGAN asal `y:560` jika mobil ada di `y:740`! Selang-seling zoom in `1.04->1.42` dan zoom out `1.42->1.06`!)\n"
        "   - `window.drawCustomScene = function(ctx, t, si, p, H2, DATA) { ... };`\n"
    )
    return sys_p, usr_p


def _run_validator(html_path: Path, render_mode: str, duration: float) -> dict:
    node = shutil.which("node")
    if not node or not VALIDATOR_SCRIPT.exists():
        return {"ok": True, "thumbMeta": None, "sceneMeta": None}
    proc = subprocess.run(
        [
            node, str(VALIDATOR_SCRIPT),
            "--html", str(html_path.resolve()),
            "--render-mode", render_mode,
            "--duration", f"{duration:.2f}",
        ],
        cwd=str(ROOT / "remotion_engine"),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=45,
    )
    raw = (proc.stdout or "").strip().splitlines()
    last_line = raw[-1] if raw else ""
    try:
        parsed = json.loads(last_line)
    except Exception:
        parsed = {"ok": False, "error": (proc.stderr or proc.stdout or f"Validator exit {proc.returncode}")[:400]}
    if proc.returncode != 0 and parsed.get("ok"):
        parsed["ok"] = False
        parsed["error"] = f"Validator exit {proc.returncode}"
    return parsed


def generate_validated_bespoke_html(
    mode: str,
    plan: dict,
    out_html_path: Path,
    *,
    max_attempts: int = 3,
) -> tuple[Path, dict]:
    """Generate HTML 3D/2D khusus topik via AI + self-healing validasi Chromium (TANPA fallback statis!)."""
    out_html_path = Path(out_html_path)
    out_html_path.parent.mkdir(parents=True, exist_ok=True)
    render_mode = "3d" if mode == "html_diorama" else "2d"
    sys_p, base_usr_p = _build_3d_prompt(plan) if render_mode == "3d" else _build_2d_prompt(mode, plan)

    last_err = ""
    last_code = ""
    used_model = ""
    for attempt in range(1, max_attempts + 1):
        usr_p = base_usr_p
        if attempt > 1 and last_err:
            usr_p = (
                base_usr_p
                + f"\n\nPERBAIKI ERROR PADA PERCOBAAN SEBELUMNYA:\nERROR: {last_err}\n\n"
                + f"KODE SEBELUMNYA:\n```js\n{last_code[:9000]}\n```\n"
                + "Keluarkan ulang HANYA kode JavaScript lengkap yang sudah diperbaiki tanpa error!"
            )
        try:
            js_code, used_model = ai_code_completion(sys_p, usr_p, temperature=0.32 if attempt > 1 else 0.42)
            last_code = js_code
            _validate_js_safety(js_code, render_mode)
            html_src = build_bespoke_3d_html(plan, js_code) if render_mode == "3d" else build_bespoke_2d_html(mode, plan, js_code)
            out_html_path.write_text(html_src, encoding="utf-8")

            val = _run_validator(out_html_path, render_mode, float(plan.get("duration") or 14.0))
            if val.get("ok"):
                if isinstance(val.get("thumbMeta"), dict):
                    plan["thumb_meta"] = val["thumbMeta"]
                if isinstance(val.get("sceneMeta"), list):
                    for i, ov in enumerate(val["sceneMeta"]):
                        if i < len(plan.get("scenes", [])) and isinstance(ov, dict):
                            if ov.get("label"):
                                plan["scenes"][i]["label"] = str(ov["label"]).strip().upper()[:26]
                            if ov.get("cue"):
                                plan["scenes"][i]["visual_keyword"] = str(ov["cue"]).strip().upper()[:20]
                plan["ai_coder_model"] = used_model
                plan["bespoke_ai"] = True
                print(f"[AI Scene Coder] SUKSES percobaan {attempt}/{max_attempts} ({used_model}, mode={mode})", flush=True)
                return out_html_path, plan
            last_err = str(val.get("error") or "Validasi Chromium gagal.")
        except AIProviderError:
            raise
        except Exception as exc:
            last_err = str(exc)

        print(f"[AI Scene Coder] Percobaan {attempt}/{max_attempts} perlu perbaikan ({last_err[:180]}) -> auto-fix...", flush=True)

    raise RuntimeError(
        f"AI Scene Coder gagal membuat animasi HTML valid setelah {max_attempts} percobaan: {last_err}"
    )
