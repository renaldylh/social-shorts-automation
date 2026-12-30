"""Pure-Code Stickman & Whiteboard Video Director Engine ($0 API Gambar/Video).

Terinspirasi dari arsitektur Code Engine `doorlessai/stickman-video-director` (B9 Whiteboard &
B1 Minimal Stickman) dipadukan dengan standar delivery `davidalfasunarna/3d-engineering-video`:
  - Style 7 (`whiteboard`): Kanvas putih hangat #FEFEFC, antrean pena `SerialPen`
    (peak_simultaneous_writing == 1), goresan polyline halus + ujung stylus aktif, dan
    marquee biru 8-handle saat jeda antar-beat.
  - Style 8 (`stickman`): Karakter stickman 2D ekspresif (kedip mata, lip-sync bicara mengikuti
    word_timings, 8 pose tubuh), line boil autentik 8fps (seed = frame // 3), pergantian panggung
    terang (#FAF9F6) / gelap (#111827), serta properti diagram kontekstual per beat.
  - Card Captions safe-zone 68% tinggi layar (1-2 kata per kartu, pop-in 3 frame, highlight kata
    aktif kuning/merah), bebas tertutup tombol UI bawah TikTok/Shorts (20%).
  - Streaming langsung RGB24 ke FFmpeg stdin (tanpa ratusan PNG sementara) + tagging warna
    BT.709 eksplisit (`-colorspace bt709 -color_primaries bt709 -color_trc bt709`).
"""

from __future__ import annotations

import math
import random
import subprocess
import time
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageFont

from .config import ROOT
from .remotion_bridge import extract_cover_frame, resolve_preset
from .subtitles import extract_word_timestamps, make_karaoke_ass, make_srt, split_phrases
from .video import _duration, find_font

# Palet B9 Whiteboard
WB_BG = (254, 254, 252)      # #FEFEFC warm paper
WB_INK = (22, 22, 22)        # #161616
WB_RED = (184, 41, 36)       # #B82924 emphasis
WB_BLUE = (74, 134, 232)     # #4A86E8 selection marquee / highlight
WB_GRAY = (112, 118, 128)
WB_CAP_TEXT = (86, 86, 86)   # #565656 quiet rounded caption
WB_HANDLE_INK = (49, 72, 103)

# Palet B1 Minimal Stickman
SM_LIGHT_BG = (250, 249, 246)
SM_LIGHT_INK = (20, 24, 33)
SM_DARK_BG = (17, 24, 39)
SM_DARK_INK = (248, 250, 252)
SM_YELLOW = (250, 204, 21)
SM_RED = (239, 68, 68)
SM_CYAN = (56, 189, 248)
SM_GREEN = (34, 197, 94)

_FONT_CACHE: dict[tuple[int, bool], ImageFont.FreeTypeFont] = {}


def _get_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    key = (int(size), bold)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    candidates = [
        ROOT / "remotion_engine" / "public" / "fonts" / ("PlusJakartaSans-ExtraBold.ttf" if bold else "PlusJakartaSans-Bold.ttf"),
        ROOT / "remotion_engine" / "public" / "fonts" / "SpaceGrotesk-Bold.ttf",
    ]
    for p in candidates:
        if p.exists():
            try:
                f = ImageFont.truetype(str(p), size)
                _FONT_CACHE[key] = f
                return f
            except Exception:
                pass
    try:
        f = ImageFont.truetype(find_font(), size)
    except Exception:
        f = ImageFont.load_default()
    _FONT_CACHE[key] = f
    return f


def _clamp(x: float, a: float = 0.0, b: float = 1.0) -> float:
    return max(a, min(b, x))


def _ease_in_out(u: float) -> float:
    u = _clamp(u)
    return 4 * u * u * u if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2


def _ease_out_back(u: float) -> float:
    u = _clamp(u)
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * ((u - 1) ** 3) + c1 * ((u - 1) ** 2)


def _arc_pts(cx: float, cy: float, rx: float, ry: float, deg0: float, deg1: float, n: int = 18) -> list[tuple[float, float]]:
    return [
        (
            cx + math.cos(math.radians(deg0 + (deg1 - deg0) * (i / n))) * rx,
            cy + math.sin(math.radians(deg0 + (deg1 - deg0) * (i / n))) * ry,
        )
        for i in range(n + 1)
    ]


def _wobble_pts(
    pts: list[tuple[float, float]],
    seed: int,
    amp: float = 1.8,
) -> list[tuple[float, float]]:
    if amp <= 0.05 or len(pts) < 2:
        return pts
    rng = random.Random(seed)
    return [(x + rng.uniform(-amp, amp), y + rng.uniform(-amp, amp)) for (x, y) in pts]


def _polyline_length(pts: list[tuple[float, float]]) -> float:
    total = 0.0
    for i in range(len(pts) - 1):
        total += math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])
    return max(1.0, total)


def _partial_polyline(pts: list[tuple[float, float]], frac: float) -> tuple[list[tuple[float, float]], tuple[float, float] | None]:
    frac = _clamp(frac)
    if frac <= 0.0 or not pts:
        return [], None
    if frac >= 0.999:
        return pts, pts[-1]
    target = _polyline_length(pts) * frac
    out = [pts[0]]
    acc = 0.0
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        seg = math.hypot(x1 - x0, y1 - y0)
        if acc + seg >= target:
            t = (target - acc) / max(1e-5, seg)
            tip = (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)
            out.append(tip)
            return out, tip
        out.append((x1, y1))
        acc += seg
    return out, out[-1]


def _draw_thick_line(draw: ImageDraw.ImageDraw, pts: list[tuple[float, float]], color: tuple[int, int, int], width: int) -> None:
    if len(pts) < 2:
        return
    draw.line(pts, fill=color, width=max(1, width), joint="curve")
    r = max(1, width // 2)
    x0, y0 = pts[0]
    x1, y1 = pts[-1]
    draw.ellipse((x0 - r, y0 - r, x0 + r, y0 + r), fill=color)
    draw.ellipse((x1 - r, y1 - r, x1 + r, y1 + r), fill=color)


class SerialPen:
    """Antrean pena tunggal B9 (`peak_simultaneous_writing == 1`).
    Semua stroke digambar satu per satu secara berurutan dengan durasi proporsional panjang garis.
    """

    def __init__(self) -> None:
        self.strokes: list[tuple[list[tuple[float, float]], tuple[int, int, int], int]] = []

    def add(self, pts: list[tuple[float, float]], color: tuple[int, int, int] = WB_INK, width: int = 5) -> None:
        if len(pts) >= 2:
            self.strokes.append((pts, color, width))

    def render(self, draw: ImageDraw.ImageDraw, progress: float, wobble_seed: int | None = None, show_pen: bool = True) -> None:
        if not self.strokes:
            return
        lengths = [_polyline_length(p) for (p, _c, _w) in self.strokes]
        total_len = sum(lengths) or 1.0
        draw_budget = total_len * _ease_in_out(_clamp(progress))

        drawn = 0.0
        tip: tuple[float, float] | None = None
        for idx, ((pts, color, width), seg_len) in enumerate(zip(self.strokes, lengths)):
            if drawn >= draw_budget:
                break
            local_frac = _clamp((draw_budget - drawn) / max(1.0, seg_len))
            sub, cur_tip = _partial_polyline(pts, local_frac)
            if wobble_seed is not None:
                sub = _wobble_pts(sub, wobble_seed + idx * 31, amp=0.9)
            if len(sub) >= 2:
                _draw_thick_line(draw, sub, color, width)
                tip = cur_tip
            drawn += seg_len

        if show_pen and tip is not None and 0.01 < progress < 0.99:
            tx, ty = tip
            # Gambar stylus / pena sederhana mengikuti ujung goresan aktif
            draw.polygon(
                [(tx, ty), (tx + 12, ty - 28), (tx + 24, ty - 22)],
                fill=(45, 55, 72),
            )
            draw.polygon(
                [(tx + 12, ty - 28), (tx + 54, ty - 110), (tx + 68, ty - 102), (tx + 24, ty - 22)],
                fill=WB_BLUE,
                outline=WB_INK,
            )
            draw.ellipse((tx - 4, ty - 4, tx + 4, ty + 4), fill=WB_RED)


def _motif_from_illustration(ill: str, headline: str = "") -> str:
    s = f"{ill} {headline}".lower()
    if any(k in s for k in ["brain", "otak", "memory", "doorway", "lupa"]):
        return "brain"
    if any(k in s for k in ["pipe", "water", "kloset", "air", "kolam", "hujan", "ice"]):
        return "water_pipe"
    if any(k in s for k in ["gear", "engine", "mesin", "motor", "mobil", "asphalt", "clock", "turbin"]):
        return "gear"
    if any(k in s for k in ["globe", "world", "jepang", "japan", "indo", "europe", "egypt", "negara", "pulau", "dunia"]):
        return "globe"
    if any(k in s for k in ["rocket", "roket", "plane", "pesawat", "terbang", "launch"]):
        return "rocket"
    if any(k in s for k in ["heart", "jantung", "darah", "dna", "cell", "bio"]):
        return "heart"
    if any(k in s for k in ["battery", "baterai", "listrik", "petir", "lightning", "phone", "hp", "chip"]):
        return "battery"
    if any(k in s for k in ["cat", "kucing", "owl", "burung", "ant", "hewan"]):
        return "cat"
    if any(k in s for k in ["money", "uang", "chart", "persen", "stat", "ekonomi"]):
        return "chart"
    if any(k in s for k in ["shield", "warning", "bahaya", "mitos", "segel", "racun"]):
        return "shield"
    return "lightbulb"


def _build_motif_strokes(motif: str, cx: float, cy: float, r: float, ink: tuple[int, int, int], accent: tuple[int, int, int], w: int) -> list[tuple[list[tuple[float, float]], tuple[int, int, int], int]]:
    """Kembalikan daftar polyline terstruktur untuk ikon/diagram edukasi."""
    st: list[tuple[list[tuple[float, float]], tuple[int, int, int], int]] = []
    if motif == "brain":
        st.append((_arc_pts(cx - r * 0.24, cy, r * 0.38, r * 0.48, 60, 300, 18), ink, w))
        st.append((_arc_pts(cx + r * 0.24, cy, r * 0.38, r * 0.48, -120, 120, 18), ink, w))
        st.append(([(cx, cy - r * 0.42), (cx, cy + r * 0.42)], accent, max(3, w - 1)))
        for dy in (-0.2, 0.05, 0.26):
            st.append((_arc_pts(cx - r * 0.28, cy + r * dy, r * 0.16, r * 0.10, 0, 180, 10), accent, max(2, w - 2)))
            st.append((_arc_pts(cx + r * 0.28, cy + r * dy, r * 0.16, r * 0.10, 0, 180, 10), accent, max(2, w - 2)))
    elif motif == "water_pipe":
        # Pipa leher angsa (S-trap)
        pipe_top = [(cx - r * 0.72, cy - r * 0.55), (cx - r * 0.72, cy + r * 0.25)]
        u_curve = _arc_pts(cx - r * 0.30, cy + r * 0.25, r * 0.42, r * 0.36, 180, 0, 16)
        n_curve = _arc_pts(cx + r * 0.35, cy - r * 0.08, r * 0.23, r * 0.28, 180, 360, 14)
        st.append((pipe_top + u_curve, ink, w + 2))
        st.append(([(cx + r * 0.12, cy + r * 0.25), (cx + r * 0.12, cy - r * 0.08)] + n_curve + [(cx + r * 0.58, cy + r * 0.45)], ink, w + 2))
        # Gelombang segel air
        water = [(cx - r * 0.62 + i * (r * 0.13), cy + r * 0.22 + math.sin(i * 1.6) * r * 0.06) for i in range(6)]
        st.append((water, WB_BLUE, w))
        st.append(([(cx + r * 0.42, cy - r * 0.45), (cx + r * 0.68, cy - r * 0.45)], accent, max(3, w - 1)))
    elif motif == "gear":
        teeth = 8
        pts = []
        for i in range(teeth * 4 + 1):
            ang = (i / (teeth * 4)) * 2 * math.pi
            rad = r * (0.72 if (i % 4 in (1, 2)) else 0.56)
            pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
        st.append((pts, ink, w))
        st.append((_arc_pts(cx, cy, r * 0.24, r * 0.24, 0, 360, 18), accent, w))
        st.append(([(cx - r * 0.14, cy), (cx + r * 0.14, cy)], accent, max(2, w - 2)))
    elif motif == "globe":
        st.append((_arc_pts(cx, cy, r * 0.62, r * 0.62, 0, 360, 26), ink, w))
        st.append((_arc_pts(cx, cy, r * 0.28, r * 0.62, 0, 360, 22), WB_BLUE, max(2, w - 2)))
        st.append(([(cx - r * 0.62, cy), (cx + r * 0.62, cy)], WB_BLUE, max(2, w - 2)))
        st.append(([(cx - r * 0.54, cy - r * 0.30), (cx + r * 0.54, cy - r * 0.30)], WB_BLUE, max(2, w - 2)))
        st.append(([(cx - r * 0.54, cy + r * 0.30), (cx + r * 0.54, cy + r * 0.30)], WB_BLUE, max(2, w - 2)))
        # Pin lokasi merah
        st.append((_arc_pts(cx + r * 0.22, cy - r * 0.22, r * 0.14, r * 0.14, 0, 360, 14), accent, w))
    elif motif == "rocket":
        st.append(([(cx, cy - r * 0.72), (cx + r * 0.28, cy - r * 0.20), (cx + r * 0.28, cy + r * 0.36), (cx - r * 0.28, cy + r * 0.36), (cx - r * 0.28, cy - r * 0.20), (cx, cy - r * 0.72)], ink, w))
        st.append(([(cx - r * 0.28, cy + r * 0.14), (cx - r * 0.52, cy + r * 0.44), (cx - r * 0.28, cy + r * 0.36)], accent, w))
        st.append(([(cx + r * 0.28, cy + r * 0.14), (cx + r * 0.52, cy + r * 0.44), (cx + r * 0.28, cy + r * 0.36)], accent, w))
        st.append((_arc_pts(cx, cy - r * 0.08, r * 0.12, r * 0.12, 0, 360, 14), WB_BLUE, w))
        st.append(([(cx - r * 0.14, cy + r * 0.40), (cx, cy + r * 0.74), (cx + r * 0.14, cy + r * 0.40)], accent, w))
    elif motif == "heart":
        heart_pts = []
        for i in range(36):
            t = (i / 35) * 2 * math.pi
            hx = 16 * (math.sin(t) ** 3)
            hy = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
            heart_pts.append((cx + hx * (r * 0.036), cy + hy * (r * 0.036)))
        st.append((heart_pts, accent, w))
        st.append(([(cx - r * 0.70, cy), (cx - r * 0.25, cy), (cx - r * 0.12, cy - r * 0.28), (cx + r * 0.08, cy + r * 0.26), (cx + r * 0.22, cy), (cx + r * 0.70, cy)], ink, max(3, w - 1)))
    elif motif == "battery":
        st.append(([(cx - r * 0.34, cy - r * 0.48), (cx + r * 0.34, cy - r * 0.48), (cx + r * 0.34, cy + r * 0.52), (cx - r * 0.34, cy + r * 0.52), (cx - r * 0.34, cy - r * 0.48)], ink, w))
        st.append(([(cx - r * 0.14, cy - r * 0.48), (cx - r * 0.14, cy - r * 0.60), (cx + r * 0.14, cy - r * 0.60), (cx + r * 0.14, cy - r * 0.48)], ink, w))
        st.append(([(cx + r * 0.06, cy - r * 0.26), (cx - r * 0.14, cy + r * 0.04), (cx + r * 0.04, cy + r * 0.04), (cx - r * 0.08, cy + r * 0.34)], accent, w + 1))
    elif motif == "cat":
        st.append((_arc_pts(cx, cy + r * 0.08, r * 0.44, r * 0.38, 0, 360, 22), ink, w))
        st.append(([(cx - r * 0.36, cy - r * 0.16), (cx - r * 0.42, cy - r * 0.58), (cx - r * 0.12, cy - r * 0.30)], ink, w))
        st.append(([(cx + r * 0.36, cy - r * 0.16), (cx + r * 0.42, cy - r * 0.58), (cx + r * 0.12, cy - r * 0.30)], ink, w))
        st.append(([(cx - r * 0.28, cy + r * 0.10), (cx - r * 0.64, cy + r * 0.04)], accent, max(2, w - 2)))
        st.append(([(cx + r * 0.28, cy + r * 0.10), (cx + r * 0.64, cy + r * 0.04)], accent, max(2, w - 2)))
        st.append((_arc_pts(cx - r * 0.16, cy, r * 0.05, r * 0.05, 0, 360, 10), ink, max(2, w - 1)))
        st.append((_arc_pts(cx + r * 0.16, cy, r * 0.05, r * 0.05, 0, 360, 10), ink, max(2, w - 1)))
    elif motif == "chart":
        st.append(([(cx - r * 0.58, cy - r * 0.52), (cx - r * 0.58, cy + r * 0.50), (cx + r * 0.64, cy + r * 0.50)], ink, w))
        st.append(([(cx - r * 0.44, cy + r * 0.32), (cx - r * 0.16, cy + r * 0.08), (cx + r * 0.08, cy + r * 0.18), (cx + r * 0.48, cy - r * 0.36)], accent, w + 1))
        st.append(([(cx + r * 0.30, cy - r * 0.36), (cx + r * 0.48, cy - r * 0.36), (cx + r * 0.48, cy - r * 0.18)], accent, w))
    elif motif == "shield":
        st.append(([(cx, cy - r * 0.60), (cx + r * 0.50, cy - r * 0.36), (cx + r * 0.42, cy + r * 0.16), (cx, cy + r * 0.62), (cx - r * 0.42, cy + r * 0.16), (cx - r * 0.50, cy - r * 0.36), (cx, cy - r * 0.60)], ink, w))
        st.append(([(cx - r * 0.20, cy + r * 0.02), (cx - r * 0.04, cy + r * 0.20), (cx + r * 0.24, cy - r * 0.18)], accent, w + 1))
    else:  # lightbulb
        st.append((_arc_pts(cx, cy - r * 0.14, r * 0.42, r * 0.42, 130, 410, 22), ink, w))
        st.append(([(cx - r * 0.20, cy + r * 0.20), (cx - r * 0.16, cy + r * 0.42), (cx + r * 0.16, cy + r * 0.42), (cx + r * 0.20, cy + r * 0.20)], ink, w))
        st.append(([(cx - r * 0.14, cy + r * 0.54), (cx + r * 0.14, cy + r * 0.54)], ink, w))
        for deg in (-90, -140, -40, 0, 180):
            rad = math.radians(deg)
            st.append(([(cx + math.cos(rad) * r * 0.54, cy - r * 0.14 + math.sin(rad) * r * 0.54), (cx + math.cos(rad) * r * 0.72, cy - r * 0.14 + math.sin(rad) * r * 0.72)], accent, max(3, w - 1)))
    return st


def _pose_from_mood(mood: str, layout: str) -> str:
    m = (mood or "").lower()
    lay = (layout or "").lower()
    if lay == "hook_burst" or m == "shocked":
        return "shocked"
    if lay == "twist_reveal" or m == "eureka":
        return "celebrating"
    if lay == "split_comparison":
        return "comparing"
    if m == "thinking":
        return "thinking"
    if m == "curious":
        return "curious"
    if m in ("happy", "travel"):
        return "celebrating"
    if m == "explaining":
        return "pointing"
    return "explaining"


def _add_stickman_strokes(
    pen: SerialPen,
    cx: float,
    base_y: float,
    scale: float,
    pose: str,
    ink: tuple[int, int, int],
    accent: tuple[int, int, int],
    lw: int,
    t: float = 0.0,
    is_speaking: bool = False,
    blink: bool = False,
    wobble_seed: int | None = None,
) -> None:
    """Gambar karakter stickman ekspresif (kepala, mata berkedip, alis, mulut lip-sync, 8 pose)."""
    head_r = 44 * scale
    head_cy = base_y - 235 * scale + math.sin(t * 3.2) * (3.0 * scale)
    neck_y = head_cy + head_r
    hip_y = base_y - 102 * scale
    sh_y = neck_y + 22 * scale
    sway = math.sin(t * 2.4) * (4.0 * scale)

    def _p(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
        return _wobble_pts(pts, wobble_seed, amp=1.5 * scale) if wobble_seed is not None else pts

    # Kepala
    pen.add(_p(_arc_pts(cx + sway * 0.4, head_cy, head_r, head_r * 0.96, 0, 360, 24)), ink, lw)

    # Torso
    pen.add(_p([(cx + sway * 0.2, neck_y), (cx, hip_y)]), ink, lw)

    # Kaki
    if pose == "celebrating":
        pen.add(_p([(cx, hip_y), (cx - 42 * scale, base_y - 45 * scale), (cx - 56 * scale, base_y)]), ink, lw)
        pen.add(_p([(cx, hip_y), (cx + 42 * scale, base_y - 45 * scale), (cx + 56 * scale, base_y)]), ink, lw)
    elif pose == "shocked":
        pen.add(_p([(cx, hip_y), (cx - 48 * scale, base_y - 34 * scale), (cx - 32 * scale, base_y)]), ink, lw)
        pen.add(_p([(cx, hip_y), (cx + 48 * scale, base_y - 34 * scale), (cx + 32 * scale, base_y)]), ink, lw)
    else:
        pen.add(_p([(cx, hip_y), (cx - 30 * scale, base_y)]), ink, lw)
        pen.add(_p([(cx, hip_y), (cx + 30 * scale, base_y)]), ink, lw)

    # Lengan (8 pose dinamis)
    gesture = math.sin(t * 5.0) * (10 * scale)
    if pose == "celebrating":
        pen.add(_p([(cx, sh_y), (cx - 56 * scale, sh_y - 26 * scale), (cx - 72 * scale, sh_y - 82 * scale + gesture)]), ink, lw)
        pen.add(_p([(cx, sh_y), (cx + 56 * scale, sh_y - 26 * scale), (cx + 72 * scale, sh_y - 82 * scale - gesture)]), ink, lw)
    elif pose == "shocked":
        pen.add(_p([(cx, sh_y), (cx - 64 * scale, head_cy + 16 * scale), (cx - 44 * scale, head_cy - 10 * scale)]), ink, lw)
        pen.add(_p([(cx, sh_y), (cx + 64 * scale, head_cy + 16 * scale), (cx + 44 * scale, head_cy - 10 * scale)]), ink, lw)
    elif pose == "thinking":
        pen.add(_p([(cx, sh_y), (cx - 46 * scale, sh_y + 38 * scale), (cx + 8 * scale, sh_y + 42 * scale)]), ink, lw)
        pen.add(_p([(cx, sh_y), (cx + 44 * scale, sh_y + 12 * scale), (cx + 18 * scale, head_cy + 36 * scale)]), ink, lw)
    elif pose == "pointing":
        pen.add(_p([(cx, sh_y), (cx - 42 * scale, sh_y + 44 * scale)]), ink, lw)
        pen.add(_p([(cx, sh_y), (cx + 58 * scale, sh_y - 18 * scale + gesture * 0.6), (cx + 102 * scale, sh_y - 52 * scale + gesture * 0.6)]), ink, lw)
    elif pose == "comparing":
        pen.add(_p([(cx, sh_y), (cx - 74 * scale, sh_y - 8 * scale + gesture * 0.5)]), ink, lw)
        pen.add(_p([(cx, sh_y), (cx + 74 * scale, sh_y - 8 * scale - gesture * 0.5)]), ink, lw)
    elif pose == "curious":
        pen.add(_p([(cx, sh_y), (cx - 48 * scale, sh_y + 40 * scale)]), ink, lw)
        pen.add(_p([(cx, sh_y), (cx + 48 * scale, sh_y - 10 * scale), (cx + 26 * scale, head_cy - 28 * scale)]), ink, lw)
    else:  # explaining
        pen.add(_p([(cx, sh_y), (cx - 56 * scale, sh_y + 16 * scale + gesture * 0.4), (cx - 76 * scale, sh_y - 12 * scale + gesture * 0.4)]), ink, lw)
        pen.add(_p([(cx, sh_y), (cx + 58 * scale, sh_y + 10 * scale - gesture * 0.5), (cx + 86 * scale, sh_y - 26 * scale - gesture * 0.5)]), ink, lw)

    # Ekspresi wajah (mata + alis + mulut lip-sync)
    ex_off = 15 * scale
    ey = head_cy - 6 * scale
    hx = cx + sway * 0.4
    if blink:
        pen.add([(hx - ex_off - 6 * scale, ey), (hx - ex_off + 6 * scale, ey)], ink, max(2, lw - 2))
        pen.add([(hx + ex_off - 6 * scale, ey), (hx + ex_off + 6 * scale, ey)], ink, max(2, lw - 2))
    else:
        pen.add(_arc_pts(hx - ex_off, ey, 4 * scale, 4.5 * scale, 0, 360, 10), ink, max(3, lw - 1))
        pen.add(_arc_pts(hx + ex_off, ey, 4 * scale, 4.5 * scale, 0, 360, 10), ink, max(3, lw - 1))

    # Alis ekspresif
    if pose == "shocked":
        pen.add([(hx - ex_off - 7 * scale, ey - 16 * scale), (hx - ex_off + 7 * scale, ey - 20 * scale)], ink, max(2, lw - 3))
        pen.add([(hx + ex_off - 7 * scale, ey - 20 * scale), (hx + ex_off + 7 * scale, ey - 16 * scale)], ink, max(2, lw - 3))
    elif pose in ("curious", "thinking"):
        pen.add([(hx - ex_off - 7 * scale, ey - 13 * scale), (hx - ex_off + 7 * scale, ey - 15 * scale)], ink, max(2, lw - 3))
        pen.add([(hx + ex_off - 7 * scale, ey - 19 * scale), (hx + ex_off + 7 * scale, ey - 12 * scale)], ink, max(2, lw - 3))

    # Mulut sinkron bicara (lip-sync)
    my = head_cy + 16 * scale
    if is_speaking:
        open_ry = (5 + 6 * abs(math.sin(t * 17.0))) * scale
        pen.add(_arc_pts(hx, my, 10 * scale, open_ry, 0, 360, 12), accent if pose == "shocked" else ink, max(2, lw - 2))
    elif pose == "shocked":
        pen.add(_arc_pts(hx, my + 2 * scale, 8 * scale, 10 * scale, 0, 360, 12), accent, max(2, lw - 2))
    elif pose == "celebrating":
        pen.add(_arc_pts(hx, my - 2 * scale, 14 * scale, 9 * scale, 15, 165, 12), ink, max(2, lw - 2))
    else:
        pen.add([(hx - 10 * scale, my), (hx + 10 * scale, my + (3 if pose == "curious" else 0) * scale)], ink, max(2, lw - 2))


def _draw_selection_marquee(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int]) -> None:
    """Signature B9 paused-pen blue selection marquee with 8 square handles."""
    x0, y0, x1, y1 = box
    draw.rectangle((x0, y0, x1, y1), outline=WB_BLUE, width=3)
    hs = 10
    pts = [
        (x0, y0), ((x0 + x1) // 2, y0), (x1, y0),
        (x0, (y0 + y1) // 2), (x1, (y0 + y1) // 2),
        (x0, y1), ((x0 + x1) // 2, y1), (x1, y1),
    ]
    for px, py in pts:
        draw.rectangle((px - hs // 2, py - hs // 2, px + hs // 2, py + hs // 2), fill=(255, 255, 255), outline=WB_HANDLE_INK, width=2)


def _wrap_text(text: str, max_chars: int = 24, max_lines: int = 2) -> list[str]:
    words = (text or "").strip().split()
    lines: list[str] = []
    cur = ""
    for w in words:
        if len(cur) + len(w) + 1 <= max_chars:
            cur = (cur + " " + w).strip()
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines[:max_lines]


def _build_card_captions(word_timings: list[dict]) -> list[dict]:
    """Kelompokkan kata menjadi kartu pendek 1-2 kata (gaya 3D Engineering / MrBeast clean card)."""
    cards: list[dict] = []
    i = 0
    while i < len(word_timings):
        w1 = word_timings[i]
        t1 = str(w1.get("word", "")).strip()
        if not t1:
            i += 1
            continue
        if i + 1 < len(word_timings):
            w2 = word_timings[i + 1]
            t2 = str(w2.get("word", "")).strip()
            if t2 and len(t1) + len(t2) + 1 <= 15 and not t1.endswith((".", "!", "?", ",")):
                cards.append({
                    "start": float(w1.get("start", 0.0)),
                    "end": max(float(w2.get("end", 0.0)), float(w1.get("start", 0.0)) + 0.18),
                    "words": [
                        {"word": t1, "start": float(w1.get("start", 0.0)), "end": float(w1.get("end", 0.0))},
                        {"word": t2, "start": float(w2.get("start", 0.0)), "end": float(w2.get("end", 0.0))},
                    ],
                })
                i += 2
                continue
        cards.append({
            "start": float(w1.get("start", 0.0)),
            "end": max(float(w1.get("end", 0.0)), float(w1.get("start", 0.0)) + 0.18),
            "words": [
                {"word": t1, "start": float(w1.get("start", 0.0)), "end": float(w1.get("end", 0.0))},
            ],
        })
        i += 1
    return cards


def _draw_card_caption(
    draw: ImageDraw.ImageDraw,
    W: int,
    H: int,
    cur_sec: float,
    card: dict | None,
    fps: int,
    is_whiteboard: bool,
    dark_stage: bool,
) -> None:
    """Gambar caption kartu 1-2 kata di zona aman 68% tinggi layar dengan pop-in 3 frame."""
    if not card:
        return
    age_frames = max(0.0, (cur_sec - card["start"]) * fps)
    pop_scale = 0.84 + 0.16 * _ease_out_back(min(1.0, age_frames / 3.0))
    font_size = max(24, int((W * 0.072) * pop_scale))
    font = _get_font(font_size, bold=True)

    words = card["words"]
    active_idx = 0
    for idx, w in enumerate(words):
        if cur_sec >= w["start"]:
            active_idx = idx

    parts = [w["word"].upper() if not is_whiteboard else w["word"] for w in words]
    full_str = " ".join(parts)
    bbox = draw.textbbox((0, 0), full_str, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]

    cy = int(H * 0.69)  # zona aman 67-72%, bebas tertutup tombol UI bawah 20%
    pad_x = int(W * 0.042)
    pad_y = int(H * 0.015)

    if is_whiteboard:
        bg_fill = (242, 243, 240)
        outline_col = WB_BLUE if active_idx == len(words) - 1 else WB_INK
        draw.rounded_rectangle(
            (W // 2 - tw // 2 - pad_x, cy - th // 2 - pad_y, W // 2 + tw // 2 + pad_x, cy + th // 2 + pad_y),
            radius=int(W * 0.025),
            fill=bg_fill,
            outline=outline_col,
            width=max(2, W // 280),
        )
    else:
        bg_fill = (15, 23, 42) if not dark_stage else (30, 41, 59)
        draw.rounded_rectangle(
            (W // 2 - tw // 2 - pad_x, cy - th // 2 - pad_y, W // 2 + tw // 2 + pad_x, cy + th // 2 + pad_y),
            radius=int(W * 0.028),
            fill=bg_fill,
            outline=SM_YELLOW,
            width=max(3, W // 260),
        )

    x_cursor = W // 2 - tw // 2
    space_w = draw.textlength(" ", font=font)
    for idx, p_txt in enumerate(parts):
        if is_whiteboard:
            fill_col = WB_RED if idx == active_idx else WB_CAP_TEXT
        else:
            fill_col = SM_YELLOW if idx == active_idx else (255, 255, 255)
        draw.text((x_cursor, cy - th // 2 - bbox[1]), p_txt, font=font, fill=fill_col)
        x_cursor += draw.textlength(p_txt, font=font) + space_w


def _build_beats(draft: dict, word_timings: list[dict], total_sec: float) -> list[dict]:
    """Gunakan koreografi beats dari explainer_director supaya 1 kalimat = 1 perubahan visual."""
    from .explainer_director import build_explainer_props

    try:
        props = build_explainer_props(draft, word_timings, total_sec)
        beats = props.get("beats") or []
        if beats:
            return beats
    except Exception:
        pass

    script = draft.get("script_data", {}).get("script", "") or draft.get("title", "")
    parts = split_phrases(script, max_chars=48)[:8] or [draft.get("title", "Shorts Edukasi")]
    step = total_sec / max(1, len(parts))
    return [
        {
            "beat_id": i + 1,
            "startSec": round(i * step, 3),
            "endSec": round((i + 1) * step, 3),
            "layout": "hook_burst" if i == 0 else ("loop_outro" if i == len(parts) - 1 else "illustrated_concept"),
            "illustration": "lightbulb_idea",
            "characterMood": "shocked" if i == 0 else "explaining",
            "headline": p[:36],
            "subtext": "",
        }
        for i, p in enumerate(parts)
    ]


def assemble_stickman_short(
    draft: dict,
    out_dir: Path,
    narration_path: Path,
    word_timings: list[dict],
    final_video_path: Path,
    mode: str = "stickman",
    preset: Optional[str] = None,
) -> dict:
    """Render video pure-code (`whiteboard` = B9, `stickman` = B1) langsung via FFmpeg pipe."""
    from .audio_assets import detect_contextual_sfx, mix_production_audio

    t0 = time.perf_counter()
    preset = resolve_preset(preset)
    is_wb = mode.lower() == "whiteboard"
    if preset == "fast":
        W, H, fps = 720, 1280, 24
    elif preset == "ultra":
        W, H, fps = 1080, 1920, 30
    else:
        W, H, fps = 720, 1280, 30

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    narration_path = Path(narration_path)
    final_video_path = Path(final_video_path)

    script_text = draft.get("script_data", {}).get("script", "")
    narration_sec = max(1.5, _duration(narration_path))
    if not word_timings:
        word_timings = extract_word_timestamps(narration_path, script_text=script_text, total_seconds=narration_sec)

    # Tulis arsip SRT & ASS (safe-zone 68%)
    phrases = split_phrases(script_text)
    make_srt(phrases, narration_sec, out_dir / "subtitle.srt")
    make_karaoke_ass(word_timings, out_dir / "subtitle.ass", margin_v=340)

    beats = _build_beats(draft, word_timings, narration_sec)
    cards = _build_card_captions(word_timings)

    # Mastering audio (-14 LUFS + BGM + beat SFX)
    enhanced_audio = out_dir / "audio-soundtrack-final.m4a"
    beat_sfx = [(float(b["startSec"]), str(b.get("sfx") or "pop")) for b in beats if b.get("sfx") != "none"]
    try:
        mix_production_audio(
            narration_path=narration_path,
            out_path=enhanced_audio,
            include_bgm=True,
            include_sfx=True,
            contextual_sfx=detect_contextual_sfx(word_timings),
            beat_sfx_events=beat_sfx,
            bgm_volume=0.14,
            theme="doraemon_day",
        )
        audio_to_use = enhanced_audio
    except Exception:
        audio_to_use = narration_path

    raw_video = out_dir / f"_{mode}_raw.mp4"
    total_frames = max(fps, int(math.ceil(narration_sec * fps)))
    scale = W / 720.0
    lw = max(4, int(6 * scale))

    # Stream RGB24 ke FFmpeg stdin dengan tagging BT.709 eksplisit
    ff_cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(fps),
        "-i", "pipe:0",
        "-c:v", "libx264", "-preset", "veryfast" if preset != "ultra" else "medium",
        "-crf", "20" if preset != "fast" else "23",
        "-pix_fmt", "yuv420p",
        "-vf", "scale=in_color_matrix=bt709:out_color_matrix=bt709",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-movflags", "+faststart",
        str(raw_video),
    ]

    font_badge = _get_font(int(22 * scale), bold=True)
    font_headline = _get_font(int(40 * scale), bold=True)
    font_sub = _get_font(int(24 * scale), bold=False)

    proc = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    try:
        card_ptr = 0
        beat_ptr = 0
        for f_idx in range(total_frames):
            cur_sec = f_idx / fps

            while beat_ptr + 1 < len(beats) and cur_sec >= float(beats[beat_ptr]["endSec"]):
                beat_ptr += 1
            beat = beats[beat_ptr]
            b_start = float(beat["startSec"])
            b_end = max(b_start + 0.4, float(beat["endSec"]))
            b_dur = b_end - b_start
            local_t = cur_sec - b_start
            b_prog = _clamp(local_t / b_dur)

            while card_ptr + 1 < len(cards) and cur_sec >= cards[card_ptr]["end"]:
                card_ptr += 1
            active_card = cards[card_ptr] if (cards and cards[card_ptr]["start"] <= cur_sec <= cards[card_ptr]["end"] + 0.12) else None
            is_speaking = any(float(w["start"]) <= cur_sec <= float(w["end"]) for w in (active_card["words"] if active_card else []))
            blink = (f_idx % int(fps * 3.1)) < max(2, int(fps * 0.12))

            layout = str(beat.get("layout") or "illustrated_concept")
            mood = str(beat.get("characterMood") or "explaining")
            headline = str(beat.get("headline") or draft.get("title") or "").strip()
            subtext = str(beat.get("subtext") or "").strip()
            ill = str(beat.get("illustration") or "lightbulb_idea")
            motif = _motif_from_illustration(ill, headline)
            pose = _pose_from_mood(mood, layout)

            if is_wb:
                img = Image.new("RGB", (W, H), WB_BG)
                draw = ImageDraw.Draw(img)

                # Progress bar tipis biru di paling atas
                bar_w = int(W * (cur_sec / max(0.1, narration_sec)))
                draw.rectangle((0, 0, bar_w, max(4, int(7 * scale))), fill=WB_BLUE)

                # Nomor step kecil pojok kiri atas
                step_txt = f"#{beat_ptr + 1:02d}/{len(beats):02d}  •  WHITEBOARD"
                draw.text((int(42 * scale), int(40 * scale)), step_txt, font=font_badge, fill=WB_GRAY)

                # Garis bawah judul (hand-drawn) & teks headline
                h_lines = _wrap_text(headline.upper(), max_chars=20, max_lines=2)
                hy = int(105 * scale)
                for ln in h_lines:
                    draw.text((W // 2, hy), ln, font=font_headline, fill=WB_INK, anchor="ma")
                    hy += int(48 * scale)

                pen = SerialPen()
                # 1. Garis aksen merah di bawah judul
                pen.add([(int(120 * scale), hy + int(8 * scale)), (W - int(120 * scale), hy + int(6 * scale))], WB_RED, max(3, lw - 1))
                # 2. Diagram motif utama di atas-tengah
                m_cx = int(W * 0.62)
                m_cy = int(H * 0.38)
                for pts, col, st_w in _build_motif_strokes(motif, m_cx, m_cy, 155 * scale, WB_INK, WB_RED, lw):
                    pen.add(pts, col, st_w)
                # 3. Panah penghubung dari stickman ke diagram
                pen.add([(int(W * 0.34), int(H * 0.42)), (int(W * 0.45), int(H * 0.39))], WB_BLUE, max(3, lw - 2))
                pen.add([(int(W * 0.42), int(H * 0.37)), (int(W * 0.45), int(H * 0.39)), (int(W * 0.42), int(H * 0.41))], WB_BLUE, max(3, lw - 2))
                # 4. Karakter stickman penjelas di kiri
                _add_stickman_strokes(
                    pen,
                    cx=W * 0.22,
                    base_y=H * 0.56,
                    scale=0.92 * scale,
                    pose=pose,
                    ink=WB_INK,
                    accent=WB_RED,
                    lw=lw,
                    t=cur_sec,
                    is_speaking=is_speaking,
                    blink=blink,
                    wobble_seed=None,
                )
                # Goresan selesai di 78% durasi beat, lalu jeda marquee 8-handle B9
                sketch_prog = _clamp(b_prog / 0.78)
                pen.render(draw, sketch_prog, wobble_seed=None, show_pen=True)

                if subtext and b_prog > 0.35:
                    draw.text((W // 2, int(H * 0.59)), subtext[:46], font=font_sub, fill=WB_GRAY, anchor="mm")

                if b_prog >= 0.84:
                    _draw_selection_marquee(draw, (int(W * 0.41), int(H * 0.24), int(W * 0.84), int(H * 0.52)))

                _draw_card_caption(draw, W, H, cur_sec, active_card, fps, is_whiteboard=True, dark_stage=False)

            else:
                # Style 8: B1 Minimal Stickman Director (Casually Explained)
                dark_stage = layout in ("hook_burst", "twist_reveal", "big_stat") or (beat_ptr % 3 == 2)
                bg_col = SM_DARK_BG if dark_stage else SM_LIGHT_BG
                ink_col = SM_DARK_INK if dark_stage else SM_LIGHT_INK
                accent_col = SM_YELLOW if dark_stage else SM_RED
                sub_col = (203, 213, 225) if dark_stage else (71, 85, 105)
                wobble_seed = (f_idx // 3) * 97 + beat_ptr * 13  # 8fps boil autentik

                img = Image.new("RGB", (W, H), bg_col)
                draw = ImageDraw.Draw(img)

                # Progress bar neon atas
                bar_w = int(W * (cur_sec / max(0.1, narration_sec)))
                draw.rectangle((0, 0, bar_w, max(4, int(7 * scale))), fill=accent_col)

                # Pill topik kecil
                pill_bg = (30, 41, 59) if dark_stage else (226, 232, 240)
                pill_txt = (f"⚡ HOOK • #{beat_ptr + 1}" if layout == "hook_burst" else (
                    f"🤯 TWIST • #{beat_ptr + 1}" if layout == "twist_reveal" else f"#{beat_ptr + 1:02d}/{len(beats):02d} • FAKTA"
                ))
                draw.rounded_rectangle((int(W * 0.28), int(48 * scale), int(W * 0.72), int(92 * scale)), radius=int(20 * scale), fill=pill_bg)
                draw.text((W // 2, int(70 * scale)), pill_txt, font=font_badge, fill=accent_col if dark_stage else ink_col, anchor="mm")

                # Headline pop-in
                h_pop = _ease_out_back(min(1.0, local_t / 0.22))
                hy = int((128 + (1.0 - h_pop) * 28) * scale)
                for ln in _wrap_text(headline.upper(), max_chars=20, max_lines=2):
                    draw.text((W // 2, hy), ln, font=font_headline, fill=ink_col, anchor="ma")
                    hy += int(48 * scale)

                # Micro-shake halus saat hook/twist awal
                shake_x = int(math.sin(f_idx * 1.9) * 6 * scale) if (layout in ("hook_burst", "twist_reveal") and local_t < 0.35) else 0
                shake_y = int(math.cos(f_idx * 2.3) * 4 * scale) if (layout in ("hook_burst", "twist_reveal") and local_t < 0.35) else 0

                # Gambar lantai sederhana
                floor_y = int(H * 0.57) + shake_y
                draw.line(_wobble_pts([(int(60 * scale), floor_y), (W - int(60 * scale), floor_y)], wobble_seed, amp=1.4 * scale), fill=sub_col, width=max(2, lw // 2))

                # Gambar diagram properti di kanan atas stickman (menggambar cepat di 0.35s awal)
                prop_pen = SerialPen()
                p_cx = W * 0.68 + shake_x
                p_cy = H * 0.37 + shake_y
                for pts, col, st_w in _build_motif_strokes(motif, p_cx, p_cy, 128 * scale, ink_col, accent_col, lw):
                    prop_pen.add(pts, col, st_w)
                prop_pen.render(draw, _clamp(local_t / 0.45), wobble_seed=wobble_seed, show_pen=False)

                # Karakter Stickman Ekspresif di kiri dengan lip-sync & kedip mata
                char_pen = SerialPen()
                _add_stickman_strokes(
                    char_pen,
                    cx=W * 0.27 + shake_x,
                    base_y=floor_y,
                    scale=1.08 * scale,
                    pose=pose,
                    ink=ink_col,
                    accent=accent_col,
                    lw=lw + 1,
                    t=cur_sec,
                    is_speaking=is_speaking,
                    blink=blink,
                    wobble_seed=wobble_seed + 501,
                )
                char_pen.render(draw, 1.0, wobble_seed=None, show_pen=False)

                # Badge subtext di bawah garis lantai
                if subtext:
                    draw.text((W // 2, floor_y + int(32 * scale)), subtext[:44], font=font_sub, fill=sub_col, anchor="mm")

                _draw_card_caption(draw, W, H, cur_sec, active_card, fps, is_whiteboard=False, dark_stage=dark_stage)

            proc.stdin.write(img.tobytes())

        proc.stdin.close()
        stderr_out = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        rc = proc.wait(timeout=300)
        if rc != 0:
            raise RuntimeError(f"FFmpeg rawvideo gagal ({mode}): {stderr_out[-1200:]}")
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
        raise

    # Ekstrak cover & mux dengan audio mastering (-14 LUFS) + BT.709
    cover_jpg = out_dir / "cover.jpg"
    extract_cover_frame(raw_video, cover_jpg, at_sec=min(1.8, narration_sec * 0.25))

    audio_codec = "copy" if audio_to_use.suffix.lower() == ".m4a" else "aac"
    mux_cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-i", str(raw_video),
        "-i", str(audio_to_use),
        "-map", "0:v", "-map", "1:a",
        "-c:v", "copy",
        "-c:a", audio_codec,
        "-movflags", "+faststart",
        "-shortest",
        str(final_video_path),
    ]
    res = subprocess.run(mux_cmd, capture_output=True, text=True, timeout=180)
    raw_video.unlink(missing_ok=True)
    if res.returncode != 0 or not final_video_path.exists():
        raise RuntimeError(f"Gagal mux audio/video ({mode}): {res.stderr[-1000:]}")

    render_sec = time.perf_counter() - t0
    return {
        "output": str(final_video_path),
        "duration_seconds": _duration(final_video_path),
        "narration_seconds": narration_sec,
        "resolution": f"{W}x{H}",
        "fps": fps,
        "preset": preset,
        "render_seconds": round(render_sec, 1),
        "beat_count": len(beats),
        "engine": mode,
    }
