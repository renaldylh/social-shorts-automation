"""Studio Animasi HTML-to-MP4 Mandiri (Dinamis Tak Terbatas, >= 30 FPS).

Menghasilkan 1 file HTML mandiri (`animation.html`) dengan:
  - 10-16 beat visual padat sinkron dengan frasa/kata narasi (`word_timings`)
  - Dunia `dynamic_3d` bebas topik (declarative 3D JSON dari Gemini + 18 kit 3D prosedural)
  - Custom inline `<svg>` aman per beat dari Gemini + 20 arketipe Canvas2D mewah
  - Kamera zoom in / zoom out dramatis (2.2x+ 3D, 0.85x-1.36x 2D) & transisi halus
  - Perekaman true >= 30 FPS + thumbnail viral YouTube Shorts / TikTok (`cover.jpg`)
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
from .thumbnail_studio import generate_viral_thumbnail

THREE_JS_PATH = ROOT / "remotion_engine" / "node_modules" / "three" / "build" / "three.min.js"
RECORDER_SCRIPT = ROOT / "remotion_engine" / "record_html.mjs"

ACCENT_PALETTE = [
    "#e4572e", "#2a9d8f", "#2563eb", "#d97706", "#7b5ea7",
    "#0e9594", "#ec4899", "#16a34a", "#f43f5e", "#0284c7",
]
BEAT_SKY_PALETTE = [
    "#7dd3fc", "#fcd34d", "#c4b5fd", "#6ee7b7",
    "#fda4af", "#67e8f9", "#a5b4fc", "#fdba74",
]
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
    "eye_blink",
    "tear_film",
    "camera_lens",
    "clock_timer",
    "shield_guard",
    "heart_pulse",
    "rocket_space",
    "lightbulb_idea",
]
DYNAMIC_3D_KITS = [
    "eye_blink",
    "tear_film",
    "brain_signal",
    "camera_shutter",
    "clock_counter",
    "shield_protect",
    "heart_body",
    "rocket_space",
    "earth_globe",
    "volcano_nature",
    "battery_tech",
    "money_growth",
    "house_diorama",
    "vehicle_city",
    "gear_system",
    "compare_vs",
    "lightbulb_idea",
    "trophy_climax",
]
WB_CAMERAS = ["zoom_in", "zoom_out", "pan_right", "pan_left", "hero_zoom", "whip_zoom"]
DIORAMA_CAM_MODES = [
    "zoom_in_dramatic",
    "zoom_out_reveal",
    "dive_closeup",
    "orbit_left_zoom",
    "orbit_right_zoom",
    "top_to_front",
    "hero_punch",
]
TRANSITIONS = ["zoom_burst", "slide_left", "slide_right", "whip_up", "flip_pop"]
STICK_POSES = ["wave", "point", "think", "eureka", "shock", "explain", "compare", "celebrate"]
STICK_PROPS = [
    "eye", "tear", "camera", "clock", "shield", "heart", "rocket",
    "whiteboard_chart", "house", "bus", "brain", "money", "globe", "gears", "checklist", "split", "trophy",
]
INFO_LAYOUTS = ["hero_stat", "bar_chart", "radial_gauge", "versus_split", "timeline_steps", "callout_card"]
DIORAMA_ACTIONS = [
    "overview", "dimensions", "wrong_layout", "highlight_front",
    "path_flow", "cutaway_roof", "closeup_detail", "night_reveal",
]

_ALLOWED_3D_TYPES = {"sphere", "box", "cyl", "cone", "torus", "ring", "capsule", "sign", "arrow"}
_ALLOWED_3D_ANIMS = {
    "none", "blink_top", "blink_bot", "pulse", "spin_y", "spin_z",
    "float", "orbit", "bounce", "wave", "sway", "flow",
}
_STOP_WORDS_ID = {
    "yang", "dan", "di", "ke", "dari", "ini", "itu", "untuk", "pada", "dengan",
    "juga", "tapi", "karena", "kita", "kamu", "bisa", "gak", "tidak", "ada",
    "saat", "ketika", "jadi", "akan", "sudah", "lebih", "sangat", "atau", "nya",
    "adalah", "sebagai", "bahwa", "pun", "loh", "kok", "aja", "lagi", "mau",
}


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
    if any(k in low for k in (
        "baterai", "battery", "hp", "smartphone", "ponsel", "cas", "charger",
        "mengecas", "ngecas", "daya", "gadget", "mesin", "turbo", "chip",
        "listrik", "kloset", "pipa", "energi", "fisika", "kimia", "robot", "komputer",
    )):
        return "science_lab"
    if any(k in low for k in (
        "rumah", "kos", "kosan", "tanah", "lahan", "bangunan", "warung",
        "kafe", "denah", "arsitek", "kamar", "ruko", "kontrakan", "villa", "atap",
    )):
        return "architecture"
    if any(k in low for k in (
        "bus", "transjakarta", "busway", "jakarta", "lalu lintas", "macet",
        "mrt", "lrt", "kereta", "tol", "motor", "mobil", "ojol", "halte", "traffic", "jalanan",
    )):
        return "city_traffic"
    if any(k in low for k in (
        "pulau", "gunung", "laut", "hutan", "amazon", "islandia",
        "alam", "cuaca", "hujan", "sungai", "indonesia", "bumi",
    )):
        return "nature_world"
    return "dynamic_3d"


def _detect_diorama_subtheme(topic: str) -> str:
    low = (topic or "").lower()
    if any(k in low for k in (
        "baterai", "battery", "hp", "smartphone", "ponsel", "cas",
        "charger", "mengecas", "ngecas", "daya", "gadget",
    )):
        return "battery"
    return ""


def _guess_archetype_from_text(text: str, idx: int, total: int, used: set[str], prev: str = "") -> str:
    low = (text or "").lower()
    if idx == total - 1 and "trophy_climax" != prev:
        return "trophy_climax"
    rules = [
        (("debu", "kotoran", "lindung", "melindungi", "bahaya", "bakteri", "tameng", "infeksi", "lapisan"), "shield_guard"),
        (("air mata", "lembap", "kering", "cairan", "tetes", "mengalir", "basah"), "tear_film"),
        (("kamera", "rana", "shutter", "lensa", "foto", "gelap", "jeda", "hitam", "blank"), "camera_lens"),
        (("otak", "psikologi", "lupa", "ingat", "kebiasaan", "pikiran", "fokus", "tidur", "menguap", "saraf", "sinyal", "sensor"), "brain_psychology"),
        (("jantung", "darah", "tubuh", "otot", "detak", "napas", "paru", "sehat"), "heart_pulse"),
        (("roket", "angkasa", "planet", "bintang", "bulan", "satelit", "luar angkasa", "orbit"), "rocket_space"),
        (("mata", "kedip", "berkedip", "kelopak", "pupil", "kornea", "iris", "melihat", "penglihatan"), "eye_blink"),
        (("ribu", "ribuan", "detik", "menit", "jam", "hari", "waktu", "cepat", "frekuensi", "sehari"), "clock_timer"),
        (("sadar", "ide", "bohlam", "ajaib", "pintar", "trik", "rahasia", "menghapus", "sembunyi", "edit"), "lightbulb_idea"),
        (("bus", "transjakarta", "mrt", "kereta", "halte", "koridor", "angkutan", "kendaraan", "jalan"), "bus_transport"),
        (("rumah", "kos", "tanah", "lahan", "bangunan", "warung", "denah", "arsitek", "kamar", "atap"), "house_blueprint"),
        (("salah", "benar", "versus", "vs", "beda", "jangan", "banding", "pilih"), "split_compare"),
        (("naik", "rekor", "persen", "%", "juta", "statistik", "data", "grafik", "terpanjang", "terbesar", "tumbuh"), "chart_growth"),
        (("mesin", "kerja", "mekanisme", "sistem", "roda", "turbo", "baterai", "proses", "listrik", "otomatis"), "gear_mechanism"),
        (("dunia", "negara", "pulau", "peta", "kota", "indonesia", "jepang", "eropa", "asia"), "earth_map"),
        (("uang", "harga", "biaya", "cuan", "modal", "untung", "hemat", "mahal", "murah", "gaji"), "money_finance"),
        (("langkah", "tips", "pertama", "kedua", "ketiga", "solusi", "cara"), "checklist_steps"),
        (("dalam", "potong", "bagian", "struktur", "pipa", "filter", "isi"), "cutaway_object"),
    ]
    for kws, arch in rules:
        if any(k in low for k in kws) and arch != prev:
            return arch
    for fallback in WB_ARCHETYPES:
        if fallback not in used and fallback != prev:
            return fallback
    for fallback in WB_ARCHETYPES:
        if fallback != prev:
            return fallback
    return WB_ARCHETYPES[idx % len(WB_ARCHETYPES)]


def _guess_3d_kit_from_text(text: str, idx: int, total: int, used: set[str], prev: str = "") -> str:
    low = (text or "").lower()
    if idx == total - 1 and total > 2 and prev != "trophy_climax":
        return "trophy_climax"
    rules = [
        (("debu", "kotoran", "lindung", "melindungi", "bahaya", "bakteri", "tameng", "infeksi", "aman"), "shield_protect"),
        (("air mata", "lembap", "kering", "cairan", "tetes", "basah", "hidrasi"), "tear_film"),
        (("kamera", "rana", "shutter", "lensa", "foto", "gelap", "hitam", "blank", "layar"), "camera_shutter"),
        (("otak", "saraf", "sinyal", "sensor", "korteks", "memori", "pikiran", "psikologi", "sadar", "mengedit", "supresi"), "brain_signal"),
        (("mata", "kedip", "berkedip", "kelopak", "pupil", "kornea", "iris", "melihat", "visual"), "eye_blink"),
        (("ribu", "ribuan", "detik", "menit", "jam", "hari", "waktu", "sehari", "cepat", "refleks", "kali"), "clock_counter"),
        (("jantung", "darah", "tubuh", "otot", "detak", "napas", "biologi"), "heart_body"),
        (("roket", "angkasa", "planet", "bintang", "bulan", "satelit", "orbit"), "rocket_space"),
        (("gunung", "vulcano", "lava", "gempa", "letusan"), "volcano_nature"),
        (("dunia", "bumi", "pulau", "negara", "peta", "indonesia"), "earth_globe"),
        (("baterai", "hp", "listrik", "cas", "energi", "chip", "gadget"), "battery_tech"),
        (("uang", "biaya", "cuan", "modal", "untung", "hemat", "harga", "gaji"), "money_growth"),
        (("rumah", "kos", "tanah", "bangunan", "warung", "kamar", "atap"), "house_diorama"),
        (("bus", "mobil", "motor", "kereta", "lalu lintas", "jalan", "transjakarta"), "vehicle_city"),
        (("mesin", "gear", "roda", "proses", "sistem", "mekanisme", "otomatis"), "gear_system"),
        (("salah", "benar", "beda", "versus", "vs", "banding"), "compare_vs"),
        (("ide", "lampu", "bohlam", "rahasia", "fakta", "ajaib", "trik"), "lightbulb_idea"),
    ]
    for kws, kit in rules:
        if any(k in low for k in kws) and kit != prev:
            return kit
    for kit in DYNAMIC_3D_KITS:
        if kit not in used and kit != prev:
            return kit
    for kit in DYNAMIC_3D_KITS:
        if kit != prev:
            return kit
    return DYNAMIC_3D_KITS[idx % len(DYNAMIC_3D_KITS)]


def _extract_stat_hint(text: str) -> str:
    m = re.search(
        r"(\d[\d.,]*\s*(?:km|m|%|juta|ribu|miliar|detik|menit|jam|hari|tahun|koridor|kamar|pulau|x|kali)?)",
        text or "",
        flags=re.IGNORECASE,
    )
    if m and m.group(1).strip():
        return m.group(1).strip()[:16]
    return ""


def _extract_visual_keyword(text: str) -> str:
    stat = _extract_stat_hint(text)
    if stat and re.search(r"\d", stat):
        return stat.upper()[:18]
    words = [re.sub(r"[^\w-]", "", w) for w in (text or "").split()]
    picks = [w for w in words if len(w) >= 4 and w.lower() not in _STOP_WORDS_ID]
    if not picks:
        picks = [w for w in words if len(w) >= 2]
    return " ".join(picks[:2]).upper()[:18] or "VISUAL"


def _sanitize_svg_markup(raw_svg: str) -> str:
    """Sanitasi ketat SVG buatan Gemini: blokir script, event handler, URL, foreignObject."""
    if not raw_svg or not isinstance(raw_svg, str):
        return ""
    s = raw_svg.strip()
    m = re.search(r"<svg\b[^>]*>(.*?)</svg>", s, flags=re.IGNORECASE | re.DOTALL)
    if not m:
        return ""
    if re.search(
        r"<\s*(?:script|foreignobject|iframe|object|embed|image|use|style|link|meta|animate)\b|\bon[a-z]+\s*=|javascript:|vbscript:|data:|expression\s*\(",
        s,
        flags=re.IGNORECASE,
    ):
        return ""
    inner = m.group(1)
    inner = re.sub(r"\s+(?:href|xlink:href|src)\s*=\s*(\"[^\"]*\"|'[^']*')", "", inner, flags=re.IGNORECASE)
    # Minimal 3 elemen vektor valid
    shapes = re.findall(r"<(?:path|circle|rect|ellipse|polygon|polyline|line)\b", inner, flags=re.IGNORECASE)
    if len(shapes) < 3:
        return ""
    clean = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 560 440" width="560" height="440">{inner}</svg>'
    if len(clean) < 120 or len(clean) > 4800:
        return ""
    return clean


def _clamp_float(val, lo: float, hi: float, default: float = 0.0) -> float:
    try:
        x = float(val)
    except Exception:
        return default
    if x < lo:
        return lo
    if x > hi:
        return hi
    return round(x, 3)


def _valid_hex(val, default: str = "#38bdf8") -> str:
    s = str(val or "").strip()
    if re.match(r"^#[0-9a-fA-F]{6}$", s):
        return s.lower()
    if re.match(r"^0x[0-9a-fA-F]{6}$", s):
        return "#" + s[2:].lower()
    return default


def _sanitize_objects_3d(raw_objs) -> list[dict]:
    """Validasi & clamp daftar primitif 3D deklaratif buatan Gemini."""
    if not isinstance(raw_objs, list):
        return []
    out: list[dict] = []
    for item in raw_objs[:14]:
        if not isinstance(item, dict):
            continue
        t = str(item.get("t") or item.get("type") or "").strip().lower()
        alias = {"cylinder": "cyl", "ellipsoid": "sphere", "cube": "box", "ball": "sphere"}
        t = alias.get(t, t)
        if t not in _ALLOWED_3D_TYPES:
            continue
        p = item.get("p") or item.get("pos") or [0, 2, 0]
        s = item.get("s") or item.get("scale") or [1, 1, 1]
        r = item.get("r") or item.get("rot") or [0, 0, 0]
        if not isinstance(p, (list, tuple)) or len(p) < 3:
            p = [0, 2, 0]
        if isinstance(s, (int, float)):
            s = [float(s), float(s), float(s)]
        if not isinstance(s, (list, tuple)) or len(s) < 3:
            s = [1, 1, 1]
        if not isinstance(r, (list, tuple)) or len(r) < 3:
            r = [0, 0, 0]
        anim = str(item.get("anim") or "none").strip().lower()
        if anim not in _ALLOWED_3D_ANIMS:
            anim = "none"
        obj: dict = {
            "t": t,
            "p": [_clamp_float(p[0], -7.5, 7.5, 0.0), _clamp_float(p[1], 0.2, 8.5, 2.0), _clamp_float(p[2], -7.5, 7.5, 0.0)],
            "s": [_clamp_float(s[0], 0.14, 7.5, 1.0), _clamp_float(s[1], 0.14, 7.5, 1.0), _clamp_float(s[2], 0.14, 7.5, 1.0)],
            "r": [_clamp_float(r[0], -6.3, 6.3, 0.0), _clamp_float(r[1], -6.3, 6.3, 0.0), _clamp_float(r[2], -6.3, 6.3, 0.0)],
            "c": _valid_hex(item.get("c") or item.get("color"), "#38bdf8"),
            "ei": _clamp_float(item.get("ei"), 0.0, 1.4, 0.0),
            "op": _clamp_float(item.get("op"), 0.22, 1.0, 1.0),
            "anim": anim,
        }
        e_col = item.get("e") or item.get("emissive")
        if e_col:
            hx = _valid_hex(e_col, obj["c"])
            # Hindari putih/terang self-emissive yang membuat objek 3D silau tanpa bayangan
            r_v, g_v, b_v = int(hx[1:3], 16), int(hx[3:5], 16), int(hx[5:7], 16)
            if (r_v + g_v + b_v) < 620:
                obj["e"] = hx
                obj["ei"] = min(0.55, obj["ei"] if obj["ei"] > 0.0 else 0.25)
            else:
                obj["ei"] = 0.0
        if t == "sign":
            txt = re.sub(r"[^\w\s.,!?%/+-]", "", str(item.get("txt") or item.get("text") or "FAKTA")).strip()[:18]
            obj["txt"] = txt or "FAKTA"
        out.append(obj)
    return out if len(out) >= 3 else []


def _split_long_phrase(chunk: str, max_words: int = 8) -> list[str]:
    words = chunk.split()
    if len(words) <= max_words:
        return [chunk]
    # Potong di kata sambung / tanda baca alami bila ada
    clause_parts = [
        p.strip(" ,;:")
        for p in re.split(
            r"[,;:\u2014]|\s+(?=(?:tapi|karena|sehingga|padahal|sedangkan|bahkan|saat|ketika|namun|jadi|agar|untuk|seperti|lalu|atau)\b)",
            chunk,
            flags=re.IGNORECASE,
        )
        if p.strip(" ,;:")
    ]
    refined: list[str] = []
    for cp in clause_parts:
        cw = cp.split()
        if len(cw) <= max_words + 1:
            refined.append(cp)
        else:
            step = max(4, min(max_words, (len(cw) + 1) // 2))
            for i in range(0, len(cw), step):
                part = " ".join(cw[i:i + step]).strip()
                if part:
                    refined.append(part)
    # Gabungkan potongan sangat pendek (< 3 kata) ke tetangganya
    merged: list[str] = []
    for r in refined:
        if merged and len(r.split()) < 3:
            merged[-1] = (merged[-1] + " " + r).strip()
        elif merged and len(merged[-1].split()) < 3:
            merged[-1] = (merged[-1] + " " + r).strip()
        else:
            merged.append(r)
    return merged or [chunk]


def _split_script_into_scenes(
    script_text: str,
    total_dur: float,
    target_n: Optional[int] = None,
    word_timings: Optional[list[dict]] = None,
) -> list[dict]:
    clean = re.sub(r"\s+", " ", (script_text or "").strip())
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean) if s.strip()]
    if not sents:
        sents = [clean or "Fakta menarik hari ini."]

    if target_n is None:
        if total_dur >= 28:
            target_n = max(30, min(40, int(round(total_dur / 1.15))))
        elif total_dur >= 16:
            target_n = max(18, min(30, int(round(total_dur / 1.0))))
        else:
            target_n = max(10, min(18, int(round(total_dur / 0.95))))

    phrases: list[str] = []
    for s in sents:
        phrases.extend(_split_long_phrase(s, max_words=4))

    # Jika masih kurang dari target_n, pecah frasa terpanjang agar rapat visual
    while len(phrases) < target_n:
        idx_long = max(range(len(phrases)), key=lambda i: len(phrases[i].split()))
        ws = phrases[idx_long].split()
        if len(ws) < 2:
            break
        mid = len(ws) // 2
        left = " ".join(ws[:mid]).strip()
        right = " ".join(ws[mid:]).strip()
        if not left or not right:
            break
        phrases[idx_long:idx_long + 1] = [left, right]

    # Jika terlalu banyak, gabungkan pasangan terdekat yg terpendek
    while len(phrases) > max(target_n, 40):
        best_i = min(
            range(len(phrases) - 1),
            key=lambda i: len(phrases[i].split()) + len(phrases[i + 1].split()),
        )
        phrases[best_i:best_i + 2] = [(phrases[best_i] + " " + phrases[best_i + 1]).strip()]

    # Hitung batas waktu: snap ke word_timings memakai pencocokan kata monoton (anti-drift 1-3 detik)
    starts: list[float] = []
    use_wt = False
    min_step = max(0.45, min(0.85, total_dur / max(1, len(phrases) * 1.45)))
    if word_timings and len(word_timings) >= len(phrases):
        total_script_words = sum(max(1, len(p.split())) for p in phrases)
        wt_len = len(word_timings)
        ratio_ok = 0.50 <= (wt_len / max(1, total_script_words)) <= 2.0
        if ratio_ok:
            use_wt = True
            norm_wt = [re.sub(r"[^a-z0-9]", "", str(w.get("word") or "").lower()) for w in word_timings]
            cursor = 0
            cum = 0
            for i, p in enumerate(phrases):
                if i == 0:
                    starts.append(0.0)
                else:
                    p_toks = [re.sub(r"[^a-z0-9]", "", w.lower()) for w in p.split()]
                    p_toks = [t for t in p_toks if len(t) >= 2]
                    est_wi = int(round(cum * wt_len / max(1, total_script_words)))
                    search_lo = max(cursor + 1, est_wi - 6)
                    search_hi = min(wt_len - 1, max(cursor + 18, est_wi + 10))
                    found = -1
                    if p_toks:
                        first_tok = p_toks[0]
                        second_tok = p_toks[1] if len(p_toks) > 1 else ""
                        # Prioritas 1: cocok 2 kata berurutan
                        if second_tok:
                            for wi in range(min(search_lo, wt_len - 1), search_hi):
                                if norm_wt[wi] == first_tok and wi + 1 < wt_len and norm_wt[wi + 1] == second_tok:
                                    found = wi
                                    break
                        # Prioritas 2: cocok kata pertama
                        if found < 0:
                            for wi in range(min(search_lo, wt_len - 1), search_hi + 1):
                                if norm_wt[wi] == first_tok:
                                    found = wi
                                    break
                    if found < 0:
                        found = max(cursor + 1 if cursor + 1 < wt_len else cursor, min(wt_len - 1, est_wi))
                    cursor = found
                    st = float(word_timings[found].get("start", 0.0))
                    st = max(starts[-1] + min_step, min(total_dur - min_step * (len(phrases) - i), st))
                    starts.append(round(st, 3))
                cum += max(1, len(p.split()))

    if not use_wt:
        weights = [max(2, len(p.split())) for p in phrases]
        wsum = sum(weights) or 1
        cur = 0.0
        for i, w in enumerate(weights):
            starts.append(round(cur, 3))
            cur += total_dur * w / wsum

    out = []
    for i, p in enumerate(phrases):
        st = starts[i]
        en = total_dur if i == len(phrases) - 1 else starts[i + 1]
        dur = max(0.45, round(en - st, 3))
        out.append({
            "index": i,
            "start": round(st, 3),
            "dur": dur,
            "narr": round(max(0.35, dur - 0.05), 3),
            "text": p,
        })
    # Normalisasi eksak agar akhir beat terakhir == total_dur
    if out:
        out[-1]["dur"] = round(max(0.45, total_dur - out[-1]["start"]), 3)
        out[-1]["narr"] = round(max(0.35, out[-1]["dur"] - 0.05), 3)
    return out


def _make_short_label(text: str, title: str, idx: int) -> str:
    words = [w.strip(".,!?:;\"'()") for w in (text or "").split() if len(w.strip(".,!?:;\"'()")) >= 2]
    if idx == 0 and title:
        tw = [w.strip(".,!?:;\"'()") for w in title.split() if w.strip(".,!?:;\"'()")]
        if tw:
            return " ".join(tw[:3]).upper()[:26]
    meaningful = [w for w in words if w.lower() not in _STOP_WORDS_ID]
    src = meaningful if len(meaningful) >= 2 else words
    if len(src) >= 2:
        return " ".join(src[:3]).upper()[:26]
    return f"POIN {idx + 1}"


def _build_bullets(text: str) -> list[str]:
    parts = [p.strip(" .!?") for p in re.split(r"[,;:]|\bdan\b|\btapi\b", text or "") if len(p.strip()) >= 5]
    out = []
    for p in parts[:3]:
        out.append(" ".join(p.split()[:4])[:28])
    return out or ["Visual utama"]


def _diorama_cam_key(idx: int, total: int, action: str) -> tuple[list[float], Optional[list[float]]]:
    presets = {
        "overview": ([38, 32, 36, 0, 1.3, -0.3], None),
        "dimensions": ([-28, 48, 34, 0, 0.7, -0.4], [0, 5.2, 0, 3.0]),
        "wrong_layout": ([6, 22, 22, 0, 1.6, 4.4], [0, 5.6, 5.6, 2.8]),
        "highlight_front": ([32, 18, 17, 2.8, 1.9, 5.6], [2.8, 4.6, 6.8, 2.3]),
        "path_flow": ([-28, 28, 20, -0.8, 1.4, 4.2], [1.0, 4.8, 2.4, 1.9]),
        "cutaway_roof": ([34, 44, 22, 2.2, 2.0, -2.2], [2.4, 4.8, -1.6, 2.2]),
        "closeup_detail": ([20, 26, 16, 2.4, 1.4, -4.6], [2.6, 4.9, -5.0, 2.2]),
        "night_reveal": ([40, 28, 35, 0, 1.6, 0.0], None),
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
    skip_llm: bool = False,
    aspect_ratio: str = "9:16",
    character: str = "nala",
    language: str = "id",
) -> dict:
    """Rencanakan beat visual padat tak terbatas + kamera zoom dramatis + objek 3D / SVG kustom."""
    topic = str(draft.get("topic") or draft.get("title") or "Fakta Menarik")
    title = str(draft.get("title") or topic)
    script_data = draft.get("script_data") if isinstance(draft.get("script_data"), dict) else {}
    script_text = str(script_data.get("script") or title)

    words = word_timings or extract_word_timestamps(None, script_text=script_text, total_seconds=total_dur)
    base_scenes = _split_script_into_scenes(script_text, total_dur, target_n=None, word_timings=words)
    world_type = _detect_diorama_world(topic + " " + title)
    subtheme = _detect_diorama_subtheme(topic + " " + title)

    # Sutradara Visual Gemini 3 Flash (dilewati saat require_ai=True karena ai_scene_coder langsung menulis kode HTML penuh)
    ai_meta: list[dict] = []
    if not skip_llm:
        try:
            scene_brief = "\n".join(f"{s['index'] + 1}. {s['text'][:140]}" for s in base_scenes)
            if mode in ("html_diorama", "html_nala_3d"):
                prompt = (
                    f"Topik video: {topic}\n"
                    f"Daftar {len(base_scenes)} beat narasi (setiap beat butuh 3D visual BERBEDA sesuai kalimatnya!):\n"
                    f"{scene_brief}\n\n"
                    "Keluarkan JSON valid berisi:\n"
                    '{"scenes": [{"index": 1, "label": "2-3 KATA", "accent": "#e4572e", "sky": "#7dd3fc", '
                    '"visual_keyword": "1-2 KATA CONTOH VISUAL", "stat": "angka opsional", '
                    f'"subject_3d": "pilih PALING COCOK dari {DYNAMIC_3D_KITS}", '
                    f'"camera": "pilih dari {DIORAMA_CAM_MODES}", '
                    f'"transition": "pilih dari {TRANSITIONS}", '
                    f'"action": "pilih dari {DIORAMA_ACTIONS}", '
                    '"bullets": ["poin 2-3 kata", "poin 2-3 kata"]}]}\n'
                    "ATURAN WAJIB:\n"
                    "- Pilih subject_3d PALING akurat dengan makna teks beat.\n"
                    "- subject_3d, camera, dan transition TIDAK BOLEH sama dengan beat sebelumnya!\n"
                    "- Gunakan warna sky cerah & jenuh seperti #7dd3fc, #fcd34d, #c4b5fd, #6ee7b7, #fda4af, #67e8f9.\n"
                    "- Selang-seling zoom_in_dramatic / zoom_out_reveal / dive_closeup / orbit_left_zoom.\n"
                    "- Tanpa emoticon."
                )
            else:
                prompt = (
                    f"Mode: {mode}\nTopik video: {topic}\n"
                    f"Daftar {len(base_scenes)} beat narasi (setiap beat butuh ilustrasi unik sesuai kalimatnya!):\n"
                    f"{scene_brief}\n\n"
                    "Keluarkan JSON valid berisi:\n"
                    '{"scenes": [{"index": 1, "label": "2-3 KATA", "accent": "#e4572e", '
                    '"visual_keyword": "1-2 KATA CONTOH VISUAL", "stat": "angka opsional", '
                    f'"archetype": "pilih PALING COCOK dari {WB_ARCHETYPES}", '
                    f'"pose": "pilih dari {STICK_POSES}", '
                    f'"prop": "pilih dari {STICK_PROPS}", '
                    f'"layout": "pilih dari {INFO_LAYOUTS}", '
                    f'"camera": "pilih dari {WB_CAMERAS}", '
                    f'"transition": "pilih dari {TRANSITIONS}", '
                    '"bullets": ["poin 2-3 kata", "poin 2-3 kata", "poin 2-3 kata"]}]}\n'
                    "ATURAN WAJIB:\n"
                    "- Pilih archetype PALING akurat dengan makna teks beat.\n"
                    "- archetype, camera, dan transition TIDAK BOLEH sama dengan beat sebelumnya!\n"
                    "- Selalu isi 2-3 bullets singkat sesuai teks beat.\n"
                    "- Tanpa emoticon."
                )
            raw, _lbl = chat_completion(
                [
                    {"role": "system", "content": "Kamu sutradara motion graphics 9:16 elit. Balas JSON valid saja tanpa markdown."},
                    {"role": "user", "content": prompt},
                ],
                json_mode=True,
                temperature=0.5,
                timeout_base=65,
            )
            parsed = json.loads(_clean_json_response(raw))
            if isinstance(parsed.get("scenes"), list):
                ai_meta = parsed["scenes"]
        except Exception as exc:
            print(f"[HTML Studio] Fallback koreografi dinamis lokal ({exc})")

    used_arch: set[str] = set()
    used_kits: set[str] = set()
    used_prop: set[str] = set()
    used_layout: set[str] = set()
    final_scenes: list[dict] = []
    n_total = len(base_scenes)

    for i, s in enumerate(base_scenes):
        meta = ai_meta[i] if i < len(ai_meta) and isinstance(ai_meta[i], dict) else {}
        label = str(meta.get("label") or _make_short_label(s["text"], title, i)).strip().upper()[:26]
        label = re.sub(r"[^\w\s.,!?%/+-]", "", label).strip() or _make_short_label(s["text"], title, i)
        accent = _valid_hex(meta.get("accent"), ACCENT_PALETTE[i % len(ACCENT_PALETTE)])
        sky = _valid_hex(meta.get("sky"), BEAT_SKY_PALETTE[i % len(BEAT_SKY_PALETTE)])
        sr, sg, sb = int(sky[1:3], 16), int(sky[3:5], 16), int(sky[5:7], 16)
        if (sr + sg + sb) > 640 or (max(sr, sg, sb) - min(sr, sg, sb)) < 35:
            sky = BEAT_SKY_PALETTE[i % len(BEAT_SKY_PALETTE)]
        prev = final_scenes[-1] if final_scenes else {}

        # Utamakan pencocokan kata kunci kuat agar makna visual selalu selaras narasi (mis. debu -> shield!)
        kw_arch = _guess_archetype_from_text(s["text"], i, n_total, used_arch, prev=str(prev.get("archetype") or ""))
        arch = str(meta.get("archetype") or "").strip()
        strong_arch_kws = {
            "eye_blink": ("mata", "kedip", "berkedip", "kelopak", "pupil", "kornea", "iris"),
            "tear_film": ("air mata", "lembap", "kering", "tetes"),
            "shield_guard": ("debu", "kotoran", "tameng", "bakteri", "lindung", "infeksi"),
            "camera_lens": ("kamera", "rana", "shutter", "lensa", "gelap", "jeda"),
            "brain_psychology": ("otak", "saraf", "sensor", "sinyal", "memori"),
            "clock_timer": ("15.000", "15000", "ribuan", "sepersekian", "detik", "menit"),
        }
        s_low = (s["text"] or "").lower()
        if any(any(k in s_low for k in kws) and kw_arch == name for name, kws in strong_arch_kws.items()):
            arch = kw_arch
        elif arch not in WB_ARCHETYPES or arch == prev.get("archetype"):
            arch = kw_arch
        used_arch.add(arch)

        kw_kit = _guess_3d_kit_from_text(s["text"], i, n_total, used_kits, prev=str(prev.get("subject_3d") or ""))
        subject_3d = str(meta.get("subject_3d") or "").strip()
        strong_kit_kws = {
            "eye_blink": ("mata", "kedip", "berkedip", "kelopak", "pupil", "kornea", "iris"),
            "tear_film": ("air mata", "lembap", "kering", "tetes"),
            "shield_protect": ("debu", "kotoran", "tameng", "bakteri", "lindung", "infeksi"),
            "camera_shutter": ("kamera", "rana", "shutter", "lensa", "gelap", "jeda"),
            "brain_signal": ("otak", "saraf", "sensor", "sinyal", "memori"),
            "clock_counter": ("15.000", "15000", "ribuan", "sepersekian", "detik", "menit"),
        }
        if any(any(k in s_low for k in kws) and kw_kit == name for name, kws in strong_kit_kws.items()):
            subject_3d = kw_kit
        elif subject_3d not in DYNAMIC_3D_KITS or subject_3d == prev.get("subject_3d"):
            subject_3d = kw_kit
        used_kits.add(subject_3d)

        prop = str(meta.get("prop") or "").strip()
        if prop not in STICK_PROPS or prop == prev.get("prop"):
            arch_to_prop = {
                "eye_blink": "eye", "tear_film": "tear", "camera_lens": "camera",
                "clock_timer": "clock", "shield_guard": "shield", "heart_pulse": "heart",
                "rocket_space": "rocket", "bus_transport": "bus", "house_blueprint": "house",
                "brain_psychology": "brain", "split_compare": "split", "chart_growth": "whiteboard_chart",
                "gear_mechanism": "gears", "earth_map": "globe", "money_finance": "money",
                "checklist_steps": "checklist", "trophy_climax": "trophy",
            }
            prop = arch_to_prop.get(arch, STICK_PROPS[i % len(STICK_PROPS)])
            if prop == prev.get("prop"):
                for p in STICK_PROPS:
                    if p not in used_prop and p != prev.get("prop"):
                        prop = p
                        break
        used_prop.add(prop)

        pose = str(meta.get("pose") or "").strip()
        if pose not in STICK_POSES:
            pose = STICK_POSES[i % len(STICK_POSES)]

        layout = str(meta.get("layout") or "").strip()
        if layout not in INFO_LAYOUTS or layout == prev.get("layout"):
            for ly in INFO_LAYOUTS:
                if ly not in used_layout and ly != prev.get("layout"):
                    layout = ly
                    break
            else:
                layout = INFO_LAYOUTS[i % len(INFO_LAYOUTS)]
        used_layout.add(layout)

        action = str(meta.get("action") or "").strip()
        if action not in DIORAMA_ACTIONS:
            action = DIORAMA_ACTIONS[i % len(DIORAMA_ACTIONS)]
        cam_key, focus = _diorama_cam_key(i, n_total, action)

        if mode in ("html_diorama", "html_nala_3d"):
            camera = str(meta.get("camera") or "").strip()
            if camera not in DIORAMA_CAM_MODES or camera == prev.get("camera"):
                camera = DIORAMA_CAM_MODES[i % len(DIORAMA_CAM_MODES)]
        else:
            camera = str(meta.get("camera") or "").strip()
            if camera not in WB_CAMERAS or camera == prev.get("camera"):
                camera = WB_CAMERAS[i % len(WB_CAMERAS)]

        transition = str(meta.get("transition") or "").strip()
        if transition not in TRANSITIONS or transition == prev.get("transition"):
            transition = TRANSITIONS[i % len(TRANSITIONS)]

        stat = str(meta.get("stat") or _extract_stat_hint(s["text"]) or "").strip()[:18]
        if len(stat) < 2 and stat.isdigit():
            stat = ""
        vkw = re.sub(r"[^\w\s.,!?%/+-]", "", str(meta.get("visual_keyword") or _extract_visual_keyword(s["text"]))).strip().upper()[:20]
        if not vkw:
            vkw = _extract_visual_keyword(s["text"])

        raw_b = meta.get("bullets") if isinstance(meta.get("bullets"), list) else []
        bullets = [str(b).strip()[:30] for b in raw_b if str(b).strip()][:3] or _build_bullets(s["text"])

        objects_3d = _sanitize_objects_3d(meta.get("objects_3d")) if mode in ("html_diorama", "html_nala_3d") else []
        svg_markup = _sanitize_svg_markup(str(meta.get("svg_markup") or "")) if mode not in ("html_diorama", "html_nala_3d") else ""

        final_scenes.append({
            "label": label,
            "accent": accent,
            "sky": sky,
            "start": s["start"],
            "dur": s["dur"],
            "narr": s["narr"],
            "text": s["text"],
            "visual_keyword": vkw,
            "archetype": arch,
            "subject_3d": subject_3d,
            "objects_3d": objects_3d,
            "svg_markup": svg_markup,
            "pose": pose,
            "prop": prop,
            "layout": layout,
            "action": action,
            "cam": cam_key,
            "focus": focus,
            "camera": camera,
            "transition": transition,
            "stat": stat,
            "bullets": bullets,
        })

    ar_clean = str(aspect_ratio or "9:16").strip()
    if ar_clean not in ("9:16", "16:9", "1:1", "4:5"):
        ar_clean = "9:16"
    char_clean = str(character or "nala").strip().lower()
    if char_clean not in ("nala", "raka", "siti", "prof", "koko", "robo"):
        char_clean = "nala"
    lang_clean = str(language or "id").strip().lower()
    if lang_clean not in ("id", "en", "zh", "ja"):
        lang_clean = "id"
    return {
        "title": title,
        "topic": topic,
        "mode": mode,
        "aspect_ratio": ar_clean,
        "character": char_clean,
        "language": lang_clean,
        "world": world_type,
        "subtheme": subtheme,
        "kit": final_scenes[0]["subject_3d"] if final_scenes else "eye_blink",
        "duration": round(total_dur, 3),
        "scenes": final_scenes,
        "words": words,
    }


def _shared_shell_css(bg_css: str) -> str:
    return (
        """
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  html, body { margin: 0; height: 100%; }
  body {
    min-height: 100dvh; display: grid; place-items: center; overflow: hidden;
    background: #0b1920;
    font-family: ui-rounded, "SF Pro Rounded", "Arial Rounded MT Bold", "Segoe UI", system-ui, sans-serif;
  }
  .stage {
    position: relative; overflow: hidden; __BG_CSS__
    width: min(100vw, calc(100dvh * 9 / 16));
    height: min(100dvh, calc(100vw * 16 / 9));
    container-type: inline-size;
    box-shadow: 0 24px 70px rgba(0,0,0,.55);
  }
  .stage canvas { position: absolute; inset: 0; width: 100%; height: 100%; display: block; }
  #penCv { pointer-events: none; z-index: 3; }
  .svg-stage {
    position: absolute; left: 8%; top: 18.5%; width: 84%; height: 47%;
    display: none; align-items: center; justify-content: center;
    z-index: 2; pointer-events: none; transform-origin: 50% 50%;
    will-change: transform, opacity;
  }
  .svg-stage svg {
    width: 100%; height: 100%; display: block; overflow: visible;
    filter: drop-shadow(0 10px 18px rgba(15,23,42,0.14));
  }
  .vignette {
    position: absolute; inset: 0; pointer-events: none; z-index: 2;
    background: radial-gradient(115% 82% at 50% 45%, transparent 64%, rgba(6,24,32,.20) 100%);
  }
  .label-wrap {
    position: absolute; top: 2.6%; left: 0; right: 0; z-index: 5;
    display: flex; justify-content: center; pointer-events: none; padding: 0 4%;
  }
  .label {
    font-weight: 900; letter-spacing: .015em;
    font-size: clamp(17px, 6.1cqw, 37px); line-height: 1.06; text-align: center; color: #fff;
    background: #e4572e; border: .85cqw solid rgba(255,255,255,.96); border-radius: 999px;
    padding: .30em .74em .34em; max-width: 96%;
    text-shadow: 0 2px 0 rgba(0,0,0,.18);
    box-shadow: 0 10px 26px rgba(8,30,40,.30);
    transform-origin: 50% 50%; will-change: transform;
  }
  .cue-pop {
    position: absolute; top: 11.8%; right: 4.2%; z-index: 5; pointer-events: none;
    background: #ffd93b; color: #0f172a; font-weight: 900;
    font-size: clamp(12px, 3.6cqw, 22px); letter-spacing: .02em;
    border: .55cqw solid #ffffff; border-radius: 999px;
    padding: .24em .68em; max-width: 58%;
    box-shadow: 0 8px 20px rgba(8,24,38,.28);
    transform-origin: 50% 50%; will-change: transform;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .scene-chip {
    position: absolute; top: 3.6%; right: 3.6%; z-index: 5; pointer-events: none;
    background: rgba(8,28,38,.55); color: #fff; font-weight: 800;
    font-size: clamp(11px, 3cqw, 16px); padding: .26em .68em; border-radius: 999px;
  }
  .subtitle-wrap {
    position: absolute; left: 4.5%; right: 4.5%; bottom: 13.5%; z-index: 5;
    text-align: center; pointer-events: none;
  }
  .subtitle {
    display: inline; font-weight: 900; line-height: 1.44;
    font-size: clamp(16px, 5.4cqw, 32px); color: #fff;
    background: rgba(7,24,34,.72); border-radius: .55em;
    padding: .32em .55em; box-decoration-break: clone; -webkit-box-decoration-break: clone;
    text-shadow: 0 2px 6px rgba(0,0,0,.45);
  }
  .subtitle .w { padding: 0 .12em; border-radius: .3em; color: rgba(255,255,255,.74); }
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
    ).replace("__BG_CSS__", bg_css)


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
    cueEl = document.getElementById("cuePop"),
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
    if (cueEl){
      var vkw = s.visual_keyword || s.stat || "";
      cueEl.textContent = vkw;
      cueEl.style.display = vkw ? "block" : "none";
      if (idx % 2 === 0){ cueEl.style.right = "4.2%"; cueEl.style.left = "auto"; }
      else { cueEl.style.left = "4.2%"; cueEl.style.right = "auto"; }
      cueEl.style.background = (idx % 3 === 0) ? "#ffd93b" : ((idx % 3 === 1) ? "#38bdf8" : "#a3e635");
    }
  }
  var pop = clamp01((t - s.start) / 0.34);
  labelEl.style.transform = "scale(" + (0.72 + 0.28 * easeOutBack(pop)).toFixed(3) + ") rotate(" + (-2.0 * Math.sin(pop * Math.PI)).toFixed(2) + "deg)";
  if (cueEl && cueEl.style.display !== "none"){
    var cpop = easeOutBack(clamp01((t - s.start - 0.08) / 0.36));
    var cTilt = (idx % 2 === 0 ? 3.5 : -3.5) + Math.sin(t * 3.8) * 1.4;
    cueEl.style.transform = "scale(" + Math.max(0.01, cpop).toFixed(3) + ") rotate(" + cTilt.toFixed(2) + "deg)";
  }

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

function compute2DCamera(sc, p, idx, t){
  var e = easeInOutQuad(p);
  var zoom = 1.0, panX = 0, panY = 0, tilt = 0;
  if (sc.camera === "zoom_in"){ zoom = lerp(0.80, 1.24, e); panY = lerp(26, -18, e); }
  else if (sc.camera === "zoom_out"){ zoom = lerp(1.26, 0.80, e); panY = lerp(-20, 18, e); }
  else if (sc.camera === "pan_right"){ zoom = 1.08; panX = lerp(-48, 48, e); tilt = lerp(-1.2, 1.2, e); }
  else if (sc.camera === "pan_left"){ zoom = 1.08; panX = lerp(48, -48, e); tilt = lerp(1.2, -1.2, e); }
  else if (sc.camera === "whip_zoom"){
    zoom = p < 0.28 ? lerp(1.28, 0.84, easeOutCubic(p / 0.28)) : lerp(0.84, 1.18, (p - 0.28) / 0.72);
    panY = lerp(-16, 14, e);
  } else {
    zoom = 0.82 + 0.38 * Math.sin(p * Math.PI);
  }
  var trP = clamp01((t - sc.start) / 0.24);
  var trE = easeOutCubic(trP);
  var entX = 0, entY = 0, entScale = 1, entRot = 0;
  if (sc.transition === "slide_left"){ entX = (1 - trE) * 140; }
  else if (sc.transition === "slide_right"){ entX = (1 - trE) * -140; }
  else if (sc.transition === "whip_up"){ entY = (1 - trE) * 110; }
  else if (sc.transition === "flip_pop"){ entScale = 0.68 + 0.32 * easeOutBack(trP); entRot = (1 - trE) * -5.5; }
  else { entScale = 1.18 - 0.18 * easeOutBack(trP); }
  return { zoom: zoom * entScale, panX: panX - entX, panY: panY - entY, tilt: tilt + entRot, trP: trP };
}
"""


def _shared_svg_2d_js() -> str:
    return r"""
var svgStage = document.getElementById("svgStage");
var _lastSvgIdx = -1, _svgItems = [], _svgAnims = [], _svgFills = [];

function syncBeatSvg(idx, sc, p, t, cam, drawPenCb){
  if (!svgStage) return false;
  var markup = sc.svg_markup || "";
  if (!markup){
    if (_lastSvgIdx !== -99){ svgStage.style.display = "none"; svgStage.innerHTML = ""; _lastSvgIdx = -99; }
    return false;
  }
  if (idx !== _lastSvgIdx){
    _lastSvgIdx = idx;
    svgStage.innerHTML = markup;
    svgStage.style.display = "flex";
    _svgItems = []; _svgAnims = []; _svgFills = [];
    var svg = svgStage.querySelector("svg");
    if (svg){
      svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
      var els = svg.querySelectorAll("path,circle,rect,ellipse,line,polyline,polygon");
      for (var i=0; i<els.length; i++){
        var el = els[i];
        var len = 0;
        try { len = el.getTotalLength ? el.getTotalLength() : 0; } catch(err){ len = 0; }
        var origFill = el.getAttribute("fill");
        if (len > 4){
          el.style.strokeDasharray = String(len);
          el.style.strokeDashoffset = String(len);
          if (!el.getAttribute("stroke")){ el.setAttribute("stroke", "#1e293b"); el.setAttribute("stroke-width", "5"); }
          _svgItems.push({ el: el, len: len });
        }
        if (origFill && origFill !== "none"){
          _svgFills.push({ el: el, op: parseFloat(el.getAttribute("fill-opacity") || "1") });
        }
      }
      var ags = svg.querySelectorAll("[data-anim]");
      for (var j=0; j<ags.length; j++){
        _svgAnims.push({ el: ags[j], mode: String(ags[j].getAttribute("data-anim") || "").toLowerCase() });
      }
    }
  }
  var drawP = clamp01(p / 0.50);
  var fillP = smooth(0.28, 0.62, p);
  var tip = null;
  var n = _svgItems.length;
  if (n > 0){
    var scaled = drawP * n;
    for (var k=0; k<n; k++){
      var it = _svgItems[k];
      var lp = clamp01(scaled - k);
      it.el.style.strokeDashoffset = String((it.len * (1 - lp)).toFixed(1));
      if (lp > 0 && lp < 1 && it.el.getPointAtLength){
        try {
          var pt = it.el.getPointAtLength(it.len * lp);
          tip = { sx: pt.x / 560, sy: pt.y / 440, col: it.el.getAttribute("stroke") || sc.accent || "#e4572e" };
        } catch(err){}
      }
    }
  }
  for (var fi=0; fi<_svgFills.length; fi++){
    _svgFills[fi].el.style.fillOpacity = String((_svgFills[fi].op * fillP).toFixed(3));
  }
  for (var ai=0; ai<_svgAnims.length; ai++){
    var ag = _svgAnims[ai], tr = "";
    if (ag.mode === "blink"){
      var cyc = t % 2.4; var sy = (cyc > 2.15 && cyc < 2.34) ? Math.abs(Math.cos((cyc - 2.15) / 0.19 * Math.PI)) : 1.0;
      tr = "scaleY(" + Math.max(0.08, sy).toFixed(3) + ")";
    } else if (ag.mode === "pulse"){ tr = "scale(" + (1 + 0.08 * Math.sin(t * 6.5)).toFixed(3) + ")"; }
    else if (ag.mode === "float"){ tr = "translateY(" + (Math.sin(t * 3.2 + ai) * 10).toFixed(1) + "px)"; }
    else if (ag.mode === "spin"){ tr = "rotate(" + ((t * 70) % 360).toFixed(1) + "deg)"; }
    else if (ag.mode === "bounce"){ tr = "translateY(" + (-Math.abs(Math.sin(t * 5.2 + ai)) * 16).toFixed(1) + "px)"; }
    else if (ag.mode === "sway"){ tr = "rotate(" + (Math.sin(t * 3.6 + ai) * 7).toFixed(1) + "deg)"; }
    ag.el.style.transformBox = "fill-box";
    ag.el.style.transformOrigin = "center";
    ag.el.style.transform = tr;
  }
  svgStage.style.transform = "translate(" + (-cam.panX * 0.42).toFixed(1) + "px," + (-cam.panY * 0.42).toFixed(1) + "px) scale(" + (cam.zoom * 0.94).toFixed(3) + ") rotate(" + cam.tilt.toFixed(2) + "deg)";
  svgStage.style.opacity = String(clamp01(cam.trP * 1.4).toFixed(3));
  if (drawPenCb && tip && drawP < 0.98){ drawPenCb(tip, p); }
  return true;
}
"""


def build_diorama_world_js() -> str:
    """Blok JavaScript Three.js bersama (dynamic_3d 18 kit + declarative JSON + 4 dunia klasik)."""
    return r"""
var _seed = 1234567;
function rnd(){ _seed = (_seed * 16807) % 2147483647; return (_seed - 1) / 2147483646; }
function pick(a){ return a[Math.floor(rnd() * a.length) % a.length]; }

var _qs = new URLSearchParams(location.search);
var IS_RECORD = _qs.get("record") === "1";
var FAST_REC = _qs.get("fast") === "1";
var REC_PR = Math.max(0.4, Math.min(1.5, parseFloat(_qs.get("pr") || "0") || 0));
var IS_DYNAMIC_3D = (WORLD === "dynamic_3d");
var stage = document.getElementById("stage");
var renderer = new THREE.WebGLRenderer({ antialias: !IS_RECORD, preserveDrawingBuffer: true });
renderer.setPixelRatio(REC_PR > 0 ? REC_PR : Math.min(window.devicePixelRatio || 1, 1.5));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = FAST_REC ? THREE.BasicShadowMap : THREE.PCFShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.09;
renderer.outputColorSpace = THREE.SRGBColorSpace;
stage.insertBefore(renderer.domElement, stage.firstChild);

var scene = new THREE.Scene();
var skyColor = new THREE.Color(IS_DYNAMIC_3D ? 0xb8e6fe : 0xaee2ff);
scene.background = skyColor;
scene.fog = new THREE.Fog(IS_DYNAMIC_3D ? 0xb8e6fe : 0xaee2ff, IS_DYNAMIC_3D ? 42 : 56, IS_DYNAMIC_3D ? 95 : 118);
var camera = new THREE.PerspectiveCamera(42, 9/16, 0.1, 260);

var hemi = new THREE.HemisphereLight(0xe0f2fe, 0x64748b, IS_DYNAMIC_3D ? 1.05 : 0.88); scene.add(hemi);
var sun = new THREE.DirectionalLight(0xfff5e0, 2.25);
sun.position.set(16, 25, 14); sun.castShadow = true;
var smSize = FAST_REC ? 512 : 768;
sun.shadow.mapSize.set(smSize, smSize);
sun.shadow.camera.left = -22; sun.shadow.camera.right = 22;
sun.shadow.camera.top = 22; sun.shadow.camera.bottom = -22;
sun.shadow.camera.near = 2; sun.shadow.camera.far = 75;
sun.shadow.bias = -0.0006; sun.shadow.normalBias = 0.03;
scene.add(sun); scene.add(sun.target);
var fill = new THREE.DirectionalLight(0xbae6fd, 0.62); fill.position.set(-15, 12, -10); scene.add(fill);
var rim = new THREE.DirectionalLight(0xfde68a, IS_DYNAMIC_3D ? 0.52 : 0.0); rim.position.set(0, 10, -18); scene.add(rim);
var warmLight = new THREE.PointLight(0xffb84d, 0, 18, 2); warmLight.position.set(2.8, 3.6, 5.2); scene.add(warmLight);
var streetLight = new THREE.PointLight(0xffd9a0, 0, 20, 2); streetLight.position.set(-5, 4.8, 10.2); scene.add(streetLight);

var matCache = {};
function M(color, rough, flat){
  var k = color + "|" + (rough==null?0.78:rough) + "|" + (flat?1:0);
  if (!matCache[k]) matCache[k] = new THREE.MeshStandardMaterial({ color:color, roughness:rough==null?0.78:rough, metalness:0.06, flatShading:!!flat, side:flat?THREE.DoubleSide:THREE.FrontSide });
  return matCache[k];
}
var glassMat = new THREE.MeshStandardMaterial({ color:0x9fd4e8, roughness:0.16, metalness:0.12, emissive:0xffb84d, emissiveIntensity:0.06, transparent:true, opacity:0.90 });
var bulbMat = new THREE.MeshStandardMaterial({ color:0xfff3cf, emissive:0xffc978, emissiveIntensity:0.3, roughness:0.35 });
var signMats = [], batteryMats = [], batteryCellColors = [0x10b981, 0x38bdf8, 0x22c55e, 0xf59e0b];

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
function torus(p,r,tb,x,y,z,c,o){ o=o||{}; return add(p, new THREE.Mesh(new THREE.TorusGeometry(r,tb,10,o.seg||24), o.mat||M(c,o.rough,o.flat)), x,y,z,o); }

function roundRect(ctx,x,y,w,h,r){ ctx.beginPath(); ctx.moveTo(x+r,y); ctx.arcTo(x+w,y,x+w,y+h,r); ctx.arcTo(x+w,y+h,x,y+h,r); ctx.arcTo(x,y+h,x,y,r); ctx.arcTo(x,y,x+w,y,r); ctx.closePath(); }
function speckleTex(base, dots, rep){
  var cv=document.createElement("canvas"); cv.width=cv.height=256;
  var ctx=cv.getContext("2d"); ctx.fillStyle=base; ctx.fillRect(0,0,256,256);
  for (var i=0;i<1600;i++){ ctx.fillStyle=dots[i%dots.length]; ctx.globalAlpha=0.18+rnd()*0.26; ctx.fillRect(rnd()*256,rnd()*256,3,3); }
  var t=new THREE.CanvasTexture(cv); t.wrapS=t.wrapT=THREE.RepeatWrapping; t.repeat.set(rep,rep); t.colorSpace=THREE.SRGBColorSpace; return t;
}
function stripesTex(c1,c2){
  var cv=document.createElement("canvas"); cv.width=256; cv.height=64;
  var ctx=cv.getContext("2d"); for (var i=0;i<8;i++){ ctx.fillStyle=i%2?c1:c2; ctx.fillRect(i*32,0,32,64); }
  var t=new THREE.CanvasTexture(cv); t.wrapS=THREE.RepeatWrapping; t.colorSpace=THREE.SRGBColorSpace; return t;
}
function sign3D(p,txt,w,h,x,y,z,ry,bg,fg){
  var g=new THREE.Group(); g.position.set(x,y,z); g.rotation.y=ry||0; p.add(g);
  box(g,w,h,0.12,0,0,0,0x1e293b);
  var cv=document.createElement("canvas"); cv.width=640; cv.height=160;
  var ctx=cv.getContext("2d"); roundRect(ctx,8,8,624,144,32); ctx.fillStyle=bg||"#0e9594"; ctx.fill();
  ctx.lineWidth=10; ctx.strokeStyle="#ffffff"; ctx.stroke();
  var fs = Math.min(76, Math.floor(540 / Math.max(5, String(txt).length * 0.62)));
  ctx.fillStyle=fg||"#ffffff"; ctx.font="900 " + fs + "px Arial, sans-serif"; ctx.textAlign="center"; ctx.textBaseline="middle";
  ctx.fillText(String(txt),320,86,560);
  var tex=new THREE.CanvasTexture(cv); tex.colorSpace=THREE.SRGBColorSpace;
  var mat=new THREE.MeshStandardMaterial({ map:tex, emissive:0xffffff, emissiveMap:tex, emissiveIntensity:0.16, roughness:0.42 });
  signMats.push(mat);
  add(g, new THREE.Mesh(new THREE.PlaneGeometry(w-0.08,h-0.08), mat), 0,0,0.07,{cast:false});
  return g;
}
function phoneScreenTex(){
  var cv=document.createElement("canvas"); cv.width=640; cv.height=360;
  var ctx=cv.getContext("2d");
  var bg=ctx.createLinearGradient(0,0,640,360);
  bg.addColorStop(0,"#0f172a"); bg.addColorStop(1,"#1e3a5f");
  ctx.fillStyle=bg; ctx.fillRect(0,0,640,360);
  roundRect(ctx,105,92,380,176,28); ctx.strokeStyle="#e2e8f0"; ctx.lineWidth=14; ctx.stroke();
  roundRect(ctx,492,140,30,80,10); ctx.fillStyle="#e2e8f0"; ctx.fill();
  var cols=["#10b981","#22c55e","#38bdf8","#38bdf8"];
  for (var i=0;i<4;i++){ roundRect(ctx,124+i*70,112,58,136,12); ctx.fillStyle=cols[i]; ctx.fill(); }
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
var beatGroups=[], beatAnims=[], dynAnims=[];
var pedestalRingMat=null;

function parseHexColor(hx, fallback){
  if (typeof hx === "number") return hx;
  var s = String(hx || "").replace("#","").replace("0x","");
  if (/^[0-9a-fA-F]{6}$/.test(s)) return parseInt(s, 16);
  return fallback == null ? 0x38bdf8 : fallback;
}

function registerAnim(mesh, anim, phase){
  if (!anim || anim === "none") return;
  beatAnims.push({
    mesh: mesh, anim: anim,
    bx: mesh.position.x, by: mesh.position.y, bz: mesh.position.z,
    rx: mesh.rotation.x, ry: mesh.rotation.y, rz: mesh.rotation.z,
    sx: mesh.scale.x, sy: mesh.scale.y, sz: mesh.scale.z,
    phase: phase || 0
  });
}

function animateDynamicItems(list, t, p){
  for (var i=0; i<list.length; i++){
    var a = list[i], m = a.mesh;
    if (a.anim === "blink_top"){
      var c1 = (t + a.phase) % 1.9;
      var k1 = c1 > 1.55 ? Math.sin(((c1 - 1.55) / 0.35) * Math.PI) : 0;
      m.rotation.x = a.rx + k1 * 1.15;
    } else if (a.anim === "blink_bot"){
      var c2 = (t + a.phase) % 1.9;
      var k2 = c2 > 1.55 ? Math.sin(((c2 - 1.55) / 0.35) * Math.PI) : 0;
      m.rotation.x = a.rx - k2 * 0.92;
    } else if (a.anim === "pulse"){
      var sc = 1 + 0.14 * Math.sin(t * 5.2 + a.phase);
      m.scale.set(a.sx * sc, a.sy * sc, a.sz * sc);
    } else if (a.anim === "spin_y"){
      m.rotation.y = a.ry + t * 1.9 + a.phase;
    } else if (a.anim === "spin_z"){
      m.rotation.z = a.rz + t * 2.1 + a.phase;
    } else if (a.anim === "float"){
      m.position.y = a.by + Math.sin(t * 2.8 + a.phase) * 0.42;
    } else if (a.anim === "orbit"){
      var ang = t * 1.5 + a.phase, rad = Math.max(2.1, Math.hypot(a.bx, a.bz));
      m.position.x = Math.cos(ang) * rad;
      m.position.z = Math.sin(ang) * rad;
      m.position.y = a.by + Math.sin(t * 3.0 + a.phase) * 0.28;
    } else if (a.anim === "bounce"){
      m.position.y = a.by + Math.abs(Math.sin(t * 4.2 + a.phase)) * 0.72;
    } else if (a.anim === "wave"){
      m.rotation.z = a.rz + Math.sin(t * 4.0 + a.phase) * 0.26;
    } else if (a.anim === "sway"){
      m.rotation.y = a.ry + Math.sin(t * 2.2 + a.phase) * 0.38;
    } else if (a.anim === "flow"){
      var u = ((t * 0.55 + a.phase * 0.2) % 1);
      m.position.y = Math.max(0.8, a.by - u * 3.0);
    }
  }
}

function buildCustom3DObjects(objs, parent, animOut){
  for (var i=0; i<objs.length; i++){
    var o = objs[i];
    var col = parseHexColor(o.c, 0x38bdf8);
    var mat = new THREE.MeshStandardMaterial({
      color: col,
      emissive: o.e ? parseHexColor(o.e, col) : 0x000000,
      emissiveIntensity: o.ei || 0,
      roughness: o.ei > 0.2 ? 0.28 : 0.45,
      metalness: o.t === "cyl" || o.t === "torus" ? 0.25 : 0.06,
      transparent: (o.op != null && o.op < 0.99),
      opacity: o.op == null ? 1.0 : o.op
    });
    var mesh = null;
    var sx = o.s[0], sy = o.s[1], sz = o.s[2];
    if (o.t === "sign"){
      mesh = sign3D(parent, o.txt || "FAKTA", Math.max(2.0, sx * 2.2), Math.max(0.6, sy * 0.7), o.p[0], o.p[1], o.p[2], o.r[1], o.c, "#ffffff");
    } else if (o.t === "arrow"){
      var ag = new THREE.Group();
      cyl(ag, 0.22, 0.22, 1.4, 0, 0.7, 0, col, { mat: mat });
      cone(ag, 0.56, 1.0, 0, 1.85, 0, col, { mat: mat });
      ag.position.set(o.p[0], o.p[1], o.p[2]);
      ag.rotation.set(o.r[0], o.r[1], o.r[2]);
      ag.scale.setScalar((sx + sy + sz) / 3);
      parent.add(ag); mesh = ag;
    } else {
      var geo;
      if (o.t === "box") geo = new THREE.BoxGeometry(sx, sy, sz);
      else if (o.t === "cyl") geo = new THREE.CylinderGeometry(sx * 0.5, sx * 0.5, sy, 18);
      else if (o.t === "cone") geo = new THREE.ConeGeometry(sx * 0.6, sy, 16);
      else if (o.t === "torus" || o.t === "ring") geo = new THREE.TorusGeometry(sx * 0.7, Math.max(0.10, sy * 0.14), 10, 28);
      else geo = new THREE.SphereGeometry(1.0, 20, 14);
      mesh = new THREE.Mesh(geo, mat);
      mesh.position.set(o.p[0], o.p[1], o.p[2]);
      mesh.rotation.set(o.r[0], o.r[1], o.r[2]);
      if (o.t === "sphere" || o.t === "capsule") mesh.scale.set(sx * 0.55, sy * (o.t === "capsule" ? 0.85 : 0.55), sz * 0.55);
      mesh.castShadow = true; mesh.receiveShadow = true;
      parent.add(mesh);
    }
    if (mesh && o.anim && o.anim !== "none"){
      animOut.push({
        mesh: mesh, anim: o.anim,
        bx: mesh.position.x, by: mesh.position.y, bz: mesh.position.z,
        rx: mesh.rotation.x, ry: mesh.rotation.y, rz: mesh.rotation.z,
        sx: mesh.scale.x, sy: mesh.scale.y, sz: mesh.scale.z,
        phase: i * 0.55
      });
    }
  }
}

function build3DKit(kit, p, sc, animOut){
  var ac = parseHexColor((sc && sc.accent) || "#e4572e", 0xe4572e);
  function reg(m, anim, ph){
    if (m && anim) animOut.push({ mesh:m, anim:anim, bx:m.position.x, by:m.position.y, bz:m.position.z, rx:m.rotation.x, ry:m.rotation.y, rz:m.rotation.z, sx:m.scale.x, sy:m.scale.y, sz:m.scale.z, phase:ph||0 });
    return m;
  }
  if (kit === "eye_blink"){
    var eg = new THREE.Group(); eg.position.set(0, 3.3, 0); p.add(eg);
    // Bola mata besar berkilau
    var sclera = new THREE.Mesh(new THREE.SphereGeometry(2.55, 28, 20), new THREE.MeshStandardMaterial({color:0xffffff, roughness:0.18, metalness:0.04}));
    sclera.castShadow = true; eg.add(sclera);
    // Iris & Pupil menghadap depan (+Z, berada di permukaan luar sclera r=2.55!)
    var iris = new THREE.Mesh(new THREE.SphereGeometry(1.22, 22, 16), new THREE.MeshStandardMaterial({color:0x0ea5e9, emissive:0x0284c7, emissiveIntensity:0.35, roughness:0.16}));
    iris.position.set(0, 0, 2.38); iris.scale.set(1, 1, 0.34); eg.add(iris);
    var pupil = new THREE.Mesh(new THREE.SphereGeometry(0.60, 18, 14), M(0x0f172a, 0.12));
    pupil.position.set(0, 0, 2.66); pupil.scale.set(1, 1, 0.28); eg.add(pupil);
    var shine = new THREE.Mesh(new THREE.SphereGeometry(0.24, 12, 10), new THREE.MeshBasicMaterial({color:0xffffff}));
    shine.position.set(0.36, 0.36, 2.84); eg.add(shine);
    // Kelopak atas & bawah (terbuka lebar di atas/bawah iris, berkedip tiap 1.9s!)
    var lidTop = new THREE.Group(); eg.add(lidTop);
    var ltMesh = new THREE.Mesh(new THREE.SphereGeometry(2.74, 24, 14, 0, Math.PI*2, 0, Math.PI*0.42), M(0xfdba74, 0.55));
    ltMesh.rotation.x = -1.72; lidTop.add(ltMesh);
    reg(lidTop, "blink_top", 0.0);
    var lidBot = new THREE.Group(); eg.add(lidBot);
    var lbMesh = new THREE.Mesh(new THREE.SphereGeometry(2.72, 24, 14, 0, Math.PI*2, Math.PI*0.58, Math.PI*0.42), M(0xfdba74, 0.55));
    lbMesh.rotation.x = 1.56; lidBot.add(lbMesh);
    reg(lidBot, "blink_bot", 0.0);
    // Cincin fokus + sinyal saraf kecil mengorbit
    reg(torus(eg, 3.6, 0.12, 0, 0, 0, ac, {rx:Math.PI/2.4}), "spin_z", 0.2);
    for (var ei=0; ei<3; ei++){
      var spk = sph(p, 0.32, Math.cos(ei*2.1)*3.9, 3.6, Math.sin(ei*2.1)*3.9, 0xfacc15, {mat:new THREE.MeshStandardMaterial({color:0xfacc15,emissive:0xf59e0b,emissiveIntensity:0.85})});
      reg(spk, "orbit", ei*2.09);
    }
    cyl(p, 0.32, 0.52, 1.4, 0, 0.7, 0, 0x334155);
  } else if (kit === "tear_film"){
    // Tetesan air mata jernih & lapisan pelindung kornea
    var dropMat = new THREE.MeshStandardMaterial({color:0x38bdf8, emissive:0x0284c7, emissiveIntensity:0.35, roughness:0.12, transparent:true, opacity:0.9});
    var dg = new THREE.Group(); dg.position.set(0, 3.6, 0); p.add(dg);
    add(dg, new THREE.Mesh(new THREE.SphereGeometry(1.75, 24, 18), dropMat), 0, -0.5, 0);
    add(dg, new THREE.Mesh(new THREE.ConeGeometry(1.68, 2.7, 22), dropMat), 0, 1.0, 0);
    reg(dg, "float", 0);
    for (var ti=0; ti<6; ti++){
      var ang = ti * Math.PI / 3;
      var mini = sph(p, 0.42, Math.cos(ang)*3.2, 4.4 - (ti%3)*0.9, Math.sin(ang)*3.2, 0x7dd3fc, {mat:dropMat});
      reg(mini, "flow", ti * 0.9);
    }
    reg(torus(p, 3.4, 0.14, 0, 1.0, 0, 0x0ea5e9, {rx:Math.PI/2}), "pulse", 0.3);
  } else if (kit === "brain_signal"){
    // 2 belahan otak 3D + pulsa listrik neuron
    var brG = new THREE.Group(); brG.position.set(0, 3.4, 0); p.add(brG);
    sph(brG, 1.75, -1.05, 0, 0, 0xfda4af, {detail:2, sx:0.95, sy:1.05, sz:1.28, rough:0.6});
    sph(brG, 1.75, 1.05, 0, 0, 0xfb7185, {detail:2, sx:0.95, sy:1.05, sz:1.28, rough:0.6});
    cyl(brG, 0.48, 0.62, 1.8, 0, -1.9, -0.2, 0xfecdd3);
    reg(brG, "float", 0.1);
    var nMat = new THREE.MeshStandardMaterial({color:0xfde047, emissive:0xfacc15, emissiveIntensity:1.0});
    for (var ni=0; ni<6; ni++){
      var na = ni * 1.047;
      var node = sph(p, 0.30, Math.cos(na)*3.3, 3.6 + Math.sin(ni*1.7)*1.1, Math.sin(na)*3.3, 0xfde047, {mat:nMat});
      reg(node, "orbit", na);
    }
    reg(torus(p, 3.6, 0.10, 0, 3.5, 0, 0x38bdf8, {rx:Math.PI/2.6}), "spin_y", 0.2);
  } else if (kit === "camera_shutter"){
    var cg = new THREE.Group(); cg.position.set(0, 3.3, 0); p.add(cg);
    box(cg, 5.2, 3.8, 2.2, 0, 0, -0.4, 0x1e293b, {rough:0.35});
    box(cg, 1.6, 0.85, 1.3, -1.2, 2.2, -0.4, 0x334155);
    box(cg, 0.9, 0.5, 0.5, 1.7, 2.1, -0.4, ac);
    cyl(cg, 1.65, 1.8, 1.5, 0, 0, 1.05, 0x475569, {rx:Math.PI/2, seg:24});
    var lensMat = new THREE.MeshStandardMaterial({color:0x38bdf8, emissive:0x0284c7, emissiveIntensity:0.55, roughness:0.1});
    cyl(cg, 1.25, 1.25, 0.4, 0, 0, 1.72, 0x38bdf8, {mat:lensMat, rx:Math.PI/2, seg:24});
    var blades = new THREE.Group(); blades.position.set(0, 0, 1.98); cg.add(blades);
    for (var bi=0; bi<6; bi++){
      var bl = box(blades, 1.15, 0.28, 0.08, Math.cos(bi*1.047)*0.58, Math.sin(bi*1.047)*0.58, 0, 0x0f172a, {rz:bi*1.047+0.4});
    }
    reg(blades, "spin_z", 0.0);
    reg(torus(cg, 1.72, 0.14, 0, 0, 1.65, 0xfacc15), "pulse", 0.2);
    reg(cg, "sway", 0.1);
  } else if (kit === "clock_counter"){
    var kg = new THREE.Group(); kg.position.set(0, 3.5, 0); p.add(kg);
    cyl(kg, 2.6, 2.6, 0.9, 0, 0, 0, 0xffffff, {rx:Math.PI/2, seg:28});
    torus(kg, 2.65, 0.24, 0, 0, 0, ac, {seg:32});
    cyl(kg, 0.4, 0.4, 0.7, 0, 2.9, 0, 0xfacc15);
    var hHand = box(kg, 0.22, 1.5, 0.14, 0, 0.55, 0.56, 0x0f172a);
    var mHand = box(kg, 0.16, 2.0, 0.14, 0, 0.8, 0.62, ac);
    reg(hHand, "spin_z", 0.4); reg(mHand, "spin_z", 1.8);
    reg(kg, "pulse", 0);
    for (var ci=0; ci<12; ci++){
      var ca = ci * Math.PI / 6;
      box(kg, 0.14, 0.34, 0.12, Math.cos(ca)*2.1, Math.sin(ca)*2.1, 0.48, 0x1e293b, {rz:ca+Math.PI/2});
    }
  } else if (kit === "shield_protect"){
    var sg = new THREE.Group(); sg.position.set(0, 3.3, 0); p.add(sg);
    var sMat = new THREE.MeshStandardMaterial({color:0x10b981, emissive:0x059669, emissiveIntensity:0.42, roughness:0.25, metalness:0.35});
    add(sg, new THREE.Mesh(new THREE.CylinderGeometry(2.6, 0.35, 4.4, 6), sMat), 0, 0.1, 0, {sz:0.3});
    sg.children[0].scale.z = 0.28;
    box(sg, 0.55, 2.2, 0.45, 0, 0.2, 0.65, 0xffffff);
    box(sg, 2.0, 0.55, 0.45, 0, 0.2, 0.65, 0xffffff);
    reg(sg, "float", 0);
    for (var di=0; di<5; di++){
      var dx = (di-2)*1.5;
      var dust = sph(p, 0.32, dx, 2.2+(di%2)*1.8, 2.6, 0xf97316);
      reg(dust, "bounce", di*0.6);
    }
  } else if (kit === "heart_body"){
    var hg = new THREE.Group(); hg.position.set(0, 3.4, 0); p.add(hg);
    var hm = new THREE.MeshStandardMaterial({color:0xef4444, emissive:0xb91c1c, emissiveIntensity:0.35, roughness:0.25});
    sph(hg, 1.45, -1.0, 0.7, 0, 0xef4444, {mat:hm, detail:2});
    sph(hg, 1.45, 1.0, 0.7, 0, 0xef4444, {mat:hm, detail:2});
    cone(hg, 2.2, 2.8, 0, -0.75, 0, 0xef4444, {mat:hm, rx:Math.PI, seg:20});
    reg(hg, "pulse", 0);
    reg(torus(p, 3.5, 0.14, 0, 1.0, 0, 0xfb7185, {rx:Math.PI/2}), "spin_y", 0);
  } else if (kit === "rocket_space"){
    var rg = new THREE.Group(); rg.position.set(0, 3.3, 0); p.add(rg);
    cyl(rg, 1.05, 1.25, 4.0, 0, 0.3, 0, 0xf8fafc, {seg:20});
    cone(rg, 1.05, 1.9, 0, 3.25, 0, ac, {seg:20});
    cyl(rg, 0.45, 0.45, 0.3, 0, 1.1, 1.0, 0x38bdf8, {rx:Math.PI/2});
    [-1.2, 1.2].forEach(function(fx){ box(rg, 0.35, 1.4, 1.1, fx, -1.1, 0, ac, {rz:fx>0?-0.4:0.4}); });
    var flame = cone(rg, 0.85, 2.0, 0, -2.5, 0, 0xfacc15, {rx:Math.PI, mat:new THREE.MeshStandardMaterial({color:0xfacc15,emissive:0xf97316,emissiveIntensity:1.1})});
    reg(flame, "pulse", 0);
    reg(rg, "float", 0.2);
  } else if (kit === "earth_globe"){
    var gl = new THREE.Group(); gl.position.set(0, 3.4, 0); p.add(gl);
    sph(gl, 2.4, 0, 0, 0, 0x0ea5e9, {detail:2, rough:0.35});
    sph(gl, 0.9, -1.2, 0.9, 1.7, 0x22c55e, {sx:1.2, sy:0.7, sz:0.45});
    sph(gl, 1.0, 1.1, -0.5, 1.65, 0x16a34a, {sx:1.0, sy:0.9, sz:0.45});
    sph(gl, 0.85, 0.2, 1.2, -1.9, 0x4ade80, {sx:1.2, sy:0.7, sz:0.45});
    reg(gl, "spin_y", 0);
    reg(torus(p, 3.5, 0.10, 0, 3.4, 0, 0xfacc15, {rx:Math.PI/2.4}), "spin_z", 0.4);
  } else if (kit === "volcano_nature"){
    cone(p, 3.8, 4.4, 0, 2.4, 0, 0x57534e, {seg:9, flat:true});
    cyl(p, 1.15, 1.35, 0.5, 0, 4.45, 0, 0xf97316, {mat:new THREE.MeshStandardMaterial({color:0xf97316,emissive:0xea580c,emissiveIntensity:0.95})});
    for (var vi=0; vi<4; vi++){
      var smk = sph(p, 0.65+vi*0.18, Math.sin(vi)*0.9, 5.2+vi*0.8, Math.cos(vi)*0.7, 0xe2e8f0, {flat:true});
      reg(smk, "float", vi*0.6);
    }
  } else if (kit === "battery_tech"){
    var bg = new THREE.Group(); bg.position.set(0, 3.3, 0); p.add(bg);
    box(bg, 4.8, 2.5, 2.2, 0, 0, 0, 0x1e293b, {rough:0.3});
    box(bg, 0.45, 1.1, 1.1, 2.6, 0, 0, 0xe2e8f0);
    [0x10b981, 0x22c55e, 0x38bdf8, 0xf59e0b].forEach(function(col, ci){
      var cm = new THREE.MeshStandardMaterial({color:col, emissive:col, emissiveIntensity:0.65, roughness:0.25});
      var bar = box(bg, 0.9, 1.9, 1.8, -1.6 + ci*1.08, 0, 0.28, col, {mat:cm});
      reg(bar, "pulse", ci*0.5);
    });
    reg(bg, "float", 0);
  } else if (kit === "money_growth"){
    var cols = [0x2563eb, 0x0e9594, 0xf59e0b, 0x16a34a];
    [1.6, 2.8, 4.1, 5.4].forEach(function(h, bi){
      var bar = box(p, 1.15, h, 1.15, -2.5 + bi*1.65, h/2 + 0.3, 0, cols[bi]);
      reg(bar, "pulse", bi*0.4);
    });
    var coin = cyl(p, 0.95, 0.95, 0.28, 2.4, 6.2, 0.5, 0xfacc15, {rx:Math.PI/2, mat:new THREE.MeshStandardMaterial({color:0xfacc15,emissive:0xd97706,emissiveIntensity:0.35})});
    reg(coin, "spin_y", 0);
  } else if (kit === "house_diorama"){
    var hd = new THREE.Group(); hd.position.set(0, 0.4, 0); p.add(hd);
    box(hd, 5.0, 2.8, 4.0, 0, 1.4, 0, 0xfff3d6);
    gableRoof(hd, 5.8, 4.8, 2.0, 0, 2.8, 0, 0xc8553d);
    box(hd, 1.1, 1.7, 0.15, 0, 0.85, 2.04, 0x0e9594);
    box(hd, 1.1, 1.0, 0.12, -1.5, 1.6, 2.04, 0,{mat:glassMat});
    box(hd, 1.1, 1.0, 0.12, 1.5, 1.6, 2.04, 0,{mat:glassMat});
    reg(hd, "sway", 0);
  } else if (kit === "vehicle_city"){
    var bus = car(p, 0x1d4ed8, 6.8, true); bus.position.set(0, 0.4, 0);
    reg(bus, "bounce", 0.1);
    box(p, 8.2, 0.2, 3.0, 0, 0.25, 0, 0x334155);
  } else if (kit === "gear_system"){
    var g1 = new THREE.Group(); g1.position.set(-1.3, 3.4, 0); p.add(g1);
    torus(g1, 1.45, 0.36, 0, 0, 0, ac, {seg:16});
    for (var gi=0; gi<8; gi++){ var ga=gi*Math.PI/4; box(g1, 0.48, 0.65, 0.55, Math.cos(ga)*1.85, Math.sin(ga)*1.85, 0, ac, {rz:ga+Math.PI/2}); }
    reg(g1, "spin_z", 0);
    var g2 = new THREE.Group(); g2.position.set(1.85, 2.55, 0); p.add(g2);
    torus(g2, 1.05, 0.28, 0, 0, 0, 0x2563eb, {seg:16});
    for (var gj=0; gj<6; gj++){ var gb=gj*Math.PI/3; box(g2, 0.4, 0.52, 0.48, Math.cos(gb)*1.38, Math.sin(gb)*1.38, 0, 0x2563eb, {rz:gb+Math.PI/2}); }
    reg(g2, "spin_z", 1.2);
  } else if (kit === "compare_vs"){
    box(p, 2.8, 3.8, 1.4, -2.0, 2.6, 0, 0xef4444);
    box(p, 2.8, 3.8, 1.4, 2.0, 2.6, 0, 0x10b981);
    sign3D(p, "SALAH", 2.3, 0.72, -2.0, 5.1, 0.2, 0, "#dc2626", "#ffffff");
    sign3D(p, "BENAR", 2.3, 0.72, 2.0, 5.1, 0.2, 0, "#059669", "#ffffff");
    var vs = sph(p, 0.78, 0, 2.7, 0.9, 0xfacc15, {mat:new THREE.MeshStandardMaterial({color:0xfacc15,emissive:0xf59e0b,emissiveIntensity:0.45})});
    reg(vs, "pulse", 0);
  } else if (kit === "lightbulb_idea"){
    var lg = new THREE.Group(); lg.position.set(0, 3.6, 0); p.add(lg);
    var bm = new THREE.MeshStandardMaterial({color:0xfef08a, emissive:0xfacc15, emissiveIntensity:0.95, roughness:0.18});
    sph(lg, 1.9, 0, 0.6, 0, 0xfef08a, {mat:bm, detail:2});
    cyl(lg, 0.85, 0.72, 1.35, 0, -1.6, 0, 0x64748b);
    reg(torus(lg, 2.8, 0.12, 0, 0.6, 0, ac, {rx:Math.PI/2.3}), "spin_z", 0.3);
    reg(lg, "float", 0);
  } else {
    // trophy_climax
    var tg = new THREE.Group(); tg.position.set(0, 3.2, 0); p.add(tg);
    var gm = new THREE.MeshStandardMaterial({color:0xfacc15, emissive:0xd97706, emissiveIntensity:0.42, roughness:0.2, metalness:0.65});
    cyl(tg, 2.0, 1.1, 2.6, 0, 1.0, 0, 0xfacc15, {mat:gm, seg:20});
    cyl(tg, 0.45, 0.55, 1.3, 0, -0.8, 0, 0xf59e0b, {mat:gm});
    box(tg, 2.8, 0.85, 2.2, 0, -1.7, 0, 0x1e293b);
    torus(tg, 0.75, 0.18, -1.9, 1.1, 0, 0xfacc15, {mat:gm});
    torus(tg, 0.75, 0.18, 1.9, 1.1, 0, 0xfacc15, {mat:gm});
    reg(tg, "spin_y", 0);
    for (var si=0; si<5; si++){
      var st = sph(p, 0.32, Math.cos(si*1.25)*3.4, 4.4, Math.sin(si*1.25)*3.4, 0xfde047, {mat:gm});
      reg(st, "orbit", si*1.25);
    }
  }
}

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

var world = new THREE.Group(); scene.add(world);
var hero = new THREE.Group(); scene.add(hero);
var sunBall, moonBall, starMat, birdMat;
var pathCurve = new THREE.CatmullRomCurve3([new THREE.Vector3(-3.2,0.8,8.5),new THREE.Vector3(-0.6,0.8,6.2),new THREE.Vector3(1.2,0.8,2.2),new THREE.Vector3(2.4,0.8,-2.5)]);

if (IS_DYNAMIC_3D){
  // Panggung Studio Ringan & Cepat (cerah & kontras gaya Blender isometric!)
  cyl(world, 6.9, 7.6, 1.0, 0, -0.5, 0, 0x94a3b8, {seg:28, rough:0.55});
  cyl(world, 7.05, 7.05, 0.28, 0, -0.06, 0, 0xf8fafc, {seg:28, rough:0.42});
  pedestalRingMat = new THREE.MeshStandardMaterial({color:0x38bdf8, emissive:0x0284c7, emissiveIntensity:0.55, roughness:0.25});
  torus(world, 6.95, 0.16, 0, 0.08, 0, 0x38bdf8, {rx:Math.PI/2, seg:36, mat:pedestalRingMat, cast:false});
  // Aksen geometris ringan di tepi panggung
  [[-5.8,-4.8,0xfacc15],[5.8,-4.8,0xec4899],[-6.0,4.8,0x38bdf8],[6.0,4.8,0x22c55e]].forEach(function(a,ai){
    var m = sph(world, 0.42, a[0], 1.3 + (ai%2)*0.9, a[1], a[2], {detail:1});
    dynAnims.push({mesh:m, anim:"float", bx:a[0], by:m.position.y, bz:a[1], rx:0, ry:0, rz:0, sx:1, sy:1, sz:1, phase:ai*1.4});
  });

  if (typeof DATA !== "undefined" && Array.isArray(DATA.scenes) && DATA.scenes.length){
    for (var si=0; si<DATA.scenes.length; si++){
      var scItem = DATA.scenes[si];
      var bg = new THREE.Group();
      bg.visible = (si === 0);
      hero.add(bg);
      var animList = [];
      // Selalu utamakan kit 3D pahatan studio yang detail; gunakan objek kustom hanya bila mode custom
      if (scItem.subject_3d === "custom" && Array.isArray(scItem.objects_3d) && scItem.objects_3d.length >= 3){
        buildCustom3DObjects(scItem.objects_3d, bg, animList);
      } else {
        build3DKit(scItem.subject_3d || "eye_blink", bg, scItem, animList);
      }
      if (scItem.stat){
        sign3D(bg, scItem.stat, 3.3, 0.78, 0, 0.95, 4.35, 0, scItem.accent || "#e4572e", "#ffffff");
      }
      beatGroups.push(bg);
      beatAnims.push(animList);
    }
  } else {
    build3DKit((typeof DATA !== "undefined" && DATA.kit) || "eye_blink", hero, {}, dynAnims);
  }
} else {
  // Dunia domain klasik (architecture Tanah L, city_traffic TransJakarta, science_lab Battery, nature_world)
  sunBall = sph(scene,2.2,-28,25,-42,0,{detail:2,cast:false,recv:false,mat:new THREE.MeshBasicMaterial({color:0xffdf7e,transparent:true,fog:false})});
  moonBall = sph(scene,1.5,26,24,-42,0,{detail:2,cast:false,recv:false,mat:new THREE.MeshBasicMaterial({color:0xf4f1de,transparent:true,opacity:0,fog:false})});
  var starPos=[]; for (var st_i=0;st_i<260;st_i++){ var sa=rnd()*6.28, se=0.25+rnd()*1.15; starPos.push(Math.cos(sa)*Math.cos(se)*90,Math.sin(se)*90,Math.sin(sa)*Math.cos(se)*90-16); }
  var starGeo=new THREE.BufferGeometry(); starGeo.setAttribute("position",new THREE.Float32BufferAttribute(starPos,3));
  starMat=new THREE.PointsMaterial({color:0xffffff,size:0.55,transparent:true,opacity:0,fog:false,depthWrite:false});
  scene.add(new THREE.Points(starGeo,starMat));
  var cloudMat=new THREE.MeshStandardMaterial({color:0xffffff,roughness:1,transparent:true,opacity:0.95,flatShading:true});
  for (var ci=0;ci<6;ci++){
    var cg=new THREE.Group();
    sph(cg,1.2,0,0,0,0,{mat:cloudMat,flat:true,sy:0.52,cast:false});
    sph(cg,0.9,-1.05,-0.1,0.12,0,{mat:cloudMat,flat:true,sy:0.48,cast:false});
    sph(cg,0.95,1.05,-0.1,-0.1,0,{mat:cloudMat,flat:true,sy:0.5,cast:false});
    cg.scale.setScalar(1.4+rnd()*1.4); cg.position.set(-28+rnd()*56,15.5+rnd()*5,-26+rnd()*26);
    scene.add(cg); clouds.push({g:cg,speed:0.35+rnd()*0.4,x0:cg.position.x});
  }
  birdMat=new THREE.MeshBasicMaterial({color:0x475569,transparent:true,opacity:0.72});
  for (var b_i=0;b_i<5;b_i++){
    var bg2=new THREE.Group(); scene.add(bg2);
    var wl=box(bg2,0.55,0.03,0.14,-0.27,0,0,0,{mat:birdMat,cast:false});
    var wr=box(bg2,0.55,0.03,0.14,0.27,0,0,0,{mat:birdMat,cast:false});
    birds.push({g:bg2,wl:wl,wr:wr,phase:b_i*1.1,r:11+b_i*1.1,h:12.5+(b_i%3)*1.2});
  }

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
    vehicles.push({g:car(world,0x1d4ed8,7.4,true),lane:8.9,dir:1,speed:4.2,offset:-6});
    vehicles.push({g:car(world,0x1d4ed8,7.4,true),lane:8.9,dir:1,speed:4.2,offset:18});
    vehicles.push({g:car(world,0xe4572e,3.4,false),lane:11.6,dir:-1,speed:3.4,offset:8});
    vehicles.push({g:car(world,0xffc53d,3.4,false),lane:11.6,dir:-1,speed:3.4,offset:-14});
  } else if (WORLD === "science_lab" && SUBTHEME === "battery"){
    var desk=new THREE.Group(); hero.add(desk);
    box(desk,18.0,0.65,12.6,-0.2,0.32,-0.5,0xf1f5f9,{rough:0.55});
    box(desk,18.4,0.28,13.0,-0.2,0.02,-0.5,0x334155,{rough:0.45});
    box(desk,14.8,0.08,9.6,0.2,0.68,-0.2,0xe0f2fe,{rough:0.85,cast:false});
    var phone=new THREE.Group(); phone.position.set(1.2,0.72,-0.2); hero.add(phone);
    box(phone,10.6,0.22,6.0,0,0.11,0,0x1e293b,{rough:0.35});
    box(phone,10.6,0.78,0.28,0,0.50,-2.86,0x334155,{rough:0.32});
    box(phone,10.6,0.78,0.28,0,0.50,2.86,0x334155,{rough:0.32});
    box(phone,0.28,0.78,5.44,-5.16,0.50,0,0x334155,{rough:0.32});
    box(phone,0.28,0.78,5.44,5.16,0.50,0,0x334155,{rough:0.32});
    box(phone,0.22,0.26,0.86,-5.32,0.44,0.3,0x0f172a);
    box(phone,1.65,0.26,1.65,4.1,0.35,-1.85,0x0f172a);
    cyl(phone,0.34,0.34,0.22,3.75,0.52,-2.2,0x38bdf8,{seg:18});
    cyl(phone,0.34,0.34,0.22,4.45,0.52,-1.5,0x38bdf8,{seg:18});
    box(phone,5.8,0.22,4.6,-1.65,0.33,0,0x0f172a,{rough:0.5});
    [-3.55,-2.28,-1.02,0.25].forEach(function(cx,cIdx){
      var bCol=batteryCellColors[cIdx];
      var bm=new THREE.MeshStandardMaterial({color:bCol,emissive:bCol,emissiveIntensity:0.55,roughness:0.25,metalness:0.15});
      batteryMats.push(bm);
      box(phone,1.08,0.48,3.9,cx,0.62,0,0,{mat:bm});
      box(phone,0.42,0.16,0.28,cx,0.58,-2.08,0xe2e8f0);
    });
    box(phone,5.3,0.08,0.24,-1.65,0.89,-1.35,0xe2e8f0);
    box(phone,5.3,0.08,0.24,-1.65,0.89,1.35,0xe2e8f0);
    var coilMat=new THREE.MeshStandardMaterial({color:0xd97706,emissive:0xb45309,emissiveIntensity:0.28,roughness:0.28,metalness:0.65});
    add(phone,new THREE.Mesh(new THREE.TorusGeometry(1.18,0.16,12,32),coilMat),2.8,0.56,0.2,{rx:Math.PI/2});
    add(phone,new THREE.Mesh(new THREE.TorusGeometry(0.78,0.12,10,28),coilMat),2.8,0.56,0.2,{rx:Math.PI/2});
    box(phone,2.6,0.18,1.5,2.8,0.34,1.85,0x0f766e,{rough:0.4});
    box(phone,1.0,0.24,0.85,2.8,0.49,1.85,0x0f172a);
    [-0.3,0,0.3].forEach(function(px){ box(phone,0.12,0.08,1.08,2.8+px,0.44,1.85,0xfacc15); });
    var coverG=new THREE.Group(); coverG.position.set(0,0.92,0); phone.add(coverG);
    box(coverG,10.55,0.16,5.95,0,0.08,0,0x0f172a,{rough:0.22});
    var scrTex=phoneScreenTex();
    var scrMat=new THREE.MeshStandardMaterial({map:scrTex,emissive:0xffffff,emissiveMap:scrTex,emissiveIntensity:0.28,roughness:0.15,transparent:true,opacity:0.93});
    signMats.push(scrMat);
    add(coverG,new THREE.Mesh(new THREE.PlaneGeometry(9.6,5.1),scrMat),0,0.17,0,{rx:-Math.PI/2,cast:false});
    liftRoofs.push({g:coverG, baseY:0.92});
    heroParts.push({g:phone, delay:0.12});
    var charger=new THREE.Group(); charger.position.set(-7.1,0.68,2.3); hero.add(charger);
    box(charger,2.0,1.65,1.5,0,0.82,0,0xf8fafc,{rough:0.3});
    cyl(charger,0.2,0.2,0.35,1.12,0.62,0,0x0e9594,{rz:Math.PI/2});
    sign3D(charger,"20W",1.5,0.52,0,1.02,0.82,0.18,"#0e9594","#ffffff");
    heroParts.push({g:charger, delay:0.25});
    pathCurve=new THREE.CatmullRomCurve3([new THREE.Vector3(-6.0,1.25,2.3),new THREE.Vector3(-5.1,1.02,0.6),new THREE.Vector3(-4.1,1.20,0.1),new THREE.Vector3(0.4,1.34,-0.2)]);
    add(hero,new THREE.Mesh(new THREE.TubeGeometry(pathCurve,28,0.12,10,false),new THREE.MeshStandardMaterial({color:0x0f172a,roughness:0.45})),0,0,0,{cast:true});
    sign3D(hero,"BATAS 80% AWET",3.8,0.72,-1.1,2.65,-4.3,0,"#10b981","#ffffff");
    sign3D(hero,"STOP 100%",3.0,0.66,3.4,2.35,-4.3,0,"#e4572e","#ffffff");
    pottedPlant(hero,-6.8,0.68,-3.9,1.25);
    pottedPlant(hero,7.2,0.68,-3.6,1.15);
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
    liftRoofs.push({g:lid, baseY:4.25});
    [-4.2,4.2].forEach(function(px){
      var pod=new THREE.Group(); pod.position.set(px,0.6,0); hero.add(pod);
      cyl(pod,1.2,1.3,2.4,0,1.2,0,0x2a9d8f); sph(pod,0.9,0,2.6,0,0xffd93b,{detail:2});
      heroParts.push({g:pod,delay:0.3});
    });
    vehicles.push({g:car(world,0x2563eb,3.5,false),lane:10.6,dir:1,speed:3.1,offset:-5});
  } else if (WORLD === "nature_world"){
    cyl(hero,7.5,9.0,1.6,0,0.6,-1,0x6cab52,{seg:10});
    cone(hero,3.4,4.8,-2.2,3.6,-2.5,0x4d7c0f,{seg:9,flat:true});
    cone(hero,1.3,1.6,-2.2,5.6,-2.5,0xe2e8f0,{seg:9,flat:true});
    [[-4.2,1.2],[3.5,1.5],[4.2,-2.2],[-1.5,3.2],[1.2,-3.8]].forEach(function(q){ var t=tree(hero,q[0],q[1],0.9+rnd()*0.4); t.position.y=1.4; });
    var hut=new THREE.Group(); hut.position.set(2.2,1.4,0.6); hero.add(hut);
    box(hut,2.6,1.6,2.2,0,0.8,0,0xffe5d9); gableRoof(hut,3.1,2.7,1.1,0,1.6,0,0xc8553d);
    heroParts.push({g:hut,delay:0.2});
    var boat=car(world,0xd97706,3.2,false); boat.position.y=0.05; vehicles.push({g:boat,lane:9.8,dir:1,speed:2.2,offset:0});
  } else {
    // ARCHITECTURE (Tanah Bentuk L — hanya bila topik memang arsitektur/rumah/kos/tanah!)
    var lot=new THREE.Shape(); [[-5,7.2],[5,7.2],[5,-7.6],[0.5,-7.6],[0.5,3.2],[-5,3.2]].forEach(function(pt,i){ if(i===0)lot.moveTo(pt[0],-pt[1]); else lot.lineTo(pt[0],-pt[1]); });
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
    box(kf,1.15,2.0,0.18,-1.22,1.0,1.46,0xffd166);
    box(kf,1.15,2.0,0.18,1.22,1.0,1.46,0xffd166);
    box(kf,1.3,1.2,0.18,0,1.4,1.46,0xffd166);
    box(kf,0.95,1.25,0.08,-0.92,0.78,1.58,0,{mat:glassMat,cast:false});
    box(kf,0.95,1.25,0.08,0.92,0.78,1.58,0,{mat:glassMat,cast:false});
    var kfRoof=new THREE.Group(); kfRoof.position.y=2.0; kf.add(kfRoof);
    gableRoof(kfRoof,4.3,3.6,1.15,0,0,0,0xc8553d);
    liftRoofs.push({g:kfRoof,baseY:2.0});
    heroParts.push({g:kf,delay:0.3});
    var rm=new THREE.Group(); rm.position.set(2.75,0.27,-4.6); hero.add(rm);
    box(rm,4.0,2.2,3.6,0,1.1,0,0xffe5d9);
    sign3D(rm,"RUMAH PRIVAT",2.8,0.52,0,2.0,1.9,0,"#c8553d");
    var rmRoof=new THREE.Group(); rmRoof.position.y=2.25; rm.add(rmRoof);
    gableRoof(rmRoof,4.4,4.0,1.2,0,0,0,0x2a9d8f);
    liftRoofs.push({g:rmRoof,baseY:2.25});
    heroParts.push({g:rm,delay:0.5});
    box(world,2.6,0.12,4.4,2.4,0.28,0.3,0x6cab52);
    tree(world,2.4,-0.2,1.1);
    [[-2.5,-4.4,4.4,4.0,0xfff3b0,0xc8553d],[-11,-2,4.5,4.2,0xdbeafe,0x546e7a],[11,-1.5,4.5,4.2,0xfce7f3,0x8d6e63]].forEach(function(n){
      var ng=new THREE.Group(); ng.position.set(n[0],0,n[1]); world.add(ng);
      box(ng,n[2],2.35,n[3],0,1.17,0,n[4]); gableRoof(ng,n[2]+0.5,n[3]+0.5,1.1,0,2.35,0,n[5]);
    });
    vehicles.push({g:car(world,0xd64545,3.5,false),lane:9.8,dir:1,speed:2.8,offset:0});
    vehicles.push({g:car(world,0x4361ee,3.4,false),lane:11.6,dir:-1,speed:3.1,offset:11});
  }
}

var arrowG=new THREE.Group(); scene.add(arrowG);
var aMat=new THREE.MeshStandardMaterial({color:0xff8c42,emissive:0xe4572e,emissiveIntensity:0.65});
cyl(arrowG,0.18,0.18,0.9,0,0.85,0,0,{mat:aMat});
cone(arrowG,0.48,0.85,0,0.05,0,0,{mat:aMat,rx:Math.PI});
var ringMat=new THREE.MeshStandardMaterial({color:0xffd93b,emissive:0xffb703,emissiveIntensity:0.85,transparent:true,opacity:0.88});
var ringMesh=add(scene,new THREE.Mesh(new THREE.TorusGeometry(1,0.06,10,42),ringMat),0,0.38,0,{rx:Math.PI/2,cast:false});
var pMat=new THREE.MeshStandardMaterial({color:0x38bdf8,emissive:0x0ea5e9,emissiveIntensity:0.95,transparent:true,opacity:0.96});
for (var pi=0;pi<12;pi++){ pathDots.push(sph(scene,0.16,0,-10,0,0,{mat:pMat,cast:false})); }

var daySky=new THREE.Color(0xaee2ff), duskSky=new THREE.Color(0xff9e64), nightSky=new THREE.Color(0x16264d);
var sunDay=new THREE.Color(0xfff2d8), sunNight=new THREE.Color(0x8fb4e8);
var _cc=new THREE.Color(), _target=new THREE.Vector3(), _warnCol=new THREE.Color(0xf97316);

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
  if (IS_DYNAMIC_3D) return;
  if (n<0.5) _cc.copy(daySky).lerp(duskSky,n*2); else _cc.copy(duskSky).lerp(nightSky,(n-0.5)*2);
  skyColor.copy(_cc); scene.fog.color.copy(_cc);
  hemi.intensity=lerp(0.88,0.34,n); sun.intensity=lerp(2.35,0.42,n);
  sun.color.copy(sunDay).lerp(sunNight,n);
  glassMat.emissiveIntensity=lerp(0.06,1.8,n);
  bulbMat.emissiveIntensity=lerp(0.3,2.8,n);
  signMats.forEach(function(m){ m.emissiveIntensity=lerp(0.10,0.85,n); });
  warmLight.intensity=28*n; streetLight.intensity=22*n;
  if (starMat) starMat.opacity=0.95*n;
  if (moonBall) moonBall.material.opacity=n;
  if (sunBall) sunBall.material.opacity=1-n;
  if (birdMat) birdMat.opacity=0.72*(1-n);
}
"""


_DIORAMA_TAIL_JS = r"""
var _skyFrom = new THREE.Color(0xb8e6fe), _skyTo = new THREE.Color(0xb8e6fe);

function applyCamera(t){
  var sc=DATA.scenes, idx=sceneIndexAt(t), cur=sc[idx];
  var p = clamp01((t - cur.start) / Math.max(0.5, cur.dur));
  var e = easeInOutQuad(p);

  if (IS_DYNAMIC_3D){
    var az=0, el=22, dist=20, ty=3.0, baseFov=42;
    if (cur.camera === "zoom_in_dramatic"){ az=lerp(-20,16,e); el=lerp(32,16,e); dist=lerp(28,12.8,e); }
    else if (cur.camera === "zoom_out_reveal"){ az=lerp(22,-18,e); el=lerp(16,32,e); dist=lerp(12.8,29,e); }
    else if (cur.camera === "dive_closeup"){ az=lerp(14,-10,e); el=lerp(28,14,e); dist=lerp(26,11.8,e); baseFov=39; }
    else if (cur.camera === "orbit_left_zoom"){ az=lerp(34,-26,e); el=lerp(26,18,e); dist=lerp(25,14.2,e); }
    else if (cur.camera === "orbit_right_zoom"){ az=lerp(-34,26,e); el=lerp(18,28,e); dist=lerp(14.2,26,e); }
    else if (cur.camera === "top_to_front"){ az=lerp(10,-12,e); el=lerp(48,16,e); dist=lerp(28,13.8,e); }
    else { az=lerp(-18,20,e); el=lerp(26,18,e); dist=27 - 12.8 * Math.sin(p * Math.PI); }

    var kick = 1 - smooth(0, 0.25, t - cur.start);
    camera.fov = baseFov + 6.0 * kick;
    camera.updateProjectionMatrix();
    _target.set(0, ty, 0);
    var azr=az*Math.PI/180, elr=el*Math.PI/180;
    camera.position.set(
      _target.x + dist*Math.sin(azr)*Math.cos(elr),
      _target.y + dist*Math.sin(elr),
      _target.z + dist*Math.cos(azr)*Math.cos(elr)
    );
    camera.lookAt(_target);
    return;
  }

  var A=cur.cam, B=sc[Math.min(sc.length-1,idx+1)].cam;
  var f=smooth(cur.start, cur.start+cur.dur, t);
  var az2=lerp(A[0],B[0],f)+Math.sin(t*0.45)*6.0;
  var el2=lerp(A[1],B[1],f)+Math.sin(t*0.3)*2.2;
  var dist2=lerp(A[2],B[2],f) - Math.sin(f*Math.PI)*9.5; // zoom in/out 2x dramatis
  dist2 = Math.max(13, dist2);
  _target.set(lerp(A[3],B[3],f),lerp(A[4],B[4],f),lerp(A[5],B[5],f));
  var azr2=az2*Math.PI/180, elr2=el2*Math.PI/180;
  camera.position.set(_target.x+dist2*Math.sin(azr2)*Math.cos(elr2), _target.y+dist2*Math.sin(elr2), _target.z+dist2*Math.cos(azr2)*Math.cos(elr2));
  camera.lookAt(_target);
}

function applyTime(t){
  t=Math.max(0,Math.min(DURATION,t));
  var idx=sceneIndexAt(t), sc=DATA.scenes[idx];
  var p=clamp01((t-sc.start)/Math.max(0.5,sc.dur));

  if (IS_DYNAMIC_3D && beatGroups.length){
    var trP = clamp01((t - sc.start) / 0.34);
    for (var bi=0; bi<beatGroups.length; bi++){
      var g = beatGroups[bi];
      if (bi === idx){
        g.visible = true;
        var sIn = Math.max(0.05, easeOutBack(trP));
        g.scale.setScalar(sIn);
        g.rotation.y = (1 - easeOutCubic(trP)) * (bi % 2 === 0 ? -0.9 : 0.9);
        g.position.x = (1 - easeOutCubic(trP)) * (bi % 2 === 0 ? 3.5 : -3.5);
        animateDynamicItems(beatAnims[bi], t, p);
      } else if (bi === idx - 1 && trP < 1.0){
        g.visible = true;
        g.scale.setScalar(Math.max(0.01, 1 - trP));
        g.position.x = -trP * (bi % 2 === 0 ? 5.5 : -5.5);
      } else {
        g.visible = false;
      }
    }
    animateDynamicItems(dynAnims, t, p);
    var prevSky = idx > 0 ? (DATA.scenes[idx-1].sky || "#b8e6fe") : (sc.sky || "#b8e6fe");
    _skyFrom.set(prevSky); _skyTo.set(sc.sky || "#b8e6fe");
    _cc.copy(_skyFrom).lerp(_skyTo, smooth(0, 0.45, t - sc.start));
    skyColor.copy(_cc); scene.fog.color.copy(_cc);
    if (pedestalRingMat){
      pedestalRingMat.color.set(sc.accent || "#38bdf8");
      pedestalRingMat.emissive.set(sc.accent || "#38bdf8");
    }
    arrowG.visible = false; ringMesh.visible = false;
    pathDots.forEach(function(d){ d.visible = false; });
  } else {
    heroParts.forEach(function(hp){
      var s=easeOutBack(clamp01((t-hp.delay)/0.65));
      hp.g.scale.setScalar(Math.max(0.02,s));
    });
    var liftAmt = (sc.action==="cutaway_roof" || (t>DURATION*0.45 && t<DURATION*0.72)) ? smooth(DURATION*0.42,DURATION*0.48,t)*(1-smooth(DURATION*0.68,DURATION*0.74,t)) : 0;
    liftRoofs.forEach(function(lr){ lr.g.position.y=lr.baseY + liftAmt*2.05; lr.g.rotation.x=-0.18*liftAmt; });
    if (typeof setBatteryWarning === "function") setBatteryWarning(liftAmt * 0.85);
    var fc=sc.focus;
    arrowG.visible=!!fc; ringMesh.visible=false;
    if (fc){
      arrowG.position.set(fc[0],fc[1]+Math.sin(t*2.8)*0.28,fc[2]);
    }
    var showPath = (sc.action==="path_flow" || sc.action==="highlight_front" || (t>DURATION*0.25 && t<DURATION*0.58));
    pathDots.forEach(function(d,i){
      d.visible=showPath;
      if (showPath){
        var u=((t*0.16)+i/pathDots.length)%1;
        d.position.copy(pathCurve.getPointAt(u));
        d.scale.setScalar(1+0.28*Math.sin(t*7+i));
      }
    });
    vehicles.forEach(function(v){
      var x=((v.offset+v.dir*v.speed*t+28)%56+56)%56-28;
      v.g.position.set(x,0.03,v.lane);
      v.g.rotation.y=v.dir>0?0:Math.PI;
    });
    swayTrees.forEach(function(tr){ tr.g.rotation.z=Math.sin(t*1.6+tr.phase)*tr.amp; });
    clouds.forEach(function(c){ c.g.position.x=((c.x0+t*c.speed+34)%68+68)%68-34; });
    birds.forEach(function(b){
      var a=t*0.12+b.phase;
      b.g.position.set(Math.cos(a)*b.r,b.h+Math.sin(t+b.phase)*0.5,-7+Math.sin(a)*b.r*0.7);
      b.g.rotation.y=-a;
      var fl=Math.sin(t*9+b.phase)*0.55; b.wl.rotation.z=fl; b.wr.rotation.z=-fl;
    });
    applyNight(smooth(DURATION*0.74, DURATION*0.86, t));
  }
  applyCamera(t);
  updateOverlayUI(t);
  renderer.render(scene, camera);
}

var curT=0, playing=false;
function resize(){
  var w=stage.clientWidth, h=stage.clientHeight;
  renderer.setSize(w,h,false); camera.aspect=w/h; camera.updateProjectionMatrix();
  applyTime(curT);
}
window.addEventListener("resize",resize);
window.seek=function(t){ playing=false; curT=Math.max(0,Math.min(DURATION,t)); applyTime(curT); return curT; };
window.play=function(){ playing=true; };
window.pause=function(){ playing=false; };
document.getElementById("playBtn").addEventListener("click",function(){ playing=!playing; });
document.getElementById("seek").addEventListener("input",function(e){ window.seek(parseFloat(e.target.value)||0); });
if (IS_RECORD) document.body.classList.add("record");
resize(); applyTime(0);
window.__animReady=true; window.__dioramaReady=true;
var last=performance.now();
function loop(now){ requestAnimationFrame(loop); var dt=Math.min(0.1,(now-last)/1000); last=now; if(playing){ curT+=dt; if(curT>=DURATION){curT=DURATION;playing=false;} applyTime(curT); } }
if (!IS_RECORD) requestAnimationFrame(loop);
"""


def _build_stage_html(title: str, first_label: str, num_scenes: int, duration: float, css: str, body_extra: str, scripts_html: str) -> str:
    return (
        f'<!doctype html>\n<html lang="id">\n<head>\n<meta charset="utf-8" />\n'
        f'<meta name="viewport" content="width=device-width, initial-scale=1" />\n'
        f'<title>{_html.escape(title)}</title>\n<style>{css}</style>\n</head>\n<body>\n'
        f'<main class="stage" id="stage">\n{body_extra}'
        f'  <div class="vignette"></div>\n'
        f'  <div class="label-wrap"><div class="label" id="label">{_html.escape(first_label)}</div></div>\n'
        f'  <div class="cue-pop" id="cuePop"></div>\n'
        f'  <div class="scene-chip" id="sceneChip">1/{num_scenes}</div>\n'
        f'  <div class="subtitle-wrap"><span class="subtitle" id="subtitle"></span></div>\n'
        f'  <div class="controls">\n'
        f'    <button class="play-btn" id="playBtn">Play</button>\n'
        f'    <input class="seek" id="seek" type="range" min="0" max="{duration}" step="0.01" value="0" />\n'
        f'    <div class="time" id="time">0:00</div>\n'
        f'  </div>\n</main>\n{scripts_html}\n</body>\n</html>'
    )


def _build_html_diorama(plan: dict) -> str:
    three_code = THREE_JS_PATH.read_text(encoding="utf-8") if THREE_JS_PATH.exists() else ""
    data_json = json.dumps(plan, ensure_ascii=False).replace("</", "<\\/")
    css = _shared_shell_css("background: #b8e6fe;")
    script_body = (
        '"use strict";\n'
        f"var DATA = {data_json};\n"
        "var DURATION = DATA.duration;\n"
        'var WORLD = DATA.world || "dynamic_3d";\n'
        'var SUBTHEME = DATA.subtheme || "";\n'
        "window.__animReady = false;\nwindow.__dioramaReady = false;\n"
        + _shared_subtitle_js()
        + build_diorama_world_js()
        + _DIORAMA_TAIL_JS
    )
    scripts = f"<script>{three_code}</script>\n<script>{script_body}</script>"
    return _build_stage_html(
        str(plan["title"]),
        str(plan["scenes"][0]["label"]),
        len(plan["scenes"]),
        float(plan["duration"]),
        css,
        "",
        scripts,
    )


_WB_JS = r"""
var cv = document.getElementById("cv"), ctx = cv.getContext("2d");
var pcv = document.getElementById("penCv"), pctx = pcv.getContext("2d");
var W = 720, H = 1280;
function resize(){
  var st = document.getElementById("stage");
  W = Math.max(360, st.clientWidth || 720);
  H = Math.max(640, st.clientHeight || 1280);
  cv.width = W; cv.height = H;
  pcv.width = W; pcv.height = H;
  applyTime(curT);
}

function createStrokeQueue(){
  var ops = [];
  return {
    line: function(x1,y1,x2,y2,col,lw){ ops.push({t:"line",x1:x1,y1:y1,x2:x2,y2:y2,col:col,lw:lw||6}); },
    rect: function(x,y,w,h,r,col,lw){ ops.push({t:"rect",x:x,y:y,w:w,h:h,r:r||18,col:col,lw:lw||6}); },
    circ: function(cx,cy,r,col,lw){ ops.push({t:"circ",cx:cx,cy:cy,r:r,col:col,lw:lw||6}); },
    poly: function(pts,col,lw,close){ ops.push({t:"poly",pts:pts,col:col,lw:lw||6,close:!!close}); },
    render: function(p){
      var n = ops.length; if (!n) return null;
      var scaled = clamp01(p) * n, tip = null;
      ctx.lineCap = "round"; ctx.lineJoin = "round";
      for (var i=0; i<n; i++){
        var op = ops[i], lp = clamp01(scaled - i);
        if (lp <= 0) break;
        ctx.strokeStyle = op.col || "#1e293b"; ctx.lineWidth = op.lw;
        ctx.beginPath();
        if (op.t === "line"){
          var ex=lerp(op.x1,op.x2,lp), ey=lerp(op.y1,op.y2,lp);
          ctx.moveTo(op.x1,op.y1); ctx.lineTo(ex,ey); ctx.stroke();
          if (lp<1) tip={x:ex,y:ey,col:op.col};
        } else if (op.t === "rect"){
          var per=[[op.x,op.y],[op.x+op.w,op.y],[op.x+op.w,op.y+op.h],[op.x,op.y+op.h],[op.x,op.y]];
          var seg=lp*4; ctx.moveTo(per[0][0],per[0][1]);
          for (var s=0;s<4;s++){
            var sp=clamp01(seg-s); if (sp<=0) break;
            var rx=lerp(per[s][0],per[s+1][0],sp), ry=lerp(per[s][1],per[s+1][1],sp);
            ctx.lineTo(rx,ry); if (sp<1) tip={x:rx,y:ry,col:op.col};
          }
          ctx.stroke();
        } else if (op.t === "circ"){
          var ang=-Math.PI/2+Math.PI*2*lp;
          ctx.arc(op.cx,op.cy,op.r,-Math.PI/2,ang); ctx.stroke();
          if (lp<1) tip={x:op.cx+Math.cos(ang)*op.r,y:op.cy+Math.sin(ang)*op.r,col:op.col};
        } else if (op.t === "poly"){
          var pts=op.close?op.pts.concat([op.pts[0]]):op.pts;
          var segs=pts.length-1, sg=lp*segs; ctx.moveTo(pts[0][0],pts[0][1]);
          for (var k=0;k<segs;k++){
            var kp=clamp01(sg-k); if (kp<=0) break;
            var px=lerp(pts[k][0],pts[k+1][0],kp), py=lerp(pts[k][1],pts[k+1][1],kp);
            ctx.lineTo(px,py); if (kp<1) tip={x:px,y:py,col:op.col};
          }
          ctx.stroke();
        }
      }
      return tip;
    }
  };
}

function drawMarkerPenOn(targetCtx, x, y, col, u){
  targetCtx.save();
  targetCtx.translate(x, y);
  targetCtx.rotate(0.62 + Math.sin(u * 26) * 0.04);
  targetCtx.fillStyle = "rgba(15,23,42,0.14)";
  targetCtx.beginPath(); targetCtx.roundRect(-8,-146,26,136,8); targetCtx.fill();
  targetCtx.fillStyle = col || "#2563eb";
  targetCtx.beginPath(); targetCtx.moveTo(0,0); targetCtx.lineTo(-9,-20); targetCtx.lineTo(9,-20); targetCtx.closePath(); targetCtx.fill();
  targetCtx.fillStyle = "#e2e8f0"; targetCtx.fillRect(-10,-32,20,12);
  targetCtx.fillStyle = col || "#2563eb";
  targetCtx.beginPath(); targetCtx.roundRect(-12,-142,24,112,8); targetCtx.fill();
  targetCtx.fillStyle = "rgba(255,255,255,0.35)"; targetCtx.fillRect(-6,-132,5,92);
  targetCtx.fillStyle = "#0f172a";
  targetCtx.beginPath(); targetCtx.roundRect(-13,-156,26,18,6); targetCtx.fill();
  targetCtx.restore();
}

function rr(x,y,w,h,r,fill,stroke,lw){
  ctx.beginPath(); ctx.roundRect(x,y,w,h,r||16);
  if (fill){ ctx.fillStyle = fill; ctx.fill(); }
  if (stroke){ ctx.strokeStyle = stroke; ctx.lineWidth = lw||4; ctx.stroke(); }
}

var _paperBg = (function(){
  var c = document.createElement("canvas"); c.width = 720; c.height = 1280;
  var p = c.getContext("2d");
  var gr = p.createLinearGradient(0,0,0,1280);
  gr.addColorStop(0, "#ffffff"); gr.addColorStop(1, "#f4f1ea");
  p.fillStyle = gr; p.fillRect(0,0,720,1280);
  p.fillStyle = "rgba(100,116,139,0.16)";
  for (var y=40; y<1260; y+=36) for (var x=34; x<700; x+=36){ p.beginPath(); p.arc(x,y,1.6,0,6.28); p.fill(); }
  p.strokeStyle = "rgba(15,23,42,0.06)"; p.lineWidth = 3;
  p.beginPath(); p.roundRect(22,22,676,1236,34); p.stroke();
  return c;
})();

function drawCardShell(accent){
  rr(56, 228, 608, 646, 32, "rgba(15,23,42,0.09)");
  rr(56, 216, 608, 646, 32, "rgba(255,255,255,0.95)", accent, 4);
}

function drawCardFooter(sc, p){
  if (sc.stat && String(sc.stat).trim().length >= 2 && p > 0.25){
    var sp = easeOutBack(clamp01((p - 0.25) / 0.3));
    ctx.save(); ctx.translate(360, 742); ctx.scale(sp, sp);
    rr(-165, -30, 330, 60, 30, sc.accent || "#e4572e", "#ffffff", 5);
    ctx.fillStyle="#ffffff"; ctx.font="900 32px Arial, sans-serif"; ctx.textAlign="center"; ctx.textBaseline="middle";
    ctx.fillText(sc.stat, 0, 2, 296);
    ctx.restore();
  }
  var bullets = sc.bullets || [];
  if (bullets.length && p > 0.45){
    ctx.globalAlpha = smooth(0.45, 0.78, p);
    rr(86, 796, 548, 52, 18, "rgba(15,23,42,0.06)", "rgba(15,23,42,0.09)", 2);
    ctx.fillStyle="#1e293b"; ctx.font="800 19px Arial, sans-serif"; ctx.textAlign="center"; ctx.textBaseline="middle";
    ctx.fillText(bullets.slice(0,2).join("  |  "), 360, 823, 516);
    ctx.globalAlpha = 1;
  }
}

function drawArchetype(arch, sc, p, t){
  var q = createStrokeQueue();
  var drawP = clamp01(p / 0.28);
  var fillP = smooth(0.14, 0.36, p);
  var ac = sc.accent || "#e4572e", ink = "#1e293b";

  if (arch === "eye_blink"){
    var cyc = t % 1.85;
    var lid = cyc > 1.50 ? Math.sin(((cyc - 1.50) / 0.35) * Math.PI) : 0;
    q.poly([[120,480],[240,360],[480,360],[600,480],[480,600],[240,600]], ink, 8, true);
    q.circ(360, 480, 96, "#0284c7", 7);
    q.circ(360, 480, 44, ink, 7);
    if (fillP > 0){
      ctx.save(); ctx.globalAlpha = fillP;
      ctx.beginPath(); ctx.moveTo(125,480); ctx.quadraticCurveTo(360,290,595,480); ctx.quadraticCurveTo(360,670,125,480); ctx.closePath();
      ctx.fillStyle = "#ffffff"; ctx.fill(); ctx.lineWidth = 7; ctx.strokeStyle = ink; ctx.stroke();
      ctx.save(); ctx.clip();
      ctx.fillStyle = "#38bdf8"; ctx.beginPath(); ctx.arc(360,480,92,0,6.28); ctx.fill();
      ctx.fillStyle = "#0f172a"; ctx.beginPath(); ctx.arc(360,480,44,0,6.28); ctx.fill();
      ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(388,452,16,0,6.28); ctx.fill();
      if (lid > 0.02){
        ctx.fillStyle = "#fdba74";
        ctx.fillRect(110, 320, 500, 175 * lid);
        ctx.fillRect(110, 640 - 175 * lid, 500, 175 * lid);
      }
      ctx.restore();
      ctx.fillStyle = ac; ctx.font = "900 24px Arial"; ctx.textAlign = "center";
      ctx.fillText(lid > 0.35 ? "KEDIP OTOMATIS!" : "KORNEA & PUPIL", 360, 675);
      ctx.restore();
    }
  } else if (arch === "tear_film"){
    q.poly([[360,285],[475,495],[430,615],[290,615],[245,495]], "#0284c7", 8, true);
    q.circ(210, 395, 28, "#38bdf8", 6); q.circ(510, 425, 26, "#38bdf8", 6);
    if (fillP > 0){
      ctx.globalAlpha = fillP;
      ctx.fillStyle = "#38bdf8"; ctx.beginPath(); ctx.moveTo(360,290); ctx.bezierCurveTo(490,460,490,615,360,615); ctx.bezierCurveTo(230,615,230,460,360,290); ctx.fill();
      ctx.fillStyle = "rgba(255,255,255,0.65)"; ctx.beginPath(); ctx.ellipse(322,485,18,46,-0.25,0,6.28); ctx.fill();
      for (var ti=0;ti<4;ti++){ var ty=360+((t*95+ti*55)%250); ctx.fillStyle="#7dd3fc"; ctx.beginPath(); ctx.arc(170+(ti%2)*380,ty,16,0,6.28); ctx.fill(); }
      ctx.fillStyle = "#0f172a"; ctx.font = "900 24px Arial"; ctx.textAlign = "center"; ctx.fillText("LAPISAN AIR MATA", 360, 676);
      ctx.globalAlpha = 1;
    }
  } else if (arch === "camera_lens"){
    q.rect(145, 345, 430, 290, 30, ink, 8);
    q.rect(255, 295, 160, 50, 12, ac, 6);
    q.circ(360, 490, 108, "#0284c7", 8);
    if (fillP > 0){
      ctx.globalAlpha = fillP;
      rr(152,352,416,276,26,"#1e293b");
      ctx.fillStyle="#0ea5e9"; ctx.beginPath(); ctx.arc(360,490,100,0,6.28); ctx.fill();
      ctx.save(); ctx.translate(360,490); ctx.rotate(t*1.8);
      for (var bi=0;bi<6;bi++){ ctx.rotate(Math.PI/3); ctx.fillStyle="#0f172a"; ctx.fillRect(10,-16,74,26); }
      ctx.restore();
      ctx.fillStyle="#ffffff"; ctx.beginPath(); ctx.arc(360,490,22+10*Math.abs(Math.sin(t*4)),0,6.28); ctx.fill();
      ctx.fillStyle = "#0f172a"; ctx.font = "900 23px Arial"; ctx.textAlign = "center"; ctx.fillText("RANA & JEDA GELAP", 360, 682);
      ctx.globalAlpha = 1;
    }
  } else if (arch === "clock_timer"){
    q.circ(360, 480, 155, ink, 8); q.line(360,480,360,365,ac,9); q.line(360,480,455,500,"#2563eb",8);
    if (fillP > 0){
      ctx.globalAlpha = fillP;
      ctx.fillStyle="rgba(254,243,199,0.75)"; ctx.beginPath(); ctx.arc(360,480,148,0,6.28); ctx.fill();
      ctx.save(); ctx.translate(360,480); ctx.rotate(t*3.2); ctx.strokeStyle=ac; ctx.lineWidth=9; ctx.beginPath(); ctx.moveTo(0,0); ctx.lineTo(0,-118); ctx.stroke(); ctx.restore();
      ctx.save(); ctx.translate(360,480); ctx.rotate(t*0.7); ctx.strokeStyle=ink; ctx.lineWidth=11; ctx.beginPath(); ctx.moveTo(0,0); ctx.lineTo(0,-84); ctx.stroke(); ctx.restore();
      ctx.fillStyle=ink; ctx.beginPath(); ctx.arc(360,480,14,0,6.28); ctx.fill();
      ctx.fillStyle="#0f172a"; ctx.font="900 24px Arial"; ctx.textAlign="center"; ctx.fillText("SUPER CEPAT!",360,680);
      ctx.globalAlpha = 1;
    }
  } else if (arch === "shield_guard"){
    q.poly([[205,320],[515,320],[495,515],[360,660],[225,515]], "#059669", 8, true);
    q.line(360,395,360,555,"#059669",10); q.line(285,475,435,475,"#059669",10);
    if (fillP > 0){
      ctx.globalAlpha = fillP;
      ctx.fillStyle="rgba(16,185,129,0.32)"; ctx.beginPath(); ctx.moveTo(212,328); ctx.lineTo(508,328); ctx.lineTo(488,512); ctx.lineTo(360,652); ctx.lineTo(232,512); ctx.closePath(); ctx.fill();
      for (var di=0;di<4;di++){ var ox=135+(di%2)*450, oy=370+di*62+Math.sin(t*6+di)*12; ctx.fillStyle="#f97316"; ctx.beginPath(); ctx.arc(ox,oy,12,0,6.28); ctx.fill(); }
      ctx.fillStyle="#047857"; ctx.font="900 24px Arial"; ctx.textAlign="center"; ctx.fillText("LINDUNGI DARI DEBU",360,695);
      ctx.globalAlpha = 1;
    }
  } else if (arch === "heart_pulse"){
    q.circ(295,435,75,"#dc2626",8); q.circ(425,435,75,"#dc2626",8);
    q.poly([[230,475],[360,640],[490,475]], "#dc2626", 8, false);
    if (fillP > 0){
      var ps = 1 + 0.08 * Math.sin(t * 7);
      ctx.save(); ctx.translate(360,485); ctx.scale(ps,ps); ctx.translate(-360,-485);
      ctx.globalAlpha = fillP;
      ctx.fillStyle = "#ef4444"; ctx.beginPath(); ctx.arc(295,435,72,0,6.28); ctx.arc(425,435,72,0,6.28); ctx.fill();
      ctx.beginPath(); ctx.moveTo(226,465); ctx.lineTo(360,636); ctx.lineTo(494,465); ctx.closePath(); ctx.fill();
      ctx.restore();
      ctx.strokeStyle="#ffffff"; ctx.lineWidth=8; ctx.beginPath(); ctx.moveTo(220,490); ctx.lineTo(300,490); ctx.lineTo(335,430); ctx.lineTo(385,550); ctx.lineTo(420,490); ctx.lineTo(500,490); ctx.stroke();
    }
  } else if (arch === "rocket_space"){
    q.poly([[360,265],[430,395],[430,575],[290,575],[290,395]], ink, 8, true);
    q.circ(360,425,38,"#0284c7",6);
    if (fillP > 0){
      var fy = Math.sin(t * 6) * 14;
      ctx.save(); ctx.translate(0, fy); ctx.globalAlpha = fillP;
      ctx.fillStyle="#f8fafc"; ctx.beginPath(); ctx.moveTo(360,270); ctx.lineTo(426,395); ctx.lineTo(426,570); ctx.lineTo(294,570); ctx.lineTo(294,395); ctx.closePath(); ctx.fill();
      ctx.fillStyle=ac; ctx.beginPath(); ctx.moveTo(360,270); ctx.lineTo(418,375); ctx.lineTo(302,375); ctx.closePath(); ctx.fill();
      ctx.fillStyle="#38bdf8"; ctx.beginPath(); ctx.arc(360,425,32,0,6.28); ctx.fill();
      ctx.fillStyle="#facc15"; ctx.beginPath(); ctx.moveTo(315,575); ctx.lineTo(360,670+Math.sin(t*18)*18); ctx.lineTo(405,575); ctx.closePath(); ctx.fill();
      ctx.restore();
    }
  } else if (arch === "lightbulb_idea"){
    q.circ(360,425,112,"#d97706",8); q.rect(310,535,100,90,14,ink,7);
    if (fillP > 0){
      ctx.globalAlpha = fillP;
      var glow = 1 + 0.14 * Math.sin(t * 6);
      ctx.fillStyle="rgba(253,224,71,0.55)"; ctx.beginPath(); ctx.arc(360,425,126*glow,0,6.28); ctx.fill();
      ctx.fillStyle="#fde047"; ctx.beginPath(); ctx.arc(360,425,106,0,6.28); ctx.fill();
      ctx.fillStyle="#475569"; rr(314,538,92,84,12,"#475569");
      ctx.fillStyle="#0f172a"; ctx.font="900 24px Arial"; ctx.textAlign="center"; ctx.fillText("AHA! TRIK OTAK",360,680);
      ctx.globalAlpha = 1;
    }
  } else if (arch === "bus_transport"){
    var slide = Math.sin(t * 2.2) * 14 * fillP;
    q.line(88,660,632,660,ink,7); q.rect(120+slide,410,420,195,22,"#1d4ed8",7);
    q.circ(210+slide,620,34,ink,7); q.circ(455+slide,620,34,ink,7);
    if (fillP > 0){
      ctx.globalAlpha = fillP;
      rr(124+slide,414,412,130,18,"rgba(219,234,254,0.92)");
      rr(124+slide,544,412,56,10,"#1d4ed8");
      ctx.fillStyle="#1d4ed8"; ctx.beginPath(); ctx.arc(210+slide,620,16,0,6.28); ctx.arc(455+slide,620,16,0,6.28); ctx.fill();
      ctx.globalAlpha = 1;
    }
  } else if (arch === "house_blueprint"){
    q.poly([[160,420],[360,270],[560,420]],ac,8,true); q.rect(185,420,350,260,8,ink,7);
    q.line(185,550,535,550,ink,5); q.line(360,420,360,680,ink,5);
    if (fillP > 0){
      ctx.globalAlpha = fillP;
      ctx.fillStyle="rgba(254,240,138,0.55)"; ctx.fillRect(190,425,165,120);
      ctx.fillStyle="rgba(186,230,253,0.55)"; ctx.fillRect(365,425,165,120);
      ctx.fillStyle="rgba(167,243,208,0.55)"; ctx.fillRect(190,555,165,120);
      ctx.fillStyle="rgba(254,215,170,0.55)"; ctx.fillRect(365,555,165,120);
      ctx.globalAlpha = 1;
    }
  } else if (arch === "brain_psychology"){
    q.circ(285,495,120,ink,7); q.circ(435,495,120,ink,7); q.circ(360,305,46,"#d97706",6);
    if (fillP > 0){
      ctx.globalAlpha = fillP;
      ctx.fillStyle="rgba(253,224,71,0.55)"; ctx.beginPath(); ctx.arc(360,305,42*(1+0.12*Math.sin(t*6)),0,6.28); ctx.fill();
      [[285,420],[320,475],[435,420],[400,475],[255,540],[465,540]].forEach(function(pt,ix){
        ctx.fillStyle=ix%2?ac:"#2563eb"; ctx.beginPath(); ctx.arc(pt[0],pt[1],10+4*Math.sin(t*7+ix),0,6.28); ctx.fill();
      });
      ctx.globalAlpha = 1;
    }
  } else if (arch === "split_compare"){
    q.rect(86,300,224,360,22,"#dc2626",7); q.rect(410,300,224,360,22,"#059669",7);
    q.line(140,385,256,501,"#dc2626",10); q.line(256,385,140,501,"#dc2626",10);
    q.poly([[462,448],[504,496],[582,390]],"#059669",11,false);
    if (fillP > 0){
      ctx.globalAlpha = fillP;
      rr(92,306,212,348,18,"rgba(254,226,226,0.55)"); rr(416,306,212,348,18,"rgba(209,250,229,0.55)");
      ctx.fillStyle="#b91c1c"; ctx.font="900 32px Arial"; ctx.textAlign="center"; ctx.fillText("SALAH",198,590);
      ctx.fillStyle="#047857"; ctx.fillText("BENAR",522,590);
      rr(324,444,72,72,36,"#ffd93b","#0f172a",5);
      ctx.fillStyle="#0f172a"; ctx.font="900 26px Arial"; ctx.fillText("VS",360,489);
      ctx.globalAlpha = 1;
    }
  } else if (arch === "chart_growth"){
    q.line(125,650,605,650,ink,7); q.line(125,650,125,310,ink,7);
    q.poly([[170,545],[320,455],[430,375],[545,295]],"#16a34a",8,false);
    if (fillP > 0){
      ctx.globalAlpha = fillP; var grow = easeOutCubic(fillP);
      [[178,98,"#2563eb"],[288,168,"#0e9594"],[398,248,"#d97706"],[508,323,ac]].forEach(function(b){
        ctx.fillStyle=b[2]; ctx.fillRect(b[0],648-b[1]*grow,64,b[1]*grow);
      });
      ctx.globalAlpha = 1;
    }
  } else if (arch === "gear_mechanism"){
    q.circ(265,485,110,ink,7); q.circ(455,545,86,ink,7);
    if (fillP > 0){
      ctx.globalAlpha = fillP;
      [[265,485,110,10,ac,t*1.2],[455,545,86,8,"#2563eb",-t*1.5]].forEach(function(g){
        ctx.save(); ctx.translate(g[0],g[1]); ctx.rotate(g[5]); ctx.fillStyle=g[4];
        for (var i=0;i<g[3];i++){ ctx.rotate(Math.PI*2/g[3]); ctx.fillRect(-12,-g[2]-20,24,28); }
        ctx.fillStyle="rgba(255,255,255,0.6)"; ctx.beginPath(); ctx.arc(0,0,g[2]*0.32,0,6.28); ctx.fill();
        ctx.restore();
      });
      ctx.globalAlpha = 1;
    }
  } else if (arch === "earth_map"){
    q.circ(360,485,165,ink,7); q.line(195,485,525,485,"#0284c7",4); q.line(360,320,360,650,"#0284c7",4);
    if (fillP > 0){
      ctx.globalAlpha = fillP;
      ctx.fillStyle="rgba(186,230,253,0.45)"; ctx.beginPath(); ctx.arc(360,485,160,0,6.28); ctx.fill();
      var rad=18+(t*38)%65; ctx.strokeStyle=ac; ctx.lineWidth=4; ctx.beginPath(); ctx.arc(395,475,rad,0,6.28); ctx.stroke();
      ctx.fillStyle=ac; ctx.beginPath(); ctx.arc(395,475,14,0,6.28); ctx.fill();
      ctx.globalAlpha = 1;
    }
  } else if (arch === "money_finance"){
    q.rect(140,515,120,85,10,"#d97706",6); q.rect(310,430,250,170,18,"#059669",7);
    if (fillP > 0){
      ctx.globalAlpha = fillP;
      rr(316,436,238,158,14,"rgba(167,243,208,0.65)");
      ctx.fillStyle="#047857"; ctx.font="900 44px Arial"; ctx.textAlign="center"; ctx.fillText("Rp",435,530);
      ctx.globalAlpha = 1;
    }
  } else if (arch === "checklist_steps"){
    q.rect(140,285,440,425,24,ink,7); q.rect(260,255,200,52,14,ac,6);
    if (fillP > 0){
      ctx.globalAlpha = fillP;
      var bs = (sc.bullets || []).slice(0, 3);
      if (!bs.length) bs = ["Poin utama"];
      var nRows = bs.length;
      for (var bi=0;bi<nRows;bi++){
        rr(185,355+bi*100,58,58,12,"#059669");
        ctx.strokeStyle="#fff"; ctx.lineWidth=7; ctx.beginPath(); ctx.moveTo(198,384+bi*100); ctx.lineTo(212,398+bi*100); ctx.lineTo(232,370+bi*100); ctx.stroke();
        ctx.fillStyle="#0f172a"; ctx.font="800 24px Arial"; ctx.textAlign="left"; ctx.fillText(bs[bi],268,392+bi*100);
      }
      ctx.globalAlpha = 1;
    }
  } else if (arch === "cutaway_object"){
    q.circ(360,485,180,ink,7); q.circ(360,485,126,"#2563eb",6); q.circ(360,485,68,ac,6);
    if (fillP > 0){
      ctx.globalAlpha = fillP;
      ctx.fillStyle="rgba(226,232,240,0.6)"; ctx.beginPath(); ctx.arc(360,485,176,0,6.28); ctx.fill();
      ctx.fillStyle="rgba(186,230,253,0.7)"; ctx.beginPath(); ctx.arc(360,485,122,0,6.28); ctx.fill();
      ctx.fillStyle="rgba(253,186,116,0.9)"; ctx.beginPath(); ctx.arc(360,485,64,0,6.28); ctx.fill();
      ctx.fillStyle="#0f172a"; ctx.font="800 22px Arial"; ctx.textAlign="center"; ctx.fillText("INTI",360,493);
      ctx.globalAlpha = 1;
    }
  } else if (arch === "character_story"){
    q.circ(210,395,48,ink,7); q.line(210,443,210,595,ink,7); q.rect(340,340,260,240,18,"#2563eb",7);
    if (fillP > 0){
      ctx.globalAlpha = fillP; rr(346,346,248,228,14,"rgba(219,234,254,0.6)");
      ctx.fillStyle="#1e293b"; ctx.beginPath(); ctx.arc(195,388,5,0,6.28); ctx.arc(225,388,5,0,6.28); ctx.fill();
      ctx.globalAlpha = 1;
    }
  } else {
    q.poly([[235,330],[485,330],[440,515],[280,515]],"#d97706",8,true);
    q.rect(250,585,220,75,14,ink,7);
    if (fillP > 0){
      ctx.globalAlpha = fillP;
      ctx.fillStyle="rgba(253,224,71,0.78)"; ctx.beginPath(); ctx.moveTo(242,336); ctx.lineTo(478,336); ctx.lineTo(436,510); ctx.lineTo(284,510); ctx.closePath(); ctx.fill();
      ctx.fillStyle="#0f172a"; ctx.font="900 32px Arial"; ctx.textAlign="center"; ctx.fillText("#1",360,440);
      ctx.globalAlpha = 1;
    }
  }

  var tip = q.render(drawP);
  if (tip && drawP < 0.99){ drawMarkerPenOn(ctx, tip.x, tip.y, tip.col || ac, p); }
}

function applyTime(t){
  t = Math.max(0, Math.min(DURATION, t));
  var idx = sceneIndexAt(t), sc = DATA.scenes[idx];
  var p = clamp01((t - sc.start) / Math.max(0.45, sc.dur));
  var cam = compute2DCamera(sc, p, idx, t);

  ctx.save(); ctx.scale(W / 720, H / 1280);
  ctx.drawImage(_paperBg, 0, 0);
  ctx.fillStyle = sc.accent || "#e4572e"; ctx.globalAlpha = 0.09;
  ctx.beginPath(); ctx.arc(580 + Math.sin(t)*30, 260, 180, 0, 6.28); ctx.fill();
  ctx.beginPath(); ctx.arc(140 - Math.sin(t)*25, 860, 150, 0, 6.28); ctx.fill();
  ctx.globalAlpha = 1;

  ctx.translate(360, 540);
  ctx.rotate(cam.tilt * Math.PI / 180);
  ctx.scale(cam.zoom, cam.zoom);
  ctx.translate(-360 - cam.panX, -540 - cam.panY);
  drawCardShell(sc.accent || "#e4572e");
  pctx.clearRect(0, 0, W, H);
  var usedSvg = syncBeatSvg(idx, sc, p, t, cam, function(tip, u){
    var px = (0.08 + tip.sx * 0.84) * W;
    var py = (0.185 + tip.sy * 0.47) * H;
    pctx.save(); pctx.scale(W / 720, H / 1280);
    drawMarkerPenOn(pctx, px * 720 / W, py * 1280 / H, tip.col, u);
    pctx.restore();
  });
  if (!usedSvg){ drawArchetype(sc.archetype, sc, p, t); }
  drawCardFooter(sc, p);
  ctx.restore();
  updateOverlayUI(t);
}

var curT=0, playing=false;
window.seek=function(t){ playing=false; curT=Math.max(0,Math.min(DURATION,t)); applyTime(curT); return curT; };
window.play=function(){ playing=true; }; window.pause=function(){ playing=false; };
document.getElementById("playBtn").addEventListener("click",function(){ playing=!playing; });
document.getElementById("seek").addEventListener("input",function(e){ window.seek(parseFloat(e.target.value)||0); });
window.addEventListener("resize",resize);
var IS_RECORD = new URLSearchParams(location.search).get("record")==="1";
if (IS_RECORD) document.body.classList.add("record");
resize(); applyTime(0); window.__animReady=true;
var last=performance.now();
function loop(now){ requestAnimationFrame(loop); var dt=Math.min(0.1,(now-last)/1000); last=now; if(playing){ curT+=dt; if(curT>=DURATION){curT=DURATION;playing=false;} applyTime(curT); } }
if (!IS_RECORD) requestAnimationFrame(loop);
"""


def _build_html_whiteboard(plan: dict) -> str:
    data_json = json.dumps(plan, ensure_ascii=False).replace("</", "<\\/")
    css = _shared_shell_css("background: #fbfaf6;")
    extra = '  <canvas id="cv"></canvas>\n  <div class="svg-stage" id="svgStage"></div>\n  <canvas id="penCv"></canvas>\n'
    scripts = (
        f'<script>\n"use strict";\nvar DATA = {data_json};\nvar DURATION = DATA.duration;\nwindow.__animReady = false;\n'
        + _shared_subtitle_js() + _shared_svg_2d_js() + _WB_JS + "\n</script>"
    )
    return _build_stage_html(str(plan["title"]), str(plan["scenes"][0]["label"]), len(plan["scenes"]), float(plan["duration"]), css, extra, scripts)


_STICK_JS = r"""
var cv = document.getElementById("cv"), ctx = cv.getContext("2d");
var pcv = document.getElementById("penCv"), pctx = pcv.getContext("2d");
var W = 720, H = 1280;
function resize(){ var st=document.getElementById("stage"); W=Math.max(360,st.clientWidth||720); H=Math.max(640,st.clientHeight||1280); cv.width=W; cv.height=H; pcv.width=W; pcv.height=H; applyTime(curT); }

function drawProp(prop, sc, t, p){
  var ac = sc.accent || "#e4572e";
  ctx.save(); ctx.translate(465, 495);
  var pop = easeOutBack(clamp01(p / 0.30)); ctx.scale(pop, pop);
  ctx.fillStyle="rgba(15,23,42,0.09)"; ctx.beginPath(); ctx.roundRect(-165,-173,330,350,28); ctx.fill();
  ctx.fillStyle="#ffffff"; ctx.strokeStyle="#1e293b"; ctx.lineWidth=6; ctx.beginPath(); ctx.roundRect(-165,-185,330,350,28); ctx.fill(); ctx.stroke();

  if (prop==="eye"){
    ctx.fillStyle="#fff"; ctx.beginPath(); ctx.ellipse(0,-10,120,70,0,0,6.28); ctx.fill(); ctx.stroke();
    ctx.fillStyle="#38bdf8"; ctx.beginPath(); ctx.arc(0,-10,50,0,6.28); ctx.fill();
    ctx.fillStyle="#0f172a"; ctx.beginPath(); ctx.arc(0,-10,22,0,6.28); ctx.fill();
    if ((t%1.9)>1.6){ ctx.fillStyle="#fdba74"; ctx.fillRect(-122,-82,244,145); }
  } else if (prop==="tear"){
    ctx.fillStyle="#38bdf8"; ctx.beginPath(); ctx.moveTo(0,-120); ctx.bezierCurveTo(95,0,95,95,0,95); ctx.bezierCurveTo(-95,95,-95,0,0,-120); ctx.fill(); ctx.stroke();
  } else if (prop==="camera"){
    ctx.fillStyle="#1e293b"; ctx.beginPath(); ctx.roundRect(-115,-70,230,145,18); ctx.fill(); ctx.stroke();
    ctx.fillStyle="#38bdf8"; ctx.beginPath(); ctx.arc(0,0,50,0,6.28); ctx.fill(); ctx.stroke();
  } else if (prop==="clock"){
    ctx.fillStyle="#fef3c7"; ctx.beginPath(); ctx.arc(0,-10,95,0,6.28); ctx.fill(); ctx.stroke();
    ctx.save(); ctx.translate(0,-10); ctx.rotate(t*3.5); ctx.strokeStyle=ac; ctx.lineWidth=8; ctx.beginPath(); ctx.moveTo(0,0); ctx.lineTo(0,-72); ctx.stroke(); ctx.restore();
  } else if (prop==="shield"){
    ctx.fillStyle="#10b981"; ctx.beginPath(); ctx.moveTo(-90,-100); ctx.lineTo(90,-100); ctx.lineTo(75,20); ctx.lineTo(0,95); ctx.lineTo(-75,20); ctx.closePath(); ctx.fill(); ctx.stroke();
  } else if (prop==="heart"){
    ctx.fillStyle="#ef4444"; ctx.beginPath(); ctx.arc(-42,-32,52,0,6.28); ctx.arc(42,-32,52,0,6.28); ctx.fill();
    ctx.beginPath(); ctx.moveTo(-88,-16); ctx.lineTo(0,85); ctx.lineTo(88,-16); ctx.closePath(); ctx.fill();
  } else if (prop==="rocket"){
    ctx.fillStyle=ac; ctx.beginPath(); ctx.moveTo(0,-115); ctx.lineTo(48,-25); ctx.lineTo(48,65); ctx.lineTo(-48,65); ctx.lineTo(-48,-25); ctx.closePath(); ctx.fill(); ctx.stroke();
  } else if (prop==="bus"){
    var bx=Math.sin(t*2.4)*14; ctx.fillStyle="#1d4ed8"; ctx.beginPath(); ctx.roundRect(-120+bx,-40,240,110,16); ctx.fill(); ctx.stroke();
    ctx.fillStyle="#bae6fd"; ctx.fillRect(-100+bx,-22,60,44); ctx.fillRect(-25+bx,-22,60,44); ctx.fillRect(50+bx,-22,52,44);
  } else if (prop==="house"){
    ctx.fillStyle=ac; ctx.beginPath(); ctx.moveTo(-115,-10); ctx.lineTo(0,-108); ctx.lineTo(115,-10); ctx.closePath(); ctx.fill(); ctx.stroke();
    ctx.fillStyle="#fef3c7"; ctx.fillRect(-92,-10,184,125); ctx.strokeRect(-92,-10,184,125);
  } else if (prop==="brain"){
    ctx.fillStyle="#fda4af"; ctx.beginPath(); ctx.arc(-40,-20,66,0,6.28); ctx.arc(40,-20,66,0,6.28); ctx.fill(); ctx.stroke();
    ctx.fillStyle="#facc15"; ctx.beginPath(); ctx.arc(0,-118,22+4*Math.sin(t*6),0,6.28); ctx.fill(); ctx.stroke();
  } else if (prop==="money"){
    ctx.fillStyle="#34d399"; ctx.beginPath(); ctx.roundRect(-110,-65,220,130,14); ctx.fill(); ctx.stroke();
    ctx.fillStyle="#065f46"; ctx.font="900 58px Arial"; ctx.textAlign="center"; ctx.fillText("Rp",0,18);
  } else if (prop==="globe"){
    ctx.fillStyle="#7dd3fc"; ctx.beginPath(); ctx.arc(0,-10,98,0,6.28); ctx.fill(); ctx.stroke();
    ctx.fillStyle="#4ade80"; ctx.beginPath(); ctx.arc(-28,-22,34,0,6.28); ctx.arc(38,24,28,0,6.28); ctx.fill();
  } else if (prop==="gears"){
    ctx.save(); ctx.translate(-35,-25); ctx.rotate(t*1.6); ctx.fillStyle=ac;
    for(var i=0;i<8;i++){ ctx.rotate(Math.PI/4); ctx.fillRect(-10,-72,20,24); }
    ctx.beginPath(); ctx.arc(0,0,50,0,6.28); ctx.fill(); ctx.stroke(); ctx.restore();
  } else if (prop==="split"){
    ctx.fillStyle="#fee2e2"; ctx.fillRect(-125,-95,112,180); ctx.strokeRect(-125,-95,112,180);
    ctx.fillStyle="#d1fae5"; ctx.fillRect(13,-95,112,180); ctx.strokeRect(13,-95,112,180);
  } else if (prop==="trophy"){
    ctx.fillStyle="#facc15"; ctx.beginPath(); ctx.moveTo(-75,-85); ctx.lineTo(75,-85); ctx.lineTo(42,35); ctx.lineTo(-42,35); ctx.closePath(); ctx.fill(); ctx.stroke();
  } else {
    var grow=easeOutCubic(clamp01(p/0.6));
    [[-80,55,"#2563eb"],[-22,105,"#0e9594"],[36,155,ac]].forEach(function(b){ ctx.fillStyle=b[2]; ctx.fillRect(b[0],95-b[1]*grow,42,b[1]*grow); });
  }
  if (sc.stat){
    ctx.fillStyle=ac; ctx.beginPath(); ctx.roundRect(-115,108,230,48,24); ctx.fill();
    ctx.fillStyle="#fff"; ctx.font="900 26px Arial"; ctx.textAlign="center"; ctx.textBaseline="middle"; ctx.fillText(sc.stat,0,133);
  }
  ctx.restore();
}

function drawStickman(pose, t, speaking, accent){
  var boil=Math.floor(t*8); function jit(k){ return Math.sin(boil*12.7+k*4.3)*1.4; }
  var bob=Math.sin(t*4.0)*6, cx=190+jit(1), headY=470+bob+jit(2);
  var la=[-58,70], ra=[62,65];
  if (pose==="wave"){ la=[-55,68]; ra=[82,-55+Math.sin(t*10)*22]; }
  else if (pose==="point"){ la=[-52,70]; ra=[118,-12+Math.sin(t*5)*8]; }
  else if (pose==="think"){ la=[-45,78]; ra=[36,-32]; }
  else if (pose==="eureka"){ la=[-76,-56]; ra=[76,-56]; }
  else if (pose==="shock"){ la=[-88,-28]; ra=[88,-28]; }
  else if (pose==="celebrate"){ la=[-80,-82+Math.sin(t*9)*14]; ra=[80,-82-Math.sin(t*9)*14]; }
  else { la=[-55,52]; ra=[108,12+Math.sin(t*6)*14]; }
  ctx.fillStyle="rgba(15,23,42,0.12)"; ctx.beginPath(); ctx.ellipse(cx,835,74,16,0,0,6.28); ctx.fill();
  ctx.strokeStyle="#111827"; ctx.lineWidth=11; ctx.lineCap="round";
  ctx.beginPath(); ctx.moveTo(cx,665+bob*0.4); ctx.lineTo(cx-46,825); ctx.moveTo(cx,665+bob*0.4); ctx.lineTo(cx+46,825); ctx.moveTo(cx,525+bob); ctx.lineTo(cx,665+bob*0.4); ctx.stroke();
  ctx.strokeStyle=accent||"#e4572e"; ctx.lineWidth=9; ctx.beginPath(); ctx.moveTo(cx,538+bob); ctx.lineTo(cx,598+bob*0.7); ctx.stroke();
  ctx.strokeStyle="#111827"; ctx.lineWidth=10; ctx.beginPath(); ctx.moveTo(cx,552+bob); ctx.lineTo(cx+la[0],552+bob+la[1]); ctx.moveTo(cx,552+bob); ctx.lineTo(cx+ra[0],552+bob+ra[1]); ctx.stroke();
  ctx.fillStyle="#ffffff"; ctx.beginPath(); ctx.arc(cx,headY,54,0,6.28); ctx.fill(); ctx.stroke();
  var blink=(t%3.2)>3.02; ctx.fillStyle="#111827";
  if (blink){ ctx.lineWidth=5; ctx.beginPath(); ctx.moveTo(cx-24,headY-8); ctx.lineTo(cx-8,headY-8); ctx.moveTo(cx+8,headY-8); ctx.lineTo(cx+24,headY-8); ctx.stroke(); }
  else { ctx.beginPath(); ctx.arc(cx-16,headY-8,6,0,6.28); ctx.arc(cx+16,headY-8,6,0,6.28); ctx.fill(); }
  ctx.lineWidth=5;
  if (speaking){ ctx.fillStyle="#e4572e"; ctx.beginPath(); ctx.ellipse(cx,headY+20,13,6+Math.abs(Math.sin(t*18))*11,0,0,6.28); ctx.fill(); ctx.stroke(); }
  else { ctx.beginPath(); ctx.arc(cx,headY+14,16,0.2,Math.PI-0.2); ctx.stroke(); }
}

function applyTime(t){
  t=Math.max(0,Math.min(DURATION,t));
  var idx=sceneIndexAt(t), sc=DATA.scenes[idx], p=clamp01((t-sc.start)/Math.max(0.45,sc.dur));
  var cam=compute2DCamera(sc,p,idx,t);
  ctx.save(); ctx.scale(W/720,H/1280);
  var g=ctx.createLinearGradient(0,0,0,1280); g.addColorStop(0,"#fffdf7"); g.addColorStop(1,"#ece6d8");
  ctx.fillStyle=g; ctx.fillRect(0,0,720,1280);
  ctx.fillStyle="rgba(15,23,42,0.04)"; ctx.fillRect(0,822,720,460);
  ctx.strokeStyle="rgba(15,23,42,0.10)"; ctx.lineWidth=4; ctx.beginPath(); ctx.moveTo(0,822); ctx.lineTo(720,822); ctx.stroke();
  ctx.translate(360,565); ctx.rotate(cam.tilt*Math.PI/180); ctx.scale(cam.zoom,cam.zoom); ctx.translate(-360-cam.panX,-565-cam.panY);
  pctx.clearRect(0,0,W,H);
  var usedSvg=syncBeatSvg(idx,sc,p,t,cam,null);
  if (!usedSvg){ drawProp(sc.prop, sc, t, p); }
  drawStickman(sc.pose, t, isSpeakingAt(t), sc.accent);
  ctx.restore();
  updateOverlayUI(t);
}

var curT=0, playing=false;
window.seek=function(t){ playing=false; curT=Math.max(0,Math.min(DURATION,t)); applyTime(curT); return curT; };
window.play=function(){ playing=true; }; window.pause=function(){ playing=false; };
document.getElementById("playBtn").addEventListener("click",function(){ playing=!playing; });
document.getElementById("seek").addEventListener("input",function(e){ window.seek(parseFloat(e.target.value)||0); });
window.addEventListener("resize",resize);
var IS_RECORD=new URLSearchParams(location.search).get("record")==="1";
if (IS_RECORD) document.body.classList.add("record");
resize(); applyTime(0); window.__animReady=true;
var last=performance.now();
function loop(now){ requestAnimationFrame(loop); var dt=Math.min(0.1,(now-last)/1000); last=now; if(playing){ curT+=dt; if(curT>=DURATION){curT=DURATION;playing=false;} applyTime(curT); } }
if (!IS_RECORD) requestAnimationFrame(loop);
"""


def _build_html_stickman(plan: dict) -> str:
    data_json = json.dumps(plan, ensure_ascii=False).replace("</", "<\\/")
    css = _shared_shell_css("background: #f8f5ec;")
    extra = '  <canvas id="cv"></canvas>\n  <div class="svg-stage" id="svgStage" style="left:36%; top:24%; width:56%; height:42%;"></div>\n  <canvas id="penCv"></canvas>\n'
    scripts = (
        f'<script>\n"use strict";\nvar DATA = {data_json};\nvar DURATION = DATA.duration;\nwindow.__animReady = false;\n'
        + _shared_subtitle_js() + _shared_svg_2d_js() + _STICK_JS + "\n</script>"
    )
    return _build_stage_html(str(plan["title"]), str(plan["scenes"][0]["label"]), len(plan["scenes"]), float(plan["duration"]), css, extra, scripts)


_INFO_JS = r"""
var cv=document.getElementById("cv"), ctx=cv.getContext("2d"), W=720, H=1280;
function resize(){ var st=document.getElementById("stage"); W=st.clientWidth||720; H=st.clientHeight||1280; cv.width=W; cv.height=H; applyTime(curT); }

function applyTime(t){
  t=Math.max(0,Math.min(DURATION,t));
  var idx=sceneIndexAt(t), sc=DATA.scenes[idx], p=clamp01((t-sc.start)/Math.max(0.45,sc.dur));
  var ac=sc.accent||"#38bdf8", e=easeOutCubic(clamp01(p/0.55));
  var cam=compute2DCamera(sc,p,idx,t);
  ctx.save(); ctx.scale(W/720,H/1280);
  var bg=ctx.createLinearGradient(0,0,720,1280);
  bg.addColorStop(0,"#0b1120"); bg.addColorStop(0.55,"#111f38"); bg.addColorStop(1,"#090f1d");
  ctx.fillStyle=bg; ctx.fillRect(0,0,720,1280);
  for (var o=0;o<4;o++){
    var ox=160+o*150+Math.sin(t*0.6+o)*40, oy=260+(o%2)*420+Math.cos(t*0.5+o)*35;
    var rg=ctx.createRadialGradient(ox,oy,10,ox,oy,210);
    rg.addColorStop(0,o%2?"rgba(56,189,248,0.26)":"rgba(249,115,22,0.24)");
    rg.addColorStop(1,"rgba(0,0,0,0)");
    ctx.fillStyle=rg; ctx.fillRect(0,0,720,1280);
  }
  ctx.translate(360,565); ctx.rotate(cam.tilt*Math.PI/180); ctx.scale(cam.zoom,cam.zoom); ctx.translate(-360-cam.panX,-565-cam.panY);
  ctx.fillStyle="rgba(255,255,255,0.09)"; ctx.strokeStyle=ac; ctx.lineWidth=4;
  ctx.beginPath(); ctx.roundRect(62,245,596,625,38); ctx.fill(); ctx.stroke();

  var usedSvg = syncBeatSvg(idx, sc, p, t, cam, null);
  if (!usedSvg){
    if (sc.layout==="bar_chart"){
      [0.35,0.58,0.78,0.96].forEach(function(v,i){
        var bh=v*340*e; ctx.fillStyle=i===3?ac:"rgba(148,163,184,0.55)";
        ctx.beginPath(); ctx.roundRect(130+i*122,740-bh,82,bh,16); ctx.fill();
      });
      ctx.fillStyle="#f8fafc"; ctx.font="900 42px Arial"; ctx.textAlign="center"; ctx.fillText(sc.stat||"TREN NAIK",360,340);
    } else if (sc.layout==="radial_gauge"){
      ctx.strokeStyle="rgba(255,255,255,0.14)"; ctx.lineWidth=32; ctx.beginPath(); ctx.arc(360,545,155,0,6.28); ctx.stroke();
      ctx.strokeStyle=ac; ctx.lineCap="round"; ctx.beginPath(); ctx.arc(360,545,155,-Math.PI/2,-Math.PI/2+Math.PI*2*0.82*e); ctx.stroke();
      ctx.fillStyle="#fff"; ctx.font="900 66px Arial"; ctx.textAlign="center"; ctx.textBaseline="middle"; ctx.fillText(sc.stat||"82%",360,545);
    } else if (sc.layout==="timeline_steps"){
      var bs=sc.bullets||["Tahap 1","Tahap 2","Tahap 3"];
      ctx.strokeStyle="rgba(255,255,255,0.28)"; ctx.lineWidth=6; ctx.beginPath(); ctx.moveTo(155,355); ctx.lineTo(155,735); ctx.stroke();
      for(var s=0;s<3;s++){
        var sp=easeOutBack(clamp01((p-s*0.14)/0.3));
        ctx.save(); ctx.globalAlpha=clamp01(sp);
        ctx.fillStyle=ac; ctx.beginPath(); ctx.arc(155,390+s*160,26,0,6.28); ctx.fill();
        ctx.fillStyle="#fff"; ctx.font="900 28px Arial"; ctx.textAlign="center"; ctx.textBaseline="middle"; ctx.fillText(String(s+1),155,391+s*160);
        ctx.fillStyle="rgba(255,255,255,0.10)"; ctx.beginPath(); ctx.roundRect(210,350+s*160,390,82,20); ctx.fill();
        ctx.fillStyle="#f8fafc"; ctx.font="800 28px Arial"; ctx.textAlign="left"; ctx.fillText(bs[s]||("Langkah "+(s+1)),236,392+s*160);
        ctx.restore();
      }
    } else {
      ctx.fillStyle=ac; ctx.beginPath(); ctx.roundRect(210,340,300,64,32); ctx.fill();
      ctx.fillStyle="#fff"; ctx.font="900 30px Arial"; ctx.textAlign="center"; ctx.textBaseline="middle"; ctx.fillText(sc.visual_keyword||"FAKTA UTAMA",360,373);
      ctx.font="900 84px Arial"; ctx.fillText(sc.stat||"#"+(idx+1),360,540);
      ctx.fillStyle="rgba(226,232,240,0.9)"; ctx.font="700 30px Arial"; ctx.fillText((sc.bullets||[sc.label]).slice(0,2).join(" • "),360,685);
    }
  }
  ctx.restore();
  updateOverlayUI(t);
}

var curT=0, playing=false;
window.seek=function(t){ playing=false; curT=Math.max(0,Math.min(DURATION,t)); applyTime(curT); return curT; };
window.play=function(){ playing=true; }; window.pause=function(){ playing=false; };
document.getElementById("playBtn").addEventListener("click",function(){ playing=!playing; });
document.getElementById("seek").addEventListener("input",function(e){ window.seek(parseFloat(e.target.value)||0); });
window.addEventListener("resize",resize);
var IS_RECORD=new URLSearchParams(location.search).get("record")==="1";
if (IS_RECORD) document.body.classList.add("record");
resize(); applyTime(0); window.__animReady=true;
var last=performance.now();
function loop(now){ requestAnimationFrame(loop); var dt=Math.min(0.1,(now-last)/1000); last=now; if(playing){ curT+=dt; if(curT>=DURATION){curT=DURATION;playing=false;} applyTime(curT); } }
if (!IS_RECORD) requestAnimationFrame(loop);
"""


def _build_html_infografis(plan: dict) -> str:
    data_json = json.dumps(plan, ensure_ascii=False).replace("</", "<\\/")
    css = _shared_shell_css("background: #0f172a;")
    extra = '  <canvas id="cv"></canvas>\n  <div class="svg-stage" id="svgStage"></div>\n'
    scripts = (
        f'<script>\n"use strict";\nvar DATA = {data_json};\nvar DURATION = DATA.duration;\nwindow.__animReady = false;\n'
        + _shared_subtitle_js() + _shared_svg_2d_js() + _INFO_JS + "\n</script>"
    )
    return _build_stage_html(str(plan["title"]), str(plan["scenes"][0]["label"]), len(plan["scenes"]), float(plan["duration"]), css, extra, scripts)


ASPECT_RATIOS = {
    "9:16": {"turbo": (480, 854), "cap": (720, 1280), "out": (1080, 1920), "label": "Vertikal 9:16 (Shorts/TikTok/Reels)"},
    "16:9": {"turbo": (854, 480), "cap": (1280, 720), "out": (1920, 1080), "label": "Horizontal 16:9 (YouTube Landscape)"},
    "1:1": {"turbo": (480, 480), "cap": (720, 720), "out": (1080, 1080), "label": "Kotak 1:1 (Feed Instagram)"},
    "4:5": {"turbo": (480, 600), "cap": (720, 900), "out": (1080, 1350), "label": "Potret 4:5 (Feed Instagram)"},
}

CHARACTER_PRESETS: dict[str, tuple[str, str]] = {
    "nala": ("NALA (Daun Hijau)", "Karakter ceria berponco oranye dengan tunas daun hijau"),
    "raka": ("Raka (Kaus Biru)", "Pemuda ramah berkaus biru sporty & rambut hitam rapi"),
    "siti": ("Siti (Hijab Pastel)", "Host berhijab teal pastel yang hangat & ekspresif"),
    "prof": ("Prof. Adi (Lab Coat)", "Ilmuwan berkacamata, jas lab putih & rambut perak"),
    "koko": ("Koko (Topi Merah)", "Petualang energik bertopi merah & kaus kuning"),
    "robo": ("Robo-X (Futuristik)", "Robot cyan metalik dengan visor neon & antena"),
}

STYLE_GUIDES: dict[int, dict[str, str]] = {
    11: {"best_for": "Rumah, tanah sempit, tusuk sate, bangunan, jalan raya, kota, alam, hewan 3D", "avoid": "Tutorial layar HP / rumus panjang / teks statistik padat"},
    22: {"best_for": "Cerita hangat, edukasi santai di meja studio, fakta unik, perbandingan ringan", "avoid": "Denah lahan sempit 360°, jalan raya padat, atau tutorial aplikasi"},
    7: {"best_for": "Penjelasan konsep, sains, sejarah, rumus, perbandingan A vs B, langkah-langkah", "avoid": "Simulasi tata ruang arsitektur 3D atau lalu lintas mobil realistis"},
    8: {"best_for": "Psikologi, kebiasaan manusia, dialog lucu, tips sosial, motivasi & kesalahan umum", "avoid": "Denah rumah/tanah 3D atau peta detail"},
    12: {"best_for": "Angka, statistik, ekonomi, bisnis, ranking, grafik pertumbuhan & fakta data", "avoid": "Cerita fabel hewan atau simulasi fisik bangunan"},
    13: {"best_for": "Edukasi umum ramah anak & keluarga, cerita lucu sehari-hari", "avoid": "Arsitektur presisi & rumus teknik"},
    14: {"best_for": "Budaya pop, tips ringan, fakta imut, hubungan & psikologi remaja", "avoid": "Properti komersial serius & teknik mesin"},
    15: {"best_for": "Fakta hewan, alam, tips anak-anak & cerita ceria", "avoid": "Bisnis korporat & analisis lahan"},
    16: {"best_for": "Teknologi, AI, komputer, baterai, gadget, chip & masa depan", "avoid": "Sejarah kuno & resep masakan"},
    17: {"best_for": "Dongeng, sejarah, budaya dunia, alam & geografi artistik", "avoid": "Dashboard statistik padat & tutorial kode"},
    18: {"best_for": "Game, nostalgia retro, sejarah teknologi & trivia cepat", "avoid": "Analisis bisnis serius & arsitektur rumah"},
    19: {"best_for": "Edukasi anak, makanan, benda lucu & fakta ringan penuh warna", "avoid": "Data keuangan kompleks & denah lahan"},
    20: {"best_for": "Plot twist, debat pro-kontra, fakta mengejutkan & cerita aksi", "avoid": "Peta geografis detail"},
    21: {"best_for": "Negara, wisata, jalur transportasi, sejarah penjelajahan & geografi", "avoid": "Anatomi organ dalam / tutorial HP"},
    23: {"best_for": "Fakta serba bisa cepat dengan gaya berganti tiap segmen", "avoid": "Topik yang butuh 1 latar konsisten seperti denah rumah"},
    24: {"best_for": "Sebab-akibat, proses berantai, cara kerja sistem & fisika sederhana", "avoid": "Profil tokoh biografi & opini singkat"},
    25: {"best_for": "Transformasi ide, evolusi benda, konsep abstrak & metafora", "avoid": "Denah tanah & ukuran meter presisi"},
    26: {"best_for": "Pemandangan jalan, sungai, sawah, desa & perjalanan cepat", "avoid": "Tutorial langkah teks & rumus"},
    27: {"best_for": "Dongeng, cerita rakyat, sejarah & edukasi visual bertahap", "avoid": "Grafik saham / statistik padat"},
    28: {"best_for": "Kreativitas, kerajinan, konsep lipatan/struktur & fakta alam ringan", "avoid": "Simulasi lalu lintas & data keuangan"},
    29: {"best_for": "Kuliner, resep, ide UMKM makanan, kafe & proses masak", "avoid": "Antariksa & sejarah perang"},
    30: {"best_for": "Hujan, awan, iklim, lingkungan, ekosistem & energi terbarukan", "avoid": "Bisnis retail & aplikasi HP"},
    31: {"best_for": "Tantangan, level hidup, finansial bertahap & tips produktivitas", "avoid": "Denah properti presisi"},
    32: {"best_for": "Tutorial HP, cara daftar aplikasi, setting & panduan langkah demi langkah", "avoid": "Pemandangan alam, hewan & arsitektur 3D"},
    33: {"best_for": "Semua topik viral! Gambar AI khusus per kalimat suara + animasi 2.5D parallax 30fps (anti gagal)", "avoid": "Tidak ada — cocok untuk sains, properti, sejarah, bisnis, psikologi & cerita"},
    34: {"best_for": "Video dokumenter fakta nyata berbasis klip video & foto asli dari internet + riset Wikipedia/web (bukan animasi)", "avoid": "Topik fiksi murni/kartun tanpa dokumentasi foto atau video nyata di internet"},
    9: {"best_for": "Visual 3D realistis sinematik ZeroGPU (butuh waktu antrean cloud)", "avoid": "Video kilat & topik teks tutorial"},
    1: {"best_for": "Miniatur 3D isometrik artistik ZeroGPU", "avoid": "Tutorial aplikasi & produksi cepat"},
    2: {"best_for": "Adegan anime 2D artistik ZeroGPU", "avoid": "Infografis angka padat"},
    6: {"best_for": "Explainer motion graphics 2D Remotion terstruktur", "avoid": "Simulasi ruang 3D bebas"},
}


def recommend_style_for_topic(topic: str, chosen_style: int) -> dict:
    """Cek kecocokan gaya animasi dengan topik & beri rekomendasi bila kurang ideal."""
    low = (topic or "").lower()
    guide = STYLE_GUIDES.get(chosen_style, {"best_for": "Edukasi umum", "avoid": "Topik yang terlalu berbeda dari gaya"})
    rec_style = chosen_style
    reason = ""

    prop_kws = ("rumah", "tanah", "lahan", "tusuk sate", "kos", "kosan", "ruko", "bangunan", "arsitek", "denah", "jalan raya", "parkir", "jembatan", "mobil", "bus", "kuda nil", "hewan", "paus", "gajah", "gunung", "pulau", "indonesia")
    app_kws = ("aplikasi", "tutorial", "cara daftar", "cara pakai", "setting", "tombol", "menu hp", "whatsapp", "instagram", "tiktok")
    stat_kws = ("persen", "%", "inflasi", "saham", "gaji", "pajak", "statistik", "ranking", "top 10", "uang", "investasi")
    psych_kws = ("psikologi", "mental", "percaya diri", "overthinking", "kebiasaan", "komunikasi", "introvert", "stres", "bahagia", "dihargai")
    food_kws = ("masak", "resep", "kopi", "warung makan", "kuliner", "roti", "goreng", "dapur", "umkm makanan")
    weather_kws = ("hujan", "pelangi", "siklus air", "iklim", "cuaca", "awan", "penguapan", "ekosistem")
    tech_kws = ("robot", "chip", "ai ", "kecerdasan buatan", "cyber", "hacker", "komputer", "baterai", "smartphone")

    if any(k in low for k in app_kws) and chosen_style in (11, 22, 1, 9, 26, 29, 30):
        rec_style = 32
        reason = "Topik tutorial HP/aplikasi paling jelas memakai Tutorial Interaktif (mockup layar HP & tombol)."
    elif any(k in low for k in prop_kws) and chosen_style in (22, 32, 29, 30, 17, 18):
        rec_style = 11
        reason = "Topik properti/bangunan/kendaraan/hewan 3D paling cocok memakai 3D Diorama (ruang 360° & objek nyata)."
    elif any(k in low for k in stat_kws) and chosen_style in (15, 19, 27, 28, 30, 29):
        rec_style = 12
        reason = "Topik angka & keuangan paling tajam memakai Infografis (grafik, gauge & perbandingan)."
    elif any(k in low for k in psych_kws) and chosen_style in (11, 26, 29, 30, 32):
        rec_style = 8
        reason = "Topik psikologi & kebiasaan manusia sangat cocok memakai Stickman atau Cerita 3D NALA."
    elif any(k in low for k in food_kws) and chosen_style in (16, 21, 30, 32):
        rec_style = 29
        reason = "Topik makanan/UMKM paling hidup memakai gaya Dapur & UMKM."
    elif any(k in low for k in weather_kws) and chosen_style in (29, 32, 18, 20):
        rec_style = 30
        reason = "Topik cuaca/siklus alam paling akurat memakai gaya Siklus Alam."
    elif any(k in low for k in tech_kws) and chosen_style in (29, 27, 30, 17):
        rec_style = 16
        reason = "Topik teknologi/gadget paling pas memakai Robot Tech atau Infografis."

    return {
        "ok": rec_style == chosen_style,
        "recommended_style": rec_style,
        "reason": reason,
        "best_for": guide["best_for"],
        "avoid": guide["avoid"],
    }


def build_html_animation(
    draft: dict,
    word_timings: list[dict],
    total_dur: float,
    out_html_path: Path,
    mode: str = "html_whiteboard",
    require_ai: bool = False,
    aspect_ratio: str = "9:16",
    character: str = "nala",
    language: str = "id",
    guaranteed: bool = False,
) -> tuple[Path, dict]:
    """Bangun 1 file HTML mandiri untuk salah satu mode Studio Animasi.
    Jika require_ai=True, wajib dibuat khusus topik oleh AI Scene Coder + validasi Chromium
    (tanpa silent fallback ke template lokal statis).
    """
    out_html_path = Path(out_html_path)
    out_html_path.parent.mkdir(parents=True, exist_ok=True)
    ar_clean = str(aspect_ratio or "9:16").strip()
    if ar_clean not in ASPECT_RATIOS:
        ar_clean = "9:16"
    char_clean = str(character or "nala").strip().lower()
    if char_clean not in CHARACTER_PRESETS:
        char_clean = "nala"
    lang_clean = str(language or "id").strip().lower()
    if lang_clean not in ("id", "en", "zh", "ja"):
        lang_clean = "id"
    plan = plan_html_scenes(
        draft, word_timings, total_dur,
        mode=mode, skip_llm=require_ai,
        aspect_ratio=ar_clean, character=char_clean, language=lang_clean,
    )

    if mode == "html_hybrid_25d":
        from .hybrid_25d import build_hybrid_25d_html
        return build_hybrid_25d_html(plan, out_html_path, out_dir=out_html_path.parent)

    if require_ai:
        from .ai_scene_coder import generate_validated_bespoke_html
        return generate_validated_bespoke_html(
            mode,
            plan,
            out_html_path,
            max_attempts=3,
            allow_fallback=True,
            allow_provider_fallback=guaranteed,
        )

    if mode.startswith("tpl_"):
        from .html_templates import build_template_pack_html
        build_template_pack_html(mode, plan, out_html_path)
        return out_html_path, plan

    if mode in ("html_diorama", "html_nala_3d"):
        html_src = _build_html_diorama(plan)
    elif mode == "html_stickman":
        html_src = _build_html_stickman(plan)
    elif mode == "html_infografis":
        html_src = _build_html_infografis(plan)
    else:
        html_src = _build_html_whiteboard(plan)

    out_html_path.write_text(html_src, encoding="utf-8")
    return out_html_path, plan


def resolve_html_render_profile(mode: str, preset: str, aspect_ratio: str = "9:16") -> dict:
    """Profil render Studio Animasi: turbo (480p cepat, 2 worker anti macet) / fast (720p) / balanced (1080p) / ultra."""
    p = (preset or "balanced").strip().lower()
    ar_key = str(aspect_ratio or "9:16").strip()
    ar_cfg = ASPECT_RATIOS.get(ar_key, ASPECT_RATIOS["9:16"])
    if ar_key not in ASPECT_RATIOS:
        ar_key = "9:16"
    turbo_w, turbo_h = ar_cfg["turbo"]
    cap_w, cap_h = ar_cfg["cap"]
    hd_w, hd_h = ar_cfg["out"]
    if mode in ("html_diorama", "html_nala_3d"):
        if p == "turbo":
            return {"render_mode": "3d", "aspect_ratio": ar_key, "workers": 2, "fast_flag": True, "cap_w": turbo_w, "cap_h": turbo_h, "cap_fps": 24, "pr": 0.85, "out_w": turbo_w, "out_h": turbo_h, "out_fps": 30, "jpeg_q": 84, "crf": 23}
        if p == "fast":
            return {"render_mode": "3d", "aspect_ratio": ar_key, "workers": 2, "fast_flag": True, "cap_w": cap_w, "cap_h": cap_h, "cap_fps": 30, "pr": 1.0, "out_w": cap_w, "out_h": cap_h, "out_fps": 30, "jpeg_q": 88, "crf": 21}
        if p == "ultra":
            return {"render_mode": "3d", "aspect_ratio": ar_key, "workers": 2, "fast_flag": False, "cap_w": hd_w, "cap_h": hd_h, "cap_fps": 30, "pr": 1.0, "out_w": hd_w, "out_h": hd_h, "out_fps": 30, "jpeg_q": 94, "crf": 18}
        return {"render_mode": "3d", "aspect_ratio": ar_key, "workers": 2, "fast_flag": True, "cap_w": cap_w, "cap_h": cap_h, "cap_fps": 30, "pr": 1.0, "out_w": hd_w, "out_h": hd_h, "out_fps": 30, "jpeg_q": 92, "crf": 19}
    if p == "turbo":
        return {"render_mode": "2d", "aspect_ratio": ar_key, "workers": 2, "fast_flag": True, "cap_w": turbo_w, "cap_h": turbo_h, "cap_fps": 24, "pr": 0.85, "out_w": turbo_w, "out_h": turbo_h, "out_fps": 30, "jpeg_q": 84, "crf": 23}
    if p == "fast":
        return {"render_mode": "2d", "aspect_ratio": ar_key, "workers": 3, "fast_flag": False, "cap_w": cap_w, "cap_h": cap_h, "cap_fps": 30, "pr": 1.0, "out_w": cap_w, "out_h": cap_h, "out_fps": 30, "jpeg_q": 88, "crf": 21}
    if p == "ultra":
        return {"render_mode": "2d", "aspect_ratio": ar_key, "workers": 2, "fast_flag": False, "cap_w": cap_w, "cap_h": cap_h, "cap_fps": 60, "pr": 1.0, "out_w": hd_w, "out_h": hd_h, "out_fps": 60, "jpeg_q": 94, "crf": 18}
    return {"render_mode": "2d", "aspect_ratio": ar_key, "workers": 3, "fast_flag": False, "cap_w": cap_w, "cap_h": cap_h, "cap_fps": 30, "pr": 1.0, "out_w": hd_w, "out_h": hd_h, "out_fps": 30, "jpeg_q": 92, "crf": 19}


def assemble_html_studio_short(
    draft: dict,
    out_dir: Path,
    narration_path: Path,
    word_timings: list[dict],
    final_video_path: Path,
    mode: str = "html_whiteboard",
    preset: str = "balanced",
    aspect_ratio: str = "9:16",
    character: str = "nala",
    thumb_theme: str = "auto",
    language: str = "id",
) -> dict:
    """Bangun animation.html -> rekam MP4 >=30fps -> buat thumbnail viral -> mix audio."""
    node = shutil.which("node")
    ffmpeg = shutil.which("ffmpeg")
    if not node or not ffmpeg:
        raise RuntimeError("Node.js dan FFmpeg diperlukan untuk merekam animasi ke MP4.")
    if not RECORDER_SCRIPT.exists():
        raise RuntimeError(f"Skrip perekam tidak ditemukan: {RECORDER_SCRIPT}")

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    final_video_path = Path(final_video_path)
    final_video_path.parent.mkdir(parents=True, exist_ok=True)

    ar_clean = str(aspect_ratio or "9:16").strip()
    if ar_clean not in ASPECT_RATIOS:
        ar_clean = "9:16"
    char_clean = str(character or "nala").strip().lower()
    if char_clean not in CHARACTER_PRESETS:
        char_clean = "nala"
    lang_clean = str(language or "id").strip().lower()
    if lang_clean not in ("id", "en", "zh", "ja"):
        lang_clean = "id"
    prof = resolve_html_render_profile(mode, preset, aspect_ratio=ar_clean)
    audio_dur = _probe_duration(Path(narration_path))
    if audio_dur <= 1.0:
        script_txt = str((draft.get("script_data") or {}).get("script") or draft.get("title") or "")
        audio_dur = max(6.0, len(script_txt.split()) / 2.6)
    total_dur = audio_dur + 0.35

    html_path = out_dir / "animation.html"
    _, plan = build_html_animation(
        draft, word_timings, total_dur, html_path,
        mode=mode, require_ai=True, aspect_ratio=ar_clean, character=char_clean, language=lang_clean,
        guaranteed=True,
    )
    cover_path = out_dir / "cover.jpg"
    print(
        f"[HTML Studio] Mode={mode} | rasio={ar_clean} | tokoh={char_clean} | bespoke_ai={plan.get('bespoke_ai', False)} ({plan.get('ai_coder_model', '-')}) | "
        f"{len(plan['scenes'])} beat visual | "
        f"{prof['cap_w']}x{prof['cap_h']}@{prof['cap_fps']} -> {prof['out_w']}x{prof['out_h']}@{prof['out_fps']} "
        f"(w={prof['workers']}, q={prof['jpeg_q']}, crf={prof['crf']}) | {total_dur:.2f}s",
        flush=True,
    )

    # Pilih momen puncak mid-beat (utamakan beat 1/2 yang zoom-in bersih pada objek utama) untuk hero frame cover
    peak_time = min(max(1.0, total_dur * 0.28), max(1.0, total_dur - 1.0))
    if len(plan["scenes"]) >= 2:
        mid_sc = plan["scenes"][1]
        peak_time = min(total_dur - 0.8, float(mid_sc["start"]) + float(mid_sc["dur"]) * 0.55)
    elif plan["scenes"]:
        mid_sc = plan["scenes"][0]
        peak_time = min(total_dur - 0.5, float(mid_sc["start"]) + float(mid_sc["dur"]) * 0.58)

    with tempfile.TemporaryDirectory() as tmp:
        raw_mp4 = Path(tmp) / "raw_html.mp4"
        raw_cover = Path(tmp) / "raw_cover.jpg"
        rec_cmd = [
            node, str(RECORDER_SCRIPT),
            "--html", str(html_path.resolve()),
            "--out", str(raw_mp4.resolve()),
            "--cover", str(raw_cover.resolve()),
            "--width", str(prof["cap_w"]),
            "--height", str(prof["cap_h"]),
            "--fps", str(prof["cap_fps"]),
            "--out-width", str(prof["out_w"]),
            "--out-height", str(prof["out_h"]),
            "--out-fps", str(prof["out_fps"]),
            "--render-mode", prof["render_mode"],
            "--workers", str(prof["workers"]),
            "--pr", f"{prof['pr']:.2f}",
            "--jpeg-quality", str(prof.get("jpeg_q", 92)),
            "--crf", str(prof.get("crf", 19)),
            "--duration", f"{total_dur:.3f}",
            "--cover-time", f"{peak_time:.2f}",
        ]
        if prof["fast_flag"]:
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

        # Thumbnail Viral YouTube Shorts / TikTok penuh warna di atas frame hero bersih
        best_stat = next((s.get("stat", "") for s in plan["scenes"] if s.get("stat")), "")
        tt_raw = str(thumb_theme or "auto").strip().lower()
        chosen_theme_idx = int(tt_raw) if tt_raw.isdigit() else None
        try:
            generate_viral_thumbnail(
                raw_cover if raw_cover.exists() else None,
                cover_path,
                title=plan["title"],
                topic=plan["topic"],
                script_data=draft.get("script_data"),
                stat_hint=best_stat,
                thumb_meta=plan.get("thumb_meta"),
                aspect_ratio=ar_clean,
                theme_index=chosen_theme_idx,
                language=lang_clean,
            )
            print(f"[HTML Studio] Thumbnail viral dibuat -> {cover_path.name}", flush=True)
        except Exception as thumb_exc:
            print(f"[HTML Studio] Fallback salin raw cover ({thumb_exc})", flush=True)
            if raw_cover.exists():
                shutil.copy2(raw_cover, cover_path)

        # Mix audio: narasi utama + BGM lembut + whoosh halus (maks 10 cut merata)
        assets = ensure_audio_assets()
        bgm_path = assets.get("bgm")
        whoosh_path = assets.get("whoosh")
        all_cuts = [int(s["start"] * 1000) for s in plan["scenes"][1:]]
        if len(all_cuts) > 10:
            step = len(all_cuts) / 10.0
            cut_ms = [all_cuts[int(i * step)] for i in range(10)]
        else:
            cut_ms = all_cuts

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
            for wi, dms in enumerate(cut_ms):
                fc.append(f"[{next_idx}:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.11,adelay={dms}|{dms}[aw{wi}]")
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
        "aspect_ratio": ar_clean,
        "world": plan["world"],
        "resolution": f"{prof['out_w']}x{prof['out_h']}",
        "fps": prof["out_fps"],
        "scenes": len(plan["scenes"]),
        "duration_seconds": round(_probe_duration(final_video_path) or total_dur, 2),
    }
