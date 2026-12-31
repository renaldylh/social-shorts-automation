"""Studio Thumbnail Viral YouTube Shorts & TikTok (1080x1920 JPEG).

Mengubah frame hero bersih dari video menjadi cover penuh warna dengan 6 tema
yang bervariasi, teks 3D tebal, badge perhatian miring, panah penunjuk,
dan pill statistik agar menarik klik di Shorts / Reels / TikTok.
"""

from __future__ import annotations

import base64
import hashlib
import html as _html
import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from .config import ROOT

CAPTURE_SINGLE_SCRIPT = ROOT / "remotion_engine" / "capture_single_html.mjs"

THUMBNAIL_THEMES: list[dict] = [
    {
        "name": "Electric Burst",
        "bg1": "#1d4ed8",
        "bg2": "#0f172a",
        "ray": "rgba(253,224,71,0.18)",
        "glow": "#f97316",
        "line1": "#ffffff",
        "line2": "#fde047",
        "shadow": "#dc2626",
        "stroke": "#0f172a",
        "badge_bg": "#ef4444",
        "badge_fg": "#ffffff",
        "badge_text": "TERNYATA!",
        "frame_border": "#38bdf8",
        "pill_bg": "#facc15",
        "pill_fg": "#0f172a",
        "arrow": "#fde047",
        "stat_bg": "#ef4444",
        "stat_fg": "#ffffff",
        "tilt": -4.0,
        "card_rot": -1.4,
    },
    {
        "name": "Cyber Neon Pop",
        "bg1": "#1e1b4b",
        "bg2": "#3b0764",
        "ray": "rgba(34,211,238,0.16)",
        "glow": "#ec4899",
        "line1": "#ffffff",
        "line2": "#22d3ee",
        "shadow": "#ec4899",
        "stroke": "#090418",
        "badge_bg": "#ec4899",
        "badge_fg": "#ffffff",
        "badge_text": "FAKTA GILA!",
        "frame_border": "#22d3ee",
        "pill_bg": "#22d3ee",
        "pill_fg": "#090418",
        "arrow": "#f472b6",
        "stat_bg": "#7c3aed",
        "stat_fg": "#ffffff",
        "tilt": 3.5,
        "card_rot": 1.3,
    },
    {
        "name": "Sunset Shock",
        "bg1": "#ea580c",
        "bg2": "#881337",
        "ray": "rgba(254,240,138,0.20)",
        "glow": "#facc15",
        "line1": "#ffffff",
        "line2": "#fde047",
        "shadow": "#9f1239",
        "stroke": "#1c0a00",
        "badge_bg": "#facc15",
        "badge_fg": "#111827",
        "badge_text": "90% SALAH!",
        "frame_border": "#fde047",
        "pill_bg": "#e11d48",
        "pill_fg": "#ffffff",
        "arrow": "#fef08a",
        "stat_bg": "#0f172a",
        "stat_fg": "#fde047",
        "tilt": -3.2,
        "card_rot": -1.1,
    },
    {
        "name": "Volt Emerald",
        "bg1": "#065f46",
        "bg2": "#022c22",
        "ray": "rgba(163,230,53,0.18)",
        "glow": "#14b8a6",
        "line1": "#ffffff",
        "line2": "#a3e635",
        "shadow": "#0f766e",
        "stroke": "#022018",
        "badge_bg": "#a3e635",
        "badge_fg": "#052e16",
        "badge_text": "RAHASIA!",
        "frame_border": "#a3e635",
        "pill_bg": "#14b8a6",
        "pill_fg": "#ffffff",
        "arrow": "#bef264",
        "stat_bg": "#f59e0b",
        "stat_fg": "#111827",
        "tilt": 3.0,
        "card_rot": 1.2,
    },
    {
        "name": "Royal Amber",
        "bg1": "#6d28d9",
        "bg2": "#311042",
        "ray": "rgba(251,191,36,0.18)",
        "glow": "#d946ef",
        "line1": "#ffffff",
        "line2": "#fbbf24",
        "shadow": "#9d174d",
        "stroke": "#160624",
        "badge_bg": "#e11d48",
        "badge_fg": "#fef08a",
        "badge_text": "BIKIN KAGET!",
        "frame_border": "#fbbf24",
        "pill_bg": "#fbbf24",
        "pill_fg": "#1e1b4b",
        "arrow": "#fbbf24",
        "stat_bg": "#d946ef",
        "stat_fg": "#ffffff",
        "tilt": -3.8,
        "card_rot": -1.3,
    },
    {
        "name": "Coral Sky Split",
        "bg1": "#0284c7",
        "bg2": "#e11d48",
        "ray": "rgba(254,240,138,0.22)",
        "glow": "#fb7185",
        "line1": "#ffffff",
        "line2": "#fef08a",
        "shadow": "#0c4a6e",
        "stroke": "#082f49",
        "badge_bg": "#fef08a",
        "badge_fg": "#082f49",
        "badge_text": "WAJIB TAHU!",
        "frame_border": "#fef08a",
        "pill_bg": "#0f172a",
        "pill_fg": "#fef08a",
        "arrow": "#fef08a",
        "stat_bg": "#0284c7",
        "stat_fg": "#ffffff",
        "tilt": 3.4,
        "card_rot": 1.1,
    },
]


THUMBNAIL_THEME_PRESETS: dict[str, tuple[str, str]] = {
    "auto": ("Otomatis (Variasi)", "Pilih tema warna otomatis sesuai judul video"),
    "0": ("Electric Burst", "Biru tua + kuning elektrik, badge TERNYATA!"),
    "1": ("Cyber Neon Pop", "Ungu neon + cyan, badge FAKTA GILA!"),
    "2": ("Sunset Shock", "Oranye merah dramatis, badge 90% SALAH!"),
    "3": ("Volt Emerald", "Hijau zamrud + lime terang, badge RAHASIA!"),
    "4": ("Royal Amber", "Ungu mewah + emas amber, badge BIKIN KAGET!"),
    "5": ("Coral Sky Split", "Biru langit + merah koral, badge WAJIB TAHU!"),
}


def _pick_theme(topic: str, title: str, theme_idx: Optional[int] = None) -> tuple[int, dict]:
    if theme_idx is not None:
        idx = int(theme_idx) % len(THUMBNAIL_THEMES)
    else:
        seed = (topic or title or "shorts").encode("utf-8", errors="ignore")
        idx = hashlib.md5(seed).digest()[0] % len(THUMBNAIL_THEMES)
    return idx, THUMBNAIL_THEMES[idx]


def _truncate_phrase(text: str, max_chars: int) -> str:
    clean = " ".join((text or "").split()).strip()
    if len(clean) <= max_chars:
        return clean
    words = clean.split()
    out = []
    cur = 0
    for w in words:
        add = len(w) + (1 if out else 0)
        if out and cur + add > max_chars:
            break
        out.append(w)
        cur += add
    return " ".join(out) if out else clean[:max_chars]


def _extract_stat_pill(text: str, explicit_stat: str = "") -> str:
    if explicit_stat and str(explicit_stat).strip():
        return str(explicit_stat).strip().upper()[:14]
    m = re.search(
        r"(\d[\d.,]*\s*(?:km|m|%|x|ribu|juta|miliar|detik|menit|jam|hari|tahun|koridor|kali))",
        text or "",
        flags=re.IGNORECASE,
    )
    if m:
        return m.group(1).strip().upper().replace("KALI", "X")[:14]
    return ""


_DANGLING_TAIL_WORDS = {
    "LEBIH", "DARI", "PUNYA", "BISA", "YANG", "DAN", "TAPI", "KARENA", "UNTUK",
    "DI", "KE", "YA", "INI", "ITU", "ADA", "KOK", "TANPA", "DENGAN", "PADA",
    "SAAT", "KITA", "KAMU", "MEREKA", "SEPERTI", "AKAN", "SUDAH", "BELUM", "GAK", "TIDAK",
    "&", "/", "-", "+", "ATAU", "SERTA", "JUGA", "MAKA", "AGAR", "SUPAYA", "DALAM",
}


def _strip_dangling(phrase: str) -> str:
    ws = [w for w in str(phrase or "").split() if w]
    while len(ws) > 1 and ws[-1].rstrip(".,!?:;").upper() in _DANGLING_TAIL_WORDS:
        ws.pop()
    return " ".join(ws)


def _thumb_source_keywords(title: str, topic: str) -> set[str]:
    stop = {
        "YANG", "DARI", "PADA", "UNTUK", "DENGAN", "ADALAH", "MENGAPA", "KENAPA",
        "BAGAIMANA", "APAKAH", "SEBUAH", "DISEBUT", "PUNYA", "LEBIH", "BISA",
        "TIDAK", "AGAR", "SUPAYA", "TETAP", "KARENA", "DALAM", "DAN", "ATAU",
        "INI", "ITU", "ADA", "KOK", "GAK", "TAK", "NYA", "JUGA", "LALU", "APA", "SIH",
    }
    raw = f"{title or ''} {topic or ''}".upper()
    toks = re.findall(r"[A-Z0-9]{3,}", raw)
    return {t for t in toks if t not in stop}


def _thumb_meta_is_faithful(thumb_meta: dict, title: str, topic: str) -> bool:
    """Tolak judul thumbnail buatan AI jika melenceng dari topik/judul asli pengguna."""
    l1 = str(thumb_meta.get("line1") or "").upper()
    l2 = str(thumb_meta.get("line2") or "").upper()
    head = f"{l1} {l2}".strip()
    if not head:
        return False
    # Cegah istilah asing/ngide seperti "NON-KUDA" bila tidak ada di judul/topik
    src_up = f"{title or ''} {topic or ''}".upper()
    if "NON-" in head and "NON-" not in src_up:
        return False
    src_kw = _thumb_source_keywords(title, topic)
    if not src_kw:
        return True
    head_kw = set(re.findall(r"[A-Z0-9]{3,}", head))
    overlap = src_kw & head_kw
    if not overlap:
        return False
    filler = {
        "FAKTA", "RAHASIA", "UNIK", "TERNYATA", "MUDAH", "CEPAT", "LEGA", "KEREN",
        "VIRAL", "WAJIB", "TAHU", "BIKIN", "KAGET", "CARA", "BUKAN", "ASLI", "NYATA",
        "TIP", "TIPS", "ZONA", "CUAN", "SOLUSI", "DAN", "ATAU", "INI", "ITU", "KOK",
        "APA", "SIH", "BISA", "ADA", "YANG", "DISEBUT", "MENGAPA", "KENAPA", "BAGAIMANA",
    }
    extra_kw = {w for w in head_kw - src_kw if w not in filler}
    # Tolak bila AI menambahkan subjek/hewan/topik baru di luar judul asli
    if len(extra_kw) > 1 or (extra_kw and len(extra_kw) >= len(overlap)):
        return False
    return True


def _build_thumb_copy(
    title: str,
    topic: str = "",
    script_data: Optional[dict] = None,
    stat_hint: str = "",
    thumb_meta: Optional[dict] = None,
) -> dict:
    script_txt = ""
    hook_txt = ""
    if isinstance(script_data, dict):
        script_txt = str(script_data.get("script") or "")
        hook_txt = str(script_data.get("hook") or script_data.get("twist") or "")

    # Hanya pakai window.THUMB_META jika terbukti setia pada judul/topik asli pengguna!
    if (
        isinstance(thumb_meta, dict)
        and str(thumb_meta.get("line1") or "").strip()
        and str(thumb_meta.get("line2") or "").strip()
        and _thumb_meta_is_faithful(thumb_meta, title, topic)
    ):
        l1 = _strip_dangling(_truncate_phrase(str(thumb_meta["line1"]).upper(), 18))
        l2 = _strip_dangling(_truncate_phrase(str(thumb_meta["line2"]).upper(), 18))
        mh = str(thumb_meta.get("hook") or hook_txt or "").strip()
        sub_hook = _strip_dangling(_truncate_phrase(re.sub(r"[^\w\s%.,!?-]", "", mh), 40)) if mh else "TONTON SAMPAI HABIS!"
        raw_stat = str(thumb_meta.get("stat") or "").strip()
        # Tolak pill statistik ngide (seperti "100% NON-KUDA") bila tidak semua tokennya muncul di judul/topik/naskah
        stat_src_up = f"{title} {topic} {script_txt}".upper()
        if raw_stat:
            stat_toks = re.findall(r"[A-Z0-9]{2,}", raw_stat.upper())
            if ("NON-" in raw_stat.upper() and "NON-" not in stat_src_up) or not stat_toks or not all(tok in stat_src_up for tok in stat_toks):
                raw_stat = ""
        stat_pill = _extract_stat_pill(f"{raw_stat} {title} {topic} {script_txt}", raw_stat or stat_hint)
        return {
            "line1": l1 or "FAKTA UNIK",
            "line2": l2 or "BIKIN KAGET!",
            "stat_pill": stat_pill,
            "sub_hook": sub_hook or "TONTON SAMPAI HABIS!",
        }

    raw = " ".join((title or topic or "FAKTA MENARIK").split()).strip()
    raw = re.sub(
        r"^(?:eh,?\s*)?(?:kok\s+bisa\s+ya\s+|pernah\s+kepikiran\s+nggak,?\s*|bagaimana\s+cara\s+kerja\s+|mengapa\s+|kenapa\s+ya\s+|kenapa\s+|tahukah\s+kamu\s+|apakah\s+|inilah\s+|rahasia\s+di\s+balik\s+)",
        "",
        raw,
        flags=re.IGNORECASE,
    ).strip()
    raw = re.sub(r"\b(?:bisa\s+punya\s+lebih\s+dari|punya\s+lebih\s+dari|lebih\s+dari)\b", " ", raw, flags=re.IGNORECASE)
    raw = " ".join(raw.rstrip("?!.,;:").split())

    stat_pill = _extract_stat_pill(f"{title} {topic} {hook_txt} {script_txt}", stat_hint)

    # Jika judul mengandung angka + kata benda (mis. "17.000 pulau"), tampilkan utuh di baris utama!
    num_m = re.search(r"(\d[\d.,]*\s*[A-Za-z%]+)", raw)
    if num_m:
        core_num = num_m.group(1).strip().upper()
        rest = re.sub(re.escape(num_m.group(1)), "", raw, count=1).strip()
        rest = _strip_dangling(" ".join(w for w in rest.split() if w.upper() not in _DANGLING_TAIL_WORDS))
        line1 = _strip_dangling(_truncate_phrase(core_num, 18))
        line2 = _strip_dangling(_truncate_phrase((f"DI {rest}" if rest and len(rest.split()) == 1 and rest.upper() in {"INDONESIA", "JAKARTA", "JEPANG", "DUNIA", "BUMI"} else (rest or "BIKIN KAGET!")).upper(), 18))
    else:
        words = [w for w in raw.split() if w]
        if not words:
            words = ["FAKTA", "MENARIK", "HARI", "INI"]
        if len(words) <= 2:
            line1 = words[0].upper()
            line2 = (words[1] if len(words) > 1 else "BIKIN KAGET!").upper()
        elif len(words) == 3:
            line1 = " ".join(words[:2]).upper()
            line2 = words[2].upper()
        else:
            best_i = max(1, min(len(words) - 1, len(words) // 2))
            best_score = 999
            for k in range(1, len(words)):
                a = " ".join(words[:k])
                b = " ".join(words[k:])
                if len(a) <= 22 and len(b) <= 22:
                    sc = abs(len(a) - len(b))
                    if sc < best_score:
                        best_score = sc
                        best_i = k
            line1 = " ".join(words[:best_i]).upper()
            line2 = " ".join(words[best_i:]).upper()
        line1 = _strip_dangling(_truncate_phrase(line1, 22))
        line2 = _strip_dangling(_truncate_phrase(line2, 22))

    if not line2:
        line2 = "WAJIB CEK!"

    if hook_txt:
        clean_h = re.sub(r"^(?:eh,?\s*|kok\s+bisa\s+ya\s+)", "", hook_txt.strip(), flags=re.IGNORECASE)
        sub_hook = _strip_dangling(_truncate_phrase(re.sub(r"[^\w\s%.,!?-]", "", clean_h), 40))
    else:
        sub_hook = _strip_dangling(_truncate_phrase(f"Fakta lengkap: {line1} {line2}", 40))

    return {
        "line1": line1,
        "line2": line2,
        "stat_pill": stat_pill,
        "sub_hook": sub_hook or "TONTON SAMPAI HABIS!",
    }


def _headline_font_px(text: str, base_px: int, min_px: int = 62) -> int:
    n = max(1, len(text))
    if n <= 8:
        return base_px
    scaled = int(base_px * (9.2 / n))
    return max(min_px, min(base_px, scaled))


def _image_to_data_uri(img_path: Path) -> str:
    if not img_path or not Path(img_path).exists():
        return ""
    try:
        with Image.open(img_path) as im:
            im = im.convert("RGB")
            im = ImageEnhance.Color(im).enhance(1.16)
            im = ImageEnhance.Contrast(im).enhance(1.05)
            im = ImageEnhance.Brightness(im).enhance(0.97)
            tmp = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False)
            tmp_path = Path(tmp.name)
            tmp.close()
            try:
                im.save(tmp_path, format="JPEG", quality=90, optimize=True)
                b64 = base64.b64encode(tmp_path.read_bytes()).decode("ascii")
            finally:
                tmp_path.unlink(missing_ok=True)
        return f"data:image/jpeg;base64,{b64}"
    except Exception:
        return ""


def _build_thumbnail_html(img_uri: str, copy_data: dict, theme: dict, idx: int) -> str:
    line1 = _html.escape(copy_data["line1"])
    line2 = _html.escape(copy_data["line2"])
    sub_hook = _html.escape(copy_data["sub_hook"])
    badge_text = _html.escape(theme["badge_text"])
    stat_pill = _html.escape(copy_data["stat_pill"])

    fs1 = _headline_font_px(copy_data["line1"], 108, 66)
    fs2 = _headline_font_px(copy_data["line2"], 126, 72)

    stat_html = ""
    if stat_pill:
        side = "right: 46px;" if idx % 2 == 0 else "left: 46px;"
        srot = 7 if idx % 2 == 0 else -7
        stat_html = (
            f'<div class="stat-pill" style="{side} transform: rotate({srot}deg); '
            f'background:{theme["stat_bg"]}; color:{theme["stat_fg"]};">{stat_pill}</div>'
        )

    arrow_svg = (
        '<svg class="arrow" viewBox="0 0 180 180" fill="none" xmlns="http://www.w3.org/2000/svg">'
        f'<path d="M22 24 C108 18, 146 68, 134 148" stroke="{theme["arrow"]}" stroke-width="18" '
        'stroke-linecap="round" filter="url(#ds)"/>'
        f'<path d="M98 118 L134 156 L162 110" stroke="{theme["arrow"]}" stroke-width="18" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
        '<defs><filter id="ds" x="-20%" y="-20%" width="140%" height="140%">'
        '<feDropShadow dx="0" dy="8" stdDeviation="6" flood-color="#000" flood-opacity="0.5"/>'
        '</filter></defs></svg>'
    )

    bg_img_html = f'<img class="bg-blur" src="{img_uri}" alt="" />' if img_uri else ""
    hero_img_html = (
        f'<img id="heroImg" class="hero-img" src="{img_uri}" alt="" />'
        if img_uri
        else '<div class="hero-fallback"></div>'
    )

    return f"""<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1080px; height: 1920px; overflow: hidden;
    background: {theme["bg2"]};
    font-family: "Arial Black", "Impact", "Segoe UI", system-ui, sans-serif;
  }}
  .poster {{
    position: relative; width: 1080px; height: 1920px; overflow: hidden;
    background:
      radial-gradient(circle at 50% 48%, {theme["glow"]}66 0%, transparent 48%),
      linear-gradient(155deg, {theme["bg1"]} 0%, {theme["bg2"]} 100%);
  }}
  .bg-blur {{
    position: absolute; inset: -40px; width: 1160px; height: 2000px;
    object-fit: cover; opacity: 0.24; filter: blur(18px) saturate(1.5);
  }}
  .rays {{
    position: absolute; left: -360px; top: 80px; width: 1800px; height: 1800px;
    background: repeating-conic-gradient(
      from 0deg,
      {theme["ray"]} 0deg 10deg,
      transparent 10deg 24deg
    );
    opacity: 0.95;
  }}
  .top-scrim {{
    position: absolute; left: 0; right: 0; top: 0; height: 540px;
    background: linear-gradient(180deg, rgba(6,10,24,0.82) 0%, rgba(6,10,24,0.42) 66%, transparent 100%);
  }}
  .bot-scrim {{
    position: absolute; left: 0; right: 0; bottom: 0; height: 420px;
    background: linear-gradient(0deg, rgba(6,10,24,0.86) 0%, rgba(6,10,24,0.45) 60%, transparent 100%);
  }}
  .frame-border-outer {{
    position: absolute; inset: 18px; border-radius: 56px;
    border: 10px solid {theme["frame_border"]};
    box-shadow: 0 0 42px {theme["frame_border"]}88, inset 0 0 36px {theme["glow"]}55;
    pointer-events: none; z-index: 9;
  }}
  .hero-wrap {{
    position: absolute; left: 78px; top: 500px; width: 924px; height: 990px;
    border-radius: 48px; overflow: hidden; z-index: 3;
    border: 14px solid #ffffff;
    box-shadow:
      0 0 0 10px {theme["frame_border"]},
      0 32px 72px rgba(0,0,0,0.62),
      0 0 80px {theme["glow"]}aa;
    transform: rotate({theme["card_rot"]}deg);
    background: #0f172a;
  }}
  .hero-img {{
    width: 100%; height: 100%; object-fit: cover;
    transform: scale(1.06);
    filter: contrast(1.06) saturate(1.18) brightness(0.98);
  }}
  .hero-fallback {{
    width: 100%; height: 100%;
    background: linear-gradient(135deg, {theme["glow"]}, {theme["bg1"]});
  }}
  .hero-ring {{
    position: absolute; right: -55px; bottom: -55px; width: 250px; height: 250px;
    border-radius: 50%; border: 14px solid {theme["frame_border"]}99;
    pointer-events: none;
  }}
  .top-band {{
    position: absolute; top: 68px; left: 42px; right: 42px; z-index: 6;
    display: flex; flex-direction: column; align-items: center; text-align: center;
  }}
  .badge {{
    display: inline-block;
    background: {theme["badge_bg"]}; color: {theme["badge_fg"]};
    font-size: 46px; font-weight: 900; letter-spacing: 0.04em;
    padding: 14px 44px; border-radius: 26px;
    border: 7px solid #ffffff;
    box-shadow: 0 12px 0 {theme["stroke"]}, 0 20px 36px rgba(0,0,0,0.45);
    transform: rotate({theme["tilt"]}deg);
    margin-bottom: 24px;
  }}
  .headline {{
    font-weight: 900; line-height: 0.96; text-transform: uppercase;
    letter-spacing: -0.02em; width: 100%;
    -webkit-text-stroke: 16px {theme["stroke"]};
    paint-order: stroke fill;
    text-shadow: 0 12px 0 {theme["shadow"]}, 0 20px 28px rgba(0,0,0,0.55);
  }}
  .hl1 {{ display: block; color: {theme["line1"]}; font-size: {fs1}px; margin-bottom: 8px; }}
  .hl2 {{ display: block; color: {theme["line2"]}; font-size: {fs2}px; }}
  .stat-pill {{
    position: absolute; top: 1365px; z-index: 8;
    font-size: 54px; font-weight: 900; padding: 16px 36px; border-radius: 999px;
    border: 8px solid #ffffff;
    box-shadow: 0 10px 0 {theme["stroke"]}, 0 20px 42px rgba(0,0,0,0.55);
  }}
  .arrow {{
    position: absolute; top: 418px; left: 56px; width: 170px; height: 170px; z-index: 7;
    transform: rotate(-18deg);
  }}
  .spark {{
    position: absolute; z-index: 7; font-size: 64px; font-weight: 900; color: {theme["line2"]};
    text-shadow: 0 6px 0 {theme["stroke"]};
  }}
  .bot-band {{
    position: absolute; left: 52px; right: 52px; bottom: 86px; z-index: 7;
    display: flex; flex-direction: column; align-items: center; gap: 18px;
  }}
  .hook-pill {{
    background: {theme["pill_bg"]}; color: {theme["pill_fg"]};
    font-size: 38px; font-weight: 900; text-align: center;
    padding: 20px 44px; border-radius: 999px; max-width: 960px;
    border: 7px solid #ffffff;
    box-shadow: 0 10px 0 {theme["stroke"]}, 0 18px 40px rgba(0,0,0,0.55);
    line-height: 1.15;
  }}
  .cta-bar {{
    color: #ffffff; font-size: 28px; font-weight: 900; letter-spacing: 0.14em;
    text-transform: uppercase;
    text-shadow: 0 4px 12px rgba(0,0,0,0.8);
  }}
</style>
</head>
<body>
<div class="poster">
  {bg_img_html}
  <div class="rays"></div>
  <div class="top-scrim"></div>
  <div class="bot-scrim"></div>
  <div class="hero-wrap">
    {hero_img_html}
  </div>
  {arrow_svg}
  <div class="spark" style="top:465px; right:52px; transform:rotate(14deg);">*</div>
  <div class="top-band">
    <div class="badge">{badge_text}</div>
    <div class="headline">
      <span class="hl1">{line1}</span>
      <span class="hl2">{line2}</span>
    </div>
  </div>
  {stat_html}
  <div class="bot-band">
    <div class="hook-pill">{sub_hook}</div>
    <div class="cta-bar">TONTON SAMPAI HABIS</div>
  </div>
  <div class="frame-border-outer"></div>
</div>
<script>
window.__thumbReady = false;
var img = document.getElementById("heroImg");
function markReady(){{ window.__thumbReady = true; }}
if (!img || img.complete) {{ setTimeout(markReady, 40); }}
else {{ img.onload = markReady; img.onerror = markReady; setTimeout(markReady, 1500); }}
</script>
</body>
</html>"""


def _hex_to_rgb(hx: str, default: tuple[int, int, int] = (20, 20, 40)) -> tuple[int, int, int]:
    s = str(hx or "").strip().lstrip("#")
    if len(s) == 6:
        try:
            return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
        except Exception:
            pass
    return default


def _load_bold_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/impact.ttf",
        "C:/Windows/Fonts/ariblk.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    try:
        from .video import find_font
        f = find_font(bold=True)
        if f:
            candidates.insert(0, str(f))
    except Exception:
        pass
    for c in candidates:
        if Path(c).exists():
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                continue
    return ImageFont.load_default()


THUMB_DIMENSIONS: dict[str, tuple[int, int]] = {
    "9:16": (1080, 1920),
    "16:9": (1920, 1080),
    "1:1": (1080, 1080),
    "4:5": (1080, 1350),
}


THUMB_CTA_BY_LANG = {
    "id": "TONTON SAMPAI HABIS",
    "en": "WATCH UNTIL THE END",
    "zh": "看到最后",
    "ja": "最後まで見てね",
}


def _render_thumbnail_pillow(
    raw_frame_path: Optional[Path],
    out_path: Path,
    copy_data: dict,
    theme: dict,
    aspect_ratio: str = "9:16",
    language: str = "id",
) -> Path:
    W, H = THUMB_DIMENSIONS.get(aspect_ratio, (1080, 1920))
    is_land = W > H
    is_sq = W == H
    c1 = _hex_to_rgb(theme["bg1"], (29, 78, 216))
    c2 = _hex_to_rgb(theme["bg2"], (15, 23, 42))
    glow = _hex_to_rgb(theme["glow"], (249, 115, 22))
    border = _hex_to_rgb(theme["frame_border"], (56, 189, 248))

    canvas = Image.new("RGB", (W, H), c2)
    draw = ImageDraw.Draw(canvas)
    for y in range(0, H, 4):
        t = y / H
        col = tuple(int(c1[i] * (1 - t) + c2[i] * t) for i in range(3))
        draw.rectangle([0, y, W, y + 4], fill=col)

    cx, cy = (int(W * 0.68), H // 2) if is_land else (W // 2, int(H * 0.50))
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    ray_r = max(W, H)
    for k in range(0, 360, 24):
        a0, a1 = math.radians(k), math.radians(k + 10)
        pts = [(cx, cy), (cx + math.cos(a0) * ray_r, cy + math.sin(a0) * ray_r), (cx + math.cos(a1) * ray_r, cy + math.sin(a1) * ray_r)]
        od.polygon(pts, fill=(*glow, 52))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), overlay)

    if is_land:
        card_box = (int(W * 0.48), 96, W - 72, H - 96)
    elif is_sq:
        card_box = (92, 330, W - 92, H - 155)
    elif aspect_ratio == "4:5":
        card_box = (84, 390, W - 84, H - 210)
    else:
        card_box = (84, 510, 996, 1480)
    cw, ch = card_box[2] - card_box[0], card_box[3] - card_box[1]
    hero_card = Image.new("RGBA", (cw, ch), (*c1, 255))
    if raw_frame_path and Path(raw_frame_path).exists():
        try:
            with Image.open(raw_frame_path) as im:
                im = im.convert("RGB")
                im = ImageEnhance.Color(im).enhance(1.26)
                im = ImageEnhance.Contrast(im).enhance(1.12)
                scale = max(cw / im.width, ch / im.height)
                im = im.resize((int(im.width * scale), int(im.height * scale)), Image.Resampling.LANCZOS)
                ox = (im.width - cw) // 2
                oy = (im.height - ch) // 2
                hero_card = im.crop((ox, oy, ox + cw, oy + ch)).convert("RGBA")
        except Exception:
            pass

    mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, cw, ch], radius=42, fill=255)
    cd = ImageDraw.Draw(canvas)
    cd.rounded_rectangle([card_box[0] - 16, card_box[1] - 16, card_box[2] + 16, card_box[3] + 16], radius=54, fill=(*border, 255))
    cd.rounded_rectangle([card_box[0] - 8, card_box[1] - 8, card_box[2] + 8, card_box[3] + 8], radius=48, fill=(255, 255, 255, 255))
    canvas.paste(hero_card, (card_box[0], card_box[1]), mask)
    cd.rounded_rectangle([18, 18, W - 18, H - 18], radius=48, outline=(*border, 255), width=12)

    badge_bg = _hex_to_rgb(theme["badge_bg"], (239, 68, 68))
    badge_fg = _hex_to_rgb(theme["badge_fg"], (255, 255, 255))
    stroke_col = _hex_to_rgb(theme["stroke"], (10, 14, 28))
    pbg = _hex_to_rgb(theme["pill_bg"], (250, 204, 21))
    pfg = _hex_to_rgb(theme["pill_fg"], (15, 23, 42))

    tx = int(W * 0.25) if is_land else W // 2
    bt = theme["badge_text"]
    f_badge = _load_bold_font(42 if is_land else 46)
    bb = cd.textbbox((0, 0), bt, font=f_badge)
    bw, bh = bb[2] - bb[0] + 68, bb[3] - bb[1] + 34
    bx0, by0 = tx - bw // 2, (165 if is_land else (48 if is_sq else 72))
    cd.rounded_rectangle([bx0, by0 + 8, bx0 + bw, by0 + bh + 8], radius=22, fill=(10, 12, 24, 220))
    cd.rounded_rectangle([bx0, by0, bx0 + bw, by0 + bh], radius=22, fill=(*badge_bg, 255), outline=(255, 255, 255, 255), width=6)
    cd.text((tx, by0 + bh // 2), bt, font=f_badge, fill=(*badge_fg, 255), anchor="mm")

    f1 = _load_bold_font(_headline_font_px(copy_data["line1"], 88 if is_land else (86 if is_sq else 104), 52))
    f2 = _load_bold_font(_headline_font_px(copy_data["line2"], 102 if is_land else (98 if is_sq else 120), 58))
    y1, y2 = (390, 520) if is_land else ((192, 272) if is_sq else (246 if aspect_ratio == "9:16" else 210, 368 if aspect_ratio == "9:16" else 312))
    cd.text((tx, y1), copy_data["line1"], font=f1, fill=(*_hex_to_rgb(theme["line1"], (255, 255, 255)), 255), anchor="mm", stroke_width=10, stroke_fill=(*stroke_col, 255))
    cd.text((tx, y2), copy_data["line2"], font=f2, fill=(*_hex_to_rgb(theme["line2"], (253, 224, 71)), 255), anchor="mm", stroke_width=12, stroke_fill=(*stroke_col, 255))

    if copy_data["stat_pill"]:
        sbg = _hex_to_rgb(theme["stat_bg"], (239, 68, 68))
        sfg = _hex_to_rgb(theme["stat_fg"], (255, 255, 255))
        fs = _load_bold_font(44 if is_land else 52)
        st = copy_data["stat_pill"]
        sb = cd.textbbox((0, 0), st, font=fs)
        sw, sh = sb[2] - sb[0] + 58, sb[3] - sb[1] + 28
        sx0 = card_box[2] - sw - 26
        sy0 = card_box[3] - sh - 26
        cd.rounded_rectangle([sx0, sy0, sx0 + sw, sy0 + sh], radius=sh // 2, fill=(*sbg, 255), outline=(255, 255, 255, 255), width=6)
        cd.text((sx0 + sw // 2, sy0 + sh // 2), st, font=fs, fill=(*sfg, 255), anchor="mm")

    sh_txt = copy_data["sub_hook"]
    fp = _load_bold_font(34 if is_land else 38)
    pb = cd.textbbox((0, 0), sh_txt, font=fp)
    pw, ph = min((int(W * 0.44) if is_land else W - 88), pb[2] - pb[0] + 76), pb[3] - pb[1] + 38
    px0, py0 = tx - pw // 2, (710 if is_land else (H - 122 if is_sq else (1645 if aspect_ratio == "9:16" else H - 155)))
    cd.rounded_rectangle([px0, py0, px0 + pw, py0 + ph], radius=ph // 2, fill=(*pbg, 255), outline=(255, 255, 255, 255), width=6)
    cd.text((tx, py0 + ph // 2), sh_txt, font=fp, fill=(*pfg, 255), anchor="mm")
    if not is_sq:
        cta_txt = THUMB_CTA_BY_LANG.get(str(language or "id").strip().lower(), "TONTON SAMPAI HABIS")
        cd.text((tx, (820 if is_land else H - 90)), cta_txt, font=_load_bold_font(28), fill=(255, 255, 255, 245), anchor="mm")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out_path, format="JPEG", quality=92, optimize=True)
    return out_path


def generate_viral_thumbnail(
    raw_frame_path: Optional[Path],
    out_path: Path,
    title: str,
    topic: str = "",
    script_data: Optional[dict] = None,
    stat_hint: str = "",
    theme_idx: Optional[int] = None,
    theme_index: Optional[int] = None,
    use_browser: bool = True,
    thumb_meta: Optional[dict] = None,
    aspect_ratio: str = "9:16",
    language: str = "id",
) -> Path:
    """Hasilkan thumbnail penuh warna sesuai rasio video (9:16, 16:9, 1:1, 4:5)."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ar = aspect_ratio if aspect_ratio in THUMB_DIMENSIONS else "9:16"
    chosen_idx = theme_index if theme_index is not None else theme_idx
    idx, theme = _pick_theme(topic, title, theme_idx=chosen_idx)
    copy_data = _build_thumb_copy(title, topic=topic, script_data=script_data, stat_hint=stat_hint, thumb_meta=thumb_meta)

    node = shutil.which("node")
    if ar == "9:16" and use_browser and node and CAPTURE_SINGLE_SCRIPT.exists():
        img_uri = _image_to_data_uri(Path(raw_frame_path)) if raw_frame_path else ""
        html_src = _build_thumbnail_html(img_uri, copy_data, theme, idx)
        if language and language != "id":
            cta_loc = THUMB_CTA_BY_LANG.get(str(language).strip().lower(), "TONTON SAMPAI HABIS")
            html_src = html_src.replace("TONTON SAMPAI HABIS", _html.escape(cta_loc))
        with tempfile.TemporaryDirectory() as tmp:
            html_file = Path(tmp) / "thumb.html"
            html_file.write_text(html_src, encoding="utf-8")
            try:
                proc = subprocess.run(
                    [
                        node,
                        str(CAPTURE_SINGLE_SCRIPT),
                        "--html", str(html_file.resolve()),
                        "--out", str(out_path.resolve()),
                        "--width", "1080",
                        "--height", "1920",
                        "--quality", "92",
                    ],
                    cwd=str(ROOT / "remotion_engine"),
                    capture_output=True,
                    text=True,
                    timeout=35,
                )
                if proc.returncode == 0 and out_path.exists() and out_path.stat().st_size > 15_000:
                    return out_path
            except Exception:
                pass

    return _render_thumbnail_pillow(Path(raw_frame_path) if raw_frame_path else None, out_path, copy_data, theme, aspect_ratio=ar, language=language)


def regenerate_video_cover(
    vdir: Path,
    *,
    theme_index: Optional[int] = None,
    frame_pct: Optional[float] = None,
) -> Path:
    """Buat ulang cover.jpg dari folder video dengan tema warna atau momen frame pilihan pengguna."""
    import json

    vdir = Path(vdir)
    meta = {}
    meta_path = vdir / "metadata.json"
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            meta = {}
    title = str(meta.get("title") or vdir.name.replace("-", " ").title())
    topic = str(meta.get("topic") or title)
    script_data = meta.get("script_data") if isinstance(meta.get("script_data"), dict) else None
    video_path = vdir / "video-final.mp4"
    cover_path = vdir / "cover.jpg"

    ar = str(meta.get("aspect_ratio") or "").strip()
    if ar not in THUMB_DIMENSIONS and video_path.exists():
        ffprobe = shutil.which("ffprobe")
        if ffprobe:
            try:
                pr = subprocess.run(
                    [ffprobe, "-v", "error", "-select_streams", "v:0",
                     "-show_entries", "stream=width,height", "-of", "csv=s=x:p=0", str(video_path)],
                    capture_output=True, text=True, timeout=15,
                )
                dims = (pr.stdout or "").strip().split("x")
                if len(dims) == 2:
                    vw, vh = int(dims[0]), int(dims[1])
                    ratio = vw / max(1, vh)
                    if ratio > 1.4:
                        ar = "16:9"
                    elif ratio > 0.9:
                        ar = "1:1"
                    elif ratio > 0.72:
                        ar = "4:5"
                    else:
                        ar = "9:16"
            except Exception:
                pass
    if ar not in THUMB_DIMENSIONS:
        ar = "9:16"

    # Simpan frame bersih sumber agar ganti tema berulang kali tetap tajam & tidak berlapis teks lama
    base_frame = vdir / ".cover_base.jpg"
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    pct = max(0.05, min(0.95, float(frame_pct))) if frame_pct is not None else 0.28

    raw_source: Optional[Path] = None
    with tempfile.TemporaryDirectory() as tmp:
        extracted = Path(tmp) / "frame.jpg"
        if video_path.exists() and ffmpeg and (frame_pct is not None or not base_frame.exists()):
            dur = 20.0
            if ffprobe:
                try:
                    pr = subprocess.run(
                        [ffprobe, "-v", "error", "-show_entries", "format=duration",
                         "-of", "default=noprint_wrappers=1:nokey=1", str(video_path)],
                        capture_output=True, text=True, timeout=15,
                    )
                    dur = max(1.0, float((pr.stdout or "").strip()))
                except Exception:
                    pass
            ts = max(0.2, min(dur - 0.2, dur * pct))
            try:
                subprocess.run(
                    [ffmpeg, "-y", "-v", "error", "-ss", f"{ts:.2f}", "-i", str(video_path),
                     "-frames:v", "1", "-q:v", "2", str(extracted)],
                    check=True, timeout=20,
                )
                if extracted.exists() and extracted.stat().st_size > 2000:
                    shutil.copy2(extracted, base_frame)
                    raw_source = extracted
            except Exception:
                pass
        if raw_source is None:
            raw_source = base_frame if base_frame.exists() else (cover_path if cover_path.exists() else None)
        return generate_viral_thumbnail(
            raw_source,
            cover_path,
            title=title,
            topic=topic,
            script_data=script_data,
            theme_index=theme_index,
            aspect_ratio=ar,
        )
