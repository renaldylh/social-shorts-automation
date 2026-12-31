"""Modul Jembatan Integrasi Remotion (Explainer 2D 1080p & 3D Toon Bridge).
Menyediakan:
1. ExplainerShort (Style 6): Motion Graphics 2D 1080x1920 @ 30fps (Kurzgesagt/Kok Bisa/Vox).
2. BridgeShort (Style 5): Three.js 3D Toon eksperimental.
"""

import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Optional

from .config import ROOT, env

REMOTION_DIR = ROOT / "remotion_engine"


def is_remotion_available() -> bool:
    """Periksa apakah runtime Node.js dan paket Remotion terpasang."""
    node_installed = shutil.which("node") is not None
    node_modules_exist = (REMOTION_DIR / "node_modules").exists()
    return bool(node_installed and node_modules_exist)


RENDER_PRESETS = {
    # preset: (scale, fps)
    "turbo": (480.0 / 1080.0, 24),  # 480x854 @ 24fps  -> super cepat & ringan
    "fast": (2.0 / 3.0, 24),        # 720x1280 @ 24fps -> ~3-4x lebih cepat
    "balanced": (1.0, 30),          # 1080x1920 @ 30fps -> JPEG capture + veryfast x264
    "ultra": (1.0, 30),             # 1080x1920 @ 30fps -> kualitas maksimum
}


def resolve_preset(preset: Optional[str]) -> str:
    """Normalisasi nama preset render (default dari env RENDER_PRESET atau 'balanced')."""
    p = (preset or env("RENDER_PRESET") or "balanced").strip().lower()
    return p if p in RENDER_PRESETS else "balanced"


def render_explainer_video(
    props_path: Path,
    output_mp4: Path,
    cover_jpg: Optional[Path] = None,
    still_frame: int = 36,
    scale: float = 1.0,
    preset: Optional[str] = None,
    comp_id: str = "ExplainerShort",
) -> bool:
    """Render klip Remotion (ExplainerShort atau Engineering3DShort) dengan bundle cache + JPEG capture."""
    preset = resolve_preset(preset)
    if not is_remotion_available():
        raise RuntimeError(
            "Remotion engine belum siap. Pastikan Node.js terinstal dan jalankan `npm install` di folder remotion_engine."
        )

    render_script = REMOTION_DIR / "render_explainer.mjs"
    if not render_script.exists():
        raise FileNotFoundError(f"Script render Explainer tidak ditemukan: {render_script}")

    props_path = Path(props_path).resolve()
    output_mp4 = Path(output_mp4).resolve()
    output_mp4.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        "node",
        "render_explainer.mjs",
        "--comp",
        comp_id,
        "--props",
        str(props_path),
        "--out",
        str(output_mp4),
        "--scale",
        str(scale),
        "--preset",
        preset,
    ]
    if cover_jpg is not None:
        cover_jpg = Path(cover_jpg).resolve()
        cover_jpg.parent.mkdir(parents=True, exist_ok=True)
        cmd.extend(["--still", str(cover_jpg), "--still-frame", str(still_frame)])

    print(
        f"\n[Remotion Explainer] Merender animasi 2D {round(1080 * scale)}x{round(1920 * scale)} "
        f"(preset={preset})..."
    )
    env = os.environ.copy()
    env["REMOTION_TMP"] = str(ROOT / "data" / "temp_remotion")
    os.makedirs(env["REMOTION_TMP"], exist_ok=True)

    proc = subprocess.run(
        cmd,
        cwd=str(REMOTION_DIR),
        capture_output=True,
        text=True,
        env=env,
        timeout=900,
    )

    if proc.returncode != 0:
        err_tail = (proc.stderr or proc.stdout or "")[-1500:]
        print(f"[Remotion Explainer Error]:\n{err_tail}")
        raise RuntimeError(f"Gagal merender Remotion ExplainerShort: {err_tail}")

    for line in (proc.stdout or "").splitlines():
        line = line.split("\r")[-1].strip()
        if line.startswith("[Explainer Engine]"):
            print(line)

    return output_mp4.exists() and output_mp4.stat().st_size > 0


def extract_cover_frame(video_path: Path, cover_jpg: Path, at_sec: float) -> bool:
    """Ambil cover.jpg langsung dari MP4 hasil render (~0.2 detik, tanpa Chromium kedua)."""
    cover_jpg = Path(cover_jpg)
    cover_jpg.parent.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-ss", f"{max(0.0, at_sec):.3f}",
                "-i", str(video_path),
                "-frames:v", "1", "-q:v", "2",
                str(cover_jpg),
            ],
            check=True,
            capture_output=True,
            timeout=60,
        )
        return cover_jpg.exists() and cover_jpg.stat().st_size > 0
    except Exception as exc:
        print(f"[Cover] Gagal ekstrak frame cover via FFmpeg: {exc}")
        return False


def assemble_explainer_short(
    draft: dict,
    out_dir: Path,
    narration_path: Path,
    word_timings: list[dict],
    final_video_path: Path,
    scale: float = 1.0,
    preset: Optional[str] = None,
) -> dict:
    """Rakit video Motion Graphics 2D penuh: koreografi beat + mastering audio + render Remotion.

    preset: 'fast' (720p@24, tercepat), 'balanced' (1080p@30, default), 'ultra' (1080p@30 kualitas maks).
    """
    from .audio_assets import detect_contextual_sfx, mix_production_audio
    from .explainer_director import build_explainer_props
    from .subtitles import extract_word_timestamps, make_karaoke_ass, make_srt, split_phrases
    from .video import _duration, _run

    t_start = time.perf_counter()
    preset = resolve_preset(preset)
    preset_scale, preset_fps = RENDER_PRESETS[preset]
    if preset == "fast":
        scale = preset_scale
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    narration_path = Path(narration_path)
    final_video_path = Path(final_video_path)

    script_text = draft.get("script_data", {}).get("script", "")
    narration_sec = _duration(narration_path)

    if not word_timings:
        word_timings = extract_word_timestamps(
            narration_path, script_text=script_text, total_seconds=narration_sec
        )

    # 1. Susun koreografi beat & caption JSON untuk Remotion
    props = build_explainer_props(draft, word_timings, narration_sec)
    props["fps"] = preset_fps
    props_path = out_dir / "explainer_props.json"
    props_path.write_text(json.dumps(props, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2. Tulis arsip subtitle SRT & ASS
    phrases = split_phrases(script_text)
    make_srt(phrases, narration_sec, out_dir / "subtitle.srt")
    make_karaoke_ass(word_timings, out_dir / "subtitle.ass")

    # 3. Mix audio studio: vokal -14 LUFS + BGM sidechain ducking + SFX selaras beat
    enhanced_audio = out_dir / "audio-soundtrack-final.m4a"
    beat_sfx_events = [(float(e["timeSec"]), str(e["type"])) for e in props.get("sfxEvents", [])]
    contextual_sfx = detect_contextual_sfx(word_timings)
    try:
        mix_production_audio(
            narration_path=narration_path,
            out_path=enhanced_audio,
            include_bgm=True,
            include_sfx=True,
            contextual_sfx=contextual_sfx,
            beat_sfx_events=beat_sfx_events,
            bgm_volume=0.18,
            theme=str(props.get("theme", "doraemon_day")),
        )
        audio_to_use = enhanced_audio
    except Exception as exc:
        print(f"[Audio Mix] Gagal mastering audio ({exc}), memakai narasi polos.")
        audio_to_use = narration_path

    # 4. Render visual (tanpa audio, JPEG capture, bundle cache) lalu ekstrak cover.jpg via FFmpeg
    raw_mp4 = out_dir / "remotion_explainer_raw.mp4"
    cover_jpg = out_dir / "cover.jpg"
    first_beat_end = float(props["beats"][0]["endSec"]) if props.get("beats") else 2.5
    still_frame = min(max(24, int(first_beat_end * 15)), 48)
    still_sec = still_frame / 30.0

    t_render = time.perf_counter()
    ok = render_explainer_video(
        props_path=props_path,
        output_mp4=raw_mp4,
        cover_jpg=None,
        still_frame=still_frame,
        scale=scale,
        preset=preset,
    )
    if not ok:
        raise RuntimeError("Render video mentah Remotion ExplainerShort gagal.")
    remotion_seconds = time.perf_counter() - t_render

    if not extract_cover_frame(raw_mp4, cover_jpg, still_sec):
        # Fallback lambat: renderStill via Chromium
        try:
            render_explainer_video(
                props_path=props_path,
                output_mp4=out_dir / "_cover_fallback.mp4",
                cover_jpg=cover_jpg,
                still_frame=int(still_sec * preset_fps),
                scale=scale,
                preset="fast",
            )
            (out_dir / "_cover_fallback.mp4").unlink(missing_ok=True)
        except Exception as exc:
            print(f"[Cover] Fallback renderStill gagal: {exc}")

    # 5. Gabungkan video 1080p + audio mastered tanpa re-encode video
    audio_codec = "copy" if audio_to_use.suffix.lower() == ".m4a" else "aac"
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(raw_mp4),
        "-i",
        str(audio_to_use),
        "-map",
        "0:v",
        "-map",
        "1:a",
        "-c:v",
        "copy",
        "-c:a",
        audio_codec,
        "-movflags",
        "+faststart",
        "-shortest",
        str(final_video_path),
    ]
    _run(cmd)

    # Hapus file mentah besar setelah mux sukses
    try:
        raw_mp4.unlink(missing_ok=True)
    except Exception:
        pass

    final_dur = _duration(final_video_path)
    render_seconds = round(time.perf_counter() - t_start, 2)
    width = int(round(1080 * scale / 2) * 2)
    height = int(round(1920 * scale / 2) * 2)
    print(
        f"[Render Speed] preset={preset} {width}x{height}@{preset_fps} | "
        f"remotion={remotion_seconds:.1f}s | total assembly={render_seconds:.1f}s"
    )
    return {
        "output": str(final_video_path),
        "duration_seconds": final_dur,
        "narration_seconds": narration_sec,
        "resolution": f"{width}x{height}",
        "fps": preset_fps,
        "preset": preset,
        "render_seconds": render_seconds,
        "remotion_seconds": round(remotion_seconds, 2),
        "beat_count": len(props.get("beats", [])),
        "engine": "remotion_explainer_2d",
    }


def assemble_engineering_3d_short(
    draft: dict,
    out_dir: Path,
    narration_path: Path,
    word_timings: list[dict],
    final_video_path: Path,
    scale: float = 1.0,
    preset: Optional[str] = None,
) -> dict:
    """Rakit video 3D Engineering Cutaway (Style 9 — Three.js + word-synced cues + BT.709 + Blender export)."""
    from .audio_assets import detect_contextual_sfx, mix_production_audio
    from .engineering_3d import build_engineering_3d_props, export_blender_cutaway_script
    from .subtitles import extract_word_timestamps, make_karaoke_ass, make_srt, split_phrases
    from .video import _duration, _run

    t_start = time.perf_counter()
    preset = resolve_preset(preset)
    preset_scale, preset_fps = RENDER_PRESETS[preset]
    if preset == "fast":
        scale = preset_scale

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    narration_path = Path(narration_path)
    final_video_path = Path(final_video_path)

    script_text = draft.get("script_data", {}).get("script", "")
    narration_sec = _duration(narration_path)
    if not word_timings:
        word_timings = extract_word_timestamps(
            narration_path, script_text=script_text, total_seconds=narration_sec
        )

    # 1. Susun JSON inputProps 3D cutaway + ekspor skrip Blender bpy
    props = build_engineering_3d_props(draft, word_timings, narration_sec, preset=preset)
    props["fps"] = preset_fps
    props_path = out_dir / "engineering_3d_props.json"
    props_path.write_text(json.dumps(props, ensure_ascii=False, indent=2), encoding="utf-8")

    blender_py = out_dir / "blender_cutaway_scene.py"
    try:
        export_blender_cutaway_script(props, blender_py)
    except Exception as exc:
        print(f"[Blender Export Warning]: {exc}")

    # 2. Arsip subtitle SRT & ASS (safe-zone 68%)
    phrases = split_phrases(script_text)
    make_srt(phrases, narration_sec, out_dir / "subtitle.srt")
    make_karaoke_ass(word_timings, out_dir / "subtitle.ass", margin_v=340)

    # 3. Mix audio studio -14 LUFS + BGM + SFX per cue
    enhanced_audio = out_dir / "audio-soundtrack-final.m4a"
    cue_sfx = [(float(c["startSec"]), "impact" if i == 0 else "whoosh") for i, c in enumerate(props.get("cues", []))]
    try:
        mix_production_audio(
            narration_path=narration_path,
            out_path=enhanced_audio,
            include_bgm=True,
            include_sfx=True,
            contextual_sfx=detect_contextual_sfx(word_timings),
            beat_sfx_events=cue_sfx,
            bgm_volume=0.14,
            theme="engineering",
        )
        audio_to_use = enhanced_audio
    except Exception as exc:
        print(f"[Audio Mix] Fallback narasi polos ({exc}).")
        audio_to_use = narration_path

    # 4. Render komposisi Three.js Engineering3DShort via Remotion
    raw_mp4 = out_dir / "remotion_eng3d_raw.mp4"
    cover_jpg = out_dir / "cover.jpg"
    t_render = time.perf_counter()
    ok = render_explainer_video(
        props_path=props_path,
        output_mp4=raw_mp4,
        cover_jpg=None,
        scale=scale,
        preset=preset,
        comp_id="Engineering3DShort",
    )
    if not ok:
        raise RuntimeError("Render video mentah Engineering3DShort gagal.")
    remotion_seconds = time.perf_counter() - t_render

    extract_cover_frame(raw_mp4, cover_jpg, at_sec=min(1.8, narration_sec * 0.25))

    # 5. Final mux dengan tagging BT.709 eksplisit + faststart
    audio_codec = "copy" if audio_to_use.suffix.lower() == ".m4a" else "aac"
    cmd = [
        "ffmpeg", "-y",
        "-i", str(raw_mp4),
        "-i", str(audio_to_use),
        "-map", "0:v", "-map", "1:a",
        "-c:v", "copy",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", audio_codec,
        "-movflags", "+faststart",
        "-shortest",
        str(final_video_path),
    ]
    _run(cmd)
    raw_mp4.unlink(missing_ok=True)

    final_dur = _duration(final_video_path)
    render_seconds = round(time.perf_counter() - t_start, 2)
    width = int(round(1080 * scale / 2) * 2)
    height = int(round(1920 * scale / 2) * 2)
    return {
        "output": str(final_video_path),
        "duration_seconds": final_dur,
        "narration_seconds": narration_sec,
        "resolution": f"{width}x{height}",
        "fps": preset_fps,
        "preset": preset,
        "render_seconds": render_seconds,
        "remotion_seconds": round(remotion_seconds, 2),
        "beat_count": len(props.get("cues", [])),
        "archetype": props.get("archetype"),
        "blender_script": str(blender_py) if blender_py.exists() else "",
        "engine": "remotion_engineering_3d",
    }


def render_remotion_video(output_mp4: Path, start_frame: int = 0,
                          end_frame: Optional[int] = None,
                          scale: float = 0.5) -> bool:
    """Render klip animasi 3D Three.js ke MP4 melalui Remotion CLI engine (Style 5)."""
    output_mp4 = Path(output_mp4).resolve()
    output_mp4.parent.mkdir(parents=True, exist_ok=True)

    if not is_remotion_available():
        raise RuntimeError("Remotion engine belum terpasang atau node_modules belum siap.")

    render_script = REMOTION_DIR / "render_video.mjs"
    if not render_script.exists():
        raise FileNotFoundError(f"Script render Remotion tidak ditemukan: {render_script}")

    cmd = ["node", "render_video.mjs", str(output_mp4)]
    if end_frame is not None:
        cmd.extend([str(start_frame), str(end_frame), str(scale)])
    else:
        cmd.extend(["", "", str(scale)])

    print(f"\n[Remotion Bridge] Memulai rendering Three.js 3D ({scale}x resolution)...")
    env = os.environ.copy()
    env["REMOTION_TMP"] = str(ROOT / "data" / "temp_remotion")
    os.makedirs(env["REMOTION_TMP"], exist_ok=True)

    proc = subprocess.run(
        cmd,
        cwd=str(REMOTION_DIR),
        capture_output=True,
        text=True,
        env=env,
        timeout=900,
    )

    if proc.returncode != 0:
        print(f"[Remotion Error Output]:\n{proc.stderr}")
        raise RuntimeError(f"Gagal merender Remotion video: {proc.stderr[:1000]}")

    return output_mp4.exists() and output_mp4.stat().st_size > 0


def render_remotion_still(output_jpg: Path, frame: int = 100, scale: float = 0.5) -> bool:
    """Render 1 still frame Three.js untuk cover/pratinjau cepat."""
    output_jpg = Path(output_jpg).resolve()
    output_jpg.parent.mkdir(parents=True, exist_ok=True)

    if not is_remotion_available():
        return False

    cmd = ["node", "render_still.mjs", str(output_jpg), str(frame), str(scale)]
    proc = subprocess.run(cmd, cwd=str(REMOTION_DIR), capture_output=True, text=True, timeout=120)
    return output_jpg.exists() and output_jpg.stat().st_size > 0


def assemble_remotion_short(out_dir: Path, voiceover_mp3: Path,
                            script_text: str, final_video_path: Path,
                            frames_limit: Optional[int] = 300,
                            scale: float = 0.5) -> Path:
    """Rakit video Remotion 3D lengkap dengan audio voiceover dan progress bar (Style 5)."""
    out_dir = Path(out_dir)
    raw_video = out_dir / "remotion_raw.mp4"

    print(f"\n[Langkah Remotion 1/3] Merender scene 3D Three.js programatis...")
    success = render_remotion_video(raw_video, start_frame=0, end_frame=frames_limit, scale=scale)
    if not success or not raw_video.exists():
        raise RuntimeError("Gagal menghasilkan file video mentah dari Remotion.")

    from .video import _duration, _run
    v_dur = _duration(raw_video)
    a_dur = _duration(voiceover_mp3)

    print(f"[Langkah Remotion 2/3] Menggabungkan visual 3D ({v_dur:.1f}s) dengan narasi ({a_dur:.1f}s)...")

    bar_filter = f"drawbox=x=0:y=0:w='iw*(t/{a_dur})':h=8:color=0x00E5FF@0.95:t=fill"
    pts_ratio = a_dur / max(0.1, v_dur)
    video_filter = f"setpts={pts_ratio:.4f}*PTS,{bar_filter}"

    cmd = [
        "ffmpeg", "-y",
        "-i", str(raw_video),
        "-i", str(voiceover_mp3),
        "-filter_complex", f"[0:v]{video_filter}[outv]",
        "-map", "[outv]",
        "-map", "1:a",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        str(final_video_path),
    ]
    _run(cmd)

    print(f"[Langkah Remotion 3/3] Video 3D Remotion selesai: {final_video_path.name}")
    return final_video_path
