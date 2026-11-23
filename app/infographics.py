"""Generator Infografis Stat & Callout Angka Dinamis (Gaya Vox / Kok Bisa).
Mendeteksi data angka atau persentase statistik dramatis dari naskah
dan merendernya menjadi visual callout badge beresolusi tinggi 720x1280.
"""

import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


STAT_REGEX = re.compile(
    r"(\d+(?:[.,]\d+)?\s*%|\b\d+(?:[.,]\d+)?\s*(?:juta|ribu|miliar|detik|hari|jam|menit|orang|derajat|kali)\b)",
    re.IGNORECASE
)


def detect_statistics(text: str) -> list[str]:
    """Ekstraksi angka statistik atau persentase dari teks naskah."""
    matches = STAT_REGEX.findall(text)
    return [m.strip() for m in matches if m.strip()]


def render_stat_badge_overlay(stat_text: str, context_label: str, out_path: Path) -> Path:
    """Buat overlay badge transparan dengan angka statistik tebal kontras tinggi."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    img = Image.new("RGBA", (720, 1280), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Box Pill di area atas layar (y: 220 - 360) agar tidak menabrak subtitle di bawah
    box_x1, box_y1, box_x2, box_y2 = 120, 220, 600, 370
    draw.rounded_rectangle(
        (box_x1, box_y1, box_x2, box_y2),
        radius=20,
        fill=(15, 23, 42, 235),
        outline=(56, 189, 248, 255),
        width=4
    )

    # Angka Statistik Besar
    stat_clean = stat_text.upper()
    draw.text((box_x1 + 40, box_y1 + 25), f"🔥 {stat_clean}", fill=(250, 204, 21, 255))

    # Label Konteks di bawah angka
    label_clean = context_label[:35]
    draw.text((box_x1 + 40, box_y1 + 85), label_clean, fill=(241, 245, 249, 255))

    img.save(out_path, "PNG")
    return out_path
