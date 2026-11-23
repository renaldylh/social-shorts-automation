"""Modul Auto-Uploader & Scheduler (Pengunggah & Penjadwal Konten Otomatis).
Menyiapkan paket metadata, antrean jadwal tayang (upload queue), serta integrasi
YouTube Data API v3 & webhooks posting multi-platform (TikTok, Instagram, X).
"""

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from .config import ROOT

UPLOAD_QUEUE_FILE = ROOT / "data" / "upload_queue.json"


def load_upload_queue() -> list[dict]:
    """Muat daftar antrean video yang siap dijadwalkan / diunggah."""
    if not UPLOAD_QUEUE_FILE.exists():
        return []
    try:
        return json.loads(UPLOAD_QUEUE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_upload_queue(queue: list[dict]) -> None:
    """Simpan antrean jadwal upload."""
    UPLOAD_QUEUE_FILE.parent.mkdir(parents=True, exist_ok=True)
    UPLOAD_QUEUE_FILE.write_text(json.dumps(queue, indent=2, ensure_ascii=False), encoding="utf-8")


def generate_affiliate_and_thread_assets(video_dir: Path, title: str, script_data: dict) -> tuple[Path, Path]:
    """Hasilkan pinned comment untuk Shopee/TikTok Affiliate dan naskah Utas 5-Slide untuk Threads & X."""
    video_dir = Path(video_dir)
    hook = script_data.get("hook", title)
    script = script_data.get("script", "")
    facts = script_data.get("facts", ["Fakta unik menarik"])
    twist = script_data.get("twist", "Fakta tak terduga")
    closing = script_data.get("closing", "Keren kan?")

    fact_1 = facts[0] if len(facts) > 0 else "Fakta pertama yang jarang disadari."
    fact_2 = facts[1] if len(facts) > 1 else "Prinsip sains di baliknya sangat efisien."

    # 1. Pinned Comment Affiliate & Engagement Booster (Kategori Kontekstual)
    t_lower = (title + " " + hook + " " + script).lower()
    if any(k in t_lower for k in ["kloset", "dapur", "baju", "bersih", "semut", "rumah", "sabun", "telur", "kulkas"]):
        product_cat = "Perlengkapan Rumah & Alat Pembersih Praktis"
        product_desc = "alat pembersih higienis & perkakas rumah viral yang ada di video ini"
    elif any(k in t_lower for k in ["mobil", "motor", "ban", "aspal", "bensin", "kendaraan", "mesin"]):
        product_cat = "Perawatan Kendaraan & Alat Ukur Presisi"
        product_desc = "alat cek tekanan ban digital / cairan pembersih mesin yang ada di video ini"
    elif any(k in t_lower for k in ["hp", "baterai", "laptop", "chip", "cas", "kabel", "gadget"]):
        product_cat = "Aksesoris Gadget & Fast Charging Awet"
        product_desc = "kabel charger braided tahan tekuk / pelindung gadget yang ada di video ini"
    elif any(k in t_lower for k in ["uang", "saham", "cuan", "harga", "belanja", "finansial", "investasi"]):
        product_cat = "Buku Edukasi Keuangan & Dompet Smart Anti-Theft"
        product_desc = "buku panduan finansial praktis & dompet proteksi kartu di video ini"
    elif any(k in t_lower for k in ["jepang", "negara", "dunia", "mesir", "eropa", "korea", "pulau", "wisata", "travel", "indonesia"]):
        product_cat = "Perlengkapan Traveling & Buku Atlas Dunia"
        product_desc = "atlas dunia bergambar, tas travel & adaptor universal yang cocok buat jelajah negara di video ini"
    elif any(k in t_lower for k in ["otak", "belajar", "sekolah", "anak", "sejarah", "cerita", "dongeng", "buku"]):
        product_cat = "Buku Edukasi Anak & Mainan Sains"
        product_desc = "buku cerita bergambar & mainan edukasi sains untuk anak yang relevan dengan video ini"
    else:
        product_cat = "Perkakas Fungsional & Produk Rekomendasi"
        product_desc = "produk praktis & perkakas rekomendasi yang dibahas di video ini"

    pinned_comment_text = (
        f"📌 REKOMENDASI PRODUK VIRAL ({product_cat}):\n"
        f"👉 Dapatkan {product_desc} di sini:\n"
        f"🔗 [MASUKKAN LINK SHOPEE/TIKTOK BIO ANDA]\n"
        f"⚠️ Klaim voucher diskon & gratis ongkir ekstra hari ini!\n\n"
        f"Kira-kira fakta atau tips apa lagi yang penasaran ingin kita bedah selanjutnya? Tulis di komentar ya! 👇"
    )
    pinned_path = video_dir / "pinned_comment.txt"
    pinned_path.write_text(pinned_comment_text, encoding="utf-8")

    # 2. Omnichannel Thread (X & Instagram Threads) 5-Slide Format
    thread_text = (
        f"🧵 [THREAD FAKTA & TIPS VIRAL]\n"
        f"{title.upper()}\n"
        f"Sebuah utas singkat kenapa hal sepele ini menyimpan rahasia ilmiah jenius. 👇\n\n"
        f"1/5 🎯 RAHASIA AWAL:\n"
        f"{hook}\n\n"
        f"2/5 🔍 LAPIS PERTAMA:\n"
        f"{fact_1}\n\n"
        f"3/5 ⚙️ MEKANISME KERJA:\n"
        f"{fact_2}\n\n"
        f"4/5 💡 TWIST TAK TERDUGA:\n"
        f"{twist}\n\n"
        f"5/5 🏁 KESIMPULAN:\n"
        f"{closing}\n\n"
        f"Jika suka dengan tips seperti ini, jangan lupa Repost (RT) & Follow untuk fakta seru setiap hari! 🔄✨"
    )
    thread_path = video_dir / "thread_x_threads.txt"
    thread_path.write_text(thread_text, encoding="utf-8")

    # 3. Tiga judul A/B SEO (pakai yang CTR-nya paling tinggi setelah 24 jam)
    try:
        from .storyboard import generate_ab_titles
        ab_titles = generate_ab_titles({"title": title, "topic": title, "script_data": script_data})
        (video_dir / "titles_ab.txt").write_text(
            "\n".join(f"{chr(65 + i)}. {t}" for i, t in enumerate(ab_titles)), encoding="utf-8"
        )
    except Exception as exc:
        print(f"[Uploader] Gagal membuat titles_ab.txt: {exc}")

    return pinned_path, thread_path


def schedule_weekly_batch(video_dirs: list[Path], start_date: Optional[datetime] = None) -> list[dict]:
    """Jadwalkan 21 video secara otomatis ke jam emas penonton Indonesia (07:30, 12:15, 19:45 WIB) selama 7 hari."""
    base_date = start_date or datetime.now()
    prime_slots = [(7, 30), (12, 15), (19, 45)]
    scheduled_manifests = []

    for idx, v_dir in enumerate(video_dirs):
        day_offset = idx // 3
        slot_idx = idx % 3
        hour, minute = prime_slots[slot_idx]

        target_time = (base_date + timedelta(days=day_offset)).replace(
            hour=hour, minute=minute, second=0, microsecond=0
        )
        # Jika waktu hari ini sudah lewat, geser ke besok
        if target_time < datetime.now():
            target_time += timedelta(days=1)

        time_str = target_time.strftime("%Y-%m-%d %H:%M:%S")
        manifest = prepare_upload_manifest(v_dir, publish_datetime=time_str)
        scheduled_manifests.append(manifest)

    return scheduled_manifests


def prepare_upload_manifest(video_dir: Path, publish_datetime: Optional[str] = None) -> dict:
    """Susun manifest paket video lengkap siap diunggah ke YouTube, TikTok, dan Instagram."""
    video_dir = Path(video_dir)
    video_file = video_dir / "video-final.mp4"
    cover_file = video_dir / "cover.jpg"

    if not video_file.exists():
        raise FileNotFoundError(f"Video final tidak ditemukan di {video_dir}")

    # Baca caption per platform
    captions = {}
    for p in ["youtube", "tiktok", "instagram", "facebook", "threads", "x"]:
        cf = video_dir / f"caption_{p}.txt"
        if cf.exists():
            captions[p] = cf.read_text(encoding="utf-8")
        elif p == "facebook" and (video_dir / "caption_instagram.txt").exists():
            captions[p] = (video_dir / "caption_instagram.txt").read_text(encoding="utf-8")
        else:
            captions[p] = video_dir.name

    pinned_file = video_dir / "pinned_comment.txt"
    pinned_comment = pinned_file.read_text(encoding="utf-8") if pinned_file.exists() else ""
    ab_file = video_dir / "titles_ab.txt"
    ab_titles = []
    if ab_file.exists():
        for line in ab_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                ab_titles.append(line[3:] if len(line) > 3 and line[1:3] == ". " else line)

    # Waktu posting default (2 jam dari sekarang jika tidak ditentukan)
    if not publish_datetime:
        target_dt = datetime.now() + timedelta(hours=2)
        publish_datetime = target_dt.strftime("%Y-%m-%d %H:%M:%S")

    manifest = {
        "id": video_dir.name,
        "video_path": str(video_file.resolve()),
        "cover_path": str(cover_file.resolve()) if cover_file.exists() else None,
        "title": (ab_titles[0] if ab_titles else captions.get("youtube", video_dir.name).split("\n")[0])[:95],
        "ab_titles": ab_titles,
        "captions": captions,
        "facebook": captions.get("facebook"),
        "youtube": captions.get("youtube"),
        "tiktok": captions.get("tiktok"),
        "instagram": captions.get("instagram"),
        "threads": captions.get("threads"),
        "x": captions.get("x"),
        "pinned_comment": pinned_comment,
        "publish_at": publish_datetime,
        "status": "READY_TO_SCHEDULE",
        "created_at": datetime.now().isoformat()
    }

    manifest_file = video_dir / "upload_manifest.json"
    manifest_file.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    # Tambahkan ke antrean global
    queue = load_upload_queue()
    # Hapus duplikat id jika ada
    queue = [q for q in queue if q.get("id") != manifest["id"]]
    queue.append(manifest)
    save_upload_queue(queue)

    return manifest
