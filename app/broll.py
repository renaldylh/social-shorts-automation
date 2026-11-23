"""Pencari & Pengunduh B-Roll Video Stok Nyata (Pexels / Open Stock API Gratis).
Menyediakan rekaman video 4K/HD bebas royalti untuk konten Tips & Trik / Sains nyata.
Jika PEXELS_API_KEY tidak diatur, otomatis fallback ke sistem grafis animasi lokal.
"""

import os
import re
import subprocess
from pathlib import Path
from typing import Optional
import requests

from .config import ROOT

BROLL_CACHE = ROOT / "data" / "assets" / "broll_cache"


KEYWORD_MAP_ID_TO_EN = {
    "air": "water drop splash slow motion",
    "kloset": "toilet plumbing bathroom water pipe",
    "aspal": "road asphalt highway construction",
    "mobil": "car driving highway engine mechanical",
    "pesawat": "airplane flying clouds sky cockpit",
    "kucing": "cute cat looking close up",
    "baterai": "smartphone charging battery electricity",
    "baju": "folding clean clothes laundry fabric",
    "otak": "human brain neuroscience thought animation",
    "uang": "counting money cash banknotes wealth",
    "tidur": "person sleeping peacefully night bedroom",
    "makan": "healthy food eating delicious kitchen",
    "kopi": "pouring hot coffee cup steam morning",
    "hp": "scrolling smartphone screen hand technology",
    "kuman": "bacteria microscope science laboratory zoom",
    "semut": "ants marching macro nature colony",
    "lampu": "light bulb glowing idea electricity",
    "mata": "human eye pupil blinking macro look",
    "tulang": "human skeleton bone anatomy x-ray",
    "saham": "stock market financial chart trading graph",
    "gula": "sugar cubes dissolving cup glass sweet",
    "bumi": "planet earth spinning space cosmos orbit",
    "matahari": "sun solar flare bright space star",
    "hujan": "heavy rain drops window glass storm",
    "petir": "lightning strike dark night storm clouds",
    "api": "fire flames burning warm slow motion",
    "es": "ice cubes melting cold fresh crystal",
    "jam": "clock ticking time lapse gears mechanical",
    "jantung": "human heart beating pulse medicine cardio",
}


def extract_keywords_from_scene(scene: dict) -> str:
    """Ekstraksi kata kunci kontekstual dari subject, action, atau visual_prompt scene."""
    # 1. Coba dari visual prompt bahasa Inggris jika ada
    vp = scene.get("visual_prompt", "")
    if vp and len(vp) > 10:
        words = re.findall(r"\b[A-Za-z]{4,}\b", vp.lower())
        stopwords = {"vertical", "short", "video", "showing", "style", "high", "detail", "close", "anime", "masterwork"}
        filtered = [w for w in words if w not in stopwords]
        if len(filtered) >= 2:
            return " ".join(filtered[:3])

    # 2. Coba dari subject dan action bahasa Indonesia
    subj = (scene.get("subject", "") + " " + scene.get("action", "")).lower()
    for id_kw, en_query in KEYWORD_MAP_ID_TO_EN.items():
        if id_kw in subj:
            return en_query

    return "science technology laboratory motion"


def translate_keyword_for_stock(text_id: str) -> str:
    """Ekstraksi kata kunci bahasa Inggris yang cocok untuk pencarian stok video."""
    lower = text_id.lower()
    for id_kw, en_query in KEYWORD_MAP_ID_TO_EN.items():
        if id_kw in lower:
            return en_query
    return "science laboratory experiment macro"


def fetch_contextual_stock_video(scene: dict, out_path: Path, duration_max: float = 8.0) -> Optional[Path]:
    """Cari dan unduh video B-roll kontekstual per scene secara otomatis."""
    query = extract_keywords_from_scene(scene)
    return fetch_pexels_video(query, out_path, duration_max=duration_max)


def fetch_pexels_video(query: str, out_path: Path, duration_max: float = 8.0) -> Optional[Path]:
    """Cari dan unduh video stok 9:16 vertikal gratis dari Pexels API."""
    api_key = os.environ.get("PEXELS_API_KEY")
    if not api_key:
        return None

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists() and out_path.stat().st_size > 50000:
        return out_path

    url = f"https://api.pexels.com/videos/search?query={query}&orientation=portrait&per_page=3"
    headers = {"Authorization": api_key, "User-Agent": "Mozilla/5.0"}

    try:
        resp = requests.get(url, headers=headers, timeout=10)
        if resp.status_code != 200:
            return None
        data = resp.json()
        videos = data.get("videos", [])
        if not videos:
            return None

        # Ambil video pertama dan cari file berformat vertikal HD
        selected_file = None
        for v in videos:
            for vf in v.get("video_files", []):
                # Cari rasio 9:16 atau kualitas HD
                if vf.get("width", 0) <= vf.get("height", 0) and vf.get("link"):
                    selected_file = vf.get("link")
                    break
            if selected_file:
                break

        if not selected_file:
            return None

        # Unduh file mentah
        tmp_download = out_path.with_suffix(".tmp.mp4")
        with requests.get(selected_file, stream=True, timeout=20) as r:
            r.raise_for_status()
            with open(tmp_download, "wb") as f:
                for chunk in r.iter_content(chunk_size=65536):
                    f.write(chunk)

        # Standarisasi resolusi 720x1280 25fps via FFmpeg
        cmd = [
            "ffmpeg", "-y", "-i", str(tmp_download),
            "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280",
            "-t", str(duration_max),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an",
            str(out_path)
        ]
        subprocess.run(cmd, check=True, capture_output=True)
        tmp_download.unlink(missing_ok=True)
        return out_path
    except Exception as exc:
        print(f"[B-Roll] Gagal mengunduh stok video Pexels ({exc}), fallback ke ilustrasi.")
        return None
