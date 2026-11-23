"""Menu interaktif ramah pengguna untuk Windows (Klik langsung jalan).
Mendukung input topik bebas, pemilihan dari bank topik, dan buka video langsung saat selesai.
"""
import json
import os
import sys
from pathlib import Path

from .config import ROOT
from .main import cmd_auto, cmd_batch, cmd_status
from .queue import OUTPUT, slugify
from .video import ANIMATION_STYLES


class _Args:
    def __init__(self, topic: str, style: int = 2):
        self.topic = topic
        self.style = style


def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")


def print_banner():
    clear_screen()
    print("=" * 64)
    print("       SOCIAL SHORTS AUTOMATION (100% OTOMATIS)")
    print("  Generator Video Edukasi Sains & Fakta Unik Siap Upload")
    print("=" * 64)
    print("  • Tanpa kuota berbayar (Suara Neural Microsoft Edge TTS Gratis)")
    print("  • Gerakan kamera dinamis & subtitle kuning tebal otomatis")
    print("  • Sekali klik langsung jadi video .MP4 siap upload")
    print("=" * 64 + "\n")


def menu_buat_bebas():
    print("\n--- [1] BUAT VIDEO DARI TOPIK BEBAS ---")
    topic = input("Ketik topik atau pertanyaan video (Contoh: Kenapa kucing takut air?):\n> ").strip()
    if not topic:
        print("[Dibatalkan] Topik tidak boleh kosong.")
        input("\nTekan Enter untuk kembali ke menu...")
        return

    print("\nPilih Gaya Visual:")
    print("  [1] Low-poly 3D Indonesia (Suasana sehari-hari)")
    print("  [2] Anime Edukasi Doraemon Style (Hangat, cerah, ramah) [DEFAULT]")
    print("  [3] Kartun 2D Datar (Vektor bersih, outline tebal)")
    print("  [4] Sinematik Realistis 4K (Dokumenter sains makro)")
    print("  [5] 3D Toon Remotion (Programatis Three.js - mirip postingan @e1genqq)")
    style_input = input("Pilih gaya [1-5, tekan Enter untuk Opsi 2]: ").strip()
    style = int(style_input) if style_input in ("1", "2", "3", "4", "5") else 2

    args = _Args(topic=topic, style=style)
    res = cmd_auto(args)

    if res == 0:
        draft_id = slugify(topic)
        final_video = OUTPUT / draft_id / "video-final.mp4"
        if final_video.exists():
            tanya = input("\n[?] Ingin langsung memutar video hasil sekarang? (Y/n): ").strip().lower()
            if tanya in ("", "y", "ya", "yes"):
                try:
                    os.startfile(str(final_video))
                except Exception as exc:
                    print(f"Gagal membuka pemutar video: {exc}")

    input("\nTekan Enter untuk kembali ke menu utama...")


def menu_pilih_topik():
    topics_file = ROOT / "data" / "topics.json"
    if not topics_file.exists():
        print("[Error] File data/topics.json tidak ditemukan.")
        input("\nTekan Enter untuk kembali...")
        return

    topics = json.loads(topics_file.read_text(encoding="utf-8"))
    print("\n--- [2] PILIH DARI BANK TOPIK TERSEDIA ---")
    for i, t in enumerate(topics, 1):
        print(f"  [{i:2d}] {t['title']}")

    pilihan = input(f"\nMasukkan nomor topik yang ingin dibuat [1-{len(topics)}]: ").strip()
    try:
        idx = int(pilihan) - 1
        if 0 <= idx < len(topics):
            selected = topics[idx]
            topic = selected["title"]
        else:
            print("[Dibatalkan] Nomor di luar daftar.")
            input("\nTekan Enter untuk kembali...")
            return
    except ValueError:
        print("[Dibatalkan] Masukkan angka yang valid.")
        input("\nTekan Enter untuk kembali...")
        return

    print(f"\nTopik terpilih: \"{topic}\"")
    print("Gaya default: Opsi 2 (Anime Edukasi Doraemon Style)")
    args = _Args(topic=topic, style=2)
    res = cmd_auto(args)

    if res == 0:
        draft_id = slugify(topic)
        final_video = OUTPUT / draft_id / "video-final.mp4"
        if final_video.exists():
            tanya = input("\n[?] Ingin langsung memutar video hasil sekarang? (Y/n): ").strip().lower()
            if tanya in ("", "y", "ya", "yes"):
                try:
                    os.startfile(str(final_video))
                except Exception as exc:
                    print(f"Gagal membuka pemutar video: {exc}")

    input("\nTekan Enter untuk kembali ke menu utama...")


def menu_batch():
    print("\n--- [3] BATCH GENERATOR (MULTI-VIDEO OTOMATIS) ---")
    print("Sistem akan membuat beberapa video sekaligus dari daftar bank topik.")
    count_input = input("Berapa video yang ingin dibuat sekaligus? [Default: 3]: ").strip()
    count = int(count_input) if count_input.isdigit() and int(count_input) > 0 else 3

    class _BatchArgs:
        def __init__(self, count, style=2):
            self.count = count
            self.style = style

    cmd_batch(_BatchArgs(count=count, style=2))
    input("\nTekan Enter untuk kembali ke menu utama...")


def menu_buka_folder():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    print(f"\nMembuka folder output: {OUTPUT}...")
    try:
        os.startfile(str(OUTPUT))
    except Exception as exc:
        print(f"Gagal membuka folder di explorer: {exc}")
    input("\nTekan Enter untuk kembali ke menu utama...")


def main():
    while True:
        print_banner()
        print("MENU UTAMA:")
        print("  [1] Buat 1 Video Shorts Otomatis (Ketik Topik Bebas)")
        print("  [2] Buat 1 Video Shorts dari Bank Topik (Pilih 1 - 20)")
        print("  [3] Buat Batch Multi-Video Sekaligus (3 s/d 5 Video)")
        print("  [4] Buka Folder Semua Hasil Video (data/output/)")
        print("  [5] Cek Status Sistem & Kesiapan Platform")
        print("  [6] Keluar")
        print("-" * 64)
        pilihan = input("Pilih menu [1-6]: ").strip()

        if pilihan == "1":
            menu_buat_bebas()
        elif pilihan == "2":
            menu_pilih_topik()
        elif pilihan == "3":
            menu_batch()
        elif pilihan == "4":
            menu_buka_folder()
        elif pilihan == "5":
            print("\n")
            cmd_status(None)
            input("\nTekan Enter untuk kembali ke menu utama...")
        elif pilihan in ("6", "q", "exit"):
            print("\nTerima kasih! Sampai jumpa.\n")
            break
        else:
            pass


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nProgram dihentikan oleh pengguna.")
        sys.exit(0)
