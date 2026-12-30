"""Studio Animasi HTML-to-MP4 Mandiri (Gaya Referensi animasi-diorama-tanah-l.html).

Menghasilkan 1 file HTML mandiri (`animation.html`) dengan `window.seek(t)`, `?record=1`,
label pil bulat di atas, dan karaoke subtitle `#ffd93b` di bawah — lalu merekam frame-per-frame
lewat Headless Chromium (`remotion_engine/record_html.mjs`) ke MP4 BT.709 dan menggabungkan
suara natural Indonesia (Gemini 3.8 Native TTS / Edge id-ID) + BGM + whoosh.

4 Mode Mewah ($0 API, cepat & hemat):
  - html_diorama    (Style 11): Three.js 3D Diorama penuh (4 dunia sesuai topik + orbit zoom + siang/malam)
  - html_whiteboard (Style 7) : Studio Whiteboard mewah 12 arketipe berbeda + pena spidol + kamera zoom in/out
  - html_stickman   (Style 8) : Stickman Director ekspresif (8 pose, lip-sync, 10 prop) + kamera zoom in/out
  - html_infografis (Style 12): Motion Infografis modern (kartu kaca, grafik, gauge, timeline) + zoom in/out
"""

from __future__ import annotations

import html as _html
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

from .ai import _clean_json_response, chat_completion
from .audio_assets import ensure_audio_assets
from .config import ROOT
from .subtitles import extract_word_timestamps

THREE_JS_PATH = ROOT / "remotion_engine" / "node_modules" / "three" / "build" / "three.min.js"
RECORDER_SCRIPT = ROOT / "remotion_engine" / "record_html.mjs"

ACCENT_PALETTE = ["#e4572e", "#2a9d8f", "#2563eb", "#d97706", "#7b5ea7", "#0e9594"]
WB_ARCHETYPES = [
    "bus_transport",
    "house_blueprint",
    "brain_psychology",
    "split_compare",
    "chart_growth",
    "gear_mechanism",
    "earth_map",
    "money_finance",
    "checklist_steps",
    "cutaway_object",
    "character_story",
    "trophy_climax",
]
WB_CAMERAS = ["zoom_in", "pan_right", "zoom_out", "pan_left", "hero_zoom"]
STICK_POSES = ["wave", "point", "think", "eureka", "shock", "explain", "compare", "celebrate"]
STICK_PROPS = ["whiteboard_chart", "house", "bus", "brain", "money", "globe", "gears", "checklist", "split", "trophy"]
INFO_LAYOUTS = ["hero_stat", "bar_chart", "radial_gauge", "versus_split", "timeline_steps", "callout_card"]
DIORAMA_ACTIONS = ["overview", "dimensions", "wrong_layout", "highlight_front", "path_flow", "cutaway_roof", "closeup_detail", "night_reveal"]


def _probe_duration(path: Path) -> float:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe or not Path(path).exists():
        return 0.0
    try:
        res = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1", str(path)],
            capture_output=True, text=True, check=True, timeout=20,
        )
        return float(res.stdout.strip().split("=", 1)[1])
    except Exception:
        return 0.0


def _detect_diorama_world(topic: str) -> str:
    low = (topic or "").lower()
    if any(k in low for k in ("baterai", "battery", "hp", "smartphone", "ponsel", "cas", "charger", "mengecas", "ngecas", "daya", "gadget", "mesin", "turbo", "chip", "listrik", "otak", "air", "kloset", "pipa", "sains", "energi", "fisika", "kimia", "robot", "komputer")):
        return "science_lab"
    if any(k in low for k in ("rumah", "kos", "kosan", "tanah", "lahan", "bangunan", "warung", "kafe", "denah", "arsitek", "kamar", "ruko", "kontrakan", "villa", "atap")):
        return "architecture"
    if any(k in low for k in ("bus", "transjakarta", "busway", "jakarta", "lalu lintas", "macet", "mrt", "lrt", "kereta", "tol", "motor", "mobil", "ojol", "halte", "traffic", "jalanan")):
        return "city_traffic"
    if any(k in low for k in ("pulau", "gunung", "laut", "hutan", "amazon", "islandia", "alam", "cuaca", "hujan", "sungai", "indonesia", "bumi", "hewan", "kucing")):
        return "nature_world"
    return "architecture"


def _detect_diorama_subtheme(topic: str) -> str:
    low = (topic or "").lower()
    if any(k in low for k in ("baterai", "battery", "hp", "smartphone", "ponsel", "cas", "charger", "mengecas", "ngecas", "daya", "gadget")):
        return "battery"
    return ""


def _guess_archetype_from_text(text: str, idx: int, total: int, used: set[str]) -> str:
    low = (text or "").lower()
    if idx == total - 1 and "trophy_climax" not in used:
        return "trophy_climax"
    rules = [
        (("bus", "transjakarta", "mrt", "kereta", "halte", "corridor", "koridor", "angkutan", "kendaraan", "jalan"), "bus_transport"),
        (("rumah", "kos", "tanah", "lahan", "bangunan", "warung", "denah", "arsitek", "kamar", "balkon", "atap"), "house_blueprint"),
        (("otak", "psikologi", "lupa", "ingat", "kebiasaan", "pikiran", "fokus", "tidur", "menguap"), "brain_psychology"),
        (("salah", "benar", "versus", "vs", "beda", "jangan", "banding", "pilih"), "split_compare"),
        (("naik", "rekor", "persen", "%", "juta", "ribu", "statistik", "data", "grafik", "terpanjang", "terbesar", "tumbuh"), "chart_growth"),
        (("mesin", "kerja", "mekanisme", "cara", "sistem", "roda", "turbo", "baterai", "proses", "listrik"), "gear_mechanism"),
        (("dunia", "negara", "pulau", "peta", "kota", "indonesia", "jepang", "eropa", "belanda", "asia"), "earth_map"),
        (("uang", "harga", "biaya", "cuan", "modal", "untung", "hemat", "mahal", "murah", "gaji", "saham"), "money_finance"),
        (("langkah", "tips", "trik", "cara", "pertama", "kedua", "ketiga", "solusi", "rahasia"), "checklist_steps"),
        (("dalam", "lapisan", "potong", "bagian", "struktur", "pipa", "filter", "isi"), "cutaway_object"),
    ]
    for kws, arch in rules:
        if any(k in low for k in kws) and arch not in used:
            return arch
    for fallback in WB_ARCHETYPES:
        if fallback not in used:
            return fallback
    return WB_ARCHETYPES[idx % len(WB_ARCHETYPES)]


def _extract_stat_hint(text: str) -> str:
    m = re.search(r"(\d[\d.,]*\s*(?:km|m|%|juta|ribu|miliar|detik|menit|jam|hari|tahun|koridor|kamar|pulau|x)?)", text or "", flags=re.IGNORECASE)
    if m and m.group(1).strip():
        return m.group(1).strip()[:16]
    return ""


def _split_script_into_scenes(script_text: str, total_dur: float, target_n: int = 6) -> list[dict]:
    clean = re.sub(r"\s+", " ", (script_text or "").strip())
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean) if s.strip()]
    if not sents:
        sents = [clean or "Fakta menarik hari ini."]
    n = max(4, min(target_n, max(4, len(sents))))
    groups: list[str] = []
    if len(sents) <= n:
        groups = sents[:]
    else:
        for i in range(n):
            a = int(round(i * len(sents) / n))
            b = int(round((i + 1) * len(sents) / n))
            chunk = " ".join(sents[a:b]).strip()
            if chunk:
                groups.append(chunk)

    weights = [max(4, len(g.split())) for g in groups]
    wsum = sum(weights) or 1
    out = []
    cursor = 0.0
    for i, (g, w) in enumerate(zip(groups, weights)):
        dur = (total_dur - cursor) if i == len(groups) - 1 else round(total_dur * w / wsum, 3)
        dur = max(1.8, dur)
        out.append({
            "index": i,
            "start": round(cursor, 3),
            "dur": round(dur, 3),
            "narr": round(max(1.2, dur - 0.15), 3),
            "text": g,
        })
        cursor += dur
    if out:
        actual_total = cursor
        if actual_total > 0 and abs(actual_total - total_dur) > 0.05:
            ratio = total_dur / actual_total
            c = 0.0
            for i, s in enumerate(out):
                s["start"] = round(c, 3)
                d = (total_dur - c) if i == len(out) - 1 else round(s["dur"] * ratio, 3)
                s["dur"] = round(max(0.8, d), 3)
                s["narr"] = round(max(0.6, s["dur"] - 0.12), 3)
                c += s["dur"]
    return out


def _make_short_label(text: str, title: str, idx: int) -> str:
    words = [w.strip(".,!?:;\"'()") for w in (text or "").split() if len(w.strip(".,!?:;\"'()")) >= 2]
    if idx == 0 and title:
        tw = [w.strip(".,!?:;\"'()") for w in title.split() if w.strip(".,!?:;\"'()")]
        if tw:
            return " ".join(tw[:3]).upper()[:26]
    if len(words) >= 3:
        return " ".join(words[:3]).upper()[:26]
    return f"POIN {idx + 1}"


def _build_bullets(text: str) -> list[str]:
    parts = [p.strip(" .!?") for p in re.split(r"[,;:]|\bdan\b|\btapi\b", text or "") if len(p.strip()) >= 6]
    out = []
    for p in parts[:3]:
        words = p.split()
        out.append(" ".join(words[:4])[:28])
    return out or ["Poin utama"]


def _diorama_cam_key(idx: int, total: int, action: str) -> tuple[list[float], Optional[list[float]]]:
    presets = {
        "overview": ([38, 33, 38, 0, 1.3, -0.3], None),
        "dimensions": ([-24, 50, 38, 0, 0.5, -0.5], [0, 5.2, 0, 3.0]),
        "wrong_layout": ([4, 26, 29, 0, 1.6, 4.4], [0, 5.6, 5.6, 2.8]),
        "highlight_front": ([30, 23, 22, 2.8, 1.9, 5.6], [2.8, 4.6, 6.8, 2.3]),
        "path_flow": ([-26, 30, 26, -0.8, 1.4, 4.2], [1.0, 4.8, 2.4, 1.9]),
        "cutaway_roof": ([34, 46, 29, 2.2, 2.0, -2.2], [2.4, 4.8, -1.6, 2.2]),
        "closeup_detail": ([22, 34, 24, 2.4, 1.4, -4.6], [2.6, 4.9, -5.0, 2.2]),
        "night_reveal": ([42, 29, 36, 0, 1.6, 0.0], None),
    }
    if idx == 0:
        return presets["overview"]
    if idx == total - 1:
        return presets["night_reveal"]
    return presets.get(action, presets["overview"])


def plan_html_scenes(
    draft: dict,
    word_timings: list[dict],
    total_dur: float,
    mode: str = "html_whiteboard",
) -> dict:
    """Rencanakan adegan dinamis + variasi arketipe + gerak kamera zoom in/out."""
    topic = str(draft.get("topic") or draft.get("title") or "Fakta Menarik")
    title = str(draft.get("title") or topic)
    script_data = draft.get("script_data") if isinstance(draft.get("script_data"), dict) else {}
    script_text = str(script_data.get("script") or title)

    target_n = 7 if total_dur >= 36 else (6 if total_dur >= 24 else 5)
    base_scenes = _split_script_into_scenes(script_text, total_dur, target_n=target_n)
    world_type = _detect_diorama_world(topic + " " + title)
    subtheme = _detect_diorama_subtheme(topic + " " + title)

    # Coba perkaya metadata visual via Gemini 3 Flash (judul pil, arketipe beragam, statistik, kamera)
    ai_meta: list[dict] = []
    try:
        scene_brief = "\n".join(f"{s['index'] + 1}. {s['text'][:180]}" for s in base_scenes)
        prompt = (
            f"Mode animasi: {mode}\n"
            f"Topik: {topic}\n"
            f"Adegan:\n{scene_brief}\n\n"
            "Keluarkan JSON valid berisi:\n"
            '{"scenes": [{"index": 1, "label": "2-3 KATA TANPA EMOTICON", "accent": "#e4572e", '
            f'"archetype": "pilih dari {WB_ARCHETYPES}", '
            f'"pose": "pilih dari {STICK_POSES}", '
            f'"prop": "pilih dari {STICK_PROPS}", '
            f'"layout": "pilih dari {INFO_LAYOUTS}", '
            f'"action": "pilih dari {DIORAMA_ACTIONS}", '
            '"stat": "angka singkat mis. 251 KM atau 92%", '
            '"bullets": ["poin 2-4 kata", "poin 2-4 kata"], '
            f'"camera": "pilih dari {WB_CAMERAS}"'
            "}]}\n"
            "WAJIB: setiap adegan harus memakai archetype/prop/layout/camera yang BERBEDA dari adegan sebelumnya "
            "dan cocok secara semantik dengan isi teks adegan itu. Jangan pakai emoticon."
        )
        raw, _lbl = chat_completion(
            [{"role": "system", "content": "Kamu sutradara motion graphics HTML vertikal 9:16. Balas JSON saja."},
             {"role": "user", "content": prompt}],
            json_mode=True,
            temperature=0.45,
            timeout_base=40,
        )
        parsed = json.loads(_clean_json_response(raw))
        if isinstance(parsed.get("scenes"), list):
            ai_meta = parsed["scenes"]
    except Exception as exc:
        print(f"[HTML Studio] Fallback koreografi deterministik ({exc})")

    used_arch: set[str] = set()
    used_prop: set[str] = set()
    used_layout: set[str] = set()
    final_scenes = []
    n_total = len(base_scenes)

    for i, s in enumerate(base_scenes):
        meta = ai_meta[i] if i < len(ai_meta) and isinstance(ai_meta[i], dict) else {}
        label = str(meta.get("label") or _make_short_label(s["text"], title, i)).strip().upper()[:26]
        label = re.sub(r"[^\w\s.,!?%/+-]", "", label).strip() or _make_short_label(s["text"], title, i)
        accent = str(meta.get("accent") or "").strip()
        if not re.match(r"^#[0-9a-fA-F]{6}$", accent):
            accent = ACCENT_PALETTE[i % len(ACCENT_PALETTE)]

        arch = str(meta.get("archetype") or "").strip()
        if arch not in WB_ARCHETYPES or (i > 0 and arch == final_scenes[-1]["archetype"]):
            arch = _guess_archetype_from_text(s["text"], i, n_total, used_arch)
        used_arch.add(arch)

        prop = str(meta.get("prop") or "").strip()
        if prop not in STICK_PROPS or (i > 0 and prop == final_scenes[-1]["prop"]):
            mapping = {
                "bus_transport": "bus", "house_blueprint": "house", "brain_psychology": "brain",
                "split_compare": "split", "chart_growth": "whiteboard_chart", "gear_mechanism": "gears",
                "earth_map": "globe", "money_finance": "money", "checklist_steps": "checklist",
                "cutaway_object": "gears", "character_story": "whiteboard_chart", "trophy_climax": "trophy",
            }
            prop = mapping.get(arch, STICK_PROPS[i % len(STICK_PROPS)])
            if i > 0 and prop == final_scenes[-1]["prop"]:
                for p in STICK_PROPS:
                    if p not in used_prop:
                        prop = p
                        break
        used_prop.add(prop)

        pose = str(meta.get("pose") or "").strip()
        if pose not in STICK_POSES:
            pose = STICK_POSES[i % len(STICK_POSES)]

        layout = str(meta.get("layout") or "").strip()
        if layout not in INFO_LAYOUTS or (i > 0 and layout == final_scenes[-1]["layout"]):
            for ly in INFO_LAYOUTS:
                if ly not in used_layout:
                    layout = ly
                    break
            else:
                layout = INFO_LAYOUTS[i % len(INFO_LAYOUTS)]
        used_layout.add(layout)

        action = str(meta.get("action") or "").strip()
        if action not in DIORAMA_ACTIONS:
            action = DIORAMA_ACTIONS[i % len(DIORAMA_ACTIONS)]
        cam_key, focus = _diorama_cam_key(i, n_total, action)

        camera = str(meta.get("camera") or "").strip()
        if camera not in WB_CAMERAS or (i > 0 and camera == final_scenes[-1]["camera"]):
            camera = WB_CAMERAS[i % len(WB_CAMERAS)]

        stat = str(meta.get("stat") or _extract_stat_hint(s["text"]) or "").strip()[:18]
        raw_b = meta.get("bullets") if isinstance(meta.get("bullets"), list) else []
        bullets = [str(b).strip()[:30] for b in raw_b if str(b).strip()][:3]
        if not bullets:
            bullets = _build_bullets(s["text"])

        final_scenes.append({
            "label": label,
            "accent": accent,
            "start": s["start"],
            "dur": s["dur"],
            "narr": s["narr"],
            "text": s["text"],
            "archetype": arch,
            "pose": pose,
            "prop": prop,
            "layout": layout,
            "action": action,
            "cam": cam_key,
            "focus": focus,
            "camera": camera,
            "stat": stat,
            "bullets": bullets,
        })

    words = word_timings or extract_word_timestamps(None, script_text=script_text, total_seconds=total_dur)
    return {
        "title": title,
        "topic": topic,
        "mode": mode,
        "world": world_type,
        "subtheme": subtheme,
        "duration": round(total_dur, 3),
        "scenes": final_scenes,
        "words": words,
    }


def _shared_shell_css(bg_css: str) -> str:
    return f"""
  * {{ box-sizing: border-box; -webkit-tap-highlight-color: transparent; }}
  html, body {{ margin: 0; height: 100%; }}
  body {{
    min-height: 100dvh; display: grid; place-items: center; overflow: hidden;
    background: #0b1920;
    font-family: ui-rounded, "SF Pro Rounded", "Arial Rounded MT Bold", "Segoe UI", system-ui, sans-serif;
  }}
  .stage {{
    position: relative; overflow: hidden; {bg_css}
    width: min(100vw, calc(100dvh * 9 / 16));
    height: min(100dvh, calc(100vw * 16 / 9));
    container-type: inline-size;
    box-shadow: 0 24px 70px rgba(0,0,0,.55);
  }}
  .stage canvas {{ position: absolute; inset: 0; width: 100%; height: 100%; display: block; }}
  .vignette {{
    position: absolute; inset: 0; pointer-events: none; z-index: 2;
    background: radial-gradient(115% 82% at 50% 45%, transparent 64%, rgba(6,24,32,.22) 100%);
  }}
  .label-wrap {{
    position: absolute; top: 2.8%; left: 0; right: 0; z-index: 4;
    display: flex; justify-content: center; pointer-events: none; padding: 0 4%;
  }}
  .label {{
    font-weight: 900; letter-spacing: .015em;
    font-size: clamp(17px, 6.2cqw, 38px); line-height: 1.06; text-align: center; color: #fff;
    background: #e4572e; border: .85cqw solid rgba(255,255,255,.96); border-radius: 999px;
    padding: .32em .74em .36em; max-width: 96%;
    text-shadow: 0 2px 0 rgba(0,0,0,.18);
    box-shadow: 0 10px 26px rgba(8,30,40,.30);
    transform-origin: 50% 50%; will-change: transform;
  }}
  .scene-chip {{
    position: absolute; top: 3.6%; right: 3.6%; z-index: 4; pointer-events: none;
    background: rgba(8,28,38,.55); color: #fff; font-weight: 800;
    font-size: clamp(11px, 3cqw, 16px); padding: .26em .68em; border-radius: 999px;
  }}
  .subtitle-wrap {{
    position: absolute; left: 4.5%; right: 4.5%; bottom: 13.5%; z-index: 4;
    text-align: center; pointer-events: none;
  }}
  .subtitle {{
    display: inline; font-weight: 900; line-height: 1.44;
    font-size: clamp(16px, 5.5cqw, 33px); color: #fff;
    background: rgba(7,24,34,.66); border-radius: .55em;
    padding: .32em .55em; box-decoration-break: clone; -webkit-box-decoration-break: clone;
    text-shadow: 0 2px 6px rgba(0,0,0,.45);
  }}
  .subtitle .w {{ padding: 0 .12em; border-radius: .3em; color: rgba(255,255,255,.72); }}
  .subtitle .w.past {{ color: #fff; }}
  .subtitle .w.now {{ background: #ffd93b; color: #161e29; text-shadow: none; }}
  .controls {{
    position: absolute; left: 0; right: 0; bottom: 0; z-index: 6;
    display: flex; align-items: center; gap: 10px; padding: 24px 16px 14px;
    background: linear-gradient(to top, rgba(5,20,28,.72), rgba(5,20,28,0));
  }}
  .play-btn {{
    width: 46px; height: 46px; border: 0; border-radius: 50%; cursor: pointer;
    background: #ffd93b; color: #161e29; font-weight: 900; font-size: 16px;
  }}
  .seek {{ flex: 1; accent-color: #ffd93b; cursor: pointer; }}
  .time {{ color: #fff; font-weight: 800; font-size: 13px; font-variant-numeric: tabular-nums; }}
  body.record .controls, body.record .scene-chip {{ display: none; }}
  body.record .subtitle-wrap {{ bottom: 8.5%; }}
"""


def _shared_subtitle_js() -> str:
    return r"""
function clamp01(x){ return x < 0 ? 0 : x > 1 ? 1 : x; }
function lerp(a,b,x){ return a + (b-a)*x; }
function smooth(a,b,t){ if (b <= a) return t >= b ? 1 : 0; var x = clamp01((t-a)/(b-a)); return x*x*(3-2*x); }
function easeOutBack(x){ x = clamp01(x); var c = 1.9; return 1 + (c+1)*Math.pow(x-1,3) + c*Math.pow(x-1,2); }
function easeOutCubic(x){ x = clamp01(x); return 1 - Math.pow(1 - x, 3); }
function easeInOutQuad(x){ x = clamp01(x); return x < 0.5 ? 2*x*x : 1 - Math.pow(-2*x+2,2)/2; }
function bump(t,a,b,c,d){ return smooth(a,b,t) * (1 - smooth(c,d,t)); }

var _wordGroups = [];
(function buildWordChunks(){
  var words = DATA.words || [];
  var cur = [];
  for (var i=0; i<words.length; i++){
    cur.push(words[i]);
    var txt = String(words[i].word || "");
    if (cur.length >= 6 || (cur.length >= 3 && /[,.?!]$/.test(txt)) || i === words.length - 1){
      _wordGroups.push({
        start: cur[0].start,
        end: (i === words.length - 1) ? Math.max(DATA.duration, cur[cur.length-1].end + 0.5) : words[i+1].start,
        words: cur.slice()
      });
      cur = [];
    }
  }
})();

var labelEl = document.getElementById("label"),
    chipEl = document.getElementById("sceneChip"),
    subEl = document.getElementById("subtitle"),
    timeEl = document.getElementById("time"),
    seekEl = document.getElementById("seek");
var _lastScene = -1, _lastChunk = -1, _lastWi = -2, _wordEls = [];

function sceneIndexAt(t){
  var sc = DATA.scenes;
  for (var i=sc.length-1; i>=0; i--) if (t >= sc[i].start) return i;
  return 0;
}

function updateOverlayUI(t){
  var idx = sceneIndexAt(t), s = DATA.scenes[idx];
  if (idx !== _lastScene){
    _lastScene = idx;
    labelEl.textContent = s.label;
    labelEl.style.background = s.accent || "#e4572e";
    chipEl.textContent = (idx + 1) + "/" + DATA.scenes.length;
  }
  var pop = clamp01((t - s.start) / 0.42);
  labelEl.style.transform = "scale(" + (0.76 + 0.24 * easeOutBack(pop)).toFixed(3) + ") rotate(" + (-1.8 * Math.sin(pop * Math.PI)).toFixed(2) + "deg)";

  var chunkIdx = -1;
  for (var c=0; c<_wordGroups.length; c++){
    if (t >= _wordGroups[c].start - 0.05 && t < _wordGroups[c].end){ chunkIdx = c; break; }
  }
  if (chunkIdx < 0 && _wordGroups.length) chunkIdx = t < _wordGroups[0].start ? 0 : _wordGroups.length - 1;
  if (chunkIdx >= 0){
    var g = _wordGroups[chunkIdx];
    if (chunkIdx !== _lastChunk){
      _lastChunk = chunkIdx; _lastWi = -2;
      subEl.innerHTML = ""; _wordEls = [];
      for (var k=0; k<g.words.length; k++){
        var sp = document.createElement("span");
        sp.className = "w"; sp.textContent = g.words[k].word;
        subEl.appendChild(sp); subEl.appendChild(document.createTextNode(" "));
        _wordEls.push(sp);
      }
    }
    var wi = -1;
    for (var j=0; j<g.words.length; j++){
      if (t >= g.words[j].start - 0.02) wi = j;
    }
    if (wi !== _lastWi){
      _lastWi = wi;
      for (var m=0; m<_wordEls.length; m++){
        _wordEls[m].className = "w" + (m < wi ? " past" : m === wi ? " now" : "");
      }
    }
  }
  var ts = Math.round(t), tot = Math.round(DATA.duration);
  timeEl.textContent = Math.floor(ts/60) + ":" + String(ts%60).padStart(2,"0") + " / " + Math.floor(tot/60) + ":" + String(tot%60).padStart(2,"0");
  seekEl.value = t;
}

function isSpeakingAt(t){
  var ws = DATA.words || [];
  for (var i=0; i<ws.length; i++){
    if (t >= ws[i].start && t <= ws[i].end) return true;
    if (ws[i].start > t) break;
  }
  return false;
}
"""


def build_diorama_world_js() -> str:
    """Blok JavaScript Three.js bersama (dipakai video HTML 3D Diorama & Carousel 3D)."""
    return r"""
var _seed = 1234567;
function rnd(){ _seed = (_seed * 16807) % 2147483647; return (_seed - 1) / 2147483646; }
function pick(a){ return a[Math.floor(rnd() * a.length) % a.length]; }

var _qs = new URLSearchParams(location.search);
var IS_RECORD = _qs.get("record") === "1";
var FAST_REC = _qs.get("fast") === "1";
var REC_PR = Math.max(0.4, Math.min(1.5, parseFloat(_qs.get("pr") || "0") || 0));
var stage = document.getElementById("stage");
var renderer = new THREE.WebGLRenderer({ antialias: !IS_RECORD, preserveDrawingBuffer: true });
renderer.setPixelRatio(REC_PR > 0 ? REC_PR : Math.min(window.devicePixelRatio || 1, 1.5));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = FAST_REC ? THREE.BasicShadowMap : THREE.PCFShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.07;
renderer.outputColorSpace = THREE.SRGBColorSpace;
stage.insertBefore(renderer.domElement, stage.firstChild);

var scene = new THREE.Scene();
var skyColor = new THREE.Color(0xaee2ff);
scene.background = skyColor;
scene.fog = new THREE.Fog(0xaee2ff, 56, 118);
var camera = new THREE.PerspectiveCamera(42, 9/16, 0.1, 260);

var hemi = new THREE.HemisphereLight(0xcfeaff, 0x7a9a5b, 0.88); scene.add(hemi);
var sun = new THREE.DirectionalLight(0xfff2d8, 2.35);
sun.position.set(18, 27, 13); sun.castShadow = true;
var smSize = FAST_REC ? 512 : 768;
sun.shadow.mapSize.set(smSize, smSize);
sun.shadow.camera.left = -27; sun.shadow.camera.right = 27;
sun.shadow.camera.top = 27; sun.shadow.camera.bottom = -27;
sun.shadow.camera.near = 2; sun.shadow.camera.far = 80;
sun.shadow.bias = -0.0006; sun.shadow.normalBias = 0.03;
scene.add(sun); scene.add(sun.target);
var fill = new THREE.DirectionalLight(0xbfe0ff, 0.45); fill.position.set(-16, 14, -10); scene.add(fill);
var warmLight = new THREE.PointLight(0xffb84d, 0, 18, 2); warmLight.position.set(2.8, 3.6, 5.2); scene.add(warmLight);
var streetLight = new THREE.PointLight(0xffd9a0, 0, 20, 2); streetLight.position.set(-5, 4.8, 10.2); scene.add(streetLight);

var matCache = {};
function M(color, rough, flat){
  var k = color + "|" + (rough==null?0.85:rough) + "|" + (flat?1:0);
  if (!matCache[k]) matCache[k] = new THREE.MeshStandardMaterial({ color:color, roughness:rough==null?0.85:rough, metalness:0, flatShading:!!flat, side:flat?THREE.DoubleSide:THREE.FrontSide });
  return matCache[k];
}
var glassMat = new THREE.MeshStandardMaterial({ color:0x9fd4e8, roughness:0.16, metalness:0.12, emissive:0xffb84d, emissiveIntensity:0.06, transparent:true, opacity:0.92 });
var bulbMat = new THREE.MeshStandardMaterial({ color:0xfff3cf, emissive:0xffc978, emissiveIntensity:0.3, roughness:0.35 });
var signMats = [];
var batteryMats = [];
var batteryCellColors = [0x10b981, 0x38bdf8, 0x22c55e, 0xf59e0b];

function add(parent, mesh, x, y, z, o){
  o = o || {};
  mesh.position.set(x||0, y||0, z||0);
  if (o.rx) mesh.rotation.x = o.rx;
  if (o.ry) mesh.rotation.y = o.ry;
  if (o.rz) mesh.rotation.z = o.rz;
  mesh.castShadow = o.cast !== false;
  mesh.receiveShadow = o.recv !== false;
  parent.add(mesh); return mesh;
}
function box(p,w,h,d,x,y,z,c,o){ o=o||{}; return add(p, new THREE.Mesh(new THREE.BoxGeometry(w,h,d), o.mat||M(c,o.rough,o.flat)), x,y,z,o); }
function cyl(p,rt,rb,h,x,y,z,c,o){ o=o||{}; return add(p, new THREE.Mesh(new THREE.CylinderGeometry(rt,rb,h,o.seg||14), o.mat||M(c,o.rough,o.flat)), x,y,z,o); }
function sph(p,r,x,y,z,c,o){ o=o||{}; var m=add(p, new THREE.Mesh(new THREE.IcosahedronGeometry(r,o.detail==null?1:o.detail), o.mat||M(c,o.rough,o.flat)), x,y,z,o); m.scale.set(o.sx||1,o.sy||1,o.sz||1); return m; }
function cone(p,r,h,x,y,z,c,o){ o=o||{}; return add(p, new THREE.Mesh(new THREE.ConeGeometry(r,h,o.seg||14), o.mat||M(c,o.rough,o.flat)), x,y,z,o); }

function roundRect(ctx,x,y,w,h,r){ ctx.beginPath(); ctx.moveTo(x+r,y); ctx.arcTo(x+w,y,x+w,y+h,r); ctx.arcTo(x+w,y+h,x,y+h,r); ctx.arcTo(x,y+h,x,y,r); ctx.arcTo(x,y,x+w,y,r); ctx.closePath(); }
function speckleTex(base, dots, rep){
  var cv=document.createElement("canvas"); cv.width=cv.height=256;
  var ctx=cv.getContext("2d"); ctx.fillStyle=base; ctx.fillRect(0,0,256,256);
  for (var i=0;i<2200;i++){ ctx.fillStyle=dots[i%dots.length]; ctx.globalAlpha=0.18+rnd()*0.28; ctx.fillRect(rnd()*256,rnd()*256,3,3); }
  var t=new THREE.CanvasTexture(cv); t.wrapS=t.wrapT=THREE.RepeatWrapping; t.repeat.set(rep,rep); t.colorSpace=THREE.SRGBColorSpace; return t;
}
function stripesTex(c1,c2){
  var cv=document.createElement("canvas"); cv.width=256; cv.height=64;
  var ctx=cv.getContext("2d"); for (var i=0;i<8;i++){ ctx.fillStyle=i%2?c1:c2; ctx.fillRect(i*32,0,32,64); }
  var t=new THREE.CanvasTexture(cv); t.wrapS=THREE.RepeatWrapping; t.colorSpace=THREE.SRGBColorSpace; return t;
}
function sign3D(p,txt,w,h,x,y,z,ry,bg,fg){
  var g=new THREE.Group(); g.position.set(x,y,z); g.rotation.y=ry||0; p.add(g);
  box(g,w,h,0.1,0,0,0,0x2e2a27);
  var cv=document.createElement("canvas"); cv.width=640; cv.height=160;
  var ctx=cv.getContext("2d"); roundRect(ctx,8,8,624,144,32); ctx.fillStyle=bg||"#0e9594"; ctx.fill();
  ctx.lineWidth=8; ctx.strokeStyle="#ffffff"; ctx.stroke();
  var fs = Math.min(76, Math.floor(540 / Math.max(5, txt.length * 0.62)));
  ctx.fillStyle=fg||"#ffffff"; ctx.font="800 " + fs + "px Arial, sans-serif"; ctx.textAlign="center"; ctx.textBaseline="middle";
  ctx.fillText(txt,320,86,560);
  var tex=new THREE.CanvasTexture(cv); tex.colorSpace=THREE.SRGBColorSpace;
  var mat=new THREE.MeshStandardMaterial({ map:tex, emissive:0xffffff, emissiveMap:tex, emissiveIntensity:0.10, roughness:0.45 });
  signMats.push(mat);
  add(g, new THREE.Mesh(new THREE.PlaneGeometry(w-0.06,h-0.06), mat), 0,0,0.06,{cast:false});
  return g;
}
function phoneScreenTex(){
  var cv=document.createElement("canvas"); cv.width=640; cv.height=360;
  var ctx=cv.getContext("2d");
  var bg=ctx.createLinearGradient(0,0,640,360);
  bg.addColorStop(0,"#0f172a"); bg.addColorStop(1,"#1e3a5f");
  ctx.fillStyle=bg; ctx.fillRect(0,0,640,360);
  // Ikon baterai utama
  roundRect(ctx,105,92,380,176,28); ctx.strokeStyle="#e2e8f0"; ctx.lineWidth=14; ctx.stroke();
  roundRect(ctx,492,140,30,80,10); ctx.fillStyle="#e2e8f0"; ctx.fill();
  // 4 bar hijau/biru (80% optimal) + 1 bar oranye transparan (100% berisiko)
  var cols=["#10b981","#22c55e","#38bdf8","#38bdf8"];
  for (var i=0;i<4;i++){
    roundRect(ctx,124+i*70,112,58,136,12); ctx.fillStyle=cols[i]; ctx.fill();
  }
  roundRect(ctx,404,112,58,136,12); ctx.fillStyle="rgba(249,115,22,0.38)"; ctx.fill();
  ctx.strokeStyle="#f97316"; ctx.lineWidth=4; ctx.stroke();
  ctx.fillStyle="#ffffff"; ctx.font="900 44px Arial, sans-serif"; ctx.textAlign="center";
  ctx.fillText("80% OPTIMAL",320,56);
  ctx.fillStyle="#fbbf24"; ctx.font="800 30px Arial, sans-serif";
  ctx.fillText("HINDARI CAS 100%",320,318);
  var t=new THREE.CanvasTexture(cv); t.colorSpace=THREE.SRGBColorSpace; return t;
}
function gableRoof(p,w,d,h,x,y,z,c){
  var g=new THREE.Group(); g.position.set(x,y,z); p.add(g);
  var a=[-w/2,0,-d/2], b=[w/2,0,-d/2], cc=[w/2,0,d/2], dd=[-w/2,0,d/2], e=[-w/2,h,0], f=[w/2,h,0];
  var pts=[a,b,f,a,f,e,dd,e,f,dd,f,cc,a,e,dd,b,cc,f,a,dd,cc,a,cc,b], flat=[];
  pts.forEach(function(q){ flat.push(q[0],q[1],q[2]); });
  var geo=new THREE.BufferGeometry(); geo.setAttribute("position",new THREE.Float32BufferAttribute(flat,3)); geo.computeVertexNormals();
  var m=new THREE.Mesh(geo, M(c,0.9,true)); m.castShadow=true; m.receiveShadow=true; g.add(m);
  cyl(g,0.09,0.09,w+0.12,0,h+0.02,0,c,{rz:Math.PI/2});
  box(g,w+0.14,0.12,0.1,0,0.02,-d/2-0.02,0xffffff);
  box(g,w+0.14,0.12,0.1,0,0.02,d/2+0.02,0xffffff);
  return g;
}

var swayTrees=[], clouds=[], birds=[], vehicles=[], pathDots=[], heroParts=[], liftRoofs=[], glowRings=[];

function tree(p,x,z,s,col){
  var g=new THREE.Group(); g.position.set(x,0,z); g.scale.setScalar(s||1); p.add(g);
  cyl(g,0.1,0.15,1.2,0,0.6,0,0x7a4a2b);
  var cr=new THREE.Group(); cr.position.y=1.15; g.add(cr);
  var lc=col||pick([0x4e9b47,0x5cab4e,0x3f8f4f,0x6ab04c]);
  sph(cr,0.8,0,0.72,0,lc,{flat:true}); sph(cr,0.56,-0.5,0.38,0.16,lc,{flat:true});
  sph(cr,0.58,0.5,0.4,-0.15,lc,{flat:true}); sph(cr,0.44,0.06,1.2,-0.1,lc,{flat:true});
  swayTrees.push({ g:cr, phase:rnd()*6.28, amp:0.04 });
  return g;
}
function pottedPlant(p,x,y,z,s){
  var g=new THREE.Group(); g.position.set(x,y,z); g.scale.setScalar(s||1); p.add(g);
  cyl(g,0.42,0.32,0.58,0,0.29,0,0xc8553d,{seg:10});
  cyl(g,0.38,0.38,0.08,0,0.58,0,0x5c3a21,{seg:10});
  sph(g,0.46,0,0.95,0,0x2a9d8f,{flat:true});
  sph(g,0.32,-0.25,1.18,0.15,0x4e9b47,{flat:true});
  sph(g,0.3,0.25,1.12,-0.12,0x6ab04c,{flat:true});
  return g;
}
function car(p,c,len,isBus){
  len = len || (isBus ? 7.6 : 3.4);
  var g = new THREE.Group(); p.add(g);
  if (isBus){
    box(g,len,1.55,1.95,0,1.15,0,0xf8fafc,{rough:0.32});
    box(g,len+0.03,0.45,1.98,0,0.65,0,0x1d4ed8,{rough:0.35});
    box(g,len*0.86,0.58,2.0,0,1.42,0,0,{mat:glassMat,cast:false});
    box(g,len*0.5,0.18,1.96,0,1.98,0,0x0284c7);
    [-len*0.32,len*0.32].forEach(function(wx){
      cyl(g,0.42,0.42,0.28,wx,0.42,0.92,0x1e293b,{rx:Math.PI/2});
      cyl(g,0.42,0.42,0.28,wx,0.42,-0.92,0x1e293b,{rx:Math.PI/2});
    });
    sph(g,0.13,len/2+0.02,0.72,0.65,0,{mat:bulbMat,cast:false});
    sph(g,0.13,len/2+0.02,0.72,-0.65,0,{mat:bulbMat,cast:false});
    return g;
  }
  box(g,len,0.62,1.62,0,0.58,0,c,{rough:0.35});
  box(g,len*0.52,0.55,1.42,-len*0.04,1.12,0,c,{rough:0.35});
  box(g,len*0.54,0.38,1.48,-len*0.04,1.14,0,0,{mat:glassMat,cast:false});
  [[-len*0.33,0.82],[len*0.33,0.82],[-len*0.33,-0.82],[len*0.33,-0.82]].forEach(function(q){
    cyl(g,0.35,0.35,0.24,q[0],0.35,q[1],0x212b31,{rx:Math.PI/2});
  });
  sph(g,0.1,len/2+0.02,0.66,0.52,0,{mat:bulbMat,cast:false});
  sph(g,0.1,len/2+0.02,0.66,-0.52,0,{mat:bulbMat,cast:false});
  return g;
}

// Langit, matahari, bulan, bintang, awan, burung
var sunBall = sph(scene,2.2,-28,25,-42,0,{detail:2,cast:false,recv:false,mat:new THREE.MeshBasicMaterial({color:0xffdf7e,transparent:true,fog:false})});
var moonBall = sph(scene,1.5,26,24,-42,0,{detail:2,cast:false,recv:false,mat:new THREE.MeshBasicMaterial({color:0xf4f1de,transparent:true,opacity:0,fog:false})});
var starPos=[]; for (var si=0;si<320;si++){ var sa=rnd()*6.28, se=0.25+rnd()*1.15; starPos.push(Math.cos(sa)*Math.cos(se)*90,Math.sin(se)*90,Math.sin(sa)*Math.cos(se)*90-16); }
var starGeo=new THREE.BufferGeometry(); starGeo.setAttribute("position",new THREE.Float32BufferAttribute(starPos,3));
var starMat=new THREE.PointsMaterial({color:0xffffff,size:0.55,transparent:true,opacity:0,fog:false,depthWrite:false});
scene.add(new THREE.Points(starGeo,starMat));
var cloudMat=new THREE.MeshStandardMaterial({color:0xffffff,roughness:1,transparent:true,opacity:0.95,flatShading:true});
for (var ci=0;ci<7;ci++){
  var cg=new THREE.Group();
  sph(cg,1.2,0,0,0,0,{mat:cloudMat,flat:true,sy:0.52,cast:false});
  sph(cg,0.9,-1.05,-0.1,0.12,0,{mat:cloudMat,flat:true,sy:0.48,cast:false});
  sph(cg,0.95,1.05,-0.1,-0.1,0,{mat:cloudMat,flat:true,sy:0.5,cast:false});
  cg.scale.setScalar(1.4+rnd()*1.5); cg.position.set(-30+rnd()*60,15.5+rnd()*5,-26+rnd()*28);
  scene.add(cg); clouds.push({g:cg,speed:0.35+rnd()*0.4,x0:cg.position.x});
}
var birdMat=new THREE.MeshBasicMaterial({color:0x475569,transparent:true,opacity:0.72});
for (var bi=0;bi<6;bi++){
  var bg2=new THREE.Group(); scene.add(bg2);
  var wl=box(bg2,0.55,0.03,0.14,-0.27,0,0,0,{mat:birdMat,cast:false});
  var wr=box(bg2,0.55,0.03,0.14,0.27,0,0,0,{mat:birdMat,cast:false});
  birds.push({g:bg2,wl:wl,wr:wr,phase:bi*1.1,r:11+bi*1.1,h:12.5+(bi%3)*1.2});
}

// Alas diorama + jalan raya
var world=new THREE.Group(); scene.add(world);
var isBattery = (WORLD === "science_lab" && SUBTHEME === "battery");
box(world,58,1.5,50,0,-0.76,-1, WORLD==="nature_world"?0x1d4ed8:(isBattery?0x475569:0x8a5a3b));
var groundTex = WORLD==="nature_world"
  ? speckleTex("#0ea5e9",["#38bdf8","#0284c7","#7dd3fc"],14)
  : (isBattery
      ? speckleTex("#cbd5e1",["#e2e8f0","#94a3b8","#bae6fd"],10)
      : speckleTex("#79b657",["#5da24a","#93c96e","#6cab52"],16));
add(world,new THREE.Mesh(new THREE.PlaneGeometry(58,50),new THREE.MeshStandardMaterial({map:groundTex,roughness:WORLD==="nature_world"?0.25:0.95})),0,0.01,-1,{rx:-Math.PI/2,cast:false});

var asphaltTex=speckleTex("#3d4450",["#2f3540","#4c5563"],10);
if (WORLD !== "nature_world" && !isBattery){
  add(world,new THREE.Mesh(new THREE.PlaneGeometry(58,5.2),new THREE.MeshStandardMaterial({map:asphaltTex,roughness:0.95})),0,0.03,10.6,{rx:-Math.PI/2,cast:false});
  box(world,58,0.14,1.3,0,0.07,7.5,0xd9d9d2);
  for (var dx=-26;dx<=26;dx+=3.2) box(world,1.6,0.025,0.2,dx,0.05,10.6,0xffffff,{cast:false});
}

var pathCurve=new THREE.CatmullRomCurve3([new THREE.Vector3(-3.2,0.8,8.5),new THREE.Vector3(-0.6,0.8,6.2),new THREE.Vector3(1.2,0.8,2.2),new THREE.Vector3(2.4,0.8,-2.5)]);

// Bangun Dunia Sesuai Topik
var hero = new THREE.Group(); scene.add(hero);
if (WORLD === "city_traffic"){
  box(world,58,0.06,2.8,0,0.035,8.9,0x991b1b,{cast:false});
  var halte = new THREE.Group(); halte.position.set(0,0.14,6.4); hero.add(halte);
  box(halte,8.6,0.35,2.6,0,0.18,0,0xe2e8f0);
  box(halte,8.4,0.22,2.8,0,3.05,0,0x1d4ed8);
  box(halte,8.1,2.6,0.12,0,1.65,-1.1,0,{mat:glassMat,cast:false});
  [-3.8,-1.2,1.2,3.8].forEach(function(px){ box(halte,0.18,2.8,0.18,px,1.5,1.1,0x334155); });
  sign3D(halte,"HALTE BRT",3.8,0.72,0,3.58,1.3,0,"#1d4ed8","#ffffff");
  heroParts.push({g:halte, delay:0.2});
  [[-10.5,-3,4.8,9.5,4.8,0xdbeafe],[-5.2,-4.5,4.6,12.5,4.6,0xfde68a],[0.8,-5.2,5.6,15.5,5.2,0xcffafe],[7.2,-4.2,5.0,11.0,4.8,0xfce7f3],[13,-2.5,4.6,8.5,4.6,0xd8f3dc]].forEach(function(b,idx){
    var gg=new THREE.Group(); gg.position.set(b[0],0,b[1]); hero.add(gg);
    box(gg,b[2],b[3],b[4],0,b[3]/2,0,b[5],{rough:0.65});
    for (var wy=1.6; wy<b[3]-1.0; wy+=1.8){
      box(gg,b[2]*0.72,0.75,0.08,0,wy,b[4]/2+0.05,0,{mat:glassMat,cast:false});
    }
    heroParts.push({g:gg, delay:0.12*idx});
  });
  [-12,-6,6,12].forEach(function(tx){ tree(world,tx,6.8,0.95); });
  var bus1=car(world,0x1d4ed8,7.4,true); vehicles.push({g:bus1,lane:8.9,dir:1,speed:4.2,offset:-6});
  var bus2=car(world,0x1d4ed8,7.4,true); vehicles.push({g:bus2,lane:8.9,dir:1,speed:4.2,offset:18});
  var c1=car(world,0xe4572e,3.4,false); vehicles.push({g:c1,lane:11.6,dir:-1,speed:3.4,offset:8});
  var c2=car(world,0xffc53d,3.4,false); vehicles.push({g:c2,lane:11.6,dir:-1,speed:3.4,offset:-14});
} else if (WORLD === "science_lab" && SUBTHEME === "battery"){
  // DIORAMA 3D SMARTPHONE & CUTAWAY BATERAI LITHIUM-ION (Meja Studio Isometric)
  var desk=new THREE.Group(); hero.add(desk);
  box(desk,18.0,0.65,12.6,-0.2,0.32,-0.5,0xf1f5f9,{rough:0.55});
  box(desk,18.4,0.28,13.0,-0.2,0.02,-0.5,0x334155,{rough:0.45});
  // Karpet desk mat biru lembut
  box(desk,14.8,0.08,9.6,0.2,0.68,-0.2,0xe0f2fe,{rough:0.85,cast:false});

  // Bodi Smartphone Berongga (cutaway)
  var phone=new THREE.Group(); phone.position.set(1.2,0.72,-0.2); hero.add(phone);
  // Lantai casing aluminium bawah + 4 dinding tipis
  box(phone,10.6,0.22,6.0,0,0.11,0,0x1e293b,{rough:0.35});
  box(phone,10.6,0.78,0.28,0,0.50,-2.86,0x334155,{rough:0.32});
  box(phone,10.6,0.78,0.28,0,0.50,2.86,0x334155,{rough:0.32});
  box(phone,0.28,0.78,5.44,-5.16,0.50,0,0x334155,{rough:0.32});
  box(phone,0.28,0.78,5.44,5.16,0.50,0,0x334155,{rough:0.32});
  // Port USB-C
  box(phone,0.22,0.26,0.86,-5.32,0.44,0.3,0x0f172a);
  // Modul kamera menonjol di sisi kanan belakang
  box(phone,1.65,0.26,1.65,4.1,0.35,-1.85,0x0f172a);
  cyl(phone,0.34,0.34,0.22,3.75,0.52,-2.2,0x38bdf8,{seg:18});
  cyl(phone,0.34,0.34,0.22,4.45,0.52,-1.5,0x38bdf8,{seg:18});

  // Baterai Lithium-Ion 4 Sel Bercahaya (terlihat penuh saat cover diangkat!)
  box(phone,5.8,0.22,4.6,-1.65,0.33,0,0x0f172a,{rough:0.5});
  var cellXs=[-3.55,-2.28,-1.02,0.25];
  cellXs.forEach(function(cx,ci){
    var bCol=batteryCellColors[ci];
    var bm=new THREE.MeshStandardMaterial({color:bCol,emissive:bCol,emissiveIntensity:0.55,roughness:0.25,metalness:0.15});
    batteryMats.push(bm);
    box(phone,1.08,0.48,3.9,cx,0.62,0,0,{mat:bm});
    box(phone,0.42,0.16,0.28,cx,0.58,-2.08,0xe2e8f0);
  });
  // Busbar perak pengikat sel
  box(phone,5.3,0.08,0.24,-1.65,0.89,-1.35,0xe2e8f0);
  box(phone,5.3,0.08,0.24,-1.65,0.89,1.35,0xe2e8f0);

  // Kumparan Copper Wireless Charging + PCB Microchip
  var coilMat=new THREE.MeshStandardMaterial({color:0xd97706,emissive:0xb45309,emissiveIntensity:0.28,roughness:0.28,metalness:0.65});
  add(phone,new THREE.Mesh(new THREE.TorusGeometry(1.18,0.16,12,32),coilMat),2.8,0.56,0.2,{rx:Math.PI/2});
  add(phone,new THREE.Mesh(new THREE.TorusGeometry(0.78,0.12,10,28),coilMat),2.8,0.56,0.2,{rx:Math.PI/2});
  box(phone,2.6,0.18,1.5,2.8,0.34,1.85,0x0f766e,{rough:0.4});
  box(phone,1.0,0.24,0.85,2.8,0.49,1.85,0x0f172a);
  [-0.3,0,0.3].forEach(function(px){ box(phone,0.12,0.08,1.08,2.8+px,0.44,1.85,0xfacc15); });

  // Cover Layar Smartphone yang Terangkat saat Cutaway (liftRoofs)
  var coverG=new THREE.Group(); coverG.position.set(0,0.92,0); phone.add(coverG);
  box(coverG,10.55,0.16,5.95,0,0.08,0,0x0f172a,{rough:0.22});
  var scrMat=new THREE.MeshStandardMaterial({map:phoneScreenTex(),emissive:0xffffff,emissiveMap:phoneScreenTex(),emissiveIntensity:0.28,roughness:0.15,transparent:true,opacity:0.93});
  signMats.push(scrMat);
  add(coverG,new THREE.Mesh(new THREE.PlaneGeometry(9.6,5.1),scrMat),0,0.17,0,{rx:-Math.PI/2,cast:false});
  liftRoofs.push({g:coverG, baseY:0.92});
  heroParts.push({g:phone, delay:0.12});

  // Adapter Charger 20W + Kabel Melengkung ke USB-C
  var charger=new THREE.Group(); charger.position.set(-7.1,0.68,2.3); hero.add(charger);
  box(charger,2.0,1.65,1.5,0,0.82,0,0xf8fafc,{rough:0.3});
  box(charger,0.18,0.18,0.5,-1.05,0.82,-0.32,0x94a3b8);
  box(charger,0.18,0.18,0.5,-1.05,0.82,0.32,0x94a3b8);
  cyl(charger,0.2,0.2,0.35,1.12,0.62,0,0x0e9594,{rz:Math.PI/2});
  sign3D(charger,"20W",1.5,0.52,0,1.02,0.82,0.18,"#0e9594","#ffffff");
  heroParts.push({g:charger, delay:0.25});

  pathCurve=new THREE.CatmullRomCurve3([
    new THREE.Vector3(-6.0,1.25,2.3),
    new THREE.Vector3(-5.5,0.95,1.8),
    new THREE.Vector3(-5.1,1.02,0.6),
    new THREE.Vector3(-4.1,1.20,0.1),
    new THREE.Vector3(-1.6,1.34,0.0),
    new THREE.Vector3(0.4,1.34,-0.2)
  ]);
  var cableMat=new THREE.MeshStandardMaterial({color:0x0f172a,roughness:0.45});
  add(hero,new THREE.Mesh(new THREE.TubeGeometry(pathCurve,32,0.12,10,false),cableMat),0,0,0,{cast:true});

  // Papan Info 3D (tanpa kepotong!) + Tanaman Mini + Lampu Meja
  sign3D(hero,"BATAS 80% AWET",3.8,0.72,-1.1,2.65,-4.3,0,"#10b981","#ffffff");
  sign3D(hero,"STOP 100%",3.0,0.66,3.4,2.35,-4.3,0,"#e4572e","#ffffff");
  pottedPlant(hero,-6.8,0.68,-3.9,1.25);
  pottedPlant(hero,7.2,0.68,-3.6,1.15);
  var lamp=new THREE.Group(); lamp.position.set(6.9,0.68,2.8); hero.add(lamp);
  cyl(lamp,0.75,0.85,0.22,0,0.11,0,0x334155);
  cyl(lamp,0.09,0.09,2.8,0,1.55,0,0x475569);
  cone(lamp,0.95,0.85,0,2.95,0,0xfef3c7,{mat:bulbMat});
  heroParts.push({g:lamp, delay:0.35});
  warmLight.position.set(6.9,3.5,2.8);
  streetLight.position.set(-1.0,4.2,1.5);
} else if (WORLD === "science_lab"){
  box(hero,12,0.6,12,0,0.3,0,0xe2e8f0);
  var shell=new THREE.Group(); shell.position.set(0,0.6,0); hero.add(shell);
  box(shell,6.8,4.2,6.8,0,2.1,0,0x334155,{rough:0.4});
  box(shell,6.2,3.6,0.2,0,2.1,3.38,0,{mat:glassMat,cast:false});
  var coreMat=new THREE.MeshStandardMaterial({color:0x38bdf8,emissive:0x0ea5e9,emissiveIntensity:0.9,roughness:0.25});
  batteryMats.push(coreMat);
  cyl(shell,1.45,1.45,3.0,0,2.0,0,0x38bdf8,{mat:coreMat});
  var lid=new THREE.Group(); lid.position.set(0,4.25,0); shell.add(lid);
  box(lid,7.2,0.45,7.2,0,0.22,0,0x0f172a);
  cyl(lid,1.6,1.6,0.35,0,0.55,0,0xf59e0b);
  liftRoofs.push({g:lid, baseY:4.25});
  [-4.2,4.2].forEach(function(px){
    var pod=new THREE.Group(); pod.position.set(px,0.6,0); hero.add(pod);
    cyl(pod,1.2,1.3,2.4,0,1.2,0,0x2a9d8f);
    sph(pod,0.9,0,2.6,0,0xffd93b,{detail:2});
    heroParts.push({g:pod,delay:0.35});
  });
  [[-10,-5],[10,-5],[-10,4],[10,4]].forEach(function(q){ tree(world,q[0],q[1],1.1); });
  var c1=car(world,0x2563eb,3.5,false); vehicles.push({g:c1,lane:10.6,dir:1,speed:3.1,offset:-5});
} else if (WORLD === "nature_world"){
  cyl(hero,7.5,9.0,1.6,0,0.6,-1,0x6cab52,{seg:10});
  cone(hero,3.4,4.8,-2.2,3.6,-2.5,0x4d7c0f,{seg:9,flat:true});
  cone(hero,1.3,1.6,-2.2,5.6,-2.5,0xe2e8f0,{seg:9,flat:true});
  [[-4.2,1.2],[3.5,1.5],[4.2,-2.2],[-1.5,3.2],[1.2,-3.8]].forEach(function(q){
    var t=tree(hero,q[0],q[1],0.9+rnd()*0.4); t.position.y=1.4;
  });
  var hut=new THREE.Group(); hut.position.set(2.2,1.4,0.6); hero.add(hut);
  box(hut,2.6,1.6,2.2,0,0.8,0,0xffe5d9); gableRoof(hut,3.1,2.7,1.1,0,1.6,0,0xc8553d);
  heroParts.push({g:hut,delay:0.25});
  var boat=car(world,0xd97706,3.2,false); boat.position.y=0.05; vehicles.push({g:boat,lane:9.8,dir:1,speed:2.2,offset:0});
} else {
  // ARCHITECTURE (Persis DNA diorama tanah bentuk L milik pengguna!)
  var lot=new THREE.Shape(); [[-5,7.2],[5,7.2],[5,-7.6],[0.5,-7.6],[0.5,3.2],[-5,3.2]].forEach(function(p,i){ if(i===0)lot.moveTo(p[0],-p[1]); else lot.lineTo(p[0],-p[1]); });
  var lotM=new THREE.Mesh(new THREE.ExtrudeGeometry(lot,{depth:0.25,bevelEnabled:false}),new THREE.MeshStandardMaterial({map:speckleTex("#e8d8ae",["#d9c48f","#cbb37e"],6),roughness:1}));
  lotM.rotation.x=-Math.PI/2; lotM.position.y=0.02; lotM.receiveShadow=true; scene.add(lotM);

  var warung=new THREE.Group(); warung.position.set(2.8,0.27,5.2); hero.add(warung);
  box(warung,3.9,2.2,3.1,0,1.1,0,0xfff3d6);
  box(warung,4.1,0.08,1.2,0,1.95,1.85,0,{mat:new THREE.MeshStandardMaterial({map:stripesTex("#0e9594","#ffffff"),side:THREE.DoubleSide}),rx:0.3});
  box(warung,2.8,0.85,0.6,0,0.45,0.9,0x9c6644);
  sign3D(warung,"KOPI & USAHA",3.0,0.58,0,1.65,2.38,0,"#0b6e6d");
  heroParts.push({g:warung,delay:0.1});

  var kf=new THREE.Group(); kf.position.set(2.8,2.55,5.2); hero.add(kf);
  box(kf,3.8,0.16,3.1,0,0.08,0,0xe2e8f0);
  box(kf,3.8,2.0,0.18,0,1.0,-1.46,0xffd166);
  box(kf,0.18,2.0,3.1,-1.81,1.0,0,0xffd166);
  box(kf,0.18,2.0,3.1,1.81,1.0,0,0xffd166);
  box(kf,0.14,1.85,2.74,0,0.98,0,0xfff3d6);
  box(kf,1.15,2.0,0.18,-1.22,1.0,1.46,0xffd166);
  box(kf,1.15,2.0,0.18,1.22,1.0,1.46,0xffd166);
  box(kf,1.3,1.2,0.18,0,1.4,1.46,0xffd166);
  box(kf,0.95,1.25,0.08,-0.92,0.78,1.58,0,{mat:glassMat,cast:false});
  box(kf,0.95,1.25,0.08,0.92,0.78,1.58,0,{mat:glassMat,cast:false});
  box(kf,1.0,0.34,1.75,-0.98,0.33,-0.25,0x4cc9f0);
  box(kf,0.82,0.16,0.42,-0.98,0.56,-0.88,0xffffff);
  box(kf,1.0,0.34,1.75,0.98,0.33,-0.25,0xff8fab);
  box(kf,0.82,0.16,0.42,0.98,0.56,-0.88,0xffffff);
  var kfRoof=new THREE.Group(); kfRoof.position.y=2.0; kf.add(kfRoof);
  gableRoof(kfRoof,4.3,3.6,1.15,0,0,0,0xc8553d);
  liftRoofs.push({g:kfRoof,baseY:2.0});
  heroParts.push({g:kf,delay:0.35});

  var rm=new THREE.Group(); rm.position.set(2.75,0.27,-4.6); hero.add(rm);
  box(rm,4.0,2.2,3.6,0,1.1,0,0xffe5d9);
  box(rm,1.2,1.2,0.1,-1.0,1.15,1.84,0,{mat:glassMat,cast:false});
  box(rm,1.2,1.2,0.1,1.0,1.15,1.84,0,{mat:glassMat,cast:false});
  sign3D(rm,"RUMAH PRIVAT",2.8,0.52,0,2.0,1.9,0,"#c8553d");
  var rmTop=new THREE.Group(); rmTop.position.y=2.25; rm.add(rmTop);
  box(rmTop,4.0,0.16,3.6,0,0.08,0,0xf1f5f9);
  box(rmTop,4.0,2.0,0.18,0,1.0,-1.71,0xfde68a);
  box(rmTop,4.0,2.0,0.18,0,1.0,1.71,0xfde68a);
  box(rmTop,0.18,2.0,3.6,-1.91,1.0,0,0xfde68a);
  box(rmTop,0.18,2.0,3.6,1.91,1.0,0,0xfde68a);
  box(rmTop,0.14,1.85,3.24,0,0.98,0,0xfffbeb);
  box(rmTop,1.05,0.36,1.9,-1.0,0.34,-0.22,0x2a9d8f);
  box(rmTop,0.84,0.16,0.44,-1.0,0.58,-0.92,0xffffff);
  box(rmTop,1.05,0.36,1.9,1.0,0.34,-0.22,0x4361ee);
  box(rmTop,0.84,0.16,0.44,1.0,0.58,-0.92,0xffffff);
  box(rmTop,0.55,0.34,0.55,-1.25,0.33,1.08,0x9c6644);
  box(rmTop,0.55,0.34,0.55,1.25,0.33,1.08,0x9c6644);
  var rmRoof=new THREE.Group(); rmRoof.position.y=2.0; rmTop.add(rmRoof);
  gableRoof(rmRoof,4.4,4.0,1.2,0,0,0,0x2a9d8f);
  liftRoofs.push({g:rmRoof,baseY:2.0});
  heroParts.push({g:rm,delay:0.55});

  box(world,2.6,0.12,4.4,2.4,0.28,0.3,0x6cab52);
  tree(world,2.4,-0.2,1.1);
  [[-2.5,-4.4,4.4,4.0,0xfff3b0,0xc8553d],[-11,-2,4.5,4.2,0xdbeafe,0x546e7a],[11,-1.5,4.5,4.2,0xfce7f3,0x8d6e63],[-10,4.2,4.4,3.8,0xd8f3dc,0x2a9d8f],[10.8,4.6,4.4,3.8,0xffe5d9,0xb3543f]].forEach(function(n){
    var ng=new THREE.Group(); ng.position.set(n[0],0,n[1]); world.add(ng);
    box(ng,n[2],2.35,n[3],0,1.17,0,n[4]); gableRoof(ng,n[2]+0.5,n[3]+0.5,1.1,0,2.35,0,n[5]);
  });
  [-7.5,7.5,13,-13].forEach(function(tx){ tree(world,tx,6.4,1.0); });
  var c1=car(world,0xd64545,3.5,false); vehicles.push({g:c1,lane:9.8,dir:1,speed:2.8,offset:0});
  var c2=car(world,0xffc53d,4.1,false); vehicles.push({g:c2,lane:9.8,dir:1,speed:2.8,offset:-22});
  var c3=car(world,0x4361ee,3.4,false); vehicles.push({g:c3,lane:11.6,dir:-1,speed:3.1,offset:11});
}

// Panah sorot oranye + cincin kuning berdenyut + jalur titik mengalir
var arrowG=new THREE.Group(); scene.add(arrowG);
var aMat=new THREE.MeshStandardMaterial({color:0xff8c42,emissive:0xe4572e,emissiveIntensity:0.65});
cyl(arrowG,0.18,0.18,0.9,0,0.85,0,0,{mat:aMat});
cone(arrowG,0.48,0.85,0,0.05,0,0,{mat:aMat,rx:Math.PI});
var ringMat=new THREE.MeshStandardMaterial({color:0xffd93b,emissive:0xffb703,emissiveIntensity:0.85,transparent:true,opacity:0.88});
var ringMesh=add(scene,new THREE.Mesh(new THREE.TorusGeometry(1,0.06,10,42),ringMat),0,0.38,0,{rx:Math.PI/2,cast:false});

var pMat=new THREE.MeshStandardMaterial({color:0x38bdf8,emissive:0x0ea5e9,emissiveIntensity:0.95,transparent:true,opacity:0.96});
for (var pi=0;pi<14;pi++){ pathDots.push(sph(scene,0.16,0,-10,0,0,{mat:pMat,cast:false})); }

var daySky=new THREE.Color(0xaee2ff), duskSky=new THREE.Color(0xff9e64), nightSky=new THREE.Color(0x16264d);
var sunDay=new THREE.Color(0xfff2d8), sunNight=new THREE.Color(0x8fb4e8);
var _cc=new THREE.Color(), _target=new THREE.Vector3();
var _okCol=new THREE.Color(0x10b981), _warnCol=new THREE.Color(0xf97316);

function setBatteryWarning(w){
  if (!batteryMats.length) return;
  for (var bi=0; bi<batteryMats.length; bi++){
    var base=new THREE.Color(batteryCellColors[bi % batteryCellColors.length]);
    var mixed=base.lerp(_warnCol, w);
    batteryMats[bi].color.copy(mixed);
    batteryMats[bi].emissive.copy(mixed);
    batteryMats[bi].emissiveIntensity = lerp(0.55, 1.35, w);
  }
}

function applyNight(n){
  if (n<0.5) _cc.copy(daySky).lerp(duskSky,n*2); else _cc.copy(duskSky).lerp(nightSky,(n-0.5)*2);
  skyColor.copy(_cc); scene.fog.color.copy(_cc);
  hemi.intensity=lerp(0.88,0.34,n); sun.intensity=lerp(2.35,0.42,n);
  sun.color.copy(sunDay).lerp(sunNight,n);
  glassMat.emissiveIntensity=lerp(0.06,1.8,n);
  bulbMat.emissiveIntensity=lerp(0.3,2.8,n);
  signMats.forEach(function(m){ m.emissiveIntensity=lerp(0.10,0.85,n); });
  warmLight.intensity=28*n; streetLight.intensity=22*n;
  starMat.opacity=0.95*n; moonBall.material.opacity=n; sunBall.material.opacity=1-n;
  birdMat.opacity=0.72*(1-n);
}
"""


def _build_html_diorama(plan: dict) -> str:
    three_code = THREE_JS_PATH.read_text(encoding="utf-8") if THREE_JS_PATH.exists() else ""
    data_json = json.dumps(plan, ensure_ascii=False).replace("</", "<\\/")
    safe_title = _html.escape(str(plan['title']))
    safe_label = _html.escape(str(plan['scenes'][0]['label']))
    css = _shared_shell_css("background: #aee2ff;")
    sub_js = _shared_subtitle_js()
    world_js = build_diorama_world_js()

    return f"""<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{safe_title}</title>
<style>{css}</style>
</head>
<body>
<main class="stage" id="stage">
  <div class="vignette"></div>
  <div class="label-wrap"><div class="label" id="label">{safe_label}</div></div>
  <div class="scene-chip" id="sceneChip">1/{len(plan['scenes'])}</div>
  <div class="subtitle-wrap"><span class="subtitle" id="subtitle"></span></div>
  <div class="controls">
    <button class="play-btn" id="playBtn">Play</button>
    <input class="seek" id="seek" type="range" min="0" max="{plan['duration']}" step="0.01" value="0" />
    <div class="time" id="time">0:00</div>
  </div>
</main>
<script>{three_code}</script>
<script>
"use strict";
var DATA = {data_json};
var DURATION = DATA.duration;
var WORLD = DATA.world || "architecture";
var SUBTHEME = DATA.subtheme || "";
window.__animReady = false;
window.__dioramaReady = false;
{sub_js}
{world_js}

function applyCamera(t){{
  var sc=DATA.scenes, idx=sceneIndexAt(t);
  var A=sc[idx].cam, B=sc[Math.min(sc.length-1,idx+1)].cam;
  var f=smooth(sc[idx].start, sc[idx].start+sc[idx].dur, t);
  var az=lerp(A[0],B[0],f)+Math.sin(t*0.35)*3.2;
  var el=lerp(A[1],B[1],f)+Math.sin(t*0.25)*1.1;
  var dist=lerp(A[2],B[2],f)-Math.sin(f*Math.PI)*3.5; // zoom-in/out dramatis tiap adegan!
  _target.set(lerp(A[3],B[3],f),lerp(A[4],B[4],f),lerp(A[5],B[5],f));
  var azr=az*Math.PI/180, elr=el*Math.PI/180;
  camera.position.set(_target.x+dist*Math.sin(azr)*Math.cos(elr), _target.y+dist*Math.sin(elr), _target.z+dist*Math.cos(azr)*Math.cos(elr));
  camera.lookAt(_target);
}}

function applyTime(t){{
  t=Math.max(0,Math.min(DURATION,t));
  var idx=sceneIndexAt(t), sc=DATA.scenes[idx];
  heroParts.forEach(function(hp){{
    var s=easeOutBack(clamp01((t-hp.delay)/0.65));
    hp.g.scale.setScalar(Math.max(0.02,s));
  }});
  var liftAmt = (sc.action==="cutaway_roof" || (t>DURATION*0.45 && t<DURATION*0.72)) ? smooth(DURATION*0.42,DURATION*0.48,t)*(1-smooth(DURATION*0.68,DURATION*0.74,t)) : 0;
  liftRoofs.forEach(function(lr){{
    lr.g.position.y=lr.baseY + liftAmt*2.05;
    lr.g.rotation.x=-0.18*liftAmt;
  }});
  if (typeof setBatteryWarning === "function") setBatteryWarning(liftAmt * 0.85);
  var fc=sc.focus;
  arrowG.visible=!!fc; ringMesh.visible=!!fc;
  if (fc){{
    arrowG.position.set(fc[0],fc[1]+Math.sin(t*2.8)*0.28,fc[2]);
    ringMesh.position.set(fc[0],0.38,fc[2]);
    ringMesh.scale.setScalar(fc[3]*(1+0.09*Math.sin(t*3.5)));
  }}
  var showPath = (sc.action==="path_flow" || sc.action==="highlight_front" || (t>DURATION*0.25 && t<DURATION*0.58));
  pathDots.forEach(function(d,i){{
    d.visible=showPath;
    if (showPath){{
      var u=((t*0.16)+i/pathDots.length)%1;
      d.position.copy(pathCurve.getPointAt(u));
      d.scale.setScalar(1+0.28*Math.sin(t*7+i));
    }}
  }});
  vehicles.forEach(function(v){{
    var x=((v.offset+v.dir*v.speed*t+28)%56+56)%56-28;
    v.g.position.set(x,0.03,v.lane);
    v.g.rotation.y=v.dir>0?0:Math.PI;
  }});
  swayTrees.forEach(function(tr){{ tr.g.rotation.z=Math.sin(t*1.6+tr.phase)*tr.amp; }});
  clouds.forEach(function(c){{ c.g.position.x=((c.x0+t*c.speed+34)%68+68)%68-34; }});
  birds.forEach(function(b){{
    var a=t*0.12+b.phase;
    b.g.position.set(Math.cos(a)*b.r,b.h+Math.sin(t+b.phase)*0.5,-7+Math.sin(a)*b.r*0.7);
    b.g.rotation.y=-a;
    var fl=Math.sin(t*9+b.phase)*0.55; b.wl.rotation.z=fl; b.wr.rotation.z=-fl;
  }});
  applyNight(smooth(DURATION*0.74, DURATION*0.86, t));
  applyCamera(t);
  updateOverlayUI(t);
  renderer.render(scene, camera);
}}

var curT=0, playing=false;
function resize(){{
  var w=stage.clientWidth, h=stage.clientHeight;
  renderer.setSize(w,h,false); camera.aspect=w/h; camera.updateProjectionMatrix();
  applyTime(curT);
}}
window.addEventListener("resize",resize);
window.seek=function(t){{ playing=false; curT=Math.max(0,Math.min(DURATION,t)); applyTime(curT); return curT; }};
window.play=function(){{ playing=true; }};
window.pause=function(){{ playing=false; }};
document.getElementById("playBtn").addEventListener("click",function(){{ playing=!playing; }});
document.getElementById("seek").addEventListener("input",function(e){{ window.seek(parseFloat(e.target.value)||0); }});
if (IS_RECORD) document.body.classList.add("record");
resize(); applyTime(0);
window.__animReady=true; window.__dioramaReady=true;
var last=performance.now();
function loop(now){{ requestAnimationFrame(loop); var dt=Math.min(0.1,(now-last)/1000); last=now; if(playing){{ curT+=dt; if(curT>=DURATION){{curT=DURATION;playing=false;}} applyTime(curT); }} }}
if (!IS_RECORD) requestAnimationFrame(loop);
</script>
</body>
</html>"""


def _build_html_whiteboard(plan: dict) -> str:
    data_json = json.dumps(plan, ensure_ascii=False).replace("</", "<\\/")
    safe_title = _html.escape(str(plan['title']))
    safe_label = _html.escape(str(plan['scenes'][0]['label']))
    css = _shared_shell_css("background: #fbfaf6;")
    sub_js = _shared_subtitle_js()

    return f"""<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{safe_title}</title>
<style>{css}</style>
</head>
<body>
<main class="stage" id="stage">
  <canvas id="cv"></canvas>
  <div class="vignette" style="background:radial-gradient(120% 90% at 50% 48%, transparent 66%, rgba(30,41,59,.10) 100%);"></div>
  <div class="label-wrap"><div class="label" id="label">{safe_label}</div></div>
  <div class="scene-chip" id="sceneChip">1/{len(plan['scenes'])}</div>
  <div class="subtitle-wrap"><span class="subtitle" id="subtitle"></span></div>
  <div class="controls">
    <button class="play-btn" id="playBtn">Play</button>
    <input class="seek" id="seek" type="range" min="0" max="{plan['duration']}" step="0.01" value="0" />
    <div class="time" id="time">0:00</div>
  </div>
</main>
<script>
"use strict";
var DATA = {data_json};
var DURATION = DATA.duration;
window.__animReady = false;
{sub_js}

var cv = document.getElementById("cv"), ctx = cv.getContext("2d");
var W = 720, H = 1280;
function resize(){{
  var st = document.getElementById("stage");
  W = Math.max(360, st.clientWidth || 720);
  H = Math.max(640, st.clientHeight || 1280);
  cv.width = W; cv.height = H;
  applyTime(curT);
}}

// ---- Mesin Pena Spidol Studio Real-Time ----
function createStrokeQueue(){{
  var ops = [];
  return {{
    line: function(x1,y1,x2,y2,col,lw){{ ops.push({{t:"line",x1:x1,y1:y1,x2:x2,y2:y2,col:col,lw:lw||6}}); }},
    rect: function(x,y,w,h,r,col,lw){{ ops.push({{t:"rect",x:x,y:y,w:w,h:h,r:r||18,col:col,lw:lw||6}}); }},
    circ: function(cx,cy,r,col,lw){{ ops.push({{t:"circ",cx:cx,cy:cy,r:r,col:col,lw:lw||6}}); }},
    poly: function(pts,col,lw,close){{ ops.push({{t:"poly",pts:pts,col:col,lw:lw||6,close:!!close}}); }},
    render: function(p){{
      var n = ops.length;
      if (!n) return null;
      var scaled = clamp01(p) * n;
      var tip = null;
      ctx.lineCap = "round"; ctx.lineJoin = "round";
      for (var i=0; i<n; i++){{
        var op = ops[i], lp = clamp01(scaled - i);
        if (lp <= 0) break;
        ctx.strokeStyle = op.col || "#1e293b";
        ctx.lineWidth = op.lw;
        ctx.beginPath();
        if (op.t === "line"){{
          var ex = lerp(op.x1,op.x2,lp), ey = lerp(op.y1,op.y2,lp);
          ctx.moveTo(op.x1,op.y1); ctx.lineTo(ex,ey); ctx.stroke();
          if (lp < 1) tip = {{x:ex,y:ey,col:op.col}};
        }} else if (op.t === "rect"){{
          var per = [
            [op.x,op.y],[op.x+op.w,op.y],[op.x+op.w,op.y+op.h],[op.x,op.y+op.h],[op.x,op.y]
          ];
          var seg = lp * 4;
          ctx.moveTo(per[0][0], per[0][1]);
          for (var s=0; s<4; s++){{
            var sp = clamp01(seg - s);
            if (sp <= 0) break;
            var rx = lerp(per[s][0],per[s+1][0],sp), ry = lerp(per[s][1],per[s+1][1],sp);
            ctx.lineTo(rx,ry);
            if (sp < 1) tip = {{x:rx,y:ry,col:op.col}};
          }}
          ctx.stroke();
        }} else if (op.t === "circ"){{
          var ang = -Math.PI/2 + Math.PI * 2 * lp;
          ctx.arc(op.cx, op.cy, op.r, -Math.PI/2, ang);
          ctx.stroke();
          if (lp < 1) tip = {{x:op.cx+Math.cos(ang)*op.r, y:op.cy+Math.sin(ang)*op.r, col:op.col}};
        }} else if (op.t === "poly"){{
          var pts = op.close ? op.pts.concat([op.pts[0]]) : op.pts;
          var segs = pts.length - 1, sg = lp * segs;
          ctx.moveTo(pts[0][0], pts[0][1]);
          for (var k=0; k<segs; k++){{
            var kp = clamp01(sg - k);
            if (kp <= 0) break;
            var px = lerp(pts[k][0],pts[k+1][0],kp), py = lerp(pts[k][1],pts[k+1][1],kp);
            ctx.lineTo(px,py);
            if (kp < 1) tip = {{x:px,y:py,col:op.col}};
          }}
          ctx.stroke();
        }}
      }}
      return tip;
    }}
  }};
}}

function drawMarkerPen(x, y, col, u){{
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(0.62 + Math.sin(u * 26) * 0.04);
  // Bayangan ringan tanpa shadowBlur agar cepat di Canvas2D software
  ctx.fillStyle = "rgba(15,23,42,0.14)";
  ctx.beginPath(); ctx.roundRect(-8,-146,26,136,8); ctx.fill();
  // Ujung nib
  ctx.fillStyle = col || "#2563eb";
  ctx.beginPath(); ctx.moveTo(0,0); ctx.lineTo(-9,-20); ctx.lineTo(9,-20); ctx.closePath(); ctx.fill();
  // Kerucut grip
  ctx.fillStyle = "#e2e8f0";
  ctx.fillRect(-10,-32,20,12);
  // Badan spidol mewah
  ctx.fillStyle = col || "#2563eb";
  ctx.beginPath(); ctx.roundRect(-12,-142,24,112,8); ctx.fill();
  ctx.fillStyle = "rgba(255,255,255,0.35)";
  ctx.fillRect(-6,-132,5,92);
  ctx.fillStyle = "#0f172a";
  ctx.beginPath(); ctx.roundRect(-13,-156,26,18,6); ctx.fill();
  ctx.restore();
}}

function rr(x,y,w,h,r,fill,stroke,lw){{
  ctx.beginPath(); ctx.roundRect(x,y,w,h,r||16);
  if (fill){{ ctx.fillStyle = fill; ctx.fill(); }}
  if (stroke){{ ctx.strokeStyle = stroke; ctx.lineWidth = lw||4; ctx.stroke(); }}
}}

var _paperBg = (function(){{
  var c = document.createElement("canvas");
  c.width = 720; c.height = 1280;
  var p = c.getContext("2d");
  var gr = p.createLinearGradient(0,0,0,1280);
  gr.addColorStop(0, "#ffffff"); gr.addColorStop(1, "#f4f1ea");
  p.fillStyle = gr; p.fillRect(0,0,720,1280);
  p.fillStyle = "rgba(100,116,139,0.16)";
  for (var y=40; y<1260; y+=36) for (var x=34; x<700; x+=36){{
    p.beginPath(); p.arc(x,y,1.6,0,6.28); p.fill();
  }}
  p.strokeStyle = "rgba(15,23,42,0.06)"; p.lineWidth = 3;
  p.beginPath(); p.roundRect(22,22,676,1236,34); p.stroke();
  return c;
}})();

function drawPaperBg(accent){{
  ctx.drawImage(_paperBg, 0, 0);
  // Garis aksen atas sangat halus
  ctx.fillStyle = accent; ctx.globalAlpha = 0.08;
  ctx.beginPath(); ctx.arc(580,260,180,0,6.28); ctx.fill();
  ctx.beginPath(); ctx.arc(140,860,150,0,6.28); ctx.fill();
  ctx.globalAlpha = 1;
}}

// ---- 12 Arketipe Gambar Mewah & Beragam (semua di kanvas logis 720x1280) ----
function drawArchetype(arch, sc, p, t){{
  var q = createStrokeQueue();
  var drawP = clamp01(p / 0.62);
  var fillP = smooth(0.46, 0.78, p);
  var ac = sc.accent || "#e4572e";
  var ink = "#1e293b";

  // Kartu studio bersih pembungkus ilustrasi (bayangan offset cepat tanpa shadowBlur)
  rr(56, 228, 608, 646, 32, "rgba(15,23,42,0.08)");
  rr(56, 216, 608, 646, 32, "rgba(255,255,255,0.94)", "rgba(15,23,42,0.09)", 3);

  if (arch === "bus_transport"){{
    // Koridor BRT + Bus Biru-Putih TransJakarta + Halte
    var slide = Math.sin(t * 2.2) * 14 * fillP;
    q.line(88, 660, 632, 660, ink, 7);
    q.line(100, 690, 620, 690, "#94a3b8", 4);
    q.rect(120 + slide, 410, 420, 195, 22, "#1d4ed8", 7);
    q.rect(145 + slide, 442, 110, 82, 10, ink, 5);
    q.rect(275 + slide, 442, 110, 82, 10, ink, 5);
    q.rect(405 + slide, 442, 110, 82, 10, ink, 5);
    q.circ(210 + slide, 620, 34, ink, 7);
    q.circ(455 + slide, 620, 34, ink, 7);
    q.line(100, 305, 620, 305, ac, 6);
    q.circ(160, 305, 16, ac, 6); q.circ(360, 305, 16, ac, 6); q.circ(560, 305, 16, ac, 6);
    if (fillP > 0){{
      ctx.globalAlpha = fillP;
      rr(124 + slide, 414, 412, 130, 18, "rgba(219,234,254,0.9)");
      rr(124 + slide, 544, 412, 56, 10, "#1d4ed8");
      rr(148 + slide, 446, 104, 74, 8, "rgba(56,189,248,0.45)");
      rr(278 + slide, 446, 104, 74, 8, "rgba(56,189,248,0.45)");
      rr(408 + slide, 446, 104, 74, 8, "rgba(56,189,248,0.45)");
      ctx.fillStyle = "#1d4ed8"; ctx.beginPath(); ctx.arc(210+slide,620,16,0,6.28); ctx.arc(455+slide,620,16,0,6.28); ctx.fill();
      ctx.fillStyle = "#1e293b"; ctx.font = "800 22px Arial, sans-serif"; ctx.textAlign="center";
      ctx.fillText("KORIDOR 1",160,275); ctx.fillText("HALTE BRT",360,275); ctx.fillText("STASIUN",560,275);
      ctx.globalAlpha = 1;
    }}
  }} else if (arch === "house_blueprint"){{
    // Denah Arsitektur & Potongan Rumah 2 Lantai
    q.poly([[160,420],[360,270],[560,420]], ac, 8, true);
    q.rect(185,420,350,260,8,ink,7);
    q.line(185,550,535,550,ink,5);
    q.line(360,420,360,680,ink,5);
    q.rect(220,455,105,65,8,"#2563eb",5);
    q.rect(395,455,105,65,8,"#2563eb",5);
    q.rect(235,585,78,95,8,"#0f766e",5);
    q.line(145,715,575,715,ac,5);
    q.line(585,420,585,680,ac,5);
    if (fillP > 0){{
      ctx.globalAlpha = fillP;
      ctx.fillStyle = "rgba(254,240,138,0.55)"; ctx.fillRect(190,425,165,120);
      ctx.fillStyle = "rgba(186,230,253,0.55)"; ctx.fillRect(365,425,165,120);
      ctx.fillStyle = "rgba(167,243,208,0.55)"; ctx.fillRect(190,555,165,120);
      ctx.fillStyle = "rgba(254,215,170,0.55)"; ctx.fillRect(365,555,165,120);
      ctx.fillStyle = "#0f172a"; ctx.font = "800 21px Arial, sans-serif"; ctx.textAlign="center";
      ctx.fillText("KOS",272,492); ctx.fillText("KAMAR",448,492); ctx.fillText("KAFE",272,638); ctx.fillText("TAMAN",448,628);
      ctx.fillStyle = ac; ctx.fillText("LEBAR 10 m",360,746);
      ctx.globalAlpha = 1;
    }}
  }} else if (arch === "brain_psychology"){{
    // Otak & Sinyal Neuron + Ide Bohlam
    q.circ(285,495,120,ink,7); q.circ(435,495,120,ink,7);
    q.line(360,375,360,615,ac,6);
    q.poly([[230,450],[285,420],[320,475],[255,540]], "#2563eb", 5, false);
    q.poly([[490,450],[435,420],[400,475],[465,540]], ac, 5, false);
    q.circ(360,305,46,"#d97706",6);
    if (fillP > 0){{
      ctx.globalAlpha = fillP;
      var pulse = 1 + 0.14 * Math.sin(t * 6);
      ctx.fillStyle = "rgba(253,224,71,0.55)"; ctx.beginPath(); ctx.arc(360,305,42*pulse,0,6.28); ctx.fill();
      [[285,420],[320,475],[435,420],[400,475],[255,540],[465,540]].forEach(function(pt,idx){{
        ctx.fillStyle = idx%2 ? ac : "#2563eb";
        ctx.beginPath(); ctx.arc(pt[0],pt[1],10 + 4*Math.sin(t*7+idx),0,6.28); ctx.fill();
      }});
      ctx.fillStyle = "#0f172a"; ctx.font = "800 22px Arial, sans-serif"; ctx.textAlign="center";
      ctx.fillText("MEMORI KERJA",275,660); ctx.fillText("RESPON CEPAT",445,660);
      ctx.globalAlpha = 1;
    }}
  }} else if (arch === "split_compare"){{
    // Perbandingan Kiri (SALAH) vs Kanan (BENAR) dengan celah tengah lebar untuk badge VS
    q.rect(86, 300, 224, 360, 22, "#dc2626", 7);
    q.rect(410, 300, 224, 360, 22, "#059669", 7);
    q.line(140, 385, 256, 501, "#dc2626", 10); q.line(256, 385, 140, 501, "#dc2626", 10);
    q.poly([[462,448],[504,496],[582,390]], "#059669", 11, false);
    if (fillP > 0){{
      ctx.globalAlpha = fillP;
      rr(92,306,212,348,18,"rgba(254,226,226,0.55)");
      rr(416,306,212,348,18,"rgba(209,250,229,0.55)");
      ctx.fillStyle="#b91c1c"; ctx.font="900 32px Arial, sans-serif"; ctx.textAlign="center"; ctx.fillText("SALAH",198,590);
      ctx.fillStyle="#047857"; ctx.fillText("BENAR",522,590);
      rr(324,444,72,72,36,"#ffd93b","#0f172a",5);
      ctx.fillStyle="#0f172a"; ctx.font="900 26px Arial, sans-serif"; ctx.fillText("VS",360,489);
      ctx.globalAlpha = 1;
    }}
  }} else if (arch === "chart_growth"){{
    // Grafik Batang & Kurva Naik + Target
    q.line(125,650,605,650,ink,7);
    q.line(125,650,125,310,ink,7);
    q.rect(175,550,70,100,6,"#2563eb",5);
    q.rect(285,480,70,170,6,"#0e9594",5);
    q.rect(395,400,70,250,6,"#d97706",5);
    q.rect(505,325,70,325,6,ac,5);
    q.poly([[170,545],[320,455],[430,375],[545,295]], "#16a34a", 8, false);
    if (fillP > 0){{
      ctx.globalAlpha = fillP;
      var grow = easeOutCubic(fillP);
      ctx.fillStyle="rgba(37,99,235,0.45)"; ctx.fillRect(178,648-98*grow,64,98*grow);
      ctx.fillStyle="rgba(14,149,148,0.45)"; ctx.fillRect(288,648-168*grow,64,168*grow);
      ctx.fillStyle="rgba(217,119,6,0.45)"; ctx.fillRect(398,648-248*grow,64,248*grow);
      ctx.fillStyle="rgba(228,87,46,0.55)"; ctx.fillRect(508,648-323*grow,64,323*grow);
      ctx.fillStyle="#16a34a"; ctx.beginPath(); ctx.arc(545,295,14+3*Math.sin(t*6),0,6.28); ctx.fill();
      ctx.globalAlpha = 1;
    }}
  }} else if (arch === "gear_mechanism"){{
    // Roda Gigi Berputar Nyata + Poros Energi
    q.circ(265,485,110,ink,7); q.circ(265,485,42,ac,6);
    q.circ(455,545,86,ink,7); q.circ(455,545,32,"#2563eb",6);
    q.line(130,335,585,335,ac,6);
    if (fillP > 0){{
      ctx.globalAlpha = fillP;
      [[265,485,110,10,ac,t*1.2],[455,545,86,8,"#2563eb",-t*1.5]].forEach(function(g){{
        ctx.save(); ctx.translate(g[0],g[1]); ctx.rotate(g[5]);
        ctx.fillStyle = g[4];
        for (var i=0;i<g[3];i++){{
          ctx.rotate(Math.PI*2/g[3]);
          ctx.fillRect(-12,-g[2]-20,24,28);
        }}
        ctx.fillStyle = "rgba(255,255,255,0.6)"; ctx.beginPath(); ctx.arc(0,0,g[2]*0.32,0,6.28); ctx.fill();
        ctx.restore();
      }});
      ctx.fillStyle="#0f172a"; ctx.font="800 22px Arial, sans-serif"; ctx.textAlign="center";
      ctx.fillText("SISTEM & PROSES OTOMATIS",360,700);
      ctx.globalAlpha = 1;
    }}
  }} else if (arch === "earth_map"){{
    // Globe & Pin Peta + Radar Pulsa
    q.circ(360,485,165,ink,7);
    q.line(195,485,525,485,"#0284c7",4);
    q.line(360,320,360,650,"#0284c7",4);
    q.poly([[235,435],[320,400],[395,465],[465,445]], "#16a34a", 7, false);
    q.poly([[265,520],[345,545],[430,520],[485,565]], "#16a34a", 7, false);
    if (fillP > 0){{
      ctx.globalAlpha = fillP;
      ctx.fillStyle="rgba(186,230,253,0.45)"; ctx.beginPath(); ctx.arc(360,485,160,0,6.28); ctx.fill();
      var rad = 18 + (t*38)%65;
      ctx.strokeStyle = ac; ctx.lineWidth = 4; ctx.globalAlpha = fillP * (1 - rad/85);
      ctx.beginPath(); ctx.arc(395,475,rad,0,6.28); ctx.stroke();
      ctx.globalAlpha = fillP;
      ctx.fillStyle = ac; ctx.beginPath(); ctx.arc(395,475,14,0,6.28); ctx.fill();
      ctx.fillStyle = "#0f172a"; ctx.font="800 24px Arial, sans-serif"; ctx.textAlign="center";
      ctx.fillText("LOKASI UTAMA",360,700);
      ctx.globalAlpha = 1;
    }}
  }} else if (arch === "money_finance"){{
    // Koin Bertumpuk + Uang + Panah Cuan
    q.rect(140,560,120,40,10,"#d97706",6); q.rect(140,515,120,40,10,"#d97706",6); q.rect(140,470,120,40,10,"#d97706",6);
    q.rect(310,430,250,170,18,"#059669",7);
    q.circ(435,515,44,"#059669",6);
    q.poly([[160,400],[340,330],[540,285]], ac, 9, false);
    if (fillP > 0){{
      ctx.globalAlpha = fillP;
      rr(144,474,112,32,8,"rgba(253,224,71,0.75)");
      rr(144,519,112,32,8,"rgba(250,204,21,0.75)");
      rr(144,564,112,32,8,"rgba(234,179,8,0.75)");
      rr(316,436,238,158,14,"rgba(167,243,208,0.65)");
      ctx.fillStyle="#047857"; ctx.font="900 44px Arial, sans-serif"; ctx.textAlign="center"; ctx.fillText("Rp",435,530);
      ctx.globalAlpha = 1;
    }}
  }} else if (arch === "checklist_steps"){{
    // Clipboard 3 Langkah Berurutan
    q.rect(140,285,440,425,24,ink,7);
    q.rect(260,255,200,52,14,ac,6);
    q.rect(185,355,58,58,12,"#059669",6);
    q.rect(185,455,58,58,12,"#059669",6);
    q.rect(185,555,58,58,12,"#059669",6);
    q.line(275,384,535,384,"#64748b",6);
    q.line(275,484,535,484,"#64748b",6);
    q.line(275,584,535,584,"#64748b",6);
    if (fillP > 0){{
      ctx.globalAlpha = fillP;
      var bs = sc.bullets || ["Langkah pertama","Langkah kedua","Langkah ketiga"];
      for (var bi=0;bi<3;bi++){{
        ctx.strokeStyle="#059669"; ctx.lineWidth=8;
        ctx.beginPath(); ctx.moveTo(196,384+bi*100); ctx.lineTo(212,400+bi*100); ctx.lineTo(234,368+bi*100); ctx.stroke();
        ctx.fillStyle="#0f172a"; ctx.font="800 24px Arial, sans-serif"; ctx.textAlign="left";
        ctx.fillText(bs[bi] || ("Poin " + (bi+1)), 272, 370 + bi*100);
      }}
      ctx.globalAlpha = 1;
    }}
  }} else if (arch === "cutaway_object"){{
    // Penampang Lapisan Potong (Cutaway Cross-Section)
    q.circ(360,485,180,ink,7);
    q.circ(360,485,126,"#2563eb",6);
    q.circ(360,485,68,ac,6);
    q.line(485,375,595,315,ink,5);
    q.line(495,560,605,605,ac,5);
    if (fillP > 0){{
      ctx.globalAlpha = fillP;
      ctx.fillStyle="rgba(226,232,240,0.6)"; ctx.beginPath(); ctx.arc(360,485,176,0,6.28); ctx.fill();
      ctx.fillStyle="rgba(186,230,253,0.7)"; ctx.beginPath(); ctx.arc(360,485,122,0,6.28); ctx.fill();
      ctx.fillStyle="rgba(253,186,116,0.9)"; ctx.beginPath(); ctx.arc(360,485,64,0,6.28); ctx.fill();
      ctx.fillStyle="#0f172a"; ctx.font="800 22px Arial, sans-serif"; ctx.textAlign="center";
      ctx.fillText("INTI",360,493); ctx.fillText("LAPISAN LUAR",545,295); ctx.fillText("PELINDUNG",550,635);
      ctx.globalAlpha = 1;
    }}
  }} else if (arch === "character_story"){{
    // Narator Stickman + Papan Cerita + Balon Ide
    q.circ(210,395,48,ink,7); q.line(210,443,210,595,ink,7);
    q.line(210,485,145,540,ink,7); q.line(210,485,315,445,ink,7);
    q.line(210,595,165,685,ink,7); q.line(210,595,255,685,ink,7);
    q.rect(340,340,260,240,18,"#2563eb",7);
    q.poly([[375,515],[445,425],[505,470],[565,385]], ac, 7, false);
    if (fillP > 0){{
      ctx.globalAlpha = fillP;
      rr(346,346,248,228,14,"rgba(219,234,254,0.6)");
      ctx.fillStyle="#1e293b"; ctx.beginPath(); ctx.arc(195,388,5,0,6.28); ctx.arc(225,388,5,0,6.28); ctx.fill();
      ctx.strokeStyle=ink; ctx.lineWidth=4; ctx.beginPath(); ctx.arc(210,402,16,0.2,Math.PI-0.2); ctx.stroke();
      ctx.globalAlpha = 1;
    }}
  }} else {{
    // trophy_climax: Podium & Piala Emas Bercahaya
    q.poly([[235,330],[485,330],[440,515],[280,515]], "#d97706", 8, true);
    q.line(360,515,360,585,"#d97706",10);
    q.rect(250,585,220,75,14,ink,7);
    q.circ(195,400,45,"#d97706",6); q.circ(525,400,45,"#d97706",6);
    if (fillP > 0){{
      ctx.globalAlpha = fillP;
      ctx.fillStyle="rgba(253,224,71,0.75)";
      ctx.beginPath(); ctx.moveTo(242,336); ctx.lineTo(478,336); ctx.lineTo(436,510); ctx.lineTo(284,510); ctx.closePath(); ctx.fill();
      for (var sp=0;sp<6;sp++){{
        var ang = t*1.8 + sp*1.047;
        ctx.fillStyle = sp%2 ? "#f59e0b" : ac;
        ctx.beginPath(); ctx.arc(360+Math.cos(ang)*175, 420+Math.sin(ang)*90, 9+4*Math.sin(t*6+sp), 0, 6.28); ctx.fill();
      }}
      ctx.fillStyle="#0f172a"; ctx.font="900 32px Arial, sans-serif"; ctx.textAlign="center"; ctx.fillText("#1",360,440);
      ctx.globalAlpha = 1;
    }}
  }}

  var tip = q.render(drawP);
  if (tip && drawP < 0.99){{
    drawMarkerPen(tip.x, tip.y, tip.col || ac, p);
  }}

  // Badge statistik & poin ringkas di dalam kartu (tidak pernah menabrak subtitle)
  if (sc.stat && p > 0.35){{
    var sp = easeOutBack(clamp01((p - 0.35) / 0.3));
    ctx.save();
    ctx.translate(360, 742); ctx.scale(sp, sp);
    rr(-165, -30, 330, 60, 30, ac, "#ffffff", 5);
    ctx.fillStyle="#ffffff"; ctx.font="900 32px Arial, sans-serif"; ctx.textAlign="center"; ctx.textBaseline="middle";
    ctx.fillText(sc.stat, 0, 2, 296);
    ctx.restore();
  }}
  var bullets = sc.bullets || [];
  if (bullets.length && p > 0.55){{
    var bp = smooth(0.55, 0.85, p);
    ctx.globalAlpha = bp;
    rr(86, 796, 548, 52, 18, "rgba(15,23,42,0.06)", "rgba(15,23,42,0.09)", 2);
    ctx.fillStyle="#1e293b"; ctx.font="800 19px Arial, sans-serif"; ctx.textAlign="center"; ctx.textBaseline="middle";
    ctx.fillText(bullets.slice(0,2).join("  |  "), 360, 823, 516);
    ctx.globalAlpha = 1;
  }}
}}

function applyTime(t){{
  t = Math.max(0, Math.min(DURATION, t));
  var idx = sceneIndexAt(t), sc = DATA.scenes[idx];
  var p = clamp01((t - sc.start) / Math.max(0.5, sc.dur));

  ctx.save();
  ctx.scale(W / 720, H / 1280);
  drawPaperBg(sc.accent || "#e4572e");

  // Kamera 2D Sinematik Nyata: Zoom-In, Zoom-Out, Pan Kiri/Kanan!
  var zoom = 1.0, panX = 0, panY = 0;
  var e = easeInOutQuad(p);
  if (sc.camera === "zoom_in"){{
    zoom = lerp(0.95, 1.16, e); panY = lerp(22, -16, e);
  }} else if (sc.camera === "zoom_out"){{
    zoom = lerp(1.18, 0.96, e); panY = lerp(-18, 12, e);
  }} else if (sc.camera === "pan_right"){{
    zoom = 1.10; panX = lerp(-36, 36, e);
  }} else if (sc.camera === "pan_left"){{
    zoom = 1.10; panX = lerp(36, -36, e);
  }} else {{
    zoom = 1.0 + 0.14 * Math.sin(p * Math.PI);
  }}
  // Efek slide halus saat adegan baru masuk
  var enterX = (1 - easeOutCubic(clamp01((t - sc.start) / 0.35))) * 90 * (idx % 2 === 0 ? 1 : -1);

  ctx.translate(360, 560);
  ctx.scale(zoom, zoom);
  ctx.translate(-360 - panX + enterX, -560 - panY);

  drawArchetype(sc.archetype, sc, p, t);
  ctx.restore();

  updateOverlayUI(t);
}}

var curT=0, playing=false;
window.seek=function(t){{ playing=false; curT=Math.max(0,Math.min(DURATION,t)); applyTime(curT); return curT; }};
window.play=function(){{ playing=true; }};
window.pause=function(){{ playing=false; }};
document.getElementById("playBtn").addEventListener("click",function(){{ playing=!playing; }});
document.getElementById("seek").addEventListener("input",function(e){{ window.seek(parseFloat(e.target.value)||0); }});
window.addEventListener("resize",resize);
var IS_RECORD = new URLSearchParams(location.search).get("record")==="1";
if (IS_RECORD) document.body.classList.add("record");
resize(); applyTime(0);
window.__animReady=true;
var last=performance.now();
function loop(now){{ requestAnimationFrame(loop); var dt=Math.min(0.1,(now-last)/1000); last=now; if(playing){{ curT+=dt; if(curT>=DURATION){{curT=DURATION;playing=false;}} applyTime(curT); }} }}
if (!IS_RECORD) requestAnimationFrame(loop);
</script>
</body>
</html>"""


def _build_html_stickman(plan: dict) -> str:
    data_json = json.dumps(plan, ensure_ascii=False).replace("</", "<\\/")
    safe_title = _html.escape(str(plan['title']))
    safe_label = _html.escape(str(plan['scenes'][0]['label']))
    css = _shared_shell_css("background: #f8f5ec;")
    sub_js = _shared_subtitle_js()

    return f"""<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{safe_title}</title>
<style>{css}</style>
</head>
<body>
<main class="stage" id="stage">
  <canvas id="cv"></canvas>
  <div class="vignette" style="background:radial-gradient(120% 90% at 50% 48%, transparent 65%, rgba(15,23,42,.12) 100%);"></div>
  <div class="label-wrap"><div class="label" id="label">{safe_label}</div></div>
  <div class="scene-chip" id="sceneChip">1/{len(plan['scenes'])}</div>
  <div class="subtitle-wrap"><span class="subtitle" id="subtitle"></span></div>
  <div class="controls">
    <button class="play-btn" id="playBtn">Play</button>
    <input class="seek" id="seek" type="range" min="0" max="{plan['duration']}" step="0.01" value="0" />
    <div class="time" id="time">0:00</div>
  </div>
</main>
<script>
"use strict";
var DATA = {data_json};
var DURATION = DATA.duration;
window.__animReady = false;
{sub_js}

var cv = document.getElementById("cv"), ctx = cv.getContext("2d");
var W = 720, H = 1280;
function resize(){{
  var st = document.getElementById("stage");
  W = Math.max(360, st.clientWidth || 720); H = Math.max(640, st.clientHeight || 1280);
  cv.width = W; cv.height = H; applyTime(curT);
}}

function drawProp(prop, sc, t, p){{
  var ac = sc.accent || "#e4572e";
  ctx.save();
  ctx.translate(460, 495);
  var pop = easeOutBack(clamp01(p / 0.35));
  ctx.scale(pop, pop);
  ctx.fillStyle="rgba(15,23,42,0.09)";
  ctx.beginPath(); ctx.roundRect(-165,-173,330,350,28); ctx.fill();
  ctx.fillStyle="#ffffff"; ctx.strokeStyle="#1e293b"; ctx.lineWidth=6;
  ctx.beginPath(); ctx.roundRect(-165,-185,330,350,28); ctx.fill(); ctx.stroke();

  if (prop==="bus"){{
    var bx = Math.sin(t*2.4)*14;
    ctx.fillStyle="#1d4ed8"; ctx.beginPath(); ctx.roundRect(-120+bx,-40,240,110,16); ctx.fill(); ctx.stroke();
    ctx.fillStyle="#bae6fd"; ctx.fillRect(-100+bx,-22,60,44); ctx.fillRect(-25+bx,-22,60,44); ctx.fillRect(50+bx,-22,52,44);
    ctx.fillStyle="#0f172a"; ctx.beginPath(); ctx.arc(-68+bx,74,22,0,6.28); ctx.arc(68+bx,74,22,0,6.28); ctx.fill();
  }} else if (prop==="house"){{
    ctx.fillStyle=ac; ctx.beginPath(); ctx.moveTo(-115,-10); ctx.lineTo(0,-108); ctx.lineTo(115,-10); ctx.closePath(); ctx.fill(); ctx.stroke();
    ctx.fillStyle="#fef3c7"; ctx.fillRect(-92,-10,184,125); ctx.strokeRect(-92,-10,184,125);
    ctx.fillStyle="#38bdf8"; ctx.fillRect(-62,18,48,48); ctx.fillRect(14,18,48,48);
  }} else if (prop==="brain"){{
    ctx.fillStyle="#fda4af"; ctx.beginPath(); ctx.arc(-40,-20,66,0,6.28); ctx.arc(40,-20,66,0,6.28); ctx.fill(); ctx.stroke();
    ctx.fillStyle="#facc15"; ctx.beginPath(); ctx.arc(0,-118,22+4*Math.sin(t*6),0,6.28); ctx.fill(); ctx.stroke();
  }} else if (prop==="money"){{
    ctx.fillStyle="#34d399"; ctx.beginPath(); ctx.roundRect(-110,-65,220,130,14); ctx.fill(); ctx.stroke();
    ctx.fillStyle="#065f46"; ctx.font="900 58px Arial, sans-serif"; ctx.textAlign="center"; ctx.fillText("Rp",0,18);
  }} else if (prop==="globe"){{
    ctx.fillStyle="#7dd3fc"; ctx.beginPath(); ctx.arc(0,-10,98,0,6.28); ctx.fill(); ctx.stroke();
    ctx.fillStyle="#4ade80"; ctx.beginPath(); ctx.arc(-28,-22,34,0,6.28); ctx.arc(38,24,28,0,6.28); ctx.fill();
  }} else if (prop==="gears"){{
    ctx.save(); ctx.translate(-35,-25); ctx.rotate(t*1.5); ctx.fillStyle=ac;
    for(var i=0;i<8;i++){{ ctx.rotate(Math.PI/4); ctx.fillRect(-10,-72,20,24); }}
    ctx.beginPath(); ctx.arc(0,0,50,0,6.28); ctx.fill(); ctx.stroke(); ctx.restore();
    ctx.save(); ctx.translate(58,45); ctx.rotate(-t*1.9); ctx.fillStyle="#2563eb";
    for(var j=0;j<8;j++){{ ctx.rotate(Math.PI/4); ctx.fillRect(-8,-56,16,20); }}
    ctx.beginPath(); ctx.arc(0,0,38,0,6.28); ctx.fill(); ctx.stroke(); ctx.restore();
  }} else if (prop==="split"){{
    ctx.fillStyle="#fee2e2"; ctx.fillRect(-125,-95,112,180); ctx.strokeRect(-125,-95,112,180);
    ctx.fillStyle="#d1fae5"; ctx.fillRect(13,-95,112,180); ctx.strokeRect(13,-95,112,180);
    ctx.fillStyle="#dc2626"; ctx.font="900 54px Arial"; ctx.textAlign="center"; ctx.fillText("X",-69,15);
    ctx.fillStyle="#059669"; ctx.fillText("OK",69,15);
  }} else if (prop==="trophy"){{
    ctx.fillStyle="#facc15"; ctx.beginPath(); ctx.moveTo(-75,-85); ctx.lineTo(75,-85); ctx.lineTo(42,35); ctx.lineTo(-42,35); ctx.closePath(); ctx.fill(); ctx.stroke();
    ctx.fillStyle="#1e293b"; ctx.fillRect(-58,52,116,42);
  }} else {{
    // whiteboard_chart / checklist
    var grow = easeOutCubic(clamp01(p/0.7));
    ctx.strokeStyle="#334155"; ctx.lineWidth=6; ctx.beginPath(); ctx.moveTo(-110,95); ctx.lineTo(115,95); ctx.moveTo(-110,95); ctx.lineTo(-110,-95); ctx.stroke();
    [[-80,55,"#2563eb"],[-22,105,"#0e9594"],[36,155,ac]].forEach(function(b){{
      ctx.fillStyle=b[2]; ctx.fillRect(b[0],95-b[1]*grow,42,b[1]*grow);
    }});
  }}
  if (sc.stat){{
    ctx.fillStyle=ac; ctx.beginPath(); ctx.roundRect(-115,108,230,48,24); ctx.fill();
    ctx.fillStyle="#fff"; ctx.font="900 26px Arial, sans-serif"; ctx.textAlign="center"; ctx.textBaseline="middle";
    ctx.fillText(sc.stat,0,133);
  }}
  ctx.restore();
}}

function drawStickman(pose, t, speaking, accent){{
  var boil = Math.floor(t * 8);
  function jit(k){{ return Math.sin(boil * 12.7 + k * 4.3) * 1.4; }}
  var bob = Math.sin(t * 4.0) * 6;
  var cx = 195 + jit(1), headY = 470 + bob + jit(2);
  var la = [-58, 70], ra = [62, 65];
  if (pose === "wave"){{ la = [-55, 68]; ra = [82, -55 + Math.sin(t*10)*22]; }}
  else if (pose === "point"){{ la = [-52, 70]; ra = [118, -12 + Math.sin(t*5)*8]; }}
  else if (pose === "think"){{ la = [-45, 78]; ra = [36, -32]; }}
  else if (pose === "eureka"){{ la = [-76, -56]; ra = [76, -56]; }}
  else if (pose === "shock"){{ la = [-88, -28]; ra = [88, -28]; }}
  else if (pose === "celebrate"){{ la = [-80, -82+Math.sin(t*9)*14]; ra = [80, -82-Math.sin(t*9)*14]; }}
  else {{ la = [-55, 52]; ra = [108, 12 + Math.sin(t*6)*14]; }}

  // Bayangan lantai
  ctx.fillStyle="rgba(15,23,42,0.12)"; ctx.beginPath(); ctx.ellipse(cx, 835, 74, 16, 0, 0, 6.28); ctx.fill();

  ctx.strokeStyle="#111827"; ctx.lineWidth=11; ctx.lineCap="round"; ctx.lineJoin="round";
  // Kaki
  ctx.beginPath(); ctx.moveTo(cx,665+bob*0.4); ctx.lineTo(cx-46,825); ctx.moveTo(cx,665+bob*0.4); ctx.lineTo(cx+46,825); ctx.stroke();
  // Tubuh + aksen dasi/jaket warna scene
  ctx.beginPath(); ctx.moveTo(cx,525+bob); ctx.lineTo(cx,665+bob*0.4); ctx.stroke();
  ctx.strokeStyle=accent||"#e4572e"; ctx.lineWidth=9;
  ctx.beginPath(); ctx.moveTo(cx,538+bob); ctx.lineTo(cx,598+bob*0.7); ctx.stroke();
  // Lengan
  ctx.strokeStyle="#111827"; ctx.lineWidth=10;
  ctx.beginPath();
  ctx.moveTo(cx,552+bob); ctx.lineTo(cx+la[0],552+bob+la[1]);
  ctx.moveTo(cx,552+bob); ctx.lineTo(cx+ra[0],552+bob+ra[1]);
  ctx.stroke();
  // Kepala
  ctx.fillStyle="#ffffff"; ctx.strokeStyle="#111827"; ctx.lineWidth=10;
  ctx.beginPath(); ctx.arc(cx,headY,54,0,6.28); ctx.fill(); ctx.stroke();
  // Mata (kedip natural tiap 3.4 detik)
  var blink = (t % 3.4) > 3.24;
  ctx.fillStyle="#111827";
  if (blink){{
    ctx.lineWidth=5; ctx.beginPath(); ctx.moveTo(cx-24,headY-8); ctx.lineTo(cx-8,headY-8); ctx.moveTo(cx+8,headY-8); ctx.lineTo(cx+24,headY-8); ctx.stroke();
  }} else {{
    ctx.beginPath(); ctx.arc(cx-16,headY-8,6,0,6.28); ctx.arc(cx+16,headY-8,6,0,6.28); ctx.fill();
  }}
  // Mulut lip-sync!
  ctx.lineWidth=5;
  if (speaking){{
    var mh = 6 + Math.abs(Math.sin(t*18))*11;
    ctx.fillStyle="#e4572e"; ctx.beginPath(); ctx.ellipse(cx,headY+20,13,mh,0,0,6.28); ctx.fill(); ctx.stroke();
  }} else {{
    ctx.beginPath(); ctx.arc(cx,headY+14,16,0.2,Math.PI-0.2); ctx.stroke();
  }}
}}

function applyTime(t){{
  t=Math.max(0,Math.min(DURATION,t));
  var idx=sceneIndexAt(t), sc=DATA.scenes[idx], p=clamp01((t-sc.start)/Math.max(0.5,sc.dur));
  ctx.save(); ctx.scale(W/720,H/1280);
  // Latar kertas hangat + lantai studio
  var g=ctx.createLinearGradient(0,0,0,1280); g.addColorStop(0,"#fffdf7"); g.addColorStop(1,"#ece6d8");
  ctx.fillStyle=g; ctx.fillRect(0,0,720,1280);
  ctx.fillStyle="rgba(15,23,42,0.04)"; ctx.fillRect(0,822,720,460);
  ctx.strokeStyle="rgba(15,23,42,0.10)"; ctx.lineWidth=4; ctx.beginPath(); ctx.moveTo(0,822); ctx.lineTo(720,822); ctx.stroke();

  // Kamera Zoom-In / Zoom-Out / Pan
  var e=easeInOutQuad(p), z=1.0, px=0, py=0;
  if (sc.camera==="zoom_in"){{ z=lerp(0.96,1.18,e); px=lerp(0,-24,e); }}
  else if (sc.camera==="zoom_out"){{ z=lerp(1.18,0.96,e); }}
  else if (sc.camera==="pan_right"){{ z=1.10; px=lerp(-40,42,e); }}
  else if (sc.camera==="pan_left"){{ z=1.10; px=lerp(42,-40,e); }}
  else {{ z=1.0+0.12*Math.sin(p*Math.PI); }}

  ctx.translate(360,570); ctx.scale(z,z); ctx.translate(-360-px,-570-py);
  drawProp(sc.prop, sc, t, p);
  drawStickman(sc.pose, t, isSpeakingAt(t), sc.accent);
  ctx.restore();
  updateOverlayUI(t);
}}

var curT=0, playing=false;
window.seek=function(t){{ playing=false; curT=Math.max(0,Math.min(DURATION,t)); applyTime(curT); return curT; }};
window.play=function(){{ playing=true; }}; window.pause=function(){{ playing=false; }};
document.getElementById("playBtn").addEventListener("click",function(){{ playing=!playing; }});
document.getElementById("seek").addEventListener("input",function(e){{ window.seek(parseFloat(e.target.value)||0); }});
window.addEventListener("resize",resize);
var IS_RECORD = new URLSearchParams(location.search).get("record")==="1";
if (IS_RECORD) document.body.classList.add("record");
resize(); applyTime(0); window.__animReady=true;
var last=performance.now();
function loop(now){{ requestAnimationFrame(loop); var dt=Math.min(0.1,(now-last)/1000); last=now; if(playing){{ curT+=dt; if(curT>=DURATION){{curT=DURATION;playing=false;}} applyTime(curT); }} }}
if (!IS_RECORD) requestAnimationFrame(loop);
</script>
</body>
</html>"""


def _build_html_infografis(plan: dict) -> str:
    data_json = json.dumps(plan, ensure_ascii=False).replace("</", "<\\/")
    safe_title = _html.escape(str(plan['title']))
    safe_label = _html.escape(str(plan['scenes'][0]['label']))
    css = _shared_shell_css("background: #0f172a;")
    sub_js = _shared_subtitle_js()

    return f"""<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{safe_title}</title>
<style>{css}</style>
</head>
<body>
<main class="stage" id="stage">
  <canvas id="cv"></canvas>
  <div class="vignette"></div>
  <div class="label-wrap"><div class="label" id="label">{safe_label}</div></div>
  <div class="scene-chip" id="sceneChip">1/{len(plan['scenes'])}</div>
  <div class="subtitle-wrap"><span class="subtitle" id="subtitle"></span></div>
  <div class="controls">
    <button class="play-btn" id="playBtn">Play</button>
    <input class="seek" id="seek" type="range" min="0" max="{plan['duration']}" step="0.01" value="0" />
    <div class="time" id="time">0:00</div>
  </div>
</main>
<script>
"use strict";
var DATA = {data_json};
var DURATION = DATA.duration;
window.__animReady = false;
{sub_js}

var cv=document.getElementById("cv"), ctx=cv.getContext("2d"), W=720, H=1280;
function resize(){{ var st=document.getElementById("stage"); W=st.clientWidth||720; H=st.clientHeight||1280; cv.width=W; cv.height=H; applyTime(curT); }}

function applyTime(t){{
  t=Math.max(0,Math.min(DURATION,t));
  var idx=sceneIndexAt(t), sc=DATA.scenes[idx], p=clamp01((t-sc.start)/Math.max(0.5,sc.dur));
  var ac=sc.accent||"#38bdf8", e=easeOutCubic(clamp01(p/0.55));
  ctx.save(); ctx.scale(W/720,H/1280);
  var bg=ctx.createLinearGradient(0,0,720,1280);
  bg.addColorStop(0,"#0b1120"); bg.addColorStop(0.55,"#111f38"); bg.addColorStop(1,"#090f1d");
  ctx.fillStyle=bg; ctx.fillRect(0,0,720,1280);
  // Orb bokeh bergerak lembut
  for (var o=0;o<4;o++){{
    var ox=160+o*150+Math.sin(t*0.6+o)*40, oy=260+(o%2)*420+Math.cos(t*0.5+o)*35;
    var rg=ctx.createRadialGradient(ox,oy,10,ox,oy,210);
    rg.addColorStop(0,o%2?"rgba(56,189,248,0.22)":"rgba(249,115,22,0.20)");
    rg.addColorStop(1,"rgba(0,0,0,0)");
    ctx.fillStyle=rg; ctx.fillRect(0,0,720,1280);
  }}
  var zoom=sc.camera==="zoom_in"?lerp(0.95,1.12,p):(sc.camera==="zoom_out"?lerp(1.14,0.96,p):1.0+0.08*Math.sin(p*Math.PI));
  ctx.translate(360,575); ctx.scale(zoom,zoom); ctx.translate(-360,-575);

  // Kartu glassmorphism utama
  ctx.fillStyle="rgba(255,255,255,0.08)"; ctx.strokeStyle="rgba(255,255,255,0.22)"; ctx.lineWidth=3;
  ctx.beginPath(); ctx.roundRect(62,250,596,620,38); ctx.fill(); ctx.stroke();

  if (sc.layout==="bar_chart"){{
    var vals=[0.35,0.58,0.78,0.96];
    vals.forEach(function(v,i){{
      var bh=v*340*e;
      ctx.fillStyle=i===3?ac:"rgba(148,163,184,0.55)";
      ctx.beginPath(); ctx.roundRect(130+i*122,740-bh,82,bh,16); ctx.fill();
    }});
    ctx.fillStyle="#f8fafc"; ctx.font="900 42px Arial,sans-serif"; ctx.textAlign="center";
    ctx.fillText(sc.stat||"TREN NAIK",360,340);
  }} else if (sc.layout==="radial_gauge"){{
    ctx.strokeStyle="rgba(255,255,255,0.14)"; ctx.lineWidth=32;
    ctx.beginPath(); ctx.arc(360,545,155,0,6.28); ctx.stroke();
    ctx.strokeStyle=ac; ctx.lineCap="round";
    ctx.beginPath(); ctx.arc(360,545,155,-Math.PI/2,-Math.PI/2+Math.PI*2*0.82*e); ctx.stroke();
    ctx.fillStyle="#fff"; ctx.font="900 66px Arial,sans-serif"; ctx.textAlign="center"; ctx.textBaseline="middle";
    ctx.fillText(sc.stat||"82%",360,545);
  }} else if (sc.layout==="timeline_steps"){{
    var bs=sc.bullets||["Tahap 1","Tahap 2","Tahap 3"];
    ctx.strokeStyle="rgba(255,255,255,0.28)"; ctx.lineWidth=6;
    ctx.beginPath(); ctx.moveTo(155,355); ctx.lineTo(155,735); ctx.stroke();
    for(var s=0;s<3;s++){{
      var sp=easeOutBack(clamp01((p-s*0.14)/0.3));
      ctx.save(); ctx.globalAlpha=clamp01(sp);
      ctx.fillStyle=ac; ctx.beginPath(); ctx.arc(155,390+s*160,26,0,6.28); ctx.fill();
      ctx.fillStyle="#fff"; ctx.font="900 28px Arial"; ctx.textAlign="center"; ctx.textBaseline="middle"; ctx.fillText(String(s+1),155,391+s*160);
      ctx.fillStyle="rgba(255,255,255,0.10)"; ctx.beginPath(); ctx.roundRect(210,350+s*160,390,82,20); ctx.fill();
      ctx.fillStyle="#f8fafc"; ctx.font="800 28px Arial"; ctx.textAlign="left"; ctx.fillText(bs[s]||("Langkah "+(s+1)),236,392+s*160);
      ctx.restore();
    }}
  }} else {{
    ctx.fillStyle=ac; ctx.beginPath(); ctx.roundRect(210,340,300,64,32); ctx.fill();
    ctx.fillStyle="#fff"; ctx.font="900 30px Arial"; ctx.textAlign="center"; ctx.textBaseline="middle"; ctx.fillText("FAKTA UTAMA",360,373);
    ctx.font="900 84px Arial,sans-serif"; ctx.fillText(sc.stat||"#"+(idx+1),360,540);
    ctx.fillStyle="rgba(226,232,240,0.9)"; ctx.font="700 30px Arial";
    ctx.fillText((sc.bullets||[sc.label]).slice(0,2).join(" • "),360,685);
  }}
  ctx.restore();
  updateOverlayUI(t);
}}

var curT=0, playing=false;
window.seek=function(t){{ playing=false; curT=Math.max(0,Math.min(DURATION,t)); applyTime(curT); return curT; }};
window.play=function(){{ playing=true; }}; window.pause=function(){{ playing=false; }};
document.getElementById("playBtn").addEventListener("click",function(){{ playing=!playing; }});
document.getElementById("seek").addEventListener("input",function(e){{ window.seek(parseFloat(e.target.value)||0); }});
window.addEventListener("resize",resize);
var IS_RECORD = new URLSearchParams(location.search).get("record")==="1";
if (IS_RECORD) document.body.classList.add("record");
resize(); applyTime(0); window.__animReady=true;
var last=performance.now();
function loop(now){{ requestAnimationFrame(loop); var dt=Math.min(0.1,(now-last)/1000); last=now; if(playing){{ curT+=dt; if(curT>=DURATION){{curT=DURATION;playing=false;}} applyTime(curT); }} }}
if (!IS_RECORD) requestAnimationFrame(loop);
</script>
</body>
</html>"""


def build_html_animation(
    draft: dict,
    word_timings: list[dict],
    total_dur: float,
    out_html_path: Path,
    mode: str = "html_whiteboard",
) -> tuple[Path, dict]:
    """Bangun 1 file HTML mandiri untuk salah satu dari 4 mode Studio HTML."""
    out_html_path = Path(out_html_path)
    out_html_path.parent.mkdir(parents=True, exist_ok=True)
    plan = plan_html_scenes(draft, word_timings, total_dur, mode=mode)

    if mode == "html_diorama":
        html_src = _build_html_diorama(plan)
    elif mode == "html_stickman":
        html_src = _build_html_stickman(plan)
    elif mode == "html_infografis":
        html_src = _build_html_infografis(plan)
    else:
        html_src = _build_html_whiteboard(plan)

    out_html_path.write_text(html_src, encoding="utf-8")
    return out_html_path, plan


def assemble_html_studio_short(
    draft: dict,
    out_dir: Path,
    narration_path: Path,
    word_timings: list[dict],
    final_video_path: Path,
    mode: str = "html_whiteboard",
    preset: str = "balanced",
) -> dict:
    """Bangun animation.html -> rekam MP4 via record_html.mjs -> mix audio broadcast BT.709."""
    node = shutil.which("node")
    ffmpeg = shutil.which("ffmpeg")
    if not node or not ffmpeg:
        raise RuntimeError("Node.js dan FFmpeg diperlukan untuk merekam animasi HTML ke MP4.")
    if not RECORDER_SCRIPT.exists():
        raise RuntimeError(f"Skrip perekam tidak ditemukan: {RECORDER_SCRIPT}")

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    final_video_path = Path(final_video_path)
    final_video_path.parent.mkdir(parents=True, exist_ok=True)

    if mode == "html_diorama":
        render_mode = "3d"
        workers = 1
        fast_flag = preset != "ultra"
        if preset == "fast":
            cap_w, cap_h, cap_fps, pr = 540, 960, 16, 0.65
            out_w, out_h, out_fps = 720, 1280, 24
        elif preset == "ultra":
            cap_w, cap_h, cap_fps, pr = 720, 1280, 24, 0.90
            out_w, out_h, out_fps = 1080, 1920, 24
        else:
            cap_w, cap_h, cap_fps, pr = 540, 960, 18, 0.75
            out_w, out_h, out_fps = 1080, 1920, 24
    else:
        render_mode = "2d"
        workers = 3
        fast_flag = False
        pr = 1.0
        if preset == "fast":
            cap_w, cap_h, cap_fps = 720, 1280, 20
            out_w, out_h, out_fps = 720, 1280, 24
        elif preset == "ultra":
            cap_w, cap_h, cap_fps = 1080, 1920, 30
            out_w, out_h, out_fps = 1080, 1920, 30
        else:
            cap_w, cap_h, cap_fps = 720, 1280, 24
            out_w, out_h, out_fps = 1080, 1920, 24

    audio_dur = _probe_duration(Path(narration_path))
    if audio_dur <= 1.0:
        script_txt = str((draft.get("script_data") or {}).get("script") or draft.get("title") or "")
        audio_dur = max(6.0, len(script_txt.split()) / 2.6)
    total_dur = audio_dur + 0.35

    html_path = out_dir / "animation.html"
    _, plan = build_html_animation(draft, word_timings, total_dur, html_path, mode=mode)
    cover_path = out_dir / "cover.jpg"
    print(
        f"[HTML Studio] Mode={mode} | {len(plan['scenes'])} adegan unik | "
        f"{cap_w}x{cap_h}@{cap_fps} -> {out_w}x{out_h}@{out_fps} (w={workers}) | {total_dur:.2f}s",
        flush=True,
    )

    with tempfile.TemporaryDirectory() as tmp:
        raw_mp4 = Path(tmp) / "raw_html.mp4"
        rec_cmd = [
            node, str(RECORDER_SCRIPT),
            "--html", str(html_path.resolve()),
            "--out", str(raw_mp4.resolve()),
            "--cover", str(cover_path.resolve()),
            "--width", str(cap_w),
            "--height", str(cap_h),
            "--fps", str(cap_fps),
            "--out-width", str(out_w),
            "--out-height", str(out_h),
            "--out-fps", str(out_fps),
            "--render-mode", render_mode,
            "--workers", str(workers),
            "--pr", f"{pr:.2f}",
            "--duration", f"{total_dur:.3f}",
            "--cover-time", f"{min(2.0, total_dur * 0.14):.2f}",
        ]
        if fast_flag:
            rec_cmd.append("--fast")
        tail_lines: list[str] = []
        proc = subprocess.Popen(
            rec_cmd,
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
                tail_lines.append(clean)
                if len(tail_lines) > 25:
                    tail_lines.pop(0)
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"record_html.mjs gagal (code={rc}): {' | '.join(tail_lines[-6:])}")

        # Mix audio: narasi utama + BGM lembut (-24 dB) + whoosh halus tiap ganti adegan
        assets = ensure_audio_assets()
        bgm_path = assets.get("bgm")
        whoosh_path = assets.get("whoosh")
        cut_ms = [int(s["start"] * 1000) for s in plan["scenes"][1:]]

        cmd = [ffmpeg, "-y", "-v", "error", "-i", str(raw_mp4), "-i", str(narration_path)]
        fc = ["[1:a]aresample=44100,aformat=channel_layouts=stereo,volume=1.0[anarr]"]
        mix = ["[anarr]"]
        next_idx = 2
        if bgm_path and Path(bgm_path).exists():
            cmd += ["-stream_loop", "-1", "-i", str(bgm_path)]
            fc.append(f"[{next_idx}:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.06,atrim=duration={total_dur:.3f}[abgm]")
            mix.append("[abgm]")
            next_idx += 1
        if whoosh_path and Path(whoosh_path).exists() and cut_ms:
            cmd += ["-i", str(whoosh_path)]
            w_lbls = []
            for wi, dms in enumerate(cut_ms[:8]):
                fc.append(f"[{next_idx}:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.14,adelay={dms}|{dms}[aw{wi}]")
                w_lbls.append(f"[aw{wi}]")
            if len(w_lbls) == 1:
                mix.append(w_lbls[0])
            else:
                fc.append(f"{''.join(w_lbls)}amix=inputs={len(w_lbls)}:normalize=0[awmix]")
                mix.append("[awmix]")

        if len(mix) == 1:
            fc.append(f"[anarr]apad=pad_dur=0.25,atrim=duration={total_dur:.3f}[aout]")
        else:
            fc.append(f"{''.join(mix)}amix=inputs={len(mix)}:duration=first:dropout_transition=2:normalize=0,alimiter=limit=0.95,atrim=duration={total_dur:.3f}[aout]")

        cmd += [
            "-filter_complex", ";".join(fc),
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
            "-movflags", "+faststart",
            str(final_video_path),
        ]
        subprocess.run(cmd, check=True, capture_output=True)

    return {
        "output": str(final_video_path),
        "cover": str(cover_path),
        "html": str(html_path),
        "mode": mode,
        "resolution": f"{out_w}x{out_h}",
        "fps": out_fps,
        "scenes": len(plan["scenes"]),
        "duration_seconds": round(_probe_duration(final_video_path) or total_dur, 2),
    }
