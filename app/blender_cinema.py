"""Mesin Flagship 3D Blender Cinema (Persis Referensi Kalau Boleh Tau & kilas60detik).

Menghasilkan video Shorts 9:16 berkualitas render studio Blender Cycles / Unreal Engine 5
100% gratis lewat rantai 5 Hugging Face ZeroGPU H200 Spaces (Z-Image-Turbo + FLUX.1):
  - Tema "diorama" (KO43rCFQHnw — Kalau Boleh Tau): diorama arsitektur/edukasi siang cerah,
    header judul bold hitam + pil biru royal (#0A46FF) di atas, transisi xfade mulus.
  - Tema "street" (2qzVXmWArBs — kilas60detik): jalanan/kendaraan 3D senja reflektif +
    wireframe emas, header rambu jalan tol hijau Indonesia (#0A6838) dengan aksen kuning.
  - Tema "anime": 6 adegan anime 2D SFW sinematik dengan xfade & karaoke subtitles.

Fitur:
  - 6 adegan 3D ultra-detail spesifik topik (Establishing -> Context -> Cutaway -> Macro -> Transformation -> Hero)
  - Pergerakan kamera 2x supersampled zoompan (nol jitter!)
  - Transisi xfade halus + overlay hook header 0-4.5s fade-out
  - Subtitle Karaoke ASS safe-zone (margin_v=340) + warna eksplisit BT.709
  - Mixing audio broadcast: narasi + BGM lembut (-24 dB) + whoosh halus tiap cut
  - Cover thumbnail asli dari render 3D Scene 1 + header viral (bukan kotak teks!)
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .ai import _clean_json_response, chat_completion
from .audio_assets import ensure_audio_assets
from .config import env
from .engineering_3d import build_engineering_3d_props, export_blender_cutaway_script
from .image_gen import generate_all_scenes_images
from .subtitles import extract_word_timestamps, make_karaoke_ass
from .video import find_font


CAMERA_MOVES = ["dolly_in", "pan_right", "dolly_out", "pan_left", "macro_push", "hero_orbit"]
XFADE_TYPES = ["smoothleft", "fade", "dissolve", "smoothright", "fade"]


def _probe_duration(path: Path) -> float:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe or not Path(path).exists():
        return 0.0
    try:
        res = subprocess.run(
            [
                ffprobe, "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1",
                str(path),
            ],
            capture_output=True, text=True, check=True, timeout=20,
        )
        return float(res.stdout.strip().split("=", 1)[1])
    except Exception:
        return 0.0


def _find_bold_font() -> str:
    """Cari font sans-serif extra-bold terbaik di Windows / Linux."""
    candidates = [
        r"C:\Windows\Fonts\ariblk.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\calibrib.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    ]
    for p in candidates:
        if Path(p).exists():
            return p
    return find_font()


def detect_blender_theme(topic: str, style: int = 9, theme: str = "auto") -> str:
    """Pilih tema visual: 'diorama' (Kalau Boleh Tau), 'street' (kilas60detik), atau 'anime'."""
    t = (theme or "auto").strip().lower()
    if t in ("diorama", "street", "anime"):
        return t
    if int(style) == 2:
        return "anime"
    if int(style) == 1:
        return "diorama"
    low = (topic or "").lower()
    street_kw = (
        "jalan", "jalanan", "jakarta", "motor", "mobil", "ojol", "macet",
        "game", "coding", "claude", "aplikasi", "nyelip", "kota", "balap",
        "malam", "tol", "lampu merah", "traffic", "highway", "street", "bensin",
    )
    if any(k in low for k in street_kw):
        return "street"
    return "diorama"


def _split_hook_lines(title: str, theme: str) -> tuple[str, str, str]:
    clean = re.sub(r"\s+", " ", (title or "Fakta Menarik")).strip(" .!:")
    words = clean.split()
    if theme == "street":
        up = [w.upper() for w in words[:8]]
        l1 = " ".join(up[:2]) or "SIMULASI 3D"
        l2 = " ".join(up[2:4]) or "SUPER DETAIL"
        l3 = " ".join(up[4:7])
        return l1, l2, l3
    if len(words) <= 3:
        return clean, "ternyata begini!", ""
    mid = max(2, min(4, len(words) // 2))
    l1 = " ".join(words[:mid])
    l2 = " ".join(words[mid:mid + 4])
    return l1, l2, ""


def _fallback_shots(topic: str, title: str, theme: str, num_shots: int = 6) -> dict:
    l1, l2, l3 = _split_hook_lines(title, theme)
    subject = re.sub(r"\s+", " ", (topic or title or "modern Indonesian miniature design")).strip()[:160]
    if theme == "street":
        templates = [
            f"Wide dusk establishing shot of an Indonesian urban street inspired by {subject}, wet reflective asphalt, glossy cars and motorcycles, glowing warm shop stalls, overpass silhouette",
            f"Low tracking rear view behind a motorcycle weaving through evening Jakarta traffic related to {subject}, glowing red brake lights, golden holographic wireframe scanning half the vehicle",
            f"Dramatic 3D Blender cutaway cross-section floating above the asphalt street revealing the inner engineering mechanism of {subject}, glowing warm amber and cyan blueprint lines",
            f"Macro cinematic close-up of detailed mechanical and asphalt PBR textures for {subject}, golden rim lighting, volumetric dust particles and warm street reflections",
            f"Dynamic elevated 3/4 view showing rapid transformation and simulation flow of {subject} across the glowing dusk city road with crisp depth of field",
            f"Hero beauty shot of the finished 3D simulation scene for {subject} at golden sunset twilight with dramatic sky gradients and crisp reflections",
        ]
    elif theme == "anime":
        templates = [
            f"Wide establishing anime shot of our friendly Indonesian narrator smiling while discovering {subject}, sunlit bright neighborhood, crisp Studio Ghibli clouds",
            f"Expressive medium shot of the narrator pointing curiously at a detailed visual example of {subject}, warm golden afternoon lighting",
            f"Illustrated anime cutaway diagram showing how {subject} works inside with glowing clean highlight lines and cozy studio background",
            f"Dynamic close-up anime frame focusing on the key mechanism and physics of {subject}, vibrant cel-shaded motion energy",
            f"Exciting transformation scene showing the clever solution to {subject} working beautifully in bright daylight",
            f"Warm uplifting sunset hero anime frame with the satisfied narrator and finished result of {subject}, crisp vertical framing",
        ]
    else:
        templates = [
            f"Isometric miniature architectural diorama of {subject} on a bright sunlit tropical Indonesian neighborhood plot, lush green palm trees, warm glowing interiors, blurred terracotta neighbor roofs",
            f"Close-up 3D miniature studio scene focusing on the core everyday challenge behind {subject}, rich tactile PBR materials, crisp natural sunlight and soft raytraced shadows",
            f"Clean 3D Blender Cycles cutaway cross-section slicing open the miniature scene of {subject}, revealing clever hidden interior layers, glowing warm accent lights, neat organized structure",
            f"Macro shallow depth-of-field close-up on the smartest material and mechanism detail of {subject}, fine surface texture, sparkling realistic lighting",
            f"Bright satisfying before-and-after transformation hero diorama of {subject}, lush potted greenery, glowing cozy details, pristine minimalist finish",
            f"Elevated golden-hour beauty shot of the completed miniature diorama showcasing {subject} in full glory against a clear sunny sky, ultra crisp tilt-shift render",
        ]
    return {
        "header_line1": l1,
        "header_line2": l2,
        "header_line3": l3,
        "shots": [
            {
                "shot_index": i + 1,
                "camera_move": CAMERA_MOVES[i % len(CAMERA_MOVES)],
                "visual_prompt": templates[i % len(templates)],
            }
            for i in range(num_shots)
        ],
    }


def plan_blender_cinema_shots(
    topic: str,
    title: str,
    script_text: str,
    theme: str = "diorama",
    num_shots: int = 6,
) -> dict:
    """Gunakan LLM (Gemini 3 Flash) untuk menyusun header viral & 6 prompt Blender Cycles spesifik topik."""
    num_shots = max(4, min(6, int(num_shots)))
    style_desc = {
        "diorama": "Bright sunlit 3D Blender Cycles isometric miniature diorama (like Indonesian architectural/facts Shorts 'Kalau Boleh Tau')",
        "street": "Dusk Indonesian urban 3D Blender Cycles / Unreal Engine 5 cinematic render with reflective wet asphalt, glowing lights, and subtle golden wireframe scan accents",
        "anime": "Clean modern SFW 2D Japanese anime cel-shaded storytelling (Studio Ghibli / Makoto Shinkai warm lighting, friendly Indonesian young narrator in blue jacket)",
    }[theme]

    system_prompt = (
        "You are a world-class Blender Cycles 3D Director for viral Indonesian YouTube Shorts. "
        "Design a punchy Indonesian hook header AND ultra-specific English 3D render shot prompts "
        "that directly visualize the EXACT topic and narration. "
        "Return ONLY valid JSON."
    )
    user_prompt = (
        f"Topic: {topic}\n"
        f"Title: {title}\n"
        f"Visual Style: {style_desc}\n"
        f"Narration (Indonesian): {(script_text or '')[:1400]}\n\n"
        f"Produce JSON with:\n"
        '- "header_line1": 2-4 catchy Indonesian words (e.g. "Tanah segitiga," or "Baju kusut," or "BIKIN ULANG")\n'
        '- "header_line2": 2-4 catchy Indonesian words for the bold accent pill/line (e.g. "dibangun apa?" or "tanpa setrika!" or "GAME NYELIP")\n'
        '- "header_line3": optional 1-3 words for green street-sign theme, empty string for diorama\n'
        f'- "shots": array of EXACTLY {num_shots} objects:\n'
        '  {"shot_index": 1..N, "camera_move": "dolly_in|pan_right|dolly_out|pan_left|macro_push|hero_orbit", '
        '"visual_prompt": "Detailed 35-55 word ENGLISH visual prompt describing exact concrete objects, lighting, materials, camera angle, and mood — NO text/words/labels inside the image, family-friendly SFW."}\n\n'
        "Shot progression rule:\n"
        "1: Wide establishing hero shot\n"
        "2: Close-up showing the relatable problem/object\n"
        "3: Dramatic 3D cutaway / cross-section revealing the inside/clever layout\n"
        "4: Macro detail of the core mechanism/material/droplets/physics\n"
        "5: Satisfying transformation / completed clever setup\n"
        "6: Golden-hour beauty hero shot of the final result"
    )
    try:
        raw, _lbl = chat_completion(
            [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
            json_mode=True,
            temperature=0.55,
            timeout_base=60,
        )
        parsed = json.loads(_clean_json_response(raw))
        shots_raw = parsed.get("shots") if isinstance(parsed, dict) else None
        if isinstance(shots_raw, list) and len(shots_raw) >= 4:
            shots = []
            for i, s in enumerate(shots_raw[:num_shots]):
                if not isinstance(s, dict):
                    continue
                vp = str(s.get("visual_prompt") or "").strip()
                if len(vp) < 15:
                    continue
                mv = str(s.get("camera_move") or CAMERA_MOVES[i % len(CAMERA_MOVES)]).strip()
                if mv not in CAMERA_MOVES:
                    mv = CAMERA_MOVES[i % len(CAMERA_MOVES)]
                shots.append({"shot_index": i + 1, "camera_move": mv, "visual_prompt": vp})
            if len(shots) >= 4:
                fb_l1, fb_l2, fb_l3 = _split_hook_lines(title, theme)
                return {
                    "header_line1": str(parsed.get("header_line1") or fb_l1).strip()[:32],
                    "header_line2": str(parsed.get("header_line2") or fb_l2).strip()[:32],
                    "header_line3": str(parsed.get("header_line3") or fb_l3).strip()[:28],
                    "shots": shots,
                }
    except Exception as exc:
        print(f"[Blender Cinema] Fallback shot planner ({exc})")
    return _fallback_shots(topic, title, theme, num_shots=num_shots)


def _fit_font(font_path: str, text: str, max_width: int, start_size: int, min_size: int = 34) -> ImageFont.FreeTypeFont:
    draw = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    for sz in range(start_size, min_size - 1, -4):
        try:
            font = ImageFont.truetype(font_path, sz)
        except Exception:
            return ImageFont.load_default()
        bbox = draw.textbbox((0, 0), text, font=font)
        if (bbox[2] - bbox[0]) <= max_width:
            return font
    try:
        return ImageFont.truetype(font_path, min_size)
    except Exception:
        return ImageFont.load_default()


def render_viral_header_overlay(
    out_path: Path,
    line1: str,
    line2: str,
    line3: str = "",
    theme: str = "diorama",
    width: int = 1080,
    height: int = 1920,
    brand_name: Optional[str] = None,
) -> Path:
    """Buat PNG RGBA transparan header viral persis gaya Kalau Boleh Tau / kilas60detik."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font_path = _find_bold_font()
    scale = width / 1080.0
    brand = (brand_name or env("CHANNEL_BRAND_NAME") or "Kalau Boleh Tau").strip()

    if theme == "street":
        # Papan Rambu Jalan Tol Hijau Indonesia (persis kilas60detik 2qzVXmWArBs)
        lines = [ln.upper().strip() for ln in (line1, line2, line3) if (ln or "").strip()]
        if not lines:
            lines = ["SIMULASI 3D", "KEREN BANGET"]
        sign_w = int(width * 0.84)
        pad_y = int(38 * scale)
        line_fonts = [
            _fit_font(font_path, ln, int(sign_w - 86 * scale), int(84 * scale), int(40 * scale))
            for ln in lines
        ]
        line_heights = []
        for ln, fnt in zip(lines, line_fonts):
            bb = draw.textbbox((0, 0), ln, font=fnt)
            line_heights.append((bb[3] - bb[1]) + int(22 * scale))
        sign_h = pad_y * 2 + sum(line_heights)
        x0 = (width - sign_w) // 2
        y0 = int(175 * scale)
        x1 = x0 + sign_w
        y1 = y0 + sign_h
        rad = int(36 * scale)

        # Shadow lembut
        sh = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(sh)
        sdraw.rounded_rectangle([x0 + int(6 * scale), y0 + int(12 * scale), x1 + int(6 * scale), y1 + int(12 * scale)],
                                radius=rad, fill=(0, 0, 0, 145))
        sh = sh.filter(ImageFilter.GaussianBlur(radius=int(12 * scale)))
        img.alpha_composite(sh)
        draw = ImageDraw.Draw(img)

        draw.rounded_rectangle(
            [x0, y0, x1, y1], radius=rad,
            fill=(10, 104, 56, 250),
            outline=(255, 255, 255, 255),
            width=max(4, int(10 * scale)),
        )
        cur_y = y0 + pad_y
        for idx, (ln, fnt, lh) in enumerate(zip(lines, line_fonts, line_heights)):
            fill = (255, 225, 53, 255) if idx == 1 else (255, 255, 255, 255)
            draw.text((width // 2, cur_y + lh // 2 - int(4 * scale)), ln, font=fnt, fill=fill, anchor="mm")
            cur_y += lh
    else:
        # Gaya Kalau Boleh Tau (KO43rCFQHnw): gradient langit lembut + titik biru + teks hitam + pil biru royal
        grad_h = int(height * 0.25)
        for y in range(grad_h):
            alpha = int(175 * (1.0 - (y / grad_h)) ** 1.4)
            draw.line([(0, y), (width, y)], fill=(236, 246, 255, alpha))

        # Brand badge di atas
        brand_font = _fit_font(font_path, brand, int(width * 0.65), int(40 * scale), int(24 * scale))
        bb_b = draw.textbbox((0, 0), brand, font=brand_font)
        bw = bb_b[2] - bb_b[0]
        dot_r = int(13 * scale)
        gap = int(12 * scale)
        total_bw = dot_r * 2 + gap + bw
        bx_start = (width - total_bw) // 2
        by_center = int(108 * scale)
        draw.ellipse(
            [bx_start, by_center - dot_r, bx_start + dot_r * 2, by_center + dot_r],
            fill=(10, 70, 255, 255),
            outline=(255, 255, 255, 255),
            width=max(1, int(3 * scale)),
        )
        b_tx = bx_start + dot_r * 2 + gap
        # Halo putih tipis agar selalu terbaca di langit cerah/gelap
        draw.text((b_tx, by_center), brand, font=brand_font, fill=(17, 24, 39, 255), anchor="lm",
                  stroke_width=max(2, int(6 * scale)), stroke_fill=(255, 255, 255, 240))

        # Baris 1: hitam extra-bold dengan halo putih tebal
        t1 = (line1 or "Tahukah kamu,").strip()
        f1 = _fit_font(font_path, t1, int(width * 0.88), int(92 * scale), int(44 * scale))
        y1 = int(208 * scale)
        draw.text(
            (width // 2, y1), t1, font=f1, fill=(10, 14, 26, 255), anchor="mm",
            stroke_width=max(4, int(13 * scale)), stroke_fill=(255, 255, 255, 255),
        )

        # Baris 2: pil biru royal (#0A46FF) dengan outline putih tebal
        t2 = (line2 or "rahasianya begini!").strip()
        f2 = _fit_font(font_path, t2, int(width * 0.80), int(84 * scale), int(40 * scale))
        bb2 = draw.textbbox((0, 0), t2, font=f2)
        tw2 = bb2[2] - bb2[0]
        th2 = bb2[3] - bb2[1]
        pill_pad_x = int(46 * scale)
        pill_pad_y = int(22 * scale)
        px0 = (width - tw2) // 2 - pill_pad_x
        px1 = (width + tw2) // 2 + pill_pad_x
        py_c = int(328 * scale)
        py0 = py_c - th2 // 2 - pill_pad_y
        py1 = py_c + th2 // 2 + pill_pad_y
        prad = (py1 - py0) // 2

        sh = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle(
            [px0, py0 + int(8 * scale), px1, py1 + int(8 * scale)],
            radius=prad, fill=(10, 30, 90, 110),
        )
        sh = sh.filter(ImageFilter.GaussianBlur(radius=int(10 * scale)))
        img.alpha_composite(sh)
        draw = ImageDraw.Draw(img)

        draw.rounded_rectangle(
            [px0, py0, px1, py1], radius=prad,
            fill=(10, 70, 255, 255),
            outline=(255, 255, 255, 255),
            width=max(3, int(9 * scale)),
        )
        draw.text((width // 2, py_c - int(3 * scale)), t2, font=f2, fill=(255, 255, 255, 255), anchor="mm")

    img.save(out_path, format="PNG")
    return out_path


def render_viral_cover(
    scene_image_path: Path,
    header_png_path: Path,
    out_cover_path: Path,
    width: int = 1080,
    height: int = 1920,
) -> Path:
    """Komposit render 3D Blender Scene 1 + Header Viral menjadi cover.jpg tajam."""
    out_cover_path = Path(out_cover_path)
    out_cover_path.parent.mkdir(parents=True, exist_ok=True)
    base = Image.open(scene_image_path).convert("RGB")
    bw, bh = base.size
    target_ratio = width / height
    cur_ratio = bw / max(1, bh)
    if cur_ratio > target_ratio:
        new_w = int(bh * target_ratio)
        left = (bw - new_w) // 2
        base = base.crop((left, 0, left + new_w, bh))
    elif cur_ratio < target_ratio:
        new_h = int(bw / target_ratio)
        top = (bh - new_h) // 2
        base = base.crop((0, top, bw, top + new_h))
    base = base.resize((width, height), Image.Resampling.LANCZOS).convert("RGBA")
    header = Image.open(header_png_path).convert("RGBA").resize((width, height), Image.Resampling.LANCZOS)
    base.alpha_composite(header)
    base.convert("RGB").save(out_cover_path, format="JPEG", quality=94)
    return out_cover_path


def _zoompan_expr(camera_move: str, frames: int) -> tuple[str, str, str]:
    """Ekspresi zoompan halus (input sudah 2x supersampled sehingga bebas jitter)."""
    n = max(1, frames - 1)
    if camera_move == "dolly_out":
        return f"1.14-0.12*(on/{n})", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    if camera_move == "pan_right":
        return "1.12", f"(iw-iw/zoom)*(on/{n})", "ih/2-(ih/zoom/2)"
    if camera_move == "pan_left":
        return "1.12", f"(iw-iw/zoom)*(1-on/{n})", "ih/2-(ih/zoom/2)"
    if camera_move == "macro_push":
        return f"1.04+0.16*(on/{n})", "iw/2-(iw/zoom/2)", f"ih*0.54-(ih/zoom/2)"
    if camera_move == "hero_orbit":
        return f"1.06+0.09*(on/{n})", f"(iw-iw/zoom)*(0.25+0.5*(on/{n}))", f"(ih-ih/zoom)*(0.55-0.12*(on/{n}))"
    # dolly_in default
    return f"1.0+0.14*(on/{n})", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"


def _render_motion_clip(
    image_path: Path,
    out_mp4: Path,
    duration: float,
    camera_move: str,
    width: int,
    height: int,
    fps: int,
) -> Path:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg tidak ditemukan di sistem.")
    frames = max(int(round(duration * fps)), fps)
    z_expr, x_expr, y_expr = _zoompan_expr(camera_move, frames)
    sw, sh = width * 2, height * 2
    vf = (
        f"scale={sw}:{sh}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={sw}:{sh},"
        f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d={frames}:s={width}x{height}:fps={fps},"
        "eq=contrast=1.05:saturation=1.10,"
        "setsar=1,format=yuv420p"
    )
    subprocess.run(
        [
            ffmpeg, "-y", "-v", "error",
            "-loop", "1", "-t", f"{duration:.3f}",
            "-i", str(image_path),
            "-vf", vf,
            "-r", str(fps),
            "-frames:v", str(frames),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
            "-pix_fmt", "yuv420p",
            "-an", str(out_mp4),
        ],
        check=True,
        capture_output=True,
    )
    return out_mp4


def _escape_ffmpeg_filter_path(path: Path) -> str:
    return path.resolve().as_posix().replace(":", r"\:").replace("'", r"\'")


def assemble_blender_cinema_short(
    draft: dict,
    out_dir: Path,
    narration_path: Path,
    word_timings: list[dict],
    final_video_path: Path,
    style: int = 9,
    preset: str = "balanced",
    theme: str = "auto",
) -> dict:
    """Rakit video Shorts 3D Blender Cycles utuh dengan xfade, header viral, karaoke ASS, dan audio broadcast."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg diperlukan untuk merender video Blender Cinema.")

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    final_video_path = Path(final_video_path)
    final_video_path.parent.mkdir(parents=True, exist_ok=True)

    topic = str(draft.get("topic") or draft.get("title") or "Fakta Unik")
    title = str(draft.get("title") or topic)
    script_data = draft.get("script_data") if isinstance(draft.get("script_data"), dict) else {}
    script_text = str(script_data.get("script") or title)

    resolved_theme = detect_blender_theme(topic, style=style, theme=theme)
    img_style = 10 if resolved_theme == "street" else (2 if resolved_theme == "anime" else 1)

    if preset == "fast":
        width, height, fps = 720, 1280, 24
    else:
        width, height, fps = 1080, 1920, 30

    audio_dur = _probe_duration(Path(narration_path))
    if audio_dur <= 1.0:
        audio_dur = max(6.0, len(script_text.split()) / 2.6)
    total_dur = audio_dur + 0.35

    num_shots = 4 if preset == "fast" and total_dur < 20.0 else 6
    print(f"[Blender Cinema] Tema={resolved_theme} | Preset={preset} ({width}x{height}@{fps}) | {num_shots} adegan 3D...")
    plan = plan_blender_cinema_shots(topic, title, script_text, theme=resolved_theme, num_shots=num_shots)
    shots = plan["shots"]
    actual_n = len(shots)

    # 1. Generate 4-6 render 3D Blender Cycles via 5 HF ZeroGPU H200 Spaces (paralel, allow_fallback=False!)
    images_dir = out_dir / "images"
    images = generate_all_scenes_images(
        shots,
        images_dir,
        style=img_style,
        allow_fallback=False,
        parallel=True,
        max_workers=3,
    )

    # 2. Header Viral (Kalau Boleh Tau / kilas60detik) + Cover asli dari Render 3D Scene 1
    header_png = out_dir / "hook_header.png"
    render_viral_header_overlay(
        header_png,
        plan["header_line1"],
        plan["header_line2"],
        plan.get("header_line3", ""),
        theme=resolved_theme,
        width=width,
        height=height,
    )
    cover_path = out_dir / "cover.jpg"
    render_viral_cover(images[0], header_png, cover_path, width=width, height=height)

    # 3. Karaoke ASS subtitles (safe zone margin_v=340, kuning cerah)
    words = word_timings or extract_word_timestamps(None, script_text=script_text, total_seconds=audio_dur)
    ass_path = out_dir / "subtitles.ass"
    make_karaoke_ass(words, ass_path, highlight_color="&H001BE0FF&", font_size=48, margin_v=340)

    # 4. Bonus Blender bpy script untuk user yang ingin render 4K di Blender lokal
    try:
        eng_props = build_engineering_3d_props(draft, words, total_dur, preset=preset)
        export_blender_cutaway_script(eng_props, out_dir / "blender_cutaway_scene.py")
    except Exception:
        pass

    # 5. Render klip gerak kamera supersampled & gabungkan via xfade + header fade-out + ASS + BGM + whoosh
    fade_dur = 0.35 if actual_n > 1 else 0.0
    seg_dur = (total_dur + fade_dur * (actual_n - 1)) / max(1, actual_n)
    seg_dur = max(2.2, seg_dur)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        clips: list[Path] = []
        for idx, (img_p, shot) in enumerate(zip(images, shots)):
            clip_p = tmp_path / f"shot_{idx:02d}.mp4"
            _render_motion_clip(img_p, clip_p, seg_dur, shot["camera_move"], width, height, fps)
            clips.append(clip_p)

        assets = ensure_audio_assets()
        bgm_path = assets.get("bgm")
        whoosh_path = assets.get("whoosh")

        cmd = [ffmpeg, "-y", "-v", "error"]
        for cp in clips:
            cmd += ["-i", str(cp)]
        idx_header = len(clips)
        cmd += ["-loop", "1", "-t", "5.0", "-i", str(header_png)]
        idx_narr = idx_header + 1
        cmd += ["-i", str(narration_path)]

        idx_bgm = None
        if bgm_path and Path(bgm_path).exists():
            idx_bgm = idx_narr + 1
            cmd += ["-stream_loop", "-1", "-i", str(bgm_path)]
        idx_whoosh = None
        if whoosh_path and Path(whoosh_path).exists() and actual_n > 1:
            idx_whoosh = (idx_bgm + 1) if idx_bgm is not None else (idx_narr + 1)
            cmd += ["-i", str(whoosh_path)]

        fc_parts: list[str] = []
        # Video xfade chain
        prev_v = "0:v"
        cut_times_ms: list[int] = []
        for i in range(1, actual_n):
            offset = max(0.2, i * (seg_dur - fade_dur))
            cut_times_ms.append(int(offset * 1000))
            out_lbl = f"vx{i}"
            tr = XFADE_TYPES[(i - 1) % len(XFADE_TYPES)]
            fc_parts.append(
                f"[{prev_v}][{i}:v]xfade=transition={tr}:duration={fade_dur:.3f}:offset={offset:.3f}[{out_lbl}]"
            )
            prev_v = out_lbl

        # Header fade-out 0-4.6s
        fc_parts.append(f"[{idx_header}:v]format=rgba,fade=t=out:st=3.9:d=0.6:alpha=1[hdr]")
        fc_parts.append(f"[{prev_v}][hdr]overlay=0:0:eof_action=pass[vhdr]")

        ass_esc = _escape_ffmpeg_filter_path(ass_path)
        fc_parts.append(
            f"[vhdr]ass='{ass_esc}',trim=duration={total_dur:.3f},setpts=PTS-STARTPTS,"
            "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[vout]"
        )

        # Audio mix
        fc_parts.append(f"[{idx_narr}:a]aresample=44100,aformat=channel_layouts=stereo,volume=1.0[anarr]")
        mix_inputs = ["[anarr]"]
        if idx_bgm is not None:
            fc_parts.append(
                f"[{idx_bgm}:a]aresample=44100,aformat=channel_layouts=stereo,"
                f"volume=0.065,atrim=duration={total_dur:.3f}[abgm]"
            )
            mix_inputs.append("[abgm]")
        if idx_whoosh is not None and cut_times_ms:
            w_labels = []
            for wi, delay_ms in enumerate(cut_times_ms):
                fc_parts.append(
                    f"[{idx_whoosh}:a]aresample=44100,aformat=channel_layouts=stereo,"
                    f"volume=0.14,adelay={delay_ms}|{delay_ms}[aw{wi}]"
                )
                w_labels.append(f"[aw{wi}]")
            if len(w_labels) == 1:
                mix_inputs.append(w_labels[0])
            else:
                fc_parts.append(f"{''.join(w_labels)}amix=inputs={len(w_labels)}:normalize=0[awmix]")
                mix_inputs.append("[awmix]")

        if len(mix_inputs) == 1:
            fc_parts.append("[anarr]apad=pad_dur=0.25,atrim=duration=" + f"{total_dur:.3f}[aout]")
        else:
            fc_parts.append(
                f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:duration=first:dropout_transition=2:normalize=0,"
                f"alimiter=limit=0.95,atrim=duration={total_dur:.3f}[aout]"
            )

        cmd += [
            "-filter_complex", ";".join(fc_parts),
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "medium" if preset != "fast" else "veryfast",
            "-crf", "19", "-pix_fmt", "yuv420p",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
            "-movflags", "+faststart",
            str(final_video_path),
        ]
        subprocess.run(cmd, check=True, capture_output=True)

    return {
        "output": str(final_video_path),
        "cover": str(cover_path),
        "theme": resolved_theme,
        "resolution": f"{width}x{height}",
        "fps": fps,
        "shots": actual_n,
        "duration_seconds": round(_probe_duration(final_video_path) or total_dur, 2),
    }
