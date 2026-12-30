"""Generator Visual AI & Motion Slide Siap Produksi (100% SFW & Character-Locked).
Urutan prioritas provider:
  1. Gemini Image API (`GEMINI_API_KEY` — gemini-2.5-flash-image, konsisten & cepat).
  2. APIMart (`APIMART_API_KEY` — gpt-image-2 / nano-banana-2 murah ~$0.0085/gambar).
  3. fal.ai (`FAL_KEY` — FLUX.1 schnell berkecepatan tinggi).
  4. Hugging Face Inference API (`HF_TOKEN` — FLUX.1-schnell / animagine-xl-3.1).
  5. Pollinations AI (`POLLINATIONS_API_KEY` atau endpoint publik).
  6. Fallback Built-in Procedural Canvas (Pillow) jika `allow_fallback=True`.
"""

import base64
import math
import os
import urllib.parse
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

from .config import env
from .video import find_font

# Character & Diorama Consistency Locks (mengikuti praktik terbaik `stickman-video-director`, 100% SFW)
SFW_DIORAMA_LOCK_PREFIX = (
    "3D isometric miniature architectural diorama render, Blender Cycles daylight studio lighting, "
    "tilt-shift miniature aesthetic, lush tropical Indonesian neighborhood greenery, warm glowing interiors, "
    "clean crisp PBR textures, 9:16 vertical composition, family-friendly SFW, safe for YouTube monetization, "
)
SFW_ANIME_LOCK_PREFIX = (
    "Clean modern 2D Japanese anime cel-shaded art, Studio Ghibli and Makoto Shinkai inspired warm lighting, "
    "consistent friendly Indonesian young narrator wearing a bright blue jacket over a white shirt, "
    "9:16 vertical composition, crisp linework, family-friendly SFW, safe for YouTube monetization, "
)
SFW_NEGATIVE_SUFFIX = " --no text, watermark, logo, nsfw, explicit, nudity, suggestive, gore, blurry, deformed"


def _build_locked_prompt(prompt: str, style: int = 2) -> str:
    if int(style) == 1:
        return f"{SFW_DIORAMA_LOCK_PREFIX}{prompt}{SFW_NEGATIVE_SUFFIX}"
    if int(style) == 2:
        return f"{SFW_ANIME_LOCK_PREFIX}{prompt}{SFW_NEGATIVE_SUFFIX}"
    return f"family-friendly SFW vertical 9:16 editorial visual, crisp lighting, {prompt}{SFW_NEGATIVE_SUFFIX}"


def _generate_gemini_image(prompt: str, out_path: Path, gemini_key: str) -> bool:
    """Generate gambar SFW via Google Gemini Image API (`GEMINI_API_KEY`) dengan fallback multi-model."""
    raw_models = [env("GEMINI_IMAGE_MODEL").strip(), "gemini-2.5-flash-image", "gemini-2.0-flash-exp-image-generation"]
    models: list[str] = []
    for m in raw_models:
        if m and m not in models:
            models.append(m)

    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        try:
            resp = requests.post(
                url,
                headers={"Content-Type": "application/json", "x-goog-api-key": gemini_key},
                json={
                    "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                    "generationConfig": {"responseModalities": ["IMAGE"]},
                },
                timeout=60,
            )
            if resp.status_code == 429:
                print(f"[Gemini Image] Model {model} kena limit gratis (429), coba cadangan...")
                continue
            if resp.status_code != 200:
                continue
            data = resp.json()
            for cand in data.get("candidates") or []:
                for part in (cand.get("content") or {}).get("parts") or []:
                    inline = part.get("inlineData") or part.get("inline_data")
                    if inline and inline.get("data"):
                        raw = base64.b64decode(inline["data"])
                        if len(raw) > 5000:
                            out_path.write_bytes(raw)
                            return True
        except Exception:
            continue
    return False


def _generate_apimart_image(prompt: str, out_path: Path, apimart_key: str) -> bool:
    """Generate gambar via APIMart (`APIMART_API_KEY` — gpt-image-2 / nano-banana-2)."""
    model = env("APIMART_IMAGE_MODEL") or "gpt-image-2"
    url = (env("APIMART_BASE_URL") or "https://api.apimart.ai/v1").rstrip("/") + "/images/generations"
    try:
        resp = requests.post(
            url,
            headers={"Authorization": f"Bearer {apimart_key}", "Content-Type": "application/json"},
            json={"model": model, "prompt": prompt, "size": "1024x1792", "n": 1},
            timeout=60,
        )
        if resp.status_code != 200:
            return False
        items = resp.json().get("data") or []
        if not items:
            return False
        item = items[0]
        if item.get("b64_json"):
            raw = base64.b64decode(item["b64_json"])
            if len(raw) > 5000:
                out_path.write_bytes(raw)
                return True
        if item.get("url"):
            img_r = requests.get(item["url"], timeout=30)
            if img_r.status_code == 200 and len(img_r.content) > 5000:
                out_path.write_bytes(img_r.content)
                return True
    except Exception:
        pass
    return False


def _generate_fal_image(prompt: str, out_path: Path, fal_key: str) -> bool:
    """Generate gambar cepat via fal.ai FLUX.1-schnell (`FAL_KEY`)."""
    try:
        resp = requests.post(
            "https://fal.run/fal-ai/flux/schnell",
            headers={"Authorization": f"Key {fal_key}", "Content-Type": "application/json"},
            json={"prompt": prompt, "image_size": "portrait_16_9", "num_inference_steps": 4},
            timeout=60,
        )
        if resp.status_code != 200:
            return False
        images = resp.json().get("images") or []
        if images and images[0].get("url"):
            img_r = requests.get(images[0]["url"], timeout=30)
            if img_r.status_code == 200 and len(img_r.content) > 5000:
                out_path.write_bytes(img_r.content)
                return True
    except Exception:
        pass
    return False


def _generate_hf_image(prompt: str, out_path: Path, hf_token: str) -> bool:
    """Generate gambar via Hugging Face Router dengan token pengguna."""
    models = [
        "black-forest-labs/FLUX.1-schnell",
        "cagliostrolab/animagine-xl-3.1",
        "stabilityai/stable-diffusion-xl-base-1.0",
    ]
    headers = {"Authorization": f"Bearer {hf_token}"}

    for model in models:
        url = f"https://router.huggingface.co/hf-inference/models/{model}"
        try:
            resp = requests.post(
                url,
                headers=headers,
                json={"inputs": prompt},
                timeout=45,
            )
            if resp.status_code == 200 and len(resp.content) > 5000:
                out_path.write_bytes(resp.content)
                return True
        except Exception:
            continue
    return False


def _generate_pollinations_image(prompt: str, out_path: Path, style: int = 2) -> bool:
    """Coba unduh dari Pollinations jika kuota gratis IP masih tersedia."""
    encoded = urllib.parse.quote(prompt[:900])
    api_key = env("POLLINATIONS_API_KEY")
    key_param = f"&key={api_key}" if api_key else ""
    url = f"https://image.pollinations.ai/prompt/{encoded}?width=720&height=1280&nologo=true&safe=true{key_param}"

    try:
        resp = requests.get(url, timeout=30)
        if resp.status_code == 200 and len(resp.content) > 5000:
            out_path.write_bytes(resp.content)
            return True
    except Exception:
        pass
    return False


def _create_fallback_canvas_slide(scene_info: dict, out_path: Path, scene_num: int) -> None:
    """Buat slide infografis edukasi vertikal 9:16 (720x1280) menggunakan Pillow.
    Ini menjamin sistem 100% mandiri dan tidak akan pernah gagal walau offline."""
    width, height = 720, 1280
    img = Image.new("RGB", (width, height), color=(15, 23, 42))  # Slate dark base
    draw = ImageDraw.Draw(img)

    # 1. Background Gradient Sinematik
    palettes = [
        ((30, 27, 75), (15, 23, 42)),   # Deep Indigo to Slate (Scene 1)
        ((12, 74, 96), (15, 23, 42)),   # Deep Cyan to Slate (Scene 2)
        ((88, 28, 135), (15, 23, 42)),  # Deep Purple to Slate (Scene 3)
        ((20, 83, 45), (15, 23, 42)),   # Deep Forest to Slate (Scene 4)
    ]
    top_color, bot_color = palettes[(scene_num - 1) % len(palettes)]

    for y in range(height):
        ratio = y / height
        r = int(top_color[0] * (1 - ratio) + bot_color[0] * ratio)
        g = int(top_color[1] * (1 - ratio) + bot_color[1] * ratio)
        b = int(top_color[2] * (1 - ratio) + bot_color[2] * ratio)
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    # 2. Ornamen Visual Kartun / Sains
    # Lingkaran aksen bercahaya di belakang
    draw.ellipse([width // 2 - 220, 320, width // 2 + 220, 760], outline=(255, 255, 255, 40), width=3)
    draw.ellipse([width // 2 - 180, 360, width // 2 + 180, 720], outline=(250, 204, 21, 60), width=2)

    # 3. Tipografi & Badge
    try:
        font_path = find_font()
        font_badge = ImageFont.truetype(font_path, 22)
        font_title = ImageFont.truetype(font_path, 34)
        font_body = ImageFont.truetype(font_path, 26)
    except Exception:
        font_badge = font_title = font_body = ImageFont.load_default()

    # Badge Kategori Scene
    badge_titles = {
        1: "FAKTA PENASARAN",
        2: "MEKANISME RAHASIA",
        3: "FAKTA PEMBALIK (TWIST)",
        4: "KESIMPULAN ILMIAH",
    }
    badge_text = f"• {badge_titles.get(scene_num, 'EDUKASI')} •"
    draw.rounded_rectangle([width // 2 - 160, 240, width // 2 + 160, 290], radius=15, fill=(234, 179, 8))
    draw.text((width // 2, 265), badge_text, fill=(0, 0, 0), font=font_badge, anchor="mm")

    # Kartu Konten Utama di Tengah (Warna dark slate dengan border emas, teks terbaca jelas)
    card_box = [60, 400, width - 60, 800]
    draw.rounded_rectangle(card_box, radius=20, fill=(30, 41, 59), outline=(250, 204, 21), width=3)

    # Teks Layar Utama
    screen_text = scene_info.get("on_screen_text", f"Scene {scene_num}")
    
    # Bungkus teks agar rapi
    words = screen_text.split()
    lines = []
    curr = ""
    for w in words:
        if len(curr) + len(w) + 1 <= 24:
            curr = (curr + " " + w).strip()
        else:
            if curr:
                lines.append(curr)
            curr = w
    if curr:
        lines.append(curr)

    start_y = 500 - (len(lines) * 25)
    for idx, line in enumerate(lines):
        draw.text((width // 2, start_y + idx * 50), line, fill=(255, 255, 255), font=font_title, anchor="mm")

    # Garis aksen bawah kartu
    draw.line([width // 2 - 80, 720, width // 2 + 80, 720], fill=(250, 204, 21), width=4)

    # Label Scene Bawah
    draw.text((width // 2, 850), f"Shorts Edukasi Sains — Scene {scene_num} / 4", fill=(148, 163, 184), font=font_body, anchor="mm")

    img.save(out_path, quality=95)


def generate_scene_image(scene_info: dict, out_path: Path, scene_num: int, style: int = 2,
                         allow_fallback: bool = False) -> Path:
    """Generate gambar visual SFW terkunci-karakter melalui rantai multi-provider."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    raw_prompt = scene_info.get("visual_prompt", f"scene {scene_num}")
    prompt = _build_locked_prompt(raw_prompt, style=style)

    # 1. Gemini Image API (kualitas & konsistensi tinggi)
    gemini_key = env("GEMINI_API_KEY")
    if gemini_key:
        style_tag = "Diorama 3D SFW" if int(style) == 1 else "Anime SFW Lock"
        print(f"-> [Gemini Image] Men-generate Scene {scene_num} ({style_tag})...")
        if _generate_gemini_image(prompt, out_path, gemini_key):
            return out_path

    # 2. APIMart (gpt-image-2 / nano-banana-2 murah)
    apimart_key = env("APIMART_API_KEY")
    if apimart_key:
        print(f"-> [APIMart] Men-generate Scene {scene_num} (SFW Anime Lock)...")
        if _generate_apimart_image(prompt, out_path, apimart_key):
            return out_path

    # 3. fal.ai FLUX.1-schnell
    fal_key = env("FAL_KEY")
    if fal_key:
        print(f"-> [fal.ai FLUX] Men-generate Scene {scene_num}...")
        if _generate_fal_image(prompt, out_path, fal_key):
            return out_path

    # 4. Hugging Face Inference API
    hf_token = env("HF_TOKEN")
    if hf_token:
        print(f"-> [HF Cloud] Men-generate Scene {scene_num}...")
        if _generate_hf_image(prompt, out_path, hf_token):
            return out_path

    # 5. Pollinations fallback
    print(f"-> [Pollinations] Mengunduh visual ilustrasi Scene {scene_num}...")
    if _generate_pollinations_image(prompt, out_path, style=style):
        return out_path

    if not allow_fallback:
        raise RuntimeError(
            f"Gagal mengunduh/men-generate visual AI untuk Scene {scene_num}. "
            "Gunakan `--style 7` (Whiteboard B9 $0), `--style 8` (Stickman B1 $0), "
            "atau isi GEMINI_API_KEY / APIMART_API_KEY / FAL_KEY / HF_TOKEN."
        )

    # 6. Fallback Built-in Infografis Motion Slide (hanya jika diminta eksplisit)
    print(f"-> [Motion Canvas] Menyiapkan infografis visual Scene {scene_num}...")
    _create_fallback_canvas_slide(scene_info, out_path, scene_num)
    return out_path


def generate_all_scenes_images(scenes: list[dict], out_dir: Path, style: int = 2,
                               allow_fallback: bool = False) -> list[Path]:
    """Generate visual untuk semua scene."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    images = []

    for i, s in enumerate(scenes, 1):
        img_path = out_dir / f"scene_{i:02d}.jpg"
        generate_scene_image(s, img_path, scene_num=i, style=style, allow_fallback=allow_fallback)
        images.append(img_path)

    return images


def generate_cover_image(title: str, hook: str, out_path: Path) -> Path:
    """Generate gambar cover/thumbnail vertikal 9:16 yang eye-catching untuk YouTube Shorts & TikTok."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    width, height = 720, 1280

    img = Image.new("RGB", (width, height), color=(10, 15, 30))
    draw = ImageDraw.Draw(img)

    # Gradient Latar Belakang (Deep Royal Blue ke Dark Obsidian)
    for y in range(height):
        ratio = y / height
        r = int(24 * (1 - ratio) + 8 * ratio)
        g = int(32 * (1 - ratio) + 12 * ratio)
        b = int(72 * (1 - ratio) + 20 * ratio)
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    # Lingkaran aksen cahaya di belakang
    draw.ellipse([80, 260, 640, 820], outline=(234, 179, 8, 80), width=6)
    draw.ellipse([120, 300, 600, 780], outline=(56, 189, 248, 60), width=3)

    try:
        font_path = find_font()
        font_badge = ImageFont.truetype(font_path, 26)
        font_hook = ImageFont.truetype(font_path, 42)
        font_cta = ImageFont.truetype(font_path, 28)
    except Exception:
        font_badge = font_hook = font_cta = ImageFont.load_default()

    # Top Pill Badge
    draw.rounded_rectangle([width // 2 - 180, 200, width // 2 + 180, 260], radius=18, fill=(234, 179, 8))
    draw.text((width // 2, 230), "• TAHUKAH KAMU? •", fill=(0, 0, 0), font=font_badge, anchor="mm")

    # Kartu Box Pertanyaan Tengah
    draw.rounded_rectangle([40, 360, width - 40, 840], radius=24, fill=(15, 23, 42, 230), outline=(234, 179, 8), width=4)

    # Bungkus teks hook agar besar dan terbaca jelas
    raw_text = hook or title
    words = raw_text.split()
    lines = []
    curr = ""
    for w in words:
        if len(curr) + len(w) + 1 <= 20:
            curr = (curr + " " + w).strip()
        else:
            if curr:
                lines.append(curr)
            curr = w
    if curr:
        lines.append(curr)

    start_y = 560 - (len(lines) * 30)
    for idx, line in enumerate(lines[:5]):
        # Teks dengan efek outline hitam tebal
        for dx, dy in [(-2, -2), (2, -2), (-2, 2), (2, 2), (0, 2), (0, -2)]:
            draw.text((width // 2 + dx, start_y + idx * 60 + dy), line, fill=(0, 0, 0), font=font_hook, anchor="mm")
        # Warna teks utama: kuning menyala
        draw.text((width // 2, start_y + idx * 60), line, fill=(254, 240, 138), font=font_hook, anchor="mm")

    # Bottom Call to Action Bar
    draw.rounded_rectangle([width // 2 - 200, 920, width // 2 + 200, 980], radius=16, fill=(239, 68, 68))
    draw.text((width // 2, 950), "🔥 TONTON SAMPAI SELESAI 🔥", fill=(255, 255, 255), font=font_cta, anchor="mm")

    img.save(out_path, quality=95)
    return out_path
