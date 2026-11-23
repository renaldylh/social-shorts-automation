"""Modul Pengunduh B-Roll & Klip Satisfying Otomatis berbasis yt-dlp.
Mengambil video latar bebas hak cipta / creative commons dari web untuk mode Split-Screen
dan transisi pemikat retensi (kinetik, kinetic sand, satisfying soap cutting, slime).
Dilengkapi fallback mulus ke loop animasi prosedural lokal jika offline.
"""

import os
import shutil
import subprocess
from pathlib import Path
from typing import Optional

from .config import ROOT

BROLL_CACHE_DIR = ROOT / "data" / "broll_cache"


def download_broll_clip(search_term: str = "satisfying kinetic sand no copyright",
                        duration_seconds: float = 30.0,
                        output_path: Optional[Path] = None) -> Optional[Path]:
    """Cari dan unduh klip B-roll satisfying via yt-dlp dengan batas durasi dan resolusi 720p."""
    BROLL_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    if output_path is None:
        safe_name = "".join(c if c.isalnum() else "_" for c in search_term)[:25]
        output_path = BROLL_CACHE_DIR / f"broll_{safe_name}.mp4"

    if output_path.exists() and output_path.stat().st_size > 50000:
        return output_path

    try:
        import yt_dlp

        temp_template = str(BROLL_CACHE_DIR / "temp_dl_%(id)s.%(ext)s")
        ydl_opts = {
            "format": "bestvideo[height<=720][ext=mp4]/best[height<=720]/best",
            "outtmpl": temp_template,
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "max_downloads": 1,
            # Ambil hanya klip berdurasi wajar (30s - 180s)
            "match_filter": yt_dlp.utils.match_filter_func("duration > 15 & duration < 300"),
        }

        query = f"ytsearch1:{search_term}"
        print(f"\n[B-Roll Harvester] Mencari klip di web: '{search_term}'...")

        downloaded_file = None
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(query, download=True)
            if info and "entries" in info and len(info["entries"]) > 0:
                entry = info["entries"][0]
                expected_fn = ydl.prepare_filename(entry)
                if Path(expected_fn).exists():
                    downloaded_file = Path(expected_fn)

        if downloaded_file and downloaded_file.exists():
            # Potong ke durasi yang dibutuhkan dengan FFmpeg
            trim_cmd = [
                "ffmpeg", "-y",
                "-i", str(downloaded_file),
                "-t", str(duration_seconds),
                "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-an",
                str(output_path)
            ]
            subprocess.run(trim_cmd, capture_output=True, check=True)
            try:
                downloaded_file.unlink(missing_ok=True)
            except Exception:
                pass
            print(f"[B-Roll Harvester] Klip siap: {output_path.name}")
            return output_path

    except Exception as exc:
        print(f"[B-Roll Harvester Notice]: {exc}. Beralih ke generator prosedural lokal.")

    return None
