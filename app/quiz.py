"""Modul Quiz & Gamifikasi Interaktif — Format Pengetahuan Paling Viral di Shorts/TikTok.
Menghasilkan struktur naskah tebak-tebakan (A vs B), countdown timer visual (3..2..1..),
dan efek suara detak jam untuk memicu banjir komentar dari audiens.
"""

import re
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

from .config import ROOT
from .audio_assets import ensure_audio_assets


def is_quiz_topic(text: str) -> bool:
    """Deteksi apakah topik merupakan kuis / pertanyaan tebak-tebakan."""
    q_words = ["kuis", "tebak", "manakah", "apakah kamu tahu", "pilihan", "a atau b", "quiz"]
    lower = text.lower()
    return any(qw in lower for qw in q_words) or ("?" in text and ("lebih" in lower or "siapa" in lower or "apa" in lower))


def build_quiz_script(question: str, option_a: str, option_b: str, correct_option: str, explanation: str) -> dict:
    """Susun naskah kuis 4-scene berdaya retensi tinggi."""
    hook = f"Kuis 3 detik! {question} Tebak, A atau B?"
    fact_choices = f"Pilihan A: {option_a}. Atau Pilihan B: {option_b}."
    fact_countdown = "Tiga, dua, satu... Waktu habis!"
    fact_reveal = f"Jawabannya adalah {correct_option}! {explanation}"
    closing = "Berapa yang tebakannya benar? Tulis jawabanmu di kolom komentar ya!"

    return {
        "hook": hook,
        "facts": [fact_choices, fact_countdown, fact_reveal],
        "closing": closing,
        "script": f"{hook} {fact_choices} {fact_countdown} {fact_reveal} {closing}",
        "quiz_meta": {
            "question": question,
            "option_a": option_a,
            "option_b": option_b,
            "correct": correct_option,
            "explanation": explanation
        }
    }


def generate_countdown_clip(out_path: Path, duration_seconds: float = 3.0) -> Path:
    """Hasilkan klip video 9:16 vertikal animasi timer 3..2..1.. dengan audio detak jam."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists() and out_path.stat().st_size > 10000:
        return out_path

    assets = ensure_audio_assets()
    tick_sound = assets["tick"]

    frames_dir = out_path.parent / "countdown_frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    # Buat 3 kartu visual: 3, 2, 1
    steps = [("3", "SIAP-SIAP...", (245, 158, 11)),
             ("2", "PIKIRKAN...", (234, 88, 12)),
             ("1", "JAWAB SEKARANG!", (220, 38, 38))]

    clip_parts = []
    for idx, (num, label, ring_color) in enumerate(steps, 1):
        img_path = frames_dir / f"step_{idx}.png"
        img = Image.new("RGB", (720, 1280), color=(15, 23, 42))
        draw = ImageDraw.Draw(img)

        # Header Badge
        draw.rounded_rectangle((160, 280, 560, 340), radius=16, fill=(30, 41, 59), outline=(56, 189, 248), width=3)
        draw.text((230, 295), "⏳ KUIS HITUNG MUNDUR", fill=(56, 189, 248))

        # Lingkaran Timer Utama
        cx, cy, r = 360, 640, 160
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(30, 41, 59), outline=ring_color, width=12)

        # Angka Besar di Tengah
        draw.text((cx - 40, cy - 80), num, fill=(255, 255, 255))

        # Label bawah lingkaran
        draw.text((cx - 80, cy + 200), label, fill=ring_color)

        img.save(img_path)

        # Render video 1 detik per nomor + audio detak jam
        part_clip = frames_dir / f"part_{idx}.mp4"
        cmd = [
            "ffmpeg", "-y", "-loop", "1", "-i", str(img_path),
            "-i", str(tick_sound),
            "-c:v", "libx264", "-t", "1.0", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-shortest", str(part_clip)
        ]
        subprocess.run(cmd, check=True, capture_output=True)
        clip_parts.append(part_clip)

    # Gabungkan 3 part menjadi 1 klip utuh 3 detik
    list_file = frames_dir / "list.txt"
    with list_file.open("w", encoding="utf-8") as f:
        for p in clip_parts:
            f.write(f"file '{p.resolve().as_posix()}'\n")

    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
        "-c", "copy", str(out_path)
    ], check=True, capture_output=True)

    return out_path
