"""Modul Karakter Anime Berbicara / Talking Mascot Lip-Sync (2-Frame Audio Driven).
Menganalisis amplitudo volume suara narasi secara real-time dan menggerakkan mulut maskot
anime chibi (buka/tutup) sinkron dengan ucapan, 100% hemat CPU tanpa GPU/PyTorch berat.
"""

import subprocess
from pathlib import Path
from typing import Optional
import numpy as np
from PIL import Image, ImageDraw

from .config import ROOT

MASCOT_DIR = ROOT / "data" / "assets" / "mascot"


def ensure_mascot_sprites() -> tuple[Path, Path]:
    """Pastikan sprite maskot anime chibi (mulut tertutup & mulut terbuka) tersedia."""
    MASCOT_DIR.mkdir(parents=True, exist_ok=True)
    closed_path = MASCOT_DIR / "mascot_closed.png"
    open_path = MASCOT_DIR / "mascot_open.png"

    if closed_path.exists() and open_path.exists():
        return closed_path, open_path

    for state, path in [("closed", closed_path), ("open", open_path)]:
        img = Image.new("RGBA", (220, 220), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Kepala (Chibi Biru Langit Doraemon Style)
        draw.ellipse((20, 20, 200, 200), fill=(2, 132, 199, 255), outline=(15, 23, 42, 255), width=5)
        # Area Wajah Putih
        draw.ellipse((45, 55, 175, 190), fill=(255, 255, 255, 255), outline=(15, 23, 42, 255), width=3)
        # Mata Anime Besar Bersinar
        draw.ellipse((75, 50, 105, 95), fill=(255, 255, 255, 255), outline=(0, 0, 0, 255), width=2)
        draw.ellipse((115, 50, 145, 95), fill=(255, 255, 255, 255), outline=(0, 0, 0, 255), width=2)
        draw.ellipse((90, 68, 100, 82), fill=(15, 23, 42, 255))
        draw.ellipse((120, 68, 130, 82), fill=(15, 23, 42, 255))
        draw.ellipse((95, 71, 99, 76), fill=(255, 255, 255, 255))  # kilau mata
        draw.ellipse((125, 71, 129, 76), fill=(255, 255, 255, 255))
        # Hidung Merah Bulat
        draw.ellipse((102, 90, 118, 106), fill=(239, 68, 68, 255), outline=(0, 0, 0, 255), width=2)
        # Kumis
        draw.line((55, 108, 95, 108), fill=(0, 0, 0, 255), width=2)
        draw.line((55, 118, 95, 122), fill=(0, 0, 0, 255), width=2)
        draw.line((125, 108, 165, 108), fill=(0, 0, 0, 255), width=2)
        draw.line((125, 122, 165, 118), fill=(0, 0, 0, 255), width=2)
        # Mulut
        if state == "closed":
            draw.arc((85, 120, 135, 150), start=0, end=180, fill=(0, 0, 0, 255), width=4)
        else:
            draw.chord((85, 120, 135, 165), start=0, end=180, fill=(239, 68, 68, 255), outline=(0, 0, 0, 255), width=3)
            # Lidah Pink
            draw.ellipse((98, 145, 122, 163), fill=(244, 114, 182, 255))

        img.save(path)

    return closed_path, open_path


def analyze_speech_activity(audio_path: Path, fps: int = 12) -> list[bool]:
    """Analisis energi RMS audio narasi untuk menentukan kapan mulut terbuka (speaking)."""
    cmd = [
        "ffmpeg", "-y", "-i", str(audio_path),
        "-f", "s16le", "-ac", "1", "-ar", "16000", "pipe:1"
    ]
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0:
        return []

    samples = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32)
    sample_rate = 16000
    samples_per_frame = int(sample_rate / fps)
    total_frames = int(len(samples) / samples_per_frame)

    activity: list[bool] = []
    # Ambang batas energi (threshold) untuk mendeteksi vokal
    threshold = 800.0

    for i in range(total_frames):
        chunk = samples[i * samples_per_frame: (i + 1) * samples_per_frame]
        rms = np.sqrt(np.mean(chunk ** 2)) if len(chunk) > 0 else 0.0
        # Bergantian mulut terbuka saat bersuara
        is_speaking = (rms > threshold) and (i % 2 == 0 or rms > 2000.0)
        activity.append(bool(is_speaking))

    return activity


def overlay_talking_mascot(video_path: Path, audio_path: Path, out_path: Path,
                           pos_x: int = 500, pos_y: int = 860) -> Path:
    """Tempelkan maskot anime yang mulutnya berbicara mengikuti audio ke pojok video."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    closed_png, open_png = ensure_mascot_sprites()
    activity = analyze_speech_activity(audio_path, fps=12)

    if not activity:
        # Fallback copy video jika gagal ekstraksi PCM
        out_path.write_bytes(video_path.read_bytes())
        return out_path

    # Buat direktori frame animasi maskot
    work_dir = out_path.parent / "mascot_anim_tmp"
    work_dir.mkdir(parents=True, exist_ok=True)

    # Simpan frame transparan
    img_closed = Image.open(closed_png)
    img_open = Image.open(open_png)

    for idx, is_open in enumerate(activity):
        img_to_use = img_open if is_open else img_closed
        img_to_use.save(work_dir / f"m_{idx:04d}.png")

    # Render video overlay transparan
    mascot_clip = work_dir / "mascot_track.mov"
    cmd_mascot = [
        "ffmpeg", "-y", "-framerate", "12",
        "-i", str(work_dir / "m_%04d.png"),
        "-c:v", "png", "-pix_fmt", "rgba",
        str(mascot_clip)
    ]
    subprocess.run(cmd_mascot, check=True, capture_output=True)

    # Gabungkan ke video utama menggunakan overlay filter FFmpeg
    cmd_overlay = [
        "ffmpeg", "-y",
        "-i", str(video_path),
        "-i", str(mascot_clip),
        "-filter_complex", f"[0:v][1:v]overlay={pos_x}:{pos_y}:eof_action=pass[v]",
        "-map", "[v]", "-map", "0:a?",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "copy",
        str(out_path)
    ]
    subprocess.run(cmd_overlay, check=True, capture_output=True)

    # Bersihkan frame sementara
    import shutil
    shutil.rmtree(work_dir, ignore_errors=True)
    return out_path
