"""Perakit video final dengan komposisi baku yang sudah disetujui.
Mendukung lintas sistem operasi: Windows, Linux, dan macOS.

Alur `assemble`:
  1. Gabungkan klip-klip scene (sudah di-render dari prompt di storyboard)
     menjadi satu video mentah, urut sesuai nama file.
  2. Baca durasi narasi (ffprobe), lalu perlambat sedikit video mentah
     supaya pas dengan narasi (setpts = durasi_narasi / durasi_video).
  3. Bakar subtitle baku: bawah, latar kuning, teks hitam tebal, kecil,
     satu baris per frasa (lihat app/subtitles.py).
  4. Audio final = narasi suara (audio klip asli dibuang).
"""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from .subtitles import make_srt, phrase_timings, split_phrases

# Komposisi subtitle baku — konsisten di semua video
SUBTITLE = {
    "position": "bottom",
    "background": "yellow",
    "text_color": "black",
    "fontsize": 26,
    "boxborderw": 12,
    "y": "h-160",
    "font_bold": True,
}

FONT_CANDIDATES = [
    # Windows
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/segoeui.ttf",
    # Linux Debian / Ubuntu / Docker
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    # macOS
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/Library/Fonts/Arial.ttf",
]


def find_font() -> str:
    """Cari font tebal yang tersedia di sistem operasi saat ini."""
    for candidate in FONT_CANDIDATES:
        if Path(candidate).exists():
            return candidate
    raise FileNotFoundError(
        "Font sistem tidak ditemukan. Di Linux pasang: apt install fonts-dejavu-core. "
        "Di Windows pastikan C:/Windows/Fonts/arialbd.ttf tersedia."
    )


def _escape_ffmpeg_path(path: str | Path) -> str:
    """Escape path agar aman di dalam filter FFmpeg drawtext di Windows & Linux."""
    p = str(path).replace("\\", "/")
    return p.replace(":", "\\:")


def _run(cmd: list[str]) -> None:
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg gagal: {result.stderr[-1500:]}")


def _duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(result.stdout.strip().split("=", 1)[1])


def _concat_clips(clips: list[Path], out_path: Path) -> None:
    list_file = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
            for clip in clips:
                # Format posix agar tidak error di Windows
                f.write(f"file '{clip.resolve().as_posix()}'\n")
            list_file = Path(f.name)
        _run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
              "-c", "copy", str(out_path)])
    finally:
        if list_file and list_file.exists():
            try:
                list_file.unlink()
            except Exception:
                pass


def create_motion_clips_from_images(images: list[Path], scenes: list[dict], out_clips_dir: Path) -> list[Path]:
    """Ubah gambar AI statis menjadi klip animasi video bergerak dinamis (Ken Burns effect)."""
    out_clips_dir = Path(out_clips_dir)
    out_clips_dir.mkdir(parents=True, exist_ok=True)
    clips = []

    for i, img in enumerate(images):
        scene_info = scenes[i] if i < len(scenes) else {}
        duration = float(scene_info.get("duration_seconds", 5))
        clip_path = out_clips_dir / f"clip_{i+1:02d}.mp4"
        frames = max(25, int(duration * 25))

        # Variasi arah kamera dinamis per scene:
        if i % 4 == 0:
            zoom_filter = f"zoompan=z='min(zoom+0.0012,1.25)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=720x1280:fps=25"
        elif i % 4 == 1:
            zoom_filter = f"zoompan=z='1.15':d={frames}:x='iw/2-(iw/zoom/2)':y='(ih-ih/zoom)*(on/{frames})':s=720x1280:fps=25"
        elif i % 4 == 2:
            zoom_filter = f"zoompan=z='min(zoom+0.0015,1.30)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/3-(ih/zoom/3)':s=720x1280:fps=25"
        else:
            zoom_filter = f"zoompan=z='if(lte(zoom,1.0),1.25,max(1.001,zoom-0.0012))':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=720x1280:fps=25"

        vf = f"scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,{zoom_filter}"

        cmd = [
            "ffmpeg", "-y", "-loop", "1", "-i", str(img),
            "-vf", vf, "-t", str(duration),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(clip_path)
        ]
        _run(cmd)
        clips.append(clip_path)

    return clips


def assemble_video(clips: list[Path], narration: Path, script_text: str,
                   output: Path, work_dir: Path | None = None,
                   include_bgm: bool = True, include_sfx: bool = True,
                   scene_durations: list[float] | None = None,
                   enable_progress_bar: bool = True) -> dict:
    """Rakit video final: klip + audio narasi (BGM & SFX mixing) + subtitle karaoke + neon progress bar."""
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise FileNotFoundError("ffmpeg / ffprobe tidak ditemukan di sistem ini. Pasang FFmpeg terlebih dahulu.")
    if not clips:
        raise ValueError("Tidak ada klip video (.mp4) di folder --clips.")
    if not narration.exists():
        raise FileNotFoundError(f"File narasi tidak ditemukan: {narration}")

    narration_seconds = _duration(narration)

    work = work_dir or output.parent
    work.mkdir(parents=True, exist_ok=True)

    # 1. Ekstraksi Kata Milidetik & Subtitle Karaoke ASS (Hormozi Style)
    from .audio_assets import detect_contextual_sfx, mix_production_audio
    from .subtitles import extract_word_timestamps, make_karaoke_ass, make_srt, split_phrases

    phrases = split_phrases(script_text)
    make_srt(phrases, narration_seconds, work / "subtitle.srt")

    words_data = extract_word_timestamps(narration, script_text=script_text, total_seconds=narration_seconds)
    contextual_sfx = detect_contextual_sfx(words_data)

    ass_path = work / "subtitle.ass"
    make_karaoke_ass(words_data, ass_path, highlight_color="&H0000FFFF&", font_size=48, margin_v=340)

    # 2. Mix Audio Soundtrack (Narasi + Lofi BGM ducking + SFX Transisi + Contextual SFX)
    enhanced_audio = work / "audio-soundtrack-final.m4a"
    try:
        mix_production_audio(
            narration_path=narration,
            out_path=enhanced_audio,
            scene_durations=scene_durations,
            include_bgm=include_bgm,
            include_sfx=include_sfx,
            contextual_sfx=contextual_sfx,
            bgm_volume=0.10
        )
        audio_to_use = enhanced_audio
    except Exception as exc:
        print(f"[Audio Mix] Gagal mix BGM/SFX ({exc}), menggunakan narasi vokal saja.")
        audio_to_use = narration

    raw = work / "video-mentah-gabungan.mp4"
    _concat_clips(sorted(clips), raw)
    video_seconds = _duration(raw)
    stretch = narration_seconds / video_seconds if video_seconds else 1.0

    # 3. Filter Video: Stretch + Neon Retention Progress Bar (Top) + Subtitle Karaoke + BT.709 eksplisit
    if enable_progress_bar and narration_seconds > 0:
        pbar = f"drawbox=x=0:y=0:w=iw*(t/{narration_seconds:.2f}):h=8:color=0x00E5FF@0.95:t=fill"
        vf = (
            f"[0:v]setpts={stretch:.4f}*PTS,{pbar},subtitles={ass_path.name},"
            "scale=in_color_matrix=bt709:out_color_matrix=bt709,format=yuv420p[v]"
        )
    else:
        vf = (
            f"[0:v]setpts={stretch:.4f}*PTS,subtitles={ass_path.name},"
            "scale=in_color_matrix=bt709:out_color_matrix=bt709,format=yuv420p[v]"
        )

    raw_name = raw.name if raw.parent == work else str(raw)
    audio_name = audio_to_use.name if audio_to_use.parent == work else str(audio_to_use)
    output_name = output.name if output.parent == work else str(output)

    cmd = [
        "ffmpeg", "-y", "-i", raw_name, "-i", audio_name,
        "-filter_complex", vf, "-map", "[v]", "-map", "1:a",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "aac", "-movflags", "+faststart",
        "-shortest", output_name
    ]
    res = subprocess.run(cmd, cwd=str(work), capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg gagal merakit video: {res.stderr[-1500:]}")

    return {
        "output": str(output),
        "duration_seconds": _duration(output),
        "narration_seconds": narration_seconds,
        "video_seconds_before_stretch": video_seconds,
        "stretch_factor": round(stretch, 4),
        "subtitle_phrases": len(phrases),
        "subtitle_style": SUBTITLE,
    }


ANIMATION_STYLES = {
    1: {
        "name": "low-poly 3D Indonesia",
        "description": "Animasi 3D low-poly, berlatar suasana Indonesia sehari-hari.",
    },
    2: {
        "name": "anime Jepang 2D (nuansa edukasi anak klasik)",
        "description": "Animasi 2D cel anime cerah, karakter orisinal yang ramah dan ekspresif.",
    },
    3: {
        "name": "kartun 2D datar menyatu (single-reference)",
        "description": "Kartun 2D datar outline tebal, tokoh dan latar konsisten antar scene.",
    },
    4: {
        "name": "sinematik realistis / dokumenter sains",
        "description": "Visual 4K photorealistic, pencahayaan sinematik dengan sudut pandang makro tajam.",
    },
    5: {
        "name": "3D Toon Remotion (Karakter 2D di Dunia 3D Three.js)",
        "description": "Animasi 3D programatis Three.js + Remotion: karakter kartun bergerak nyata, ink outline, lens blur, dan gliding camera.",
    },
    6: {
        "name": "Motion Graphics 2D Anime Keluarga (Gaya Doraemon & Cerita Dunia — Remotion 1080p)",
        "description": "Animasi 2D cel-shaded 1080x1920 @ 30fps di Remotion: maskot lucu Momo dengan lip-sync, 14 latar dunia penuh (kota, negara, sejarah, alam), kartu cerita & wisata, serta kinetic captions.",
    },
    7: {
        "name": "HTML Whiteboard Mewah (Zoom In/Out & 12 Arketipe)",
        "description": "Studio whiteboard HTML5-to-MP4 dengan 12 arketipe ilustrasi berbeda, pena spidol real-time, warna stabilo, kamera zoom in/out & pan halus, serta subtitle karaoke.",
    },
    8: {
        "name": "HTML Stickman Dinamis (Zoom In/Out & Lip-Sync)",
        "description": "Stickman HTML5-to-MP4 dengan 8 pose ekspresif, kedip mata, lip-sync kata, 10 prop latar spesifik topik, dan kamera zoom in/out.",
    },
    9: {
        "name": "3D Blender AI Studio (Kalau Boleh Tau & Jalanan)",
        "description": "Render 3D Blender Cycles via 5 Space ZeroGPU H200 gratis dengan transisi xfade, header viral, subtitle karaoke, dan ekspor skrip Blender bpy.",
    },
    11: {
        "name": "HTML 3D Diorama (Three.js Gaya Contoh HTML)",
        "description": "Animasi diorama 3D Three.js mandiri dalam 1 file HTML (awan, burung, pohon, kendaraan, cutaway atap, siang-malam, orbit zoom in/out) direkam ke MP4.",
    },
    12: {
        "name": "HTML Motion Infografis Modern (Kartu Kaca & Grafik)",
        "description": "Infografis HTML5-to-MP4 modern dengan kartu glassmorphism, bar chart, radial gauge, timeline bernomor, dan kamera zoom in/out.",
    },
    13: {
        "name": "HTML Kartun 2D (Paket Template)",
        "description": "Template animasi kartun 2D ekspresif dengan langit dinamis, zoom sorotan, dan subtitle karaoke kata-per-kata.",
    },
    14: {
        "name": "HTML Chibi Anime (Paket Template)",
        "description": "Template karakter chibi pastel cerah dengan efek bintang/hati dan kamera zoom sorotan.",
    },
    15: {
        "name": "HTML Maskot Hewan (Paket Template)",
        "description": "Template maskot kucing oranye lucu melompat & berkedip di taman cerah dengan zoom sorotan.",
    },
    16: {
        "name": "HTML Robot Tech (Paket Template)",
        "description": "Template robot futuristik & jaringan cyber biru neon dengan zoom sorotan teknologi.",
    },
    17: {
        "name": "HTML Paper Cutout (Paket Template)",
        "description": "Template lapisan kertas berlapis bayangan hangat (paper craft) dengan paralaks halus.",
    },
    18: {
        "name": "HTML Pixel Art (Paket Template)",
        "description": "Template game retro 8-bit piksel penuh warna dengan awan bergerak & sorotan kotak.",
    },
    19: {
        "name": "HTML Clay Plastisin (Paket Template)",
        "description": "Template gaya plastisin empuk menggemaskan dengan animasi kenyal & sorotan blob.",
    },
    20: {
        "name": "HTML Komik Panel (Paket Template)",
        "description": "Template panel komik halftone pop-art dengan efek suara dinamis & burst zoom.",
    },
    21: {
        "name": "HTML Peta Perjalanan (Paket Template)",
        "description": "Template peta rute perjalanan animasi dengan kendaraan bergerak & pin 5 tahap dinamis.",
    },
    33: {
        "name": "Hybrid 2.5D Cinema (Gambar AI Per-Shot + Animasi 2.5D Parallax)",
        "description": "1 gambar ilustrasi penuh per kalimat suara + dolly/zoom/pan 2.5D parallax, cross-dissolve cahaya & partikel bokeh 30fps.",
    },
    34: {
        "name": "Video Data Internet (Klip Nyata + Riset Web)",
        "description": "Bukan animasi: klip video & foto asli dari internet + riset fakta web real-time, suara tetap natural.",
    },
}


def visual_prompt_for_style(style: int, setting: str, action: str) -> str:
    """Pilih prompt AI video sesuai opsi gaya yang ditentukan."""
    s = int(style)
    if s == 9:
        return (
            "Vertical 9:16 1080p 3D engineering cutaway explainer (Blender Cycles / Three.js PBR studio lighting), "
            f"cross-section plane facing camera, animated flow arrows and clean technical callouts: {action}, {setting}"
        )
    elif s == 8:
        return (
            "Vertical 9:16 minimal hand-drawn stickman animation (Casually Explained / B1 style), "
            f"clean expressive stick figure with subtle ink boil, minimal props and punchy headline: {action}, {setting}"
        )
    elif s == 7:
        return (
            "Vertical 9:16 live-sketch whiteboard animation (#FEFEFC warm paper canvas, B9 style), "
            f"single-pen monoline black ink strokes with red emphasis highlights: {action}, {setting}"
        )
    elif s == 6:
        return (
            "Vertical 9:16 1080p 2D vector motion graphics explainer (Kurzgesagt / Kok Bisa / Vox style), "
            f"bold geometric vector art, smooth kinetic typography, animated cutaway diagram: {action}, {setting}"
        )
    elif s == 2:
        return (
            "Vertical 9:16 short video, Japanese 2D anime cel animation, bright warm colors, "
            f"expressive original characters, educational anime mood: {action}, at {setting}, "
            "warm ambient lighting, masterwork composition, 60fps feel"
        )
    elif s == 3:
        return (
            "Vertical 9:16 short video, flat 2D vector cartoon, bold clean outlines, vibrant flat colors: "
            f"{action}, at {setting}, animate the exact same reference character, "
            "consistent clothing and face, clean solid background"
        )
    elif s == 4:
        return (
            "Vertical 9:16 short video, 4K UHD photorealistic cinematic documentary footage: "
            f"{action}, at {setting}, anamorphic lens, shallow depth of field, dramatic natural lighting, "
            "macro lens detail, highly realistic physics, 30fps smooth motion"
        )
    elif s == 5:
        return (
            "Vertical 9:16 short video, 2D cartoon characters inside a colourful 3D Three.js world, "
            f"ink outlines, lens blur depth of field, painted town architecture: {action}, at {setting}, "
            "gliding cinematic camera movements, whimsical storybook aesthetic"
        )
    # Default: style 1 (low-poly 3D)
    return (
        "Vertical 9:16 short video, clean low-poly 3D animation, isometric or dynamic camera angle: "
        f"{action}, set in {setting}, authentic Indonesian atmosphere and details, "
        "warm natural lighting, vibrant pastel palette, stylized 3D render"
    )
