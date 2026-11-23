"""Modul Layar Ganda / Split-Screen (Viral Retention Booster ala TikTok & Reels).
Menggabungkan video edukasi utama di bagian atas (50%) dan video latar yang memikat /
satisfying di bagian bawah (50%) menggunakan filter vstack FFmpeg.
"""

import math
import subprocess
from pathlib import Path
from typing import Optional
from PIL import Image, ImageDraw

from .config import ROOT

ASSETS_SPLIT_DIR = ROOT / "data" / "assets" / "satisfying"


def generate_satisfying_loop(out_path: Path, duration_seconds: float = 30.0, fps: int = 25) -> Path:
    """Hasilkan video latar satisfying kinetik animasi prosedural (720x640) berulang mulus."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists() and out_path.stat().st_size > 20000:
        return out_path

    frames_dir = out_path.parent / "satisfying_frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    total_frames = 50  # 2 detik loop yang di-stream berulang
    width, height = 720, 640

    for f_idx in range(total_frames):
        img = Image.new("RGB", (width, height), (15, 23, 42))
        draw = ImageDraw.Draw(img)

        t = f_idx / total_frames
        cx, cy = width // 2, height // 2

        # Cincin partikel kinetik berputar
        for ring in range(1, 6):
            r = ring * 45
            angle_offset = t * 2 * math.pi * (1 if ring % 2 == 0 else -1)
            num_dots = 16
            for d in range(num_dots):
                theta = (d / num_dots) * 2 * math.pi + angle_offset
                px = int(cx + r * math.cos(theta))
                py = int(cy + (r * 0.7) * math.sin(theta))
                dot_r = 6 + int(3 * math.sin(t * 2 * math.pi + ring))
                # Warna gradasi neon pastel
                color = (
                    int(100 + 120 * math.sin(theta)),
                    int(180 + 75 * math.cos(theta)),
                    int(220 + 35 * math.sin(t * math.pi))
                )
                draw.ellipse((px - dot_r, py - dot_r, px + dot_r, py + dot_r), fill=color)

        frame_file = frames_dir / f"frame_{f_idx:03d}.png"
        img.save(frame_file)

    cmd = [
        "ffmpeg", "-y", "-framerate", str(fps),
        "-i", str(frames_dir / "frame_%03d.png"),
        "-stream_loop", "-1", "-t", str(duration_seconds),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an",
        str(out_path)
    ]
    subprocess.run(cmd, check=True, capture_output=True)

    # Bersihkan file frame
    import shutil
    shutil.rmtree(frames_dir, ignore_errors=True)
    return out_path


def make_split_screen_video(top_video: Path, out_path: Path,
                            bottom_video: Optional[Path] = None,
                            duration_seconds: Optional[float] = None) -> Path:
    """Gabungkan top_video (edukasi 720x640) dan bottom_video (satisfying 720x640) menjadi 720x1280."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if not bottom_video or not bottom_video.exists():
        # Coba ambil klip nyata dari web via yt-dlp, fallback ke animasi kinetik lokal jika offline
        try:
            from .broll_downloader import download_broll_clip
            bottom_video = download_broll_clip("satisfying kinetic sand no copyright", duration_seconds=duration_seconds or 40.0)
        except Exception:
            bottom_video = None

        if not bottom_video or not bottom_video.exists():
            sat_path = ASSETS_SPLIT_DIR / "satisfying_loop.mp4"
            bottom_video = generate_satisfying_loop(sat_path, duration_seconds=duration_seconds or 40.0)

    filter_complex = (
        "[0:v]scale=720:640:force_original_aspect_ratio=increase,crop=720:640[top];"
        "[1:v]scale=720:640:force_original_aspect_ratio=increase,crop=720:640[bot];"
        "[top][bot]vstack=inputs=2[v]"
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", str(top_video),
        "-stream_loop", "-1", "-i", str(bottom_video),
        "-filter_complex", filter_complex,
        "-map", "[v]", "-map", "0:a?",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-shortest",
        str(out_path)
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    return out_path
