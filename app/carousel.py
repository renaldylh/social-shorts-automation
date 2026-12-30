"""Modul Multi-Format Photo Carousel 3D Diorama (Gaya animasi-diorama-tanah-l.html).

Menghasilkan 6 slide vertikal 1080x1920 (PNG) memakai Three.js 3D Diorama yang sama dengan
Studio Animasi HTML (`app/html_studio.py`), lengkap dengan:
  - 6 sudut kamera 3D & zoom berbeda (overview, highlight, flow path, cutaway, dusk, night)
  - Label pil bulat putih di atas & kartu frosted glass modern di bawah (terang siang / gelap malam)
  - 6 titik progres & tombol geser CTA
  - Fallback Pillow terang modern jika `use_3d=False` atau Chromium tidak tersedia.
"""

from __future__ import annotations

import html as _html
import json
import shutil
import subprocess
from pathlib import Path
from typing import List

from PIL import Image, ImageDraw, ImageFont

from .config import ROOT
from .html_studio import (
    THREE_JS_PATH,
    _detect_diorama_subtheme,
    _detect_diorama_world,
    _guess_3d_kit_from_text,
    build_diorama_world_js,
)

CAPTURE_SLIDES_SCRIPT = ROOT / "remotion_engine" / "capture_html_slides.mjs"

SLIDE_ACCENTS = ["#e4572e", "#0e9594", "#2563eb", "#d97706", "#16a34a", "#7b5ea7"]


def _resolve_carousel_dir(out_dir: Path) -> Path:
    """Terima baik folder paket video (`out_dir`) maupun langsung `out_dir/carousel`."""
    p = Path(out_dir)
    carousel_dir = p if p.name == "carousel" else (p / "carousel")
    carousel_dir.mkdir(parents=True, exist_ok=True)
    return carousel_dir


def _clean_text(text: str, max_chars: int = 220) -> str:
    s = " ".join(str(text or "").split()).strip()
    if len(s) > max_chars:
        cut = s[:max_chars].rsplit(" ", 1)[0].rstrip(".,;:")
        s = cut + "..."
    return s


def _make_short_pill(title: str, fallback: str) -> str:
    words = [w.strip(".,!?:;\"'()") for w in str(title or "").split() if w.strip(".,!?:;\"'()")]
    if words:
        return " ".join(words[:3]).upper()[:24]
    return fallback


def _camera_presets_for_world(world: str, subtheme: str) -> list[dict]:
    """6 pose kamera & state diorama 3D (target.y sedikit diturunkan agar hero di atas kartu)."""
    if world == "science_lab" and subtheme == "battery":
        return [
            {"cam": [30, 31, 36, 0.2, -1.6, -0.4], "focus": None, "lift": 0.0, "path": False, "night": 0.0, "warn": 0.0, "darkCard": False},
            {"cam": [18, 26, 25, 0.8, -1.2, 0.2], "focus": [0.8, 2.35, 1.35, 2.1], "lift": 0.0, "path": False, "night": 0.0, "warn": 0.0, "darkCard": False},
            {"cam": [-30, 28, 26, -1.8, -1.1, 0.5], "focus": [-6.8, 3.4, 2.2, 1.8], "lift": 0.0, "path": True, "night": 0.0, "warn": 0.0, "darkCard": False},
            {"cam": [22, 36, 27, 0.8, -0.5, -0.2], "focus": [-0.8, 2.55, -0.2, 2.4], "lift": 1.0, "path": True, "night": 0.08, "warn": 0.92, "darkCard": False},
            {"cam": [-22, 27, 29, 0.2, -1.2, -0.3], "focus": None, "lift": 0.22, "path": False, "night": 0.52, "warn": 0.0, "darkCard": True},
            {"cam": [34, 27, 33, 0.4, -1.3, -0.3], "focus": None, "lift": 0.35, "path": True, "night": 0.95, "warn": 0.0, "darkCard": True},
        ]
    if world == "city_traffic":
        return [
            {"cam": [36, 30, 38, 0.0, -1.8, 1.5], "focus": None, "lift": 0.0, "path": False, "night": 0.0, "warn": 0.0, "darkCard": False},
            {"cam": [16, 20, 26, 0.0, -0.6, 6.2], "focus": [0.0, 5.2, 6.4, 3.2], "lift": 0.0, "path": False, "night": 0.0, "warn": 0.0, "darkCard": False},
            {"cam": [-32, 26, 30, 0.0, -0.8, 6.0], "focus": None, "lift": 0.0, "path": True, "night": 0.0, "warn": 0.0, "darkCard": False},
            {"cam": [26, 40, 30, 0.5, -0.5, 2.0], "focus": [0.5, 6.0, -3.5, 2.8], "lift": 0.6, "path": True, "night": 0.1, "warn": 0.0, "darkCard": False},
            {"cam": [-28, 24, 34, 0.0, -1.2, 3.0], "focus": None, "lift": 0.0, "path": False, "night": 0.52, "warn": 0.0, "darkCard": True},
            {"cam": [38, 25, 36, 0.0, -1.4, 2.0], "focus": None, "lift": 0.0, "path": True, "night": 0.95, "warn": 0.0, "darkCard": True},
        ]
    if world == "nature_world":
        return [
            {"cam": [36, 30, 32, 0.0, -1.2, -0.5], "focus": None, "lift": 0.0, "path": False, "night": 0.0, "warn": 0.0, "darkCard": False},
            {"cam": [18, 24, 24, 1.5, -0.5, 0.4], "focus": [2.2, 4.4, 0.6, 2.4], "lift": 0.0, "path": False, "night": 0.0, "warn": 0.0, "darkCard": False},
            {"cam": [-30, 28, 26, -0.6, -0.6, -0.8], "focus": None, "lift": 0.0, "path": True, "night": 0.0, "warn": 0.0, "darkCard": False},
            {"cam": [22, 38, 24, -1.0, 0.0, -1.2], "focus": [-2.2, 6.6, -2.5, 2.5], "lift": 0.0, "path": False, "night": 0.08, "warn": 0.0, "darkCard": False},
            {"cam": [-26, 25, 30, 0.0, -1.0, -0.5], "focus": None, "lift": 0.0, "path": False, "night": 0.52, "warn": 0.0, "darkCard": True},
            {"cam": [36, 26, 30, 0.0, -1.1, -0.5], "focus": None, "lift": 0.0, "path": False, "night": 0.95, "warn": 0.0, "darkCard": True},
        ]
    if world == "dynamic_3d":
        return [
            {"cam": [24, 24, 24, 0.0, 2.0, 0.0], "focus": None, "lift": 0.0, "path": False, "night": 0.0, "warn": 0.0, "darkCard": False},
            {"cam": [-18, 18, 17, 0.0, 2.4, 0.0], "focus": None, "lift": 0.0, "path": False, "night": 0.0, "warn": 0.0, "darkCard": False},
            {"cam": [36, 30, 22, 0.0, 2.0, 0.0], "focus": None, "lift": 0.0, "path": False, "night": 0.0, "warn": 0.0, "darkCard": False},
            {"cam": [-32, 34, 20, 0.0, 2.2, 0.0], "focus": None, "lift": 0.0, "path": False, "night": 0.0, "warn": 0.0, "darkCard": False},
            {"cam": [16, 16, 18, 0.0, 2.5, 0.0], "focus": None, "lift": 0.0, "path": False, "night": 0.0, "warn": 0.0, "darkCard": True},
            {"cam": [-26, 26, 23, 0.0, 2.1, 0.0], "focus": None, "lift": 0.0, "path": False, "night": 0.0, "warn": 0.0, "darkCard": True},
        ]
    # architecture (Tanah Bentuk L — DNA animasi-diorama-tanah-l.html)
    return [
        {"cam": [36, 30, 36, 0.8, -1.6, 0.4], "focus": None, "lift": 0.0, "path": False, "night": 0.0, "warn": 0.0, "darkCard": False},
        {"cam": [22, 22, 23, 2.6, -0.2, 5.2], "focus": [2.8, 5.2, 5.2, 2.4], "lift": 0.0, "path": False, "night": 0.0, "warn": 0.0, "darkCard": False},
        {"cam": [-24, 28, 26, 0.2, -0.6, 3.0], "focus": None, "lift": 0.0, "path": True, "night": 0.0, "warn": 0.0, "darkCard": False},
        {"cam": [26, 40, 24, 2.5, 0.2, -2.2], "focus": [2.75, 5.4, -4.6, 2.4], "lift": 1.0, "path": False, "night": 0.08, "warn": 0.0, "darkCard": False},
        {"cam": [-28, 26, 30, 1.2, -1.0, 0.4], "focus": None, "lift": 0.22, "path": True, "night": 0.52, "warn": 0.0, "darkCard": True},
        {"cam": [38, 26, 34, 1.0, -1.2, 0.4], "focus": None, "lift": 0.0, "path": False, "night": 0.95, "warn": 0.0, "darkCard": True},
    ]


def _build_slides_content(title: str, script_data: dict, world: str, subtheme: str) -> list[dict]:
    hook = _clean_text(script_data.get("hook") or title, 165)
    facts = script_data.get("facts") if isinstance(script_data.get("facts"), list) else []
    fact_1 = _clean_text(
        facts[0] if len(facts) > 0 else "Hal ini sering dianggap sepele, padahal sangat menentukan hasil akhir.",
        175,
    )
    fact_2 = _clean_text(
        facts[1] if len(facts) > 1 else "Komponen bagian dalamnya bekerja mengikuti prinsip sains dan tata letak yang presisi.",
        175,
    )
    twist = _clean_text(script_data.get("twist") or "Banyak orang salah kaprah soal bagian paling pentingnya.", 175)
    closing = _clean_text(script_data.get("closing") or "Terapkan langkah sederhana ini agar hasilnya lebih maksimal!", 170)

    short_topic = _make_short_pill(title, "FAKTA 3D")
    poses = _camera_presets_for_world(world, subtheme)

    raw_slides = [
        {
            "pill": short_topic,
            "tag": "TAHUKAH KAMU?",
            "headline": _clean_text(title, 72),
            "body": hook,
            "cta": "GESER UNTUK BUKTI  ->",
        },
        {
            "pill": "PENGAMATAN",
            "tag": "LAPIS 01: FAKTA AWAL",
            "headline": "Apa yang Terjadi Sebenarnya?",
            "body": fact_1,
            "cta": "LANJUT KE MEKANISME  ->",
        },
        {
            "pill": "CARA KERJA",
            "tag": "LAPIS 02: MEKANISME",
            "headline": "Prinsip di Baliknya",
            "body": fact_2,
            "cta": "LIHAT CUTAWAY 3D  ->",
        },
        {
            "pill": "FAKTA PEMBALIK",
            "tag": "CUTAWAY 3D: TWIST",
            "headline": "90% Orang Salah Paham!",
            "body": twist,
            "cta": "SIMAK KESIMPULAN  ->",
        },
        {
            "pill": "KESIMPULAN",
            "tag": "SOLUSI UTAMA",
            "headline": "Pelajaran Penting",
            "body": closing,
            "cta": "PENDAPATMU?  ->",
        },
        {
            "pill": "DISKUSI",
            "tag": "SIMPAN & BAGIKAN",
            "headline": "Bagaimana Menurutmu?",
            "body": "Baru tahu fakta ini? Tulis pengalamanmu di komentar. Simpan postingan ini agar mudah dicek lagi nanti.",
            "cta": "FOLLOW UNTUK FAKTA HARIAN",
        },
    ]

    slides = []
    for i, (s, p) in enumerate(zip(raw_slides, poses)):
        item = dict(s)
        item.update(p)
        item["accent"] = SLIDE_ACCENTS[i % len(SLIDE_ACCENTS)]
        item["index"] = i
        slides.append(item)
    return slides


def build_carousel_3d_html(out_html: Path, title: str, script_data: dict) -> Path:
    """Bangun 1 file HTML mandiri Carousel 3D Diorama (6 slide interaktif & siap rekam PNG)."""
    out_html = Path(out_html)
    out_html.parent.mkdir(parents=True, exist_ok=True)

    topic_hint = f"{title} {script_data.get('hook', '')} {script_data.get('script', '')[:120]}"
    world = _detect_diorama_world(topic_hint)
    subtheme = _detect_diorama_subtheme(topic_hint)
    slides = _build_slides_content(title, script_data, world, subtheme)

    three_code = THREE_JS_PATH.read_text(encoding="utf-8") if THREE_JS_PATH.exists() else ""
    world_js = build_diorama_world_js()
    data = {
        "title": title,
        "world": world,
        "subtheme": subtheme,
        "kit": _guess_3d_kit_from_text(topic_hint, 0, 1, set()),
        "slides": slides,
    }
    data_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    safe_title = _html.escape(str(title))
    first = slides[0]

    html_src = f"""<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Carousel 3D — {safe_title}</title>
<style>
  * {{ box-sizing: border-box; -webkit-tap-highlight-color: transparent; }}
  html, body {{ margin: 0; height: 100%; }}
  body {{
    min-height: 100dvh; display: grid; place-items: center; overflow: hidden;
    background: #0b1920;
    font-family: ui-rounded, "SF Pro Rounded", "Segoe UI", system-ui, Arial, sans-serif;
  }}
  .stage {{
    position: relative; overflow: hidden; background: #aee2ff;
    width: min(100vw, calc(100dvh * 9 / 16));
    height: min(100dvh, calc(100vw * 16 / 9));
    container-type: inline-size;
    box-shadow: 0 24px 70px rgba(0,0,0,.55);
  }}
  .stage canvas {{ position: absolute; inset: 0; width: 100%; height: 100%; display: block; }}
  .vignette {{
    position: absolute; inset: 0; pointer-events: none; z-index: 2;
    background: radial-gradient(120% 85% at 50% 38%, transparent 56%, rgba(8,22,34,.26) 100%);
  }}
  .top-bar {{
    position: absolute; top: 3.1%; left: 4.5%; right: 4.5%; z-index: 5;
    display: flex; align-items: center; justify-content: space-between; gap: 12px; pointer-events: none;
  }}
  .pill {{
    font-weight: 900; letter-spacing: .02em;
    font-size: clamp(16px, 4.9cqw, 52px); line-height: 1.05; color: #fff;
    background: #e4572e; border: .72cqw solid rgba(255,255,255,.96); border-radius: 999px;
    padding: .30em .72em .33em; max-width: 78%;
    text-shadow: 0 2px 0 rgba(0,0,0,.16);
    box-shadow: 0 12px 28px rgba(8,30,40,.28);
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }}
  .counter {{
    font-weight: 900; font-size: clamp(13px, 3.2cqw, 34px); color: #fff;
    background: rgba(15,23,42,.56); border: 2px solid rgba(255,255,255,.55);
    border-radius: 999px; padding: .34em .74em; letter-spacing: .05em;
    backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px);
  }}
  .card-wrap {{
    position: absolute; left: 4.5%; right: 4.5%; bottom: 3.4%; z-index: 5;
    pointer-events: none;
  }}
  .card {{
    background: rgba(255,255,255,.91);
    border: 3px solid rgba(255,255,255,.98);
    border-radius: 4.2cqw;
    padding: 3.8cqw 4.4cqw 4.0cqw;
    box-shadow: 0 22px 54px rgba(8,24,38,.30);
    backdrop-filter: blur(18px); -webkit-backdrop-filter: blur(18px);
    color: #0f172a;
  }}
  .card.dark {{
    background: rgba(15,23,42,.86);
    border-color: rgba(255,217,59,.55);
    color: #f8fafc;
    box-shadow: 0 24px 60px rgba(0,0,0,.52);
  }}
  .tag {{
    display: inline-block; font-weight: 900; letter-spacing: .08em;
    font-size: clamp(11px, 2.55cqw, 28px);
    text-transform: uppercase; color: #e4572e;
    margin-bottom: 1.5cqw;
  }}
  .headline {{
    font-weight: 900; line-height: 1.13; letter-spacing: -.01em;
    font-size: clamp(18px, 5.2cqw, 56px);
    margin: 0 0 2.0cqw 0;
  }}
  .body-text {{
    font-weight: 600; line-height: 1.38;
    font-size: clamp(13px, 3.6cqw, 39px);
    color: #334155;
    margin: 0 0 3.2cqw 0;
    border-left: .8cqw solid #e4572e;
    padding-left: 2.6cqw;
  }}
  .card.dark .body-text {{ color: #e2e8f0; }}
  .dots {{
    display: flex; justify-content: center; align-items: center; gap: 1.5cqw;
    margin-bottom: 3.0cqw;
  }}
  .dot {{
    width: 1.6cqw; height: 1.6cqw; border-radius: 999px;
    background: rgba(100,116,139,.38);
  }}
  .card.dark .dot {{ background: rgba(148,163,184,.38); }}
  .dot.active {{ width: 5.4cqw; background: #e4572e; }}
  .cta {{
    width: 100%; text-align: center; font-weight: 900; letter-spacing: .04em;
    font-size: clamp(12px, 3.0cqw, 32px); color: #fff;
    background: #e4572e; border-radius: 999px; padding: 2.2cqw 3cqw;
    box-shadow: 0 8px 20px rgba(15,23,42,.20);
  }}
  .nav-btns {{
    position: absolute; top: 46%; left: 2.2%; right: 2.2%; z-index: 7;
    display: flex; justify-content: space-between; pointer-events: none;
  }}
  .nav-btn {{
    pointer-events: auto; width: 46px; height: 46px; border-radius: 50%; border: 0;
    background: rgba(15,23,42,.62); color: #fff; font-size: 22px; font-weight: 900; cursor: pointer;
  }}
  body.record .nav-btns {{ display: none; }}
</style>
</head>
<body>
<main class="stage" id="stage">
  <div class="vignette"></div>
  <div class="top-bar">
    <div class="pill" id="pill">{_html.escape(first['pill'])}</div>
    <div class="counter" id="counter">01/06</div>
  </div>
  <div class="nav-btns">
    <button class="nav-btn" id="prevBtn">&lt;</button>
    <button class="nav-btn" id="nextBtn">&gt;</button>
  </div>
  <div class="card-wrap">
    <div class="card" id="card">
      <div class="tag" id="tag">{_html.escape(first['tag'])}</div>
      <h1 class="headline" id="headline">{_html.escape(first['headline'])}</h1>
      <p class="body-text" id="bodyText">{_html.escape(first['body'])}</p>
      <div class="dots" id="dots"></div>
      <div class="cta" id="cta">{_html.escape(first['cta'])}</div>
    </div>
  </div>
</main>
<script>{three_code}</script>
<script>
"use strict";
var DATA = {data_json};
var WORLD = DATA.world || "architecture";
var SUBTHEME = DATA.subtheme || "";
var SLIDES = DATA.slides || [];
window.__carouselReady = false;
window.__animReady = false;
function lerp(a,b,x){{ return a + (b-a)*x; }}
{world_js}

var pillEl = document.getElementById("pill");
var counterEl = document.getElementById("counter");
var cardEl = document.getElementById("card");
var tagEl = document.getElementById("tag");
var headEl = document.getElementById("headline");
var bodyEl = document.getElementById("bodyText");
var dotsEl = document.getElementById("dots");
var ctaEl = document.getElementById("cta");
var curIdx = 0;

function renderSlide(idx){{
  curIdx = Math.max(0, Math.min(SLIDES.length - 1, idx | 0));
  var s = SLIDES[curIdx];
  var ac = s.accent || "#e4572e";

  // UI Kartu & Header
  pillEl.textContent = s.pill;
  pillEl.style.background = ac;
  counterEl.textContent = String(curIdx + 1).padStart(2, "0") + "/" + String(SLIDES.length).padStart(2, "0");
  cardEl.className = "card" + (s.darkCard ? " dark" : "");
  cardEl.style.borderColor = s.darkCard ? ac : "rgba(255,255,255,0.98)";
  tagEl.textContent = s.tag;
  tagEl.style.color = s.darkCard ? "#ffd93b" : ac;
  headEl.textContent = s.headline;
  bodyEl.textContent = s.body;
  bodyEl.style.borderLeftColor = ac;
  ctaEl.textContent = s.cta;
  ctaEl.style.background = ac;

  dotsEl.innerHTML = "";
  for (var i = 0; i < SLIDES.length; i++){{
    var d = document.createElement("div");
    d.className = "dot" + (i === curIdx ? " active" : "");
    if (i === curIdx) d.style.background = ac;
    dotsEl.appendChild(d);
  }}

  // State 3D Diorama
  var tAnim = 1.6 + curIdx * 1.15;
  heroParts.forEach(function(hp){{ hp.g.scale.setScalar(1); }});
  if (typeof animateDynamicItems === "function" && typeof dynAnims !== "undefined" && dynAnims.length){{
    animateDynamicItems(dynAnims, tAnim, 0.5);
  }}
  var liftAmt = s.lift || 0;
  liftRoofs.forEach(function(lr){{
    lr.g.position.y = lr.baseY + liftAmt * 2.55;
    lr.g.rotation.x = -0.22 * liftAmt;
  }});
  setBatteryWarning(s.warn || 0);

  var fc = s.focus;
  arrowG.visible = !!fc; ringMesh.visible = !!fc;
  if (fc){{
    arrowG.position.set(fc[0], fc[1], fc[2]);
    ringMesh.position.set(fc[0], isBattery ? 0.85 : 0.38, fc[2]);
    ringMesh.scale.setScalar(fc[3]);
  }}
  pathDots.forEach(function(d, i){{
    d.visible = !!s.path;
    if (s.path){{
      var u = (0.06 + i / pathDots.length) % 1;
      d.position.copy(pathCurve.getPointAt(u));
      d.scale.setScalar(1.0 + 0.25 * Math.sin(i * 1.4));
    }}
  }});
  vehicles.forEach(function(v){{
    var x = ((v.offset + v.dir * v.speed * tAnim + 28) % 56 + 56) % 56 - 28;
    v.g.position.set(x, 0.03, v.lane);
    v.g.rotation.y = v.dir > 0 ? 0 : Math.PI;
  }});
  swayTrees.forEach(function(tr){{ tr.g.rotation.z = Math.sin(tAnim + tr.phase) * tr.amp; }});
  clouds.forEach(function(c){{ c.g.position.x = ((c.x0 + tAnim * c.speed + 34) % 68 + 68) % 68 - 34; }});
  birds.forEach(function(b){{
    var a = tAnim * 0.14 + b.phase;
    b.g.position.set(Math.cos(a) * b.r, b.h, -7 + Math.sin(a) * b.r * 0.7);
    b.g.rotation.y = -a;
  }});

  applyNight(s.night || 0);

  var c = s.cam;
  var azr = c[0] * Math.PI / 180, elr = c[1] * Math.PI / 180, dist = c[2];
  _target.set(c[3], c[4], c[5]);
  camera.position.set(
    _target.x + dist * Math.sin(azr) * Math.cos(elr),
    _target.y + dist * Math.sin(elr),
    _target.z + dist * Math.cos(azr) * Math.cos(elr)
  );
  camera.lookAt(_target);
  renderer.render(scene, camera);
  return curIdx;
}}

function resize(){{
  var w = stage.clientWidth || 1080, h = stage.clientHeight || 1920;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  renderSlide(curIdx);
}}
window.addEventListener("resize", resize);
window.showSlide = renderSlide;
window.seek = function(t){{ return renderSlide(Math.floor(t) % SLIDES.length); }};
document.getElementById("prevBtn").addEventListener("click", function(){{ renderSlide(curIdx - 1); }});
document.getElementById("nextBtn").addEventListener("click", function(){{ renderSlide(curIdx + 1); }});
if (IS_RECORD) document.body.classList.add("record");
resize();
renderSlide(0);
window.__carouselReady = true;
window.__animReady = true;
</script>
</body>
</html>"""

    out_html.write_text(html_src, encoding="utf-8")
    return out_html


# ---------------------------------------------------------------------------
# Fallback Pillow Terang Modern (dipakai hanya jika Chromium/Node tidak ada)
# ---------------------------------------------------------------------------
def _get_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    font_paths = [
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for p in font_paths:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _wrap_text_pixels(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width_px: int) -> list[str]:
    wrapped: list[str] = []
    for para in text.splitlines():
        words = para.split()
        if not words:
            wrapped.append("")
            continue
        current = words[0]
        for word in words[1:]:
            candidate = f"{current} {word}"
            if draw.textlength(candidate, font=font) <= max_width_px:
                current = candidate
            else:
                wrapped.append(current)
                current = word
        wrapped.append(current)
    return wrapped


def _hex_rgb(hx: str) -> tuple[int, int, int]:
    h = hx.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _generate_pillow_fallback(carousel_dir: Path, slides: list[dict]) -> List[Path]:
    width, height = 1080, 1920
    f_pill = _get_font(44, bold=True)
    f_tag = _get_font(28, bold=True)
    f_head = _get_font(56, bold=True)
    f_body = _get_font(40, bold=False)
    f_cta = _get_font(30, bold=True)
    out: List[Path] = []
    total = len(slides)

    for idx, s in enumerate(slides, 1):
        ac = _hex_rgb(s["accent"])
        dark = bool(s.get("darkCard"))
        bg = (22, 38, 77) if dark else (174, 226, 255)
        img = Image.new("RGB", (width, height), bg)
        draw = ImageDraw.Draw(img)

        # Ilustrasi bukit & bayangan ringan ala diorama terang
        hill = (30, 58, 95) if dark else (121, 182, 87)
        draw.rounded_rectangle([(-80, 760), (width + 80, height + 80)], radius=240, fill=hill)
        # Pill atas
        draw.rounded_rectangle([(60, 66), (760, 166)], radius=50, fill=ac, outline=(255, 255, 255), width=8)
        draw.text((410, 116), s["pill"], font=f_pill, fill=(255, 255, 255), anchor="mm")
        draw.rounded_rectangle([(840, 74), (1020, 158)], radius=42, fill=(15, 23, 42), outline=(255, 255, 255), width=4)
        draw.text((930, 116), f"{idx:02d}/{total:02d}", font=f_tag, fill=(255, 255, 255), anchor="mm")

        # Kartu frosted bawah
        c_fill = (15, 23, 42) if dark else (255, 255, 255)
        c_out = ac if dark else (255, 255, 255)
        draw.rounded_rectangle([(52, 1080), (1028, 1848)], radius=46, fill=c_fill, outline=c_out, width=6)
        draw.text((104, 1136), s["tag"], font=f_tag, fill=(255, 217, 59) if dark else ac)
        h_lines = _wrap_text_pixels(draw, s["headline"], f_head, 870)
        y = 1188
        for ln in h_lines[:2]:
            draw.text((104, y), ln, font=f_head, fill=(248, 250, 252) if dark else (15, 23, 42))
            y += 68
        draw.rounded_rectangle([(104, y + 14), (114, y + 230)], radius=5, fill=ac)
        b_lines = _wrap_text_pixels(draw, s["body"], f_body, 820)
        by = y + 18
        for ln in b_lines[:4]:
            draw.text((134, by), ln, font=f_body, fill=(226, 232, 240) if dark else (51, 65, 85))
            by += 54

        # Dots
        dot_y = 1656
        ws = [56 if d == idx else 18 for d in range(1, total + 1)]
        dx = (width - (sum(ws) + 16 * (total - 1))) // 2
        for d_i, dw in enumerate(ws, 1):
            draw.rounded_rectangle([(dx, dot_y), (dx + dw, dot_y + 18)], radius=9, fill=ac if d_i == idx else (148, 163, 184))
            dx += dw + 16

        draw.rounded_rectangle([(104, 1712), (976, 1802)], radius=45, fill=ac)
        draw.text((width // 2, 1757), s["cta"], font=f_cta, fill=(255, 255, 255), anchor="mm")

        out_file = carousel_dir / f"slide_{idx:02d}.png"
        img.save(out_file, "PNG")
        out.append(out_file)
    return out


def generate_carousel_slides(
    out_dir: Path,
    title: str,
    script_data: dict,
    use_3d: bool = True,
) -> List[Path]:
    """Hasilkan 6 slide Carousel 3D Diorama (1080x1920 PNG) + file carousel_3d.html."""
    carousel_dir = _resolve_carousel_dir(out_dir)
    topic_hint = f"{title} {script_data.get('hook', '')} {script_data.get('script', '')[:120]}"
    world = _detect_diorama_world(topic_hint)
    subtheme = _detect_diorama_subtheme(topic_hint)
    slides_meta = _build_slides_content(title, script_data, world, subtheme)

    html_path = carousel_dir / "carousel_3d.html"
    marker_3d = carousel_dir / ".rendered_3d"
    build_carousel_3d_html(html_path, title, script_data)

    node = shutil.which("node")
    if use_3d and node and CAPTURE_SLIDES_SCRIPT.exists() and THREE_JS_PATH.exists():
        try:
            proc = subprocess.Popen(
                [
                    node, str(CAPTURE_SLIDES_SCRIPT),
                    "--html", str(html_path.resolve()),
                    "--out-dir", str(carousel_dir.resolve()),
                    "--count", "6",
                    "--width", "1080",
                    "--height", "1920",
                ],
                cwd=str(ROOT / "remotion_engine"),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            assert proc.stdout is not None
            for line in proc.stdout:
                clean = line.rstrip()
                if clean:
                    print(clean, flush=True)
            rc = proc.wait(timeout=120)
            pngs = [carousel_dir / f"slide_{i:02d}.png" for i in range(1, 7)]
            if rc == 0 and all(p.exists() and p.stat().st_size > 15000 for p in pngs):
                marker_3d.write_text("ok", encoding="utf-8")
                return pngs
        except Exception as exc:
            print(f"[Carousel 3D] Fallback ke Pillow terang ({exc})")

    marker_3d.unlink(missing_ok=True)
    return _generate_pillow_fallback(carousel_dir, slides_meta)
