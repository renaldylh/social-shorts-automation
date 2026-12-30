"""3D Engineering Cutaway Director & Blender bpy Script Exporter.

Mengadopsi alur disiplin dari `davidalfasunarna/3d-engineering-video-claude-skills`:
  1. `normalize_numbers_for_tts`: Mengubah angka/simbol (17.000, 1.000, 270°, 99%, 3x)
     menjadi kata lisan Bahasa Indonesia sebelum TTS supaya WordBoundary 1:1 cocok dengan
     caption (tanpa mismatch jumlah token).
  2. `select_engineering_archetype`: Memetakan topik ke 5 model cutaway 3D prosedural:
     `fluid_pipe_system`, `engine_piston_turbo`, `battery_circuit_chip`, `bio_organ_cutaway`,
     dan `earth_tectonic_cutaway`.
  3. `build_engineering_3d_props`: Menyusun timeline `1 kalimat = 1 perubahan visual` (`cues`),
     pose kamera orbit/cut, tag teknis pop-in tersinkron kata, serta card captions 1–2 kata
     di zona aman 68% tinggi layar (bebas tertutup tombol UI bawah TikTok/Shorts).
  4. `export_blender_cutaway_script`: Mengekspor skrip Python Blender `bpy` siap render
     Cycles/EEVEE 4K (bidang potong y=0, kamera menghadap +Y, cue T_... berbasis detik kata).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .infographics import detect_statistics

_UNITS = ["", "satu", "dua", "tiga", "empat", "lima", "enam", "tujuh", "delapan", "sembilan"]


def _int_to_id(n: int) -> str:
    """Konversi bilangan bulat 0..999.999.999 menjadi pelafalan Bahasa Indonesia alami."""
    if n < 0:
        return "minus " + _int_to_id(-n)
    if n == 0:
        return "nol"
    if n < 10:
        return _UNITS[n]
    if n == 10:
        return "sepuluh"
    if n == 11:
        return "sebelas"
    if n < 20:
        return f"{_UNITS[n - 10]} belas"
    if n < 100:
        puluh, sisa = divmod(n, 10)
        return f"{_UNITS[puluh]} puluh" + (f" {_UNITS[sisa]}" if sisa else "")
    if n < 200:
        sisa = n - 100
        return "seratus" + (f" {_int_to_id(sisa)}" if sisa else "")
    if n < 1000:
        ratus, sisa = divmod(n, 100)
        return f"{_UNITS[ratus]} ratus" + (f" {_int_to_id(sisa)}" if sisa else "")
    if n < 2000:
        sisa = n - 1000
        return "seribu" + (f" {_int_to_id(sisa)}" if sisa else "")
    if n < 1_000_000:
        ribu, sisa = divmod(n, 1000)
        return f"{_int_to_id(ribu)} ribu" + (f" {_int_to_id(sisa)}" if sisa else "")
    if n < 1_000_000_000:
        juta, sisa = divmod(n, 1_000_000)
        return f"{_int_to_id(juta)} juta" + (f" {_int_to_id(sisa)}" if sisa else "")
    return str(n)


def _num_token_to_id(num_str: str) -> str:
    """Konversi token angka (mendukung pemisah ribuan '.' dan desimal ',')."""
    s = num_str.strip()
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", s):
        return _int_to_id(int(s.replace(".", "")))
    if re.fullmatch(r"\d+[.,]\d+", s):
        left, right = re.split(r"[.,]", s, maxsplit=1)
        right_words = " ".join(_int_to_id(int(ch)) for ch in right)
        return f"{_int_to_id(int(left))} koma {right_words}"
    if s.isdigit():
        return _int_to_id(int(s))
    return s


def normalize_numbers_for_tts(text: str) -> str:
    """Ubah angka & simbol (17.000, 1.000, 270°, 99%, 3x) menjadi kata lisan sebelum TTS.

    Aturan inti `3d-engineering-video-claude-skills`: gugus digit dibaca sebagai beberapa kata
    oleh TTS sehingga tanpa normalisasi akan merusak sinkronisasi caption per kata.
    """
    out = text or ""

    def _repl_degree(m: re.Match) -> str:
        return f"{_num_token_to_id(m.group(1))} derajat"

    def _repl_percent(m: re.Match) -> str:
        return f"{_num_token_to_id(m.group(1))} persen"

    def _repl_mult(m: re.Match) -> str:
        return f"{_num_token_to_id(m.group(1))} kali"

    def _repl_plus_num(m: re.Match) -> str:
        return f"lebih dari {_num_token_to_id(m.group(1))}"

    def _repl_plain_num(m: re.Match) -> str:
        return _num_token_to_id(m.group(0))

    # Tangani simbol yang menempel dulu agar urutannya rapi
    out = re.sub(r"(\d{1,3}(?:\.\d{3})+|\d+[.,]\d+|\d+)\s*(?:°|derajat)", _repl_degree, out, flags=re.IGNORECASE)
    out = re.sub(r"(\d{1,3}(?:\.\d{3})+|\d+[.,]\d+|\d+)\s*%", _repl_percent, out)
    out = re.sub(r"\b(\d{1,3}(?:\.\d{3})+|\d+)\s*[xX×]\b", _repl_mult, out)
    out = re.sub(r"(\d{1,3}(?:\.\d{3})+|\d+)\+", _repl_plus_num, out)
    # Tangani singkatan unit teknis umum
    out = re.sub(r"\b(\d+(?:[.,]\d+)?)\s*hp\b", lambda m: f"{_num_token_to_id(m.group(1))} tenaga kuda", out, flags=re.IGNORECASE)
    out = re.sub(r"\b(\d+(?:[.,]\d+)?)\s*km/j\b", lambda m: f"{_num_token_to_id(m.group(1))} kilometer per jam", out, flags=re.IGNORECASE)
    # Sisanya: bilangan ribuan, desimal, atau integer
    out = re.sub(r"\b\d{1,3}(?:\.\d{3})+\b|\b\d+[.,]\d+\b|\b\d+\b", _repl_plain_num, out)
    out = re.sub(r"\s+", " ", out).strip()
    return out


def select_engineering_archetype(topic: str, script: str = "") -> str:
    """Pilih salah satu dari 7 model 3D cutaway/diorama prosedural paling sesuai."""
    combined = f"{topic} {script}".lower()
    # Prioritas 1: Archetype viral Indonesia (Kalau Boleh Tau & kilas60detik)
    if any(k in combined for k in [
        "tanah", "rumah", "kos ", "kosan", "kamar kos", "petakan", "ruko",
        "tikungan", "segitiga", "bangunan", "arsitek", "desain rumah",
        "warmindo", "laundry", "lahan", "properti", "kolam renang", "kontrakan",
    ]):
        return "diorama_architecture_id"
    if any(k in combined for k in [
        "game", "nyelip", "macet", "ojol", "simatupang", "trotoar",
        "lalulintas", "lalu lintas", "parkir", "jalan raya", "jalanan",
        "sepeda motor", "jakarta", "kota",
    ]):
        return "street_3d_sim_id"
    if any(k in combined for k in ["kloset", "wc", "pipa", "septic", "kolam", "air", "ac ", "saluran", "hujan", "laut", "banjir", "pompa", "pendingin", "freezer"]):
        return "fluid_pipe_system"
    if any(k in combined for k in ["mesin", "mobil", "cr-v", "crv", "turbo", "piston", "motor", "pesawat", "roket", "aspal", "truk", "gear", "turbin", "tenaga kuda", "kereta"]):
        return "engine_piston_turbo"
    if any(k in combined for k in ["baterai", "hp", "smartphone", "chip", "prosesor", "listrik", "sinyal", "wifi", "petir", "komputer", "charger", "volt", "cpu"]):
        return "battery_circuit_chip"
    if any(k in combined for k in ["otak", "jantung", "darah", "mata", "sel", "dna", "tubuh", "kucing", "burung", "semut", "hewan", "tidur", "mimpi", "lupa"]):
        return "bio_organ_cutaway"
    return "earth_tectonic_cutaway"


_ARCHETYPE_PALETTES = {
    "diorama_architecture_id": {
        "bg": "#93c5fd", "accent": "#2563eb", "highlight": "#facc15",
        "label": "DIORAMA 3D ARSITEKTUR", "isDaylight": True, "bannerStyle": "pill_yellow",
    },
    "street_3d_sim_id": {
        "bg": "#1e1b2e", "accent": "#f59e0b", "highlight": "#facc15",
        "label": "SIMULASI 3D JALANAN", "isDaylight": False, "bannerStyle": "roadsign_green",
    },
    "fluid_pipe_system": {
        "bg": "#0b1726", "accent": "#38bdf8", "highlight": "#facc15",
        "label": "HIDROLIKA & FLUIDA", "isDaylight": False, "bannerStyle": "pill_blue",
    },
    "engine_piston_turbo": {
        "bg": "#111827", "accent": "#f97316", "highlight": "#facc15",
        "label": "MESIN & MEKANIKA", "isDaylight": False, "bannerStyle": "pill_red",
    },
    "battery_circuit_chip": {
        "bg": "#0a1628", "accent": "#22d3ee", "highlight": "#facc15",
        "label": "ENERGI & ELEKTRONIKA", "isDaylight": False, "bannerStyle": "pill_blue",
    },
    "bio_organ_cutaway": {
        "bg": "#14122b", "accent": "#a78bfa", "highlight": "#facc15",
        "label": "BIO-MEKANIKA & ANATOMI", "isDaylight": False, "bannerStyle": "pill_red",
    },
    "earth_tectonic_cutaway": {
        "bg": "#0d1f1f", "accent": "#34d399", "highlight": "#facc15",
        "label": "GEOLOGI & DUNIA", "isDaylight": False, "bannerStyle": "roadsign_green",
    },
}


def _build_3d_card_captions(word_timings: list[dict], keywords: set[str]) -> list[dict]:
    """Bangun kartu caption 2–3 kata (maks 19 huruf) untuk inline active-word pill highlight."""
    cards: list[dict] = []
    cur: list[dict] = []
    cur_len = 0
    for raw_w in word_timings:
        txt = str(raw_w.get("word", "")).strip()
        if not txt:
            continue
        item = {
            "word": txt,
            "start": round(float(raw_w.get("start", 0.0)), 3),
            "end": round(float(raw_w.get("end", 0.0)), 3),
            "isKey": re.sub(r"[^a-z0-9]", "", txt.lower()) in keywords,
        }
        add_len = len(txt) + (1 if cur else 0)
        ended_clause = bool(cur and cur[-1]["word"].endswith((".", "!", "?", ",")))
        if cur and (len(cur) >= 3 or cur_len + add_len > 19 or ended_clause):
            cards.append({
                "start": cur[0]["start"],
                "end": max(cur[-1]["end"], cur[0]["start"] + 0.16),
                "words": cur,
            })
            cur = [item]
            cur_len = len(txt)
        else:
            cur.append(item)
            cur_len += add_len
    if cur:
        cards.append({
            "start": cur[0]["start"],
            "end": max(cur[-1]["end"], cur[0]["start"] + 0.16),
            "words": cur,
        })
    return cards


def _extract_focus_keywords(draft: dict, script_text: str) -> set[str]:
    stop = {"yang", "dan", "di", "ke", "dari", "ini", "itu", "untuk", "dengan", "pada", "adalah", "bisa", "juga", "kalau", "karena", "ada", "jadi", "akan", "tidak", "nggak", "cuma", "kamu", "kita", "mereka", "saat", "lebih"}
    candidates = re.findall(r"[A-Za-z0-9]{4,}", f"{draft.get('title', '')} {draft.get('script_data', {}).get('twist', '')} {script_text}")
    keys: set[str] = set()
    for tok in candidates:
        low = tok.lower()
        if low not in stop:
            keys.add(low)
        if len(keys) >= 24:
            break
    return keys


def build_engineering_3d_props(
    draft: dict,
    word_timings: list[dict],
    narration_sec: float,
    preset: str = "balanced",
) -> dict[str, Any]:
    """Bangun JSON inputProps untuk komposisi Three.js `Engineering3DShort`."""
    script_data = draft.get("script_data", {})
    script_text = script_data.get("script", "") or draft.get("title", "")
    topic = draft.get("topic", "") or draft.get("title", "")
    title = draft.get("title", "") or topic

    archetype = select_engineering_archetype(topic, script_text)
    palette = _ARCHETYPE_PALETTES[archetype]
    fps = 24 if preset == "fast" else 30
    total_sec = max(3.0, round(float(narration_sec), 3))

    # Bangun segmen 1 kalimat = 1 perubahan visual (mengikuti panduan 3D Engineering)
    from .explainer_director import build_explainer_props

    base_beats = []
    try:
        expl = build_explainer_props(draft, word_timings, total_sec)
        base_beats = expl.get("beats") or []
    except Exception:
        base_beats = []

    if not base_beats:
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", script_text) if s.strip()] or [title]
        step = total_sec / len(sents)
        base_beats = [
            {
                "beat_id": i + 1,
                "startSec": round(i * step, 3),
                "endSec": round((i + 1) * step, 3),
                "layout": "hook_burst" if i == 0 else ("loop_outro" if i == len(sents) - 1 else "cutaway_diagram"),
                "headline": " ".join(s.split()[:4]).upper(),
                "subtext": s[:56],
            }
            for i, s in enumerate(sents[:9])
        ]

    # Pose kamera sinematik: tiap kalimat bergeser sudut/jarak agar kedalaman 3D terasa nyata
    orbit_presets = [
        {"azimuth": 0.15, "elevation": 0.18, "distance": 6.8, "targetY": 0.15, "cut": True},
        {"azimuth": -0.45, "elevation": 0.25, "distance": 5.9, "targetY": 0.10, "cut": False},
        {"azimuth": 0.55, "elevation": 0.12, "distance": 5.2, "targetY": -0.05, "cut": False},
        {"azimuth": -0.22, "elevation": 0.36, "distance": 6.4, "targetY": 0.20, "cut": True},
        {"azimuth": 0.38, "elevation": 0.08, "distance": 4.9, "targetY": 0.05, "cut": False},
        {"azimuth": -0.58, "elevation": 0.22, "distance": 6.1, "targetY": 0.10, "cut": False},
        {"azimuth": 0.08, "elevation": 0.28, "distance": 5.5, "targetY": 0.15, "cut": True},
        {"azimuth": -0.15, "elevation": 0.16, "distance": 6.9, "targetY": 0.12, "cut": False},
    ]

    detected_stats = detect_statistics(script_text)
    badge_cycle = ["red", "yellow", "blue", "green"] if palette.get("isDaylight") else ["green", "yellow", "red", "blue"]
    cues: list[dict] = []
    for idx, b in enumerate(base_beats):
        st = round(float(b.get("startSec", 0.0)), 3)
        en = round(float(b.get("endSec", total_sec)), 3)
        cam = orbit_presets[idx % len(orbit_presets)]
        stat_badge = ""
        if b.get("layout") == "big_stat" and b.get("statValue"):
            stat_badge = f"{b.get('statValue')} {b.get('statUnit', '')}".strip()
        elif detected_stats and idx == min(len(base_beats) - 2, max(1, len(base_beats) // 2)):
            stat_badge = detected_stats[0]
        cues.append({
            "id": f"S{idx + 1:02d}",
            "index": idx,
            "startSec": st,
            "endSec": max(st + 0.35, en),
            "headline": str(b.get("headline") or title[:32]).upper(),
            "subtext": str(b.get("subtext") or "")[:58],
            "layout": str(b.get("layout") or "cutaway_diagram"),
            "activeTag": stat_badge,
            "badgeVariant": badge_cycle[idx % len(badge_cycle)],
            "revealStage": round(min(1.0, (idx + 1) / max(1, len(base_beats))), 3),
            "flowSpeed": 2.4 if b.get("layout") in ("hook_burst", "twist_reveal") else 1.35,
            "camera": cam,
        })

    keywords = _extract_focus_keywords(draft, script_text)
    captions = _build_3d_card_captions(word_timings, keywords)

    return {
        "width": 1080,
        "height": 1920,
        "fps": fps,
        "durationSec": total_sec,
        "title": title[:68],
        "archetype": archetype,
        "categoryLabel": palette["label"],
        "bgHex": palette["bg"],
        "accentHex": palette["accent"],
        "highlightHex": palette["highlight"],
        "isDaylight": bool(palette.get("isDaylight", False)),
        "bannerStyle": str(palette.get("bannerStyle", "pill_yellow")),
        "cues": cues,
        "captions": captions,
    }


def export_blender_cutaway_script(props: dict[str, Any], out_path: Path) -> Path:
    """Ekspor skrip Python Blender (`bpy`) mandiri untuk render Cycles/EEVEE 4K opsional."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    archetype = props.get("archetype", "fluid_pipe_system")
    title = str(props.get("title", "3D Engineering Cutaway")).replace('"', "'")
    fps = int(props.get("fps", 30))
    is_daylight = bool(props.get("isDaylight", False))
    total_frames = max(90, int(round(float(props.get("durationSec", 30.0)) * fps)))
    cues = props.get("cues") or []

    cue_lines = []
    for c in cues:
        cue_lines.append(
            f'    ("{c["id"]}", {c["startSec"]}, {c["endSec"]}, {c["camera"]["azimuth"]}, '
            f'{c["camera"]["elevation"]}, {c["camera"]["distance"]}, "{c["headline"].replace(chr(34), chr(39))}"),'
        )

    code = f'''"""Skrip Blender Cutaway 3D Otomatis — {title}
Archetype: {archetype} | Bidang potong: y = 0 | Kamera menghadap +Y | Warna: BT.709
Jalankan di Blender 4.x/5.x (atau Higgsfield GPU):
  blender --background --python {out_path.name}
"""
import math
import bpy

FPS = {fps}
TOTAL_FRAMES = {total_frames}
ARCHETYPE = "{archetype}"

# 1. Reset scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = FPS
scene.frame_start = 1
scene.frame_end = TOTAL_FRAMES
scene.render.resolution_x = 1080
scene.render.resolution_y = 1920
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "Standard"
world = bpy.data.worlds.new("StudioWorld")
scene.world = world
world.use_nodes = True
bg_node = world.node_tree.nodes.get("Background")
bg_node.inputs["Color"].default_value = {(0.72, 0.88, 0.99, 1.0) if is_daylight else (0.05, 0.08, 0.14, 1.0)}
bg_node.inputs["Strength"].default_value = {1.2 if is_daylight else 0.7}

# 2. Helper material
def make_mat(name, rgba, metallic=0.1, roughness=0.45, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Alpha"].default_value = alpha
    return m

mat_shell = make_mat("MAT_SHELL", (0.18, 0.23, 0.30, 1.0), metallic=0.55, roughness=0.35)
mat_accent = make_mat("MAT_ACCENT", (0.22, 0.74, 0.97, 1.0), metallic=0.20, roughness=0.22)
mat_glass = make_mat("MAT_GLASS", (0.75, 0.90, 1.0, 0.35), metallic=0.05, roughness=0.10, alpha=0.35)

# 3. Rakitan Cutaway Dasar (bidang potong y = 0)
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.65, 0.0))
body = bpy.context.active_object
body.name = f"CUTAWAY_{{ARCHETYPE}}"
body.scale = (2.6, 0.65, 2.2)
body.data.materials.append(mat_shell)

bpy.ops.mesh.primitive_cylinder_add(radius=0.32, depth=2.8, location=(0, 0.05, 0.0), rotation=(0, math.pi / 2, 0))
pipe = bpy.context.active_object
pipe.name = "PIPE_FLOW_MAIN"
pipe.data.materials.append(mat_glass)

# Indikator bola aliran tersinkron durasi
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.14, location=(-1.2, 0.05, 0.0))
orb = bpy.context.active_object
orb.name = "FLOW_ORB_1"
orb.data.materials.append(mat_accent)
orb.keyframe_insert(data_path="location", frame=1)
orb.location = (1.2, 0.05, 0.0)
orb.keyframe_insert(data_path="location", frame=TOTAL_FRAMES)

# 4. Studio Lighting 3-titik
def add_light(name, kind, loc, energy):
    bpy.ops.object.light_add(type=kind, location=loc)
    lo = bpy.context.active_object
    lo.name = name
    lo.data.energy = energy

add_light("KEY_SUN", "SUN", (4, -5, 7), 3.0)
add_light("FILL_AREA", "AREA", (-5, -3, 3), 240.0)
add_light("RIM_AREA", "AREA", (0, 4, 5), 180.0)

# 5. Kamera & Keyframe Cue Tersinkron Kata
CUES = [
{chr(10).join(cue_lines)}
]

bpy.ops.object.camera_add(location=(0, -6.5, 1.2))
cam = bpy.context.active_object
cam.name = "CAM_MAIN"
cam.data.lens = 36
scene.camera = cam

bpy.ops.object.empty_add(location=(0, 0, 0.1))
target = bpy.context.active_object
target.name = "CAM_TARGET"
cst = cam.constraints.new(type="TRACK_TO")
cst.target = target
cst.track_axis = "TRACK_NEGATIVE_Z"
cst.up_axis = "UP_Y"

for cid, t0, t1, az, el, dist, _label in CUES:
    f0 = max(1, int(round(t0 * FPS)))
    x = math.sin(az) * math.cos(el) * dist
    y = -math.cos(az) * math.cos(el) * dist
    z = math.sin(el) * dist
    cam.location = (x, y, z)
    cam.keyframe_insert(data_path="location", frame=f0)

print(f"[Blender Export] Scene '{title}' siap ({{len(CUES)}} cue, {{TOTAL_FRAMES}} frames).")
'''
    out_path.write_text(code, encoding="utf-8")
    return out_path
