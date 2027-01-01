"""Hybrid Image-per-Shot + 2.5D Parallax Cinema Engine (Style 33).

Setiap shot storyboard mendapat 1 gambar ilustrasi penuh (via cloud image AI
`app/image_gen.py`, atau fallback ilustrasi kaya berlapis berbasis Pillow saat
offline/limit), lalu dihidupkan sebagai film 2.5D parallax 30 FPS di HTML5 Canvas:
  - Kamera dolly/zoom/pan mulus (`smootherstep`) sesuai `cam_motion`
  - Cross-dissolve 0.45s + sapuan cahaya hangat antar shot
  - Partikel atmosfer bokeh 2.5D di foreground (1.8x parallax)
  - Pil judul shot, badge keyword, & subtitle karaoke sinkron kata per kata
"""

from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
import html as _html
import io
import json
import math
import os
import random
import threading
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from .ai_scene_coder import (
    _ASPECT_CANVAS_DIMS,
    _ASPECT_RATIO_MAP,
    _run_validator,
    plan_storyboard_from_voice,
)
from .config import env
from .image_gen import fetch_real_stock_photo, generate_scene_image


_PALETTES = [
    ((22, 101, 178), (112, 198, 250), (255, 224, 130), (24, 72, 118), (249, 115, 22)),
    ((18, 128, 120), (110, 224, 212), (255, 241, 168), (16, 86, 82), (244, 63, 94)),
    ((108, 62, 178), (206, 164, 255), (255, 218, 148), (64, 34, 112), (56, 189, 248)),
    ((196, 86, 48), (255, 196, 134), (255, 244, 196), (118, 46, 28), (14, 165, 233)),
    ((28, 118, 72), (142, 228, 164), (254, 240, 138), (20, 78, 48), (234, 88, 12)),
    ((30, 64, 142), (125, 186, 255), (255, 214, 120), (22, 42, 92), (16, 185, 129)),
]


def _render_fallback_shot_data_uri(
    shot: dict,
    idx: int,
    topic: str,
    width: int = 720,
    height: int = 1280,
) -> str:
    """Bangun ilustrasi 2.5D kaya berlapis (multi-stop gradient, glow, lanskap, & motif topik) via Pillow."""
    w = min(720, max(480, width))
    h = int(round(w * (height / max(1, width))))
    top_c, mid_c, glow_c, fg_c, acc_c = _PALETTES[idx % len(_PALETTES)]
    rng = random.Random(1000 + idx * 97 + sum(ord(ch) for ch in (topic or "")[:16]))

    img = Image.new("RGB", (w, h), top_c)
    draw = ImageDraw.Draw(img, "RGBA")

    # 1. Multi-stop gradient sky/studio backdrop
    for y in range(h):
        t = y / max(1, h - 1)
        if t < 0.62:
            u = t / 0.62
            r = int(top_c[0] * (1 - u) + mid_c[0] * u)
            g = int(top_c[1] * (1 - u) + mid_c[1] * u)
            b = int(top_c[2] * (1 - u) + mid_c[2] * u)
        else:
            u = (t - 0.62) / 0.38
            r = int(mid_c[0] * (1 - u) + fg_c[0] * u)
            g = int(mid_c[1] * (1 - u) + fg_c[1] * u)
            b = int(mid_c[2] * (1 - u) + fg_c[2] * u)
        draw.line([(0, y), (w, y)], fill=(r, g, b, 255))

    # 2. Radiant sun/studio glow behind hero area
    gx = int(w * (0.32 + (idx % 3) * 0.18))
    gy = int(h * (0.30 + (idx % 2) * 0.08))
    max_rad = int(min(w, h) * 0.42)
    for step in range(8, 0, -1):
        rad = int(max_rad * (step / 8.0))
        alpha = int(18 + (9 - step) * 8)
        draw.ellipse([gx - rad, gy - rad, gx + rad, gy + rad], fill=(*glow_c, alpha))

    # 3. Soft drifting clouds / abstract atmospheric ribbons
    for ci in range(4):
        cx = int(w * rng.uniform(0.08, 0.92))
        cy = int(h * rng.uniform(0.14, 0.42))
        cw = int(w * rng.uniform(0.16, 0.30))
        ch = int(cw * 0.36)
        draw.ellipse([cx - cw, cy - ch, cx + cw, cy + ch], fill=(255, 255, 255, 62))
        draw.ellipse([cx - int(cw * 0.65), cy - int(ch * 1.35), cx + int(cw * 0.65), cy + int(ch * 0.45)], fill=(255, 255, 255, 76))

    # 4. Distant layered hills / horizon depth
    horizon_y = int(h * 0.64)
    hill_pts_1 = [(0, h), (0, horizon_y)]
    for x in range(0, w + 40, 40):
        yh = horizon_y + int(math.sin(x * 0.008 + idx * 1.3) * h * 0.045)
        hill_pts_1.append((x, yh))
    hill_pts_1.append((w, h))
    draw.polygon(hill_pts_1, fill=(fg_c[0], fg_c[1], fg_c[2], 150))

    hill_pts_2 = [(0, h), (0, int(h * 0.72))]
    for x in range(0, w + 40, 40):
        yh = int(h * 0.72) + int(math.cos(x * 0.011 + idx * 2.1) * h * 0.038)
        hill_pts_2.append((x, yh))
    hill_pts_2.append((w, h))
    draw.polygon(hill_pts_2, fill=(fg_c[0], fg_c[1], fg_c[2], 235))

    # 5. Stylized architectural / topic centerpiece silhouettes so every shot looks distinct
    cx_h = w // 2
    cy_h = int(h * 0.49)
    hr = int(min(w, h) * 0.23)
    draw.ellipse([cx_h - hr - 18, cy_h - hr - 18, cx_h + hr + 18, cy_h + hr + 18], fill=(255, 255, 255, 36), outline=(255, 255, 255, 110), width=4)
    draw.ellipse([cx_h - hr, cy_h - hr, cx_h + hr, cy_h + hr], fill=(255, 255, 255, 218), outline=(*fg_c, 220), width=5)

    motif = idx % 6
    if motif == 0:
        # Stylized house + rising airflow arrows
        draw.rectangle([cx_h - int(hr * 0.52), cy_h - int(hr * 0.08), cx_h + int(hr * 0.52), cy_h + int(hr * 0.48)], fill=(*acc_c, 235), outline=fg_c, width=4)
        draw.polygon([(cx_h - int(hr * 0.68), cy_h - int(hr * 0.04)), (cx_h, cy_h - int(hr * 0.56)), (cx_h + int(hr * 0.68), cy_h - int(hr * 0.04))], fill=(*fg_c, 245))
        draw.rectangle([cx_h - int(hr * 0.14), cy_h + int(hr * 0.16), cx_h + int(hr * 0.14), cy_h + int(hr * 0.48)], fill=(255, 250, 230, 245))
        draw.rectangle([cx_h - int(hr * 0.40), cy_h + int(hr * 0.05), cx_h - int(hr * 0.20), cy_h + int(hr * 0.24)], fill=(125, 211, 252, 245))
        draw.rectangle([cx_h + int(hr * 0.20), cy_h + int(hr * 0.05), cx_h + int(hr * 0.40), cy_h + int(hr * 0.24)], fill=(125, 211, 252, 245))
    elif motif == 1:
        # Growing bars + trend arrow
        bar_hs = [0.28, 0.48, 0.68, 0.88]
        b_cols = [(56, 189, 248, 245), (250, 204, 21, 245), (249, 115, 22, 245), (16, 185, 129, 245)]
        bw = int(hr * 0.24)
        for bi, bh in enumerate(bar_hs):
            bx = cx_h - int(hr * 0.56) + bi * int(hr * 0.30)
            by_top = cy_h + int(hr * 0.44) - int(hr * 0.88 * bh)
            draw.rounded_rectangle([bx, by_top, bx + bw, cy_h + int(hr * 0.44)], radius=8, fill=b_cols[bi], outline=fg_c, width=3)
    elif motif == 2:
        # Radial sun / energy core with orbiting rings
        draw.ellipse([cx_h - int(hr * 0.36), cy_h - int(hr * 0.36), cx_h + int(hr * 0.36), cy_h + int(hr * 0.36)], fill=(*acc_c, 245), outline=fg_c, width=4)
        for ray in range(12):
            ang = ray * math.tau / 12
            x1 = cx_h + int(math.cos(ang) * hr * 0.46)
            y1 = cy_h + int(math.sin(ang) * hr * 0.46)
            x2 = cx_h + int(math.cos(ang) * hr * 0.66)
            y2 = cy_h + int(math.sin(ang) * hr * 0.66)
            draw.line([(x1, y1), (x2, y2)], fill=(*glow_c, 245), width=8)
    elif motif == 3:
        # City skyline silhouette inside frame
        specs = [(-0.56, 0.54, 0.24), (-0.28, 0.78, 0.26), (0.04, 0.62, 0.22), (0.30, 0.86, 0.26)]
        for sx, sh, sw in specs:
            bx0 = cx_h + int(hr * sx)
            bw0 = int(hr * sw)
            by0 = cy_h + int(hr * 0.48) - int(hr * sh)
            draw.rounded_rectangle([bx0, by0, bx0 + bw0, cy_h + int(hr * 0.48)], radius=6, fill=(*fg_c, 240))
            for wy in range(by0 + 14, cy_h + int(hr * 0.40), 22):
                draw.rectangle([bx0 + 6, wy, bx0 + bw0 - 6, wy + 10], fill=(*glow_c, 220))
    elif motif == 4:
        # Layered globe / cycle rings
        draw.ellipse([cx_h - int(hr * 0.52), cy_h - int(hr * 0.52), cx_h + int(hr * 0.52), cy_h + int(hr * 0.52)], fill=(14, 165, 233, 240), outline=fg_c, width=4)
        draw.ellipse([cx_h - int(hr * 0.28), cy_h - int(hr * 0.36), cx_h + int(hr * 0.08), cy_h - int(hr * 0.02)], fill=(34, 197, 94, 240))
        draw.ellipse([cx_h + int(hr * 0.06), cy_h + int(hr * 0.02), cx_h + int(hr * 0.38), cy_h + int(hr * 0.32)], fill=(22, 163, 74, 240))
        draw.arc([cx_h - int(hr * 0.72), cy_h - int(hr * 0.30), cx_h + int(hr * 0.72), cy_h + int(hr * 0.30)], start=190, end=350, fill=(*acc_c, 245), width=8)
    else:
        # Layered diamond / lightbulb breakthrough emblem
        pts = [(cx_h, cy_h - int(hr * 0.62)), (cx_h + int(hr * 0.52), cy_h), (cx_h, cy_h + int(hr * 0.62)), (cx_h - int(hr * 0.52), cy_h)]
        draw.polygon(pts, fill=(*acc_c, 240), outline=fg_c, width=5)
        draw.ellipse([cx_h - int(hr * 0.20), cy_h - int(hr * 0.20), cx_h + int(hr * 0.20), cy_h + int(hr * 0.20)], fill=(255, 255, 255, 245))

    # 6. Decorative foreground foliage / bokeh orbs for rich parallax depth
    for _ in range(14):
        ox = rng.randint(0, w)
        oy = rng.randint(int(h * 0.10), int(h * 0.88))
        orad = rng.randint(6, 26)
        draw.ellipse([ox - orad, oy - orad, ox + orad, oy + orad], fill=(255, 255, 255, rng.randint(24, 64)))

    # 7. Subtle soft vignette & slight bloom feel
    img = img.filter(ImageFilter.SMOOTH)
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=88)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def _file_to_data_uri(img_path: Path, max_side: int = 900) -> str:
    img = Image.open(img_path).convert("RGB")
    w, h = img.size
    if max(w, h) > max_side:
        scale = max_side / float(max(w, h))
        img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=88)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def _generate_shot_images(
    storyboard: list[dict],
    topic: str,
    out_dir: Path,
    aspect_ratio: str = "9:16",
    allow_cloud: bool = True,
) -> list[dict]:
    """Generate/fallback 1 gambar penuh berkualitas untuk setiap shot storyboard."""
    cv_w, cv_h = _ASPECT_CANVAS_DIMS.get(aspect_ratio, (720, 1280))
    use_cloud = bool(allow_cloud) and os.environ.get("HYBRID_25D_OFFLINE") != "1"
    img_dir = Path(out_dir) / "hybrid_shots"
    img_dir.mkdir(parents=True, exist_ok=True)

    results: dict[int, dict] = {}
    used_urls: set[str] = set()
    used_lock = threading.Lock()
    has_paid_image_api = bool(env("APIMART_API_KEY") or env("FAL_KEY"))
    topic_fallback = ""
    if storyboard:
        topic_fallback = str(storyboard[0].get("search_query_en") or "").strip()
    if not topic_fallback:
        topic_fallback = topic
    ai_failures = [0]
    ai_lock = threading.Lock()

    def _work(idx: int, shot: dict) -> tuple[int, dict]:
        hero = str(shot.get("hero_object") or shot.get("scene_title") or topic)
        props = ", ".join(str(x) for x in (shot.get("props") or [])[:4])
        # Gunakan deskripsi visual murni TANPA menyalin kalimat narasi/judul mentah agar AI tidak mencetak teks rusak di gambar!
        visual_subject = str(shot.get("visual_prompt_en") or "").strip()
        if not visual_subject:
            visual_subject = f"close-up scene showing {hero}" + (f" with {props}" if props else "")
        search_query = str(shot.get("search_query_en") or shot.get("visual_prompt_en") or f"{hero} {topic}").strip()
        prompt = (
            f"Pure visual photography without any typography, showing {visual_subject}. "
            "Dramatic natural lighting, ultra detailed realistic materials, shallow depth of field, "
            "clean vertical cinematic framing, wholesome family-friendly documentary photography."
        )
        data_uri = ""
        source = "illustrated_25d"
        if use_cloud:
            target = img_dir / f"shot_{idx:02d}.jpg"
            with ai_lock:
                try_ai = has_paid_image_api and ai_failures[0] < 2
            if try_ai:
                try:
                    generate_scene_image(
                        {"visual_prompt": prompt, "headline": shot.get("scene_title", ""), "text": ""},
                        target,
                        scene_num=idx + 1,
                        style=33,
                        allow_fallback=False,
                    )
                    if target.exists() and target.stat().st_size > 4000:
                        data_uri = _file_to_data_uri(target)
                        source = "ai_image"
                except Exception as exc:
                    with ai_lock:
                        ai_failures[0] += 1
                    print(f"[Hybrid 2.5D] Shot {idx + 1} AI gagal ({str(exc)[:80]}) -> coba foto realistis gratis", flush=True)
            if not data_uri:
                photo_ok = fetch_real_stock_photo(
                    search_query,
                    target,
                    aspect_ratio=aspect_ratio,
                    used_urls=used_urls,
                    used_lock=used_lock,
                    fallback_query=topic_fallback,
                )
                if photo_ok and target.exists() and target.stat().st_size > 4000:
                    data_uri = _file_to_data_uri(target)
                    source = "real_photo"
                    print(f"[Hybrid 2.5D] Shot {idx + 1} foto realistis OK ({search_query[:40]})", flush=True)
        if not data_uri:
            data_uri = _render_fallback_shot_data_uri(shot, idx, topic, width=cv_w, height=cv_h)
        trans_cycle = ("whip_slide", "zoom_punch", "light_sweep", "cross_dissolve")
        return idx, {
            "shot_id": int(shot.get("shot_id", idx)),
            "start_sec": float(shot.get("start_sec", 0.0)),
            "end_sec": float(shot.get("end_sec", 4.0)),
            "scene_title": str(shot.get("scene_title") or f"SHOT {idx + 1}").upper()[:26],
            "hero_object": str(shot.get("hero_object") or "").upper()[:28],
            "highlight_stat": str(shot.get("highlight_stat") or "").upper()[:18],
            "cam_motion": str(shot.get("cam_motion") or "wide_to_closeup"),
            "transition": trans_cycle[idx % len(trans_cycle)],
            "src": data_uri,
            "source": source,
        }

    if use_cloud and len(storyboard) > 1:
        with ThreadPoolExecutor(max_workers=4) as pool:
            futs = [pool.submit(_work, idx, sh) for idx, sh in enumerate(storyboard[:16])]
            for fut in as_completed(futs):
                idx, item = fut.result()
                results[idx] = item
    else:
        for idx, sh in enumerate(storyboard[:16]):
            k, item = _work(idx, sh)
            results[k] = item

    return [results[i] for i in sorted(results)]


_HYBRID_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title>
<style>
 html,body{margin:0;height:100%;background:#0f172a;font-family:Arial,Helvetica,sans-serif}
 #wrap{height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px}
 canvas{height:min(calc(100vh - 64px),calc(100vw * __AR_H__ / __AR_W__));aspect-ratio:__AR_W__/__AR_H__;background:#1e293b;border-radius:10px;box-shadow:0 8px 40px #000a}
 #ctl{display:flex;gap:10px;align-items:center;width:min(94vw,520px);color:#fff}
 #ctl button{font-size:20px;padding:6px 16px;border:0;border-radius:20px;background:#ffd23f;cursor:pointer;font-weight:bold}
 #ctl input{flex:1;accent-color:#ffd23f}
 body.record #ctl{display:none}
 body.record #wrap{width:100vw;height:100vh;gap:0}
 body.record canvas{width:100vw;height:100vh;max-height:100vh;border-radius:0;box-shadow:none}
</style></head><body>
<div id="wrap"><canvas id="cv" width="__CV_W__" height="__CV_H__"></canvas>
<div id="ctl"><button id="btn">Pause</button><input id="bar" type="range" min="0" max="1000" value="0"><span id="tm">0.0s</span></div></div>
<script>
"use strict";
const DATA = __DATA_JSON__;
const SHOTS = __SHOTS_JSON__;
const SCENES = DATA.scenes || [];
const WORDS = DATA.words || [];
const TOTAL = Math.max(1.5, Number(DATA.duration || 14));
const cv = document.getElementById('cv'), ctx = cv.getContext('2d');
const CW = cv.width, CH = cv.height;
const PALETTE = ['#ffd23f','#7ee081','#6ec6ff','#ff9f68','#f78fb3','#b39dfb'];

window.THUMB_META = __THUMB_META_JSON__;
window.SCENE_META = __SCENE_META_JSON__;

function clamp(v,a,b){return Math.max(a,Math.min(b,v))}
function clamp01(x){return clamp(x,0,1)}
function lerp(a,b,p){return a+(b-a)*p}
function smoother(p){p=clamp01(p);return p*p*p*(p*(p*6-15)+10)}
function pop(p){p=clamp01(p);const c=1.70158;return 1+(c+1)*Math.pow(p-1,3)+c*Math.pow(p-1,2)}
function rr(x,y,w,h,r,fill,stroke,lw){ctx.beginPath();ctx.roundRect(x,y,w,h,r||0);if(fill){ctx.fillStyle=fill;ctx.fill()}if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=lw||4;ctx.stroke()}}

const IMGS = SHOTS.map(s => {
  const img = new Image();
  const entry = { img, ready: false, meta: s };
  return entry;
});

const MOTES = [];
for (let i = 0; i < 28; i++){
  MOTES.push({
    x: ((Math.sin(i * 127.1 + 311.7) * 43758.5453) % 1 + 1) % 1,
    y: ((Math.sin(i * 269.5 + 183.3) * 43758.5453) % 1 + 1) % 1,
    r: 3 + (i % 5) * 2.4,
    sp: 0.025 + (i % 4) * 0.014,
    ph: i * 1.13
  });
}

function shotIndexAt(t){
  for (let i = SHOTS.length - 1; i >= 0; i--){
    if (t >= Number(SHOTS[i].start_sec || 0)) return i;
  }
  return 0;
}

function voiceEnergy(t){
  for (let i = 0; i < WORDS.length; i++){
    const w = WORDS[i];
    const st = Number(w.start || 0), en = Number(w.end || st + 0.18);
    if (t >= st - 0.04 && t <= en + 0.05){
      const u = clamp01((t - st) / Math.max(0.08, en - st));
      return Math.sin(u * Math.PI) * 0.85 + 0.15;
    }
  }
  return 0.0;
}

function drawCoverParallax(entry, sp, alpha, motionOverride, pulseScale, extraDx){
  if (!entry || !entry.ready || !entry.img || !entry.img.naturalWidth) return { dx: 0, dy: 0 };
  const img = entry.img;
  const u = smoother(sp);
  const motion = String(motionOverride || entry.meta.cam_motion || 'wide_to_closeup');
  let sc = 1.08, px = 0, py = 0;
  if (motion === 'closeup_to_wide'){
    sc = lerp(1.24, 1.06, u);
    px = lerp(0.02, -0.015, u);
    py = lerp(-0.02, 0.01, u);
  } else if (motion === 'pan_left_zoom'){
    sc = lerp(1.12, 1.24, u);
    px = lerp(0.048, -0.048, u);
    py = lerp(0.01, -0.01, u);
  } else if (motion === 'pan_right_zoom'){
    sc = lerp(1.12, 1.24, u);
    px = lerp(-0.048, 0.048, u);
    py = lerp(-0.01, 0.01, u);
  } else if (motion === 'orbit_focus'){
    sc = 1.15 + 0.07 * Math.sin(sp * Math.PI);
    px = Math.sin(sp * Math.PI * 2) * 0.030;
    py = Math.cos(sp * Math.PI * 2) * 0.018;
  } else {
    sc = lerp(1.06, 1.24, u);
    px = lerp(-0.018, 0.018, u);
    py = lerp(0.016, -0.022, u);
  }
  sc *= (pulseScale || 1.0);
  const cover = Math.max(CW / img.naturalWidth, CH / img.naturalHeight) * sc;
  const dw = img.naturalWidth * cover;
  const dh = img.naturalHeight * cover;
  const maxOx = Math.max(0, (dw - CW) * 0.5);
  const maxOy = Math.max(0, (dh - CH) * 0.5);
  const dx = clamp(px * CW, -maxOx, maxOx) + (extraDx || 0);
  const dy = clamp(py * CH, -maxOy, maxOy);
  ctx.save();
  ctx.globalAlpha = clamp01(alpha);
  ctx.drawImage(img, (CW - dw) * 0.5 + dx, (CH - dh) * 0.5 + dy, dw, dh);
  ctx.restore();
  return { dx, dy };
}

function drawAtmosphere(t, pOffset){
  // Subtle cinematic edge vignette & warm top rim glow
  const rim = ctx.createRadialGradient(CW * 0.5, CH * 0.25, CW * 0.05, CW * 0.5, CH * 0.4, Math.max(CW, CH) * 0.72);
  rim.addColorStop(0, 'rgba(255,244,200,0.08)');
  rim.addColorStop(0.7, 'rgba(15,23,42,0.0)');
  rim.addColorStop(1, 'rgba(7,14,28,0.34)');
  ctx.fillStyle = rim;
  ctx.fillRect(0, 0, CW, CH);
  // Foreground bokeh light motes moving at 1.8x parallax speed
  for (let i = 0; i < MOTES.length; i++){
    const m = MOTES[i];
    const mx = (((m.x * CW - pOffset.dx * 1.8 + Math.sin(t * 0.7 + m.ph) * 28) % CW) + CW) % CW;
    const my = (((m.y * CH - t * m.sp * CH - pOffset.dy * 1.8) % CH) + CH) % CH;
    const a = 0.16 + 0.18 * (0.5 + 0.5 * Math.sin(t * 2.2 + m.ph));
    ctx.beginPath();
    ctx.arc(mx, my, m.r, 0, Math.PI * 2);
    ctx.fillStyle = 'rgba(255,250,220,' + a.toFixed(3) + ')';
    ctx.fill();
  }
}

function drawLabelAndCue(shot, idx, t){
  const startT = Number(shot.start_sec || 0);
  const s = 0.82 + 0.18 * Math.min(1.12, pop((t - startT) / 0.34));
  const isWide = CW > CH;
  const uiS = Math.min(CW, CH) / 720;
  const label = String(shot.scene_title || ('SHOT ' + (idx + 1))).toUpperCase().slice(0, 26);
  ctx.save();
  ctx.translate(CW / 2, isWide ? Math.round(52 * uiS) : Math.round(92 * uiS));
  ctx.scale(s, s);
  const fs = Math.round((label.length > 18 ? 32 : 38) * uiS * (isWide ? 0.78 : 1.0));
  ctx.font = 'bold ' + fs + 'px Arial';
  const padX = Math.round(58 * uiS * (isWide ? 0.78 : 1.0));
  const pillH = Math.round(62 * uiS * (isWide ? 0.76 : 1.0));
  const w = Math.min(CW * 0.9, ctx.measureText(label).width + padX);
  rr(-w/2 + 4*uiS, -pillH/2 + 5*uiS, w, pillH, pillH/2, 'rgba(0,0,0,0.34)');
  rr(-w/2, -pillH/2, w, pillH, pillH/2, PALETTE[idx % PALETTE.length], '#161616', Math.max(2, 5*uiS));
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.fillStyle = '#161616'; ctx.fillText(label, 0, 2*uiS);
  ctx.restore();

  const cue = String(shot.hero_object || '').toUpperCase().slice(0, 20);
  if (cue){
    const cs = 0.76 + 0.24 * Math.min(1.1, pop((t - startT - 0.12) / 0.32));
    const cfs = Math.round((isWide ? 20 : 24) * uiS);
    ctx.font = 'bold ' + cfs + 'px Arial';
    const cw = Math.min(CW * 0.56, ctx.measureText(cue).width + 38 * uiS);
    const ch = Math.round(42 * uiS);
    const cx = idx % 2 === 0 ? CW - cw/2 - 30*uiS : cw/2 + 30*uiS;
    const cy = isWide ? Math.round(112 * uiS) : Math.round(166 * uiS);
    ctx.save();
    ctx.translate(cx, cy + Math.sin(t * 3.1 + idx) * 4 * uiS);
    ctx.rotate((idx % 2 === 0 ? 0.04 : -0.04));
    ctx.scale(cs, cs);
    rr(-cw/2 + 3*uiS, -ch/2 + 4*uiS, cw, ch, ch/2, 'rgba(0,0,0,0.28)');
    rr(-cw/2, -ch/2, cw, ch, ch/2, '#ffffff', '#161616', Math.max(2, 3.5*uiS));
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillStyle = '#0f172a'; ctx.fillText(cue, 0, 1*uiS);
    ctx.restore();
  }

  // Interactive shot counter pill (e.g. "03 / 14")
  const counterTxt = String(idx + 1).padStart(2, '0') + ' / ' + String(SHOTS.length).padStart(2, '0');
  const cntFs = Math.round((isWide ? 18 : 21) * uiS);
  const cntX = 26 * uiS, cntY = isWide ? 24 * uiS : 28 * uiS;
  rr(cntX, cntY, Math.round(92 * uiS), Math.round(34 * uiS), 17 * uiS, 'rgba(10,14,26,0.68)', 'rgba(255,255,255,0.45)', Math.max(1.5, 2*uiS));
  ctx.font = 'bold ' + cntFs + 'px Arial';
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.fillStyle = '#ffd23f';
  ctx.fillText(counterTxt, cntX + Math.round(46 * uiS), cntY + Math.round(17 * uiS));

  // Interactive 7-bar voice-synced waveform indicator (top right)
  const ve = voiceEnergy(t);
  const wfRight = CW - 28 * uiS;
  const wfCy = isWide ? 41 * uiS : 45 * uiS;
  const barW = Math.max(3, Math.round(5 * uiS));
  const barGap = Math.max(3, Math.round(5 * uiS));
  for (let b = 0; b < 7; b++){
    const wave = 0.35 + 0.65 * Math.abs(Math.sin(t * (9.0 + b * 1.7) + b * 0.9));
    const bh = Math.round((6 + ve * 22 * wave) * uiS);
    const bx = wfRight - (7 - b) * (barW + barGap);
    rr(bx, wfCy - bh / 2, barW, bh, barW / 2, ve > 0.1 ? '#ffd23f' : 'rgba(255,255,255,0.55)');
  }

  // Animated Stat / Highlight Callout Card when shot mentions numbers/metrics
  const statTxt = String(shot.highlight_stat || '').trim();
  if (statTxt){
    const ss = 0.72 + 0.28 * Math.min(1.14, pop((t - startT - 0.18) / 0.36));
    const sfs = Math.round((isWide ? 28 : 34) * uiS);
    ctx.font = '900 ' + sfs + 'px Arial';
    const sw = Math.min(CW * 0.62, ctx.measureText(statTxt).width + 44 * uiS);
    const sh = Math.round(58 * uiS);
    const sx = idx % 2 === 0 ? sw/2 + 30*uiS : CW - sw/2 - 30*uiS;
    const sy = isWide ? Math.round(188 * uiS) : Math.round(252 * uiS);
    ctx.save();
    ctx.translate(sx, sy);
    ctx.scale(ss, ss);
    rr(-sw/2 + 4*uiS, -sh/2 + 5*uiS, sw, sh, 16*uiS, 'rgba(0,0,0,0.36)');
    rr(-sw/2, -sh/2, sw, sh, 16*uiS, '#e4572e', '#ffffff', Math.max(2, 4*uiS));
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillStyle = '#ffffff';
    ctx.fillText(statTxt, 0, 1*uiS);
    ctx.restore();
  }
}

function drawSub(tNow){
  let sc = SCENES[0] || { text: '' };
  for (let i = SCENES.length - 1; i >= 0; i--){
    if (tNow >= Number(SCENES[i].start || 0)){ sc = SCENES[i]; break; }
  }
  const words = String(sc.sub || sc.text || '').split(/\s+/).filter(Boolean);
  if (!words.length) return;
  const sp = clamp01((tNow - Number(sc.start || 0)) / Math.max(0.3, Number(sc.dur || 2)));
  let active = Math.min(words.length - 1, Math.floor(sp * words.length));
  if (WORDS && WORDS.length){
    for (let wi = 0; wi < WORDS.length; wi++){
      if (tNow >= WORDS[wi].start - 0.03 && tNow <= WORDS[wi].end + 0.08){
        const wLow = String(WORDS[wi].word || '').toLowerCase().replace(/[^a-z0-9]/g, '');
        if (wLow){
          const est = Math.round(sp * Math.max(0, words.length - 1));
          let best = -1, bestDist = 999;
          for (let j = 0; j < words.length; j++){
            const jLow = words[j].toLowerCase().replace(/[^a-z0-9]/g, '');
            if (jLow === wLow && Math.abs(j - est) < bestDist){ best = j; bestDist = Math.abs(j - est); }
          }
          if (best >= 0) active = best;
        }
        break;
      }
    }
  }
  const isWide = CW > CH;
  const uiS = Math.min(CW, CH) / 720;
  const fs = Math.round((isWide ? 30 : 40) * uiS);
  const gap = Math.round((isWide ? 10 : 13) * uiS);
  const maxW = isWide ? CW * 0.80 : CW * 0.84;
  ctx.font = 'bold ' + fs + 'px Arial';
  const lines = []; let cur = [];
  words.forEach((w, i) => {
    const test = cur.concat([[w, i]]).map(o => o[0]).join(' ');
    if (ctx.measureText(test).width > maxW && cur.length){ lines.push(cur); cur = [[w, i]]; }
    else cur.push([w, i]);
  });
  if (cur.length) lines.push(cur);
  const lh = Math.round(fs * 1.35), padV = Math.round(fs * 0.85);
  const boxH = lines.length * lh + padV;
  const boxY = CH - Math.round((isWide ? 28 : 70) * uiS) - boxH;
  const boxX = isWide ? CW * 0.08 : 36 * uiS;
  const boxW = CW - boxX * 2;
  rr(boxX, boxY, boxW, boxH, Math.round(24 * uiS), 'rgba(10,14,26,0.78)');
  lines.forEach((ln, li) => {
    const widths = ln.map(o => ctx.measureText(o[0]).width);
    const tot = widths.reduce((a, b) => a + b, 0) + (ln.length - 1) * gap;
    let x = (CW - tot) / 2;
    const y = boxY + padV * 0.52 + li * lh + lh / 2 - Math.round(fs * 0.14);
    ln.forEach((o, wi) => {
      const w = widths[wi];
      if (o[1] === active) rr(x - 6*uiS, y - fs*0.65, w + 12*uiS, fs*1.3, 10*uiS, '#ffd23f');
      ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
      ctx.font = 'bold ' + fs + 'px Arial';
      ctx.fillStyle = o[1] === active ? '#161616' : '#fff';
      ctx.fillText(o[0], x, y);
      x += w + gap;
    });
  });
}

let curT = 0, playing = true, lastTs = null;
function render(t){
  curT = clamp(t, 0, TOTAL - 0.001);
  ctx.clearRect(0, 0, CW, CH);
  if (!SHOTS.length) return;
  const si = shotIndexAt(curT);
  const shot = SHOTS[si];
  const dur = Math.max(0.5, Number(shot.end_sec || TOTAL) - Number(shot.start_sec || 0));
  const sp = clamp01((curT - Number(shot.start_sec || 0)) / dur);
  const dt = curT - Number(shot.start_sec || 0);
  const transDur = 0.42;
  const ve = voiceEnergy(curT);
  const pulseSc = 1.0 + ve * 0.012;
  const transKind = String(shot.transition || 'cross_dissolve');
  let pOff = { dx: 0, dy: 0 };
  if (si > 0 && dt >= 0 && dt < transDur){
    const k = smoother(dt / transDur);
    if (transKind === 'whip_slide'){
      drawCoverParallax(IMGS[si - 1], 1.0, 1.0 - k * 0.35, null, 1.0, -k * CW * 0.85);
      pOff = drawCoverParallax(IMGS[si], sp, 1.0, null, pulseSc, (1.0 - k) * CW * 0.85);
      ctx.fillStyle = 'rgba(255,255,255,' + ((1 - Math.abs(k * 2 - 1)) * 0.22).toFixed(3) + ')';
      ctx.fillRect(0, 0, CW, CH);
    } else if (transKind === 'zoom_punch'){
      drawCoverParallax(IMGS[si - 1], 1.0, 1.0 - k, null, 1.0 + k * 0.16, 0);
      pOff = drawCoverParallax(IMGS[si], sp, k, null, pulseSc * lerp(1.16, 1.0, k), 0);
    } else if (transKind === 'light_sweep'){
      drawCoverParallax(IMGS[si - 1], 1.0, 1.0, null, 1.0, 0);
      pOff = drawCoverParallax(IMGS[si], sp, k, null, pulseSc, 0);
      const lx = lerp(-CW * 0.4, CW * 1.4, k);
      const sw = ctx.createLinearGradient(lx - CW * 0.28, 0, lx + CW * 0.28, 0);
      sw.addColorStop(0, 'rgba(255,248,210,0)');
      sw.addColorStop(0.5, 'rgba(255,248,210,0.34)');
      sw.addColorStop(1, 'rgba(255,248,210,0)');
      ctx.fillStyle = sw;
      ctx.fillRect(0, 0, CW, CH);
    } else {
      drawCoverParallax(IMGS[si - 1], 1.0, 1.0, null, 1.0, 0);
      pOff = drawCoverParallax(IMGS[si], sp, k, null, pulseSc, 0);
    }
  } else {
    pOff = drawCoverParallax(IMGS[si], sp, 1.0, null, pulseSc, 0);
  }
  drawAtmosphere(curT, pOff);
  if (!document.body.classList.contains('thumb-clean')){
    drawLabelAndCue(shot, si, curT);
    drawSub(curT);
    rr(0, 0, CW * (curT / TOTAL), Math.max(6, Math.round(8 * Math.min(CW, CH) / 720)), 0, '#ffd23f');
  }
  const barEl = document.getElementById('bar');
  const tmEl = document.getElementById('tm');
  if (barEl) barEl.value = Math.round(curT / TOTAL * 1000);
  if (tmEl) tmEl.textContent = curT.toFixed(1) + 's';
}

function seek(t){ render(t); return curT; }
window.seek = seek;
window.play = () => setPlay(true);
window.pause = () => setPlay(false);
window.__animReady = false;
function frame(ts){
  if (lastTs === null) lastTs = ts;
  const dt = (ts - lastTs) / 1000;
  lastTs = ts;
  if (playing){ let nt = curT + dt; if (nt >= TOTAL) nt = 0; render(nt); }
  requestAnimationFrame(frame);
}
const btn = document.getElementById('btn');
function setPlay(v){ playing = v; if (btn) btn.textContent = v ? 'Pause' : 'Play'; }
if (btn) btn.onclick = () => setPlay(!playing);
const bar = document.getElementById('bar');
if (bar) bar.oninput = e => { setPlay(false); render(e.target.value / 1000 * TOTAL); };
const q = new URLSearchParams(location.search);
if (q.has('record')){ document.body.classList.add('record'); setPlay(false); }

Promise.all(IMGS.map(entry => new Promise(resolve => {
  entry.img.onload = () => { entry.ready = true; resolve(); };
  entry.img.onerror = () => { entry.ready = false; resolve(); };
  entry.img.src = entry.meta.src;
  if (entry.img.complete && entry.img.naturalWidth > 0){ entry.ready = true; resolve(); }
}))).then(() => {
  if (q.has('t')){ setPlay(false); render(parseFloat(q.get('t')) || 0); } else render(0);
  window.__animReady = true;
  if (!q.has('record')) requestAnimationFrame(frame);
});
</script></body></html>
"""


def build_hybrid_25d_html(
    plan: dict,
    out_html_path: Path,
    *,
    out_dir: Path | None = None,
    allow_cloud: bool = True,
) -> tuple[Path, dict]:
    """Bangun 1 file HTML Hybrid Image-per-Shot + 2.5D Parallax Cinema mandiri (Style 33)."""
    out_html_path = Path(out_html_path)
    out_html_path.parent.mkdir(parents=True, exist_ok=True)
    work_dir = Path(out_dir) if out_dir is not None else out_html_path.parent
    ar_key = str(plan.get("aspect_ratio") or "9:16").strip()
    ar_w, ar_h = _ASPECT_RATIO_MAP.get(ar_key, (9, 16))
    cv_w, cv_h = _ASPECT_CANVAS_DIMS.get(ar_key, (720, 1280))

    storyboard = plan_storyboard_from_voice(plan, "html_hybrid_25d")
    topic = str(plan.get("topic") or plan.get("title") or "Edukasi")
    shots = _generate_shot_images(storyboard, topic, work_dir, aspect_ratio=ar_key, allow_cloud=allow_cloud)
    # Pastikan shot terakhir menutupi penuh durasi total
    total_dur = float(plan.get("duration") or 14.0)
    if shots:
        shots[0]["start_sec"] = 0.0
        shots[-1]["end_sec"] = max(shots[-1]["end_sec"], total_dur)

    title = str(plan.get("title") or topic)
    words_t = [w for w in title.replace("?", "").replace("!", "").split() if len(w) >= 2]
    line1 = " ".join(words_t[:2]).upper()[:18] or "FAKTA UNIK"
    line2 = " ".join(words_t[2:4]).upper()[:18] or (shots[0]["scene_title"] if shots else "TERUNGKAP")
    thumb_meta = {
        "line1": line1,
        "line2": line2,
        "hook": title[:34],
        "stat": "",
    }
    scene_meta = []
    scenes = plan.get("scenes") or []
    for i, sc in enumerate(scenes):
        sid = int(sc.get("shot_id", min(i, max(0, len(shots) - 1)))) if shots else 0
        sh = shots[min(sid, len(shots) - 1)] if shots else {}
        scene_meta.append({
            "label": sh.get("scene_title") or str(sc.get("label") or f"SHOT {i + 1}"),
            "cue": sh.get("hero_object") or str(sc.get("visual_keyword") or ""),
        })

    html_src = (
        _HYBRID_HTML_TEMPLATE
        .replace("__TITLE__", _html.escape(title))
        .replace("__AR_W__", str(ar_w))
        .replace("__AR_H__", str(ar_h))
        .replace("__CV_W__", str(cv_w))
        .replace("__CV_H__", str(cv_h))
        .replace("__DATA_JSON__", json.dumps(plan, ensure_ascii=False).replace("</", "<\\/"))
        .replace("__SHOTS_JSON__", json.dumps(shots, ensure_ascii=False).replace("</", "<\\/"))
        .replace("__THUMB_META_JSON__", json.dumps(thumb_meta, ensure_ascii=False).replace("</", "<\\/"))
        .replace("__SCENE_META_JSON__", json.dumps(scene_meta, ensure_ascii=False).replace("</", "<\\/"))
    )
    out_html_path.write_text(html_src, encoding="utf-8")

    val = _run_validator(out_html_path, "2d", total_dur)
    if not val.get("ok"):
        print(f"[Hybrid 2.5D] Peringatan validator: {val.get('error')}", flush=True)

    plan["thumb_meta"] = thumb_meta
    plan["bespoke_ai"] = True
    plan["ai_coder_model"] = "hybrid-2.5d-cinema"
    n_ai = sum(1 for s in shots if s.get("source") == "ai_image")
    n_photo = sum(1 for s in shots if s.get("source") == "real_photo")
    n_fb = len(shots) - n_ai - n_photo
    print(f"[Hybrid 2.5D] Siap {len(shots)} shot ({n_ai} AI image, {n_photo} real photo, {n_fb} illustrated 2.5D)", flush=True)
    return out_html_path, plan
