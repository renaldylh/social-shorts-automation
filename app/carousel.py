"""Modul Multi-Format Photo Carousel (TikTok & Instagram Swipeable Infographic).
Menghasilkan 6 slide infografis vertikal 1080x1920 (PNG) estetis dari naskah video.
Format foto geser (Photo-Swipe) di TikTok dan Instagram memiliki jangkauan organik
sangat tinggi dan waktu baca (dwell-time) lebih lama dibanding video biasa.
"""

from pathlib import Path
from typing import List
from PIL import Image, ImageDraw, ImageFont


def _get_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    """Ambil font tebal yang tersedia di Windows / Linux atau default bitmap."""
    font_paths = [
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for p in font_paths:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _wrap_text_pixels(
    draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width_px: int
) -> list[str]:
    """Bungkus teks berdasarkan lebar piksel sambil mempertahankan jeda paragraf."""
    wrapped: list[str] = []
    for para in text.splitlines():
        words = para.split()
        if not words:
            wrapped.append("")
            continue
        current = words[0]
        for word in words[1:]:
            candidate = f"{current} {word}"
            if draw.textlength(candidate, font=font) <= max_width_px:
                current = candidate
            else:
                wrapped.append(current)
                current = word
        wrapped.append(current)
    return wrapped


def _draw_lines(
    draw: ImageDraw.ImageDraw,
    lines: list[str],
    x: int,
    y: int,
    font: ImageFont.ImageFont,
    fill: tuple,
    line_spacing: int = 16,
    para_gap: int = 24,
) -> int:
    """Gambar daftar baris yang sudah dibungkus dan kembalikan posisi Y akhir."""
    font_sz = getattr(font, "size", 32)
    curr_y = y
    for line in lines:
        if line == "":
            curr_y += para_gap
            continue
        draw.text((x, curr_y), line, font=font, fill=fill)
        curr_y += font_sz + line_spacing
    return curr_y


def generate_carousel_slides(out_dir: Path, title: str, script_data: dict) -> List[Path]:
    """Hasilkan 6 slide infografis vertikal 1080x1920 siap upload ke TikTok / Instagram Carousel."""
    carousel_dir = Path(out_dir) / "carousel"
    carousel_dir.mkdir(parents=True, exist_ok=True)

    hook = script_data.get("hook", title)
    facts = script_data.get("facts", ["Fakta menarik pertama.", "Mekanisme sains di baliknya."])
    twist = script_data.get("twist", "Fakta tak terduga yang sering disalahpahami.")
    closing = script_data.get("closing", "Sekarang kamu sudah tahu fakta sebenarnya!")

    fact_1 = facts[0] if len(facts) > 0 else "Banyak yang mengira hal ini terjadi secara acak."
    fact_2 = facts[1] if len(facts) > 1 else "Prinsip ilmiah dan struktur internalnya bekerja sangat presisi."

    font_heading = _get_font(54, bold=True)
    font_body = _get_font(44, bold=False)
    font_meta = _get_font(28, bold=True)

    # Definisi 6 Slide Berdaya Retensi Tinggi (simbol tipografi aman di semua font)
    slides_content = [
        {
            "tag": "• TAHUKAH KAMU?",
            "headline": "FAKTA MENGEJUTKAN",
            "main_text": hook,
            "badge": "GESER KE SAMPING UNTUK BUKTI NYATA  →",
            "is_highlight": False,
        },
        {
            "tag": "• LAPIS PERTAMA: PENGAMATAN",
            "headline": "APA YANG TERJADI SEBENARNYA?",
            "main_text": fact_1,
            "badge": "Lanjut ke mekanisme sains  →",
            "is_highlight": False,
        },
        {
            "tag": "• LAPIS KEDUA: MEKANISME",
            "headline": "PRINSIP ILMIAH DI BALIKNYA",
            "main_text": fact_2,
            "badge": "Ada fakta mengejutkan di slide berikutnya  →",
            "is_highlight": False,
        },
        {
            "tag": "• FAKTA PEMBALIK (TWIST)",
            "headline": "90% ORANG SALAH PAHAM!",
            "main_text": twist,
            "badge": "Simak kesimpulan akhirnya  →",
            "is_highlight": True,
        },
        {
            "tag": "• KESIMPULAN UTAMA",
            "headline": "PELAJARAN PENTING",
            "main_text": closing,
            "badge": "Tulis pendapatmu di slide terakhir  →",
            "is_highlight": False,
        },
        {
            "tag": "• DISKUSI & REKOMENDASI",
            "headline": "BAGAIMANA MENURUTMU?",
            "main_text": (
                "Apakah kamu baru tahu fakta ini hari ini? "
                "Tulis di kolom komentar ya!\n\n"
                "• Rekomendasi produk & alat pendukung sudah ada di Bio/Keranjang.\n"
                "• Simpan postingan ini & Repost ke temanmu!"
            ),
            "badge": "• FOLLOW UNTUK FAKTA SERU SETIAP HARI •",
            "is_highlight": False,
        },
    ]

    generated_slides = []
    width, height = 1080, 1920
    total_slides = len(slides_content)

    for idx, slide in enumerate(slides_content, 1):
        # Background Gelap Modern (Midnight Dark)
        img = Image.new("RGB", (width, height), (11, 15, 25))
        draw = ImageDraw.Draw(img)

        # Border Card Utama
        card_outline = (245, 158, 11) if slide["is_highlight"] else (0, 229, 255)
        draw.rounded_rectangle(
            [(50, 80), (1030, 1840)],
            radius=44,
            fill=(15, 23, 42) if not slide["is_highlight"] else (24, 24, 38),
            outline=card_outline,
            width=5,
        )

        # Header: Kategori / Tag & Pagination
        draw.text((100, 148), slide["tag"], font=font_meta, fill=card_outline)
        draw.text((900, 148), f"{idx:02d}/{total_slides:02d}", font=font_meta, fill=(148, 163, 184))

        # Garis Pembatas Header
        draw.line([(100, 205), (980, 205)], fill=(51, 65, 85), width=2)

        # Headline Card (dibungkus berbasis piksel agar presisi)
        head_lines = _wrap_text_pixels(draw, slide["headline"], font_heading, 880)
        curr_y = _draw_lines(draw, head_lines, 100, 260, font_heading, (255, 255, 255), line_spacing=14)

        # Kotak Konten Utama mengisi proporsi kartu dengan seimbang
        box_y1 = curr_y + 36
        box_y2 = 1510
        box_fill = (30, 41, 59) if not slide["is_highlight"] else (45, 30, 60)
        draw.rounded_rectangle([(100, box_y1), (980, box_y2)], radius=32, fill=box_fill, outline=(71, 85, 105), width=2)

        # Hitung tinggi blok teks agar terpusat vertikal di dalam kotak
        body_lines = _wrap_text_pixels(draw, slide["main_text"], font_body, 730)
        body_line_h = getattr(font_body, "size", 44) + 18
        para_gap = 26
        block_height = sum(para_gap if ln == "" else body_line_h for ln in body_lines) - 18
        block_height = max(block_height, body_line_h)
        text_start_y = max(box_y1 + 64, (box_y1 + box_y2 - block_height) // 2)

        # Garis aksen vertikal di sebelah kiri teks utama
        draw.rounded_rectangle(
            [(136, text_start_y - 4), (144, text_start_y + block_height + 4)],
            radius=4,
            fill=card_outline,
        )

        text_fill = (255, 255, 255) if not slide["is_highlight"] else (254, 243, 199)
        _draw_lines(draw, body_lines, 172, text_start_y, font_body, text_fill, line_spacing=18, para_gap=para_gap)

        # Titik paginasi terpusat di atas badge CTA
        dot_y = 1595
        dot_widths = [36 if d == idx else 12 for d in range(1, total_slides + 1)]
        dot_gap = 16
        total_dots_w = sum(dot_widths) + dot_gap * (total_slides - 1)
        dot_x = (width - total_dots_w) // 2
        for d_idx, d_w in enumerate(dot_widths, 1):
            dot_color = card_outline if d_idx == idx else (71, 85, 105)
            draw.rounded_rectangle([(dot_x, dot_y), (dot_x + d_w, dot_y + 12)], radius=6, fill=dot_color)
            dot_x += d_w + dot_gap

        # Badge Bawah / Call-to-Action (teks terpusat di dalam pill)
        badge_y = 1680
        badge_fill = (245, 158, 11) if slide["is_highlight"] else (2, 132, 199)
        draw.rounded_rectangle([(100, badge_y), (980, badge_y + 90)], radius=24, fill=badge_fill)
        draw.text((width // 2, badge_y + 45), slide["badge"], font=font_meta, fill=(255, 255, 255), anchor="mm")

        out_file = carousel_dir / f"slide_{idx:02d}.png"
        img.save(out_file, "PNG", quality=95)
        generated_slides.append(out_file)

    return generated_slides
