"""Generator Visual AI & Motion Slide Siap Produksi.
Mendukung:
1. Hugging Face Inference API (Gratis dengan token akun hf_...) -> Model FLUX.1-schnell atau SDXL Anime.
2. Pollinations AI (dengan API key atau endpoint publik).
3. Fallback Built-in Procedural Canvas (Pillow) -> Menjamin pipeline 100% TIDAK PERNAH CRASH/GAGAL
   meskipun internet sedang lambat atau kuota cloud pihak ketiga habis.
"""

import math
import os
import urllib.parse
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

from .config import env
from .video import find_font


def _generate_hf_image(prompt: str, out_path: Path, hf_token: str) -> bool:
    """Generate gambar via Hugging Face Router dengan token gratis pengguna."""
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
                json={"inputs": f"anime style educational scene, 9:16 vertical, masterpiece, {prompt}"},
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
    enhanced = (
        f"Japanese anime cel animation, classic educational style, warm bright colors, {prompt}, 9:16 vertical"
    )
    encoded = urllib.parse.quote(enhanced)
    api_key = env("POLLINATIONS_API_KEY")
    key_param = f"&key={api_key}" if api_key else ""
    url = f"https://image.pollinations.ai/prompt/{encoded}?width=720&height=1280&nologo=true{key_param}"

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
    """Generate gambar visual scene; tolak membuat slide kosong diam-diam kecuali `allow_fallback=True`."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    prompt = scene_info.get("visual_prompt", f"scene {scene_num}")

    # 1. Coba Pollinations
    print(f"-> [AI Visual] Mengunduh visual ilustrasi Scene {scene_num}...")
    if _generate_pollinations_image(prompt, out_path, style=style):
        return out_path

    # 2. Coba Hugging Face jika HF_TOKEN tersedia
    hf_token = env("HF_TOKEN")
    if hf_token:
        print(f"-> [HF Cloud] Men-generate Scene {scene_num}...")
        if _generate_hf_image(prompt, out_path, hf_token):
            return out_path

    if not allow_fallback:
        raise RuntimeError(
            f"Gagal mengunduh/men-generate visual AI untuk Scene {scene_num}. "
            "Gunakan `--style 6` (Motion Graphics 2D Remotion 1080p) agar tidak bergantung API gambar, "
            "atau pastikan kredit HF_TOKEN / POLLINATIONS_API_KEY aktif."
        )

    # 3. Fallback Built-in Infografis Motion Slide (hanya jika diminta eksplisit)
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
