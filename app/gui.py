"""Aplikasi Desktop Modern (GUI) — Edisi Tema Animasi (Anime Shorts Studio Pro).
Dibangun menggunakan CustomTkinter dengan estetika Anime Studio (Doraemon & Cel Anime Style).
Mendukung pemilihan topik viral, gaya visual anime, pengisi suara neural gratis,
subtitle karaoke kata menyala (Hormozi style), live progress, batch generator,
serta tab caption multi-platform (TikTok, YouTube, Instagram, Threads, X) dan panduan monetisasi 1 Juta/Minggu.
"""

import json
import os
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

import customtkinter as ctk

from .config import ROOT
from .main import cmd_auto
from .queue import OUTPUT, slugify
from .video import ANIMATION_STYLES
from .analytics import format_daily_dispatch_report, generate_sequel_topic

# Konfigurasi Tampilan Tema Animasi
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

MONETIZATION_GUIDE_TEXT = """=== STRATEGI MENCAPAI TARGET CUAN Rp 1.000.000 / MINGGU ===
(Analisis Nyata Berbasis Algoritma 2026 Tanpa Halusinasi)

1. RUMUS MATEMATIKA VIEWS & REVENUE ADSENSE SHORTS:
• RPM YouTube Shorts di Indonesia rata-rata: Rp 150 - Rp 300 per 1.000 tayangan.
• Untuk mencapai Rp 1.000.000 / minggu murni dari AdSense Shorts Indonesia:
  -> Butuh ~4.000.000 - 5.000.000 views per minggu (sekitar 600k views / hari).

2. RAHASIA OMNICHANNEL (1 VIDEO = 5 SUMBER PENDAPATAN):
Jangan hanya upload ke 1 platform! Aplikasi ini otomatis membuatkan caption & video untuk 5 platform sekaligus:
  1. YouTube Shorts (AdSense + Fitur Pendanaan Penggemar)
  2. TikTok (TikTok Creator Rewards + TikTok Series)
  3. Instagram Reels (Bonus Reels + Kerjasama Brand)
  4. Facebook Reels (Monetisasi Stars & Overlay Ads)
  5. Threads & X (Twitter Ad Revenue Sharing dari impresi naskah thread)

Jika Anda posting 3 video per hari (21 video per minggu):
• 21 video x 5 platform = 105 peluang viral per minggu!
• Tiap video hanya butuh 15.000 - 30.000 views di masing-masing platform untuk mengumpulkan target 1 juta/minggu!

3. MULTI-STREAM MONETISASI (CARA TERCEPAT SEBELUM TEMBUS ADSENSE):
• TikTok Shop / Shopee Affiliate: Pasang link produk terkait topik (misal buku sains anak, gadget unik, atau pembersih AC). Cukup 2 penjualan per hari (komisi Rp 25.000) = Rp 350.000/minggu tambahan.
• Endorsement Mikro: Akun edukasi anime dengan 10.000 followers memiliki engagement rate tinggi dan rate card sponsor Rp 250.000 - Rp 500.000 per video.
• Target Audiens Global (English Pivot): Jika mengganti suara TTS ke Bahasa Inggris, RPM naik 10x lipat (Rp 2.500 - Rp 5.000 per 1k views di US/Eropa). Target views turun jadi hanya 200k views/minggu!

4. JADWAL EMAS POSTING DI INDONESIA:
• Slot Siang: 11:30 - 12:45 WIB (Waktu istirahat kantor & sekolah)
• Slot Sore : 17:00 - 18:15 WIB (Perjalanan pulang kerja)
• Slot Malam (Prime Time): 19:30 - 21:00 WIB (Waktu santai santai rebahan)

Gunakan fitur "⚡ BATCH GENERATE" di panel kiri untuk membuat stok 3-6 video sekaligus hanya dalam 15 menit!
"""


class _Args:
    def __init__(self, topic: str, style: int = 6, custom_instructions: str = "", custom_script: str = "", global_dub: bool = False, demo: bool = False):
        self.topic = topic
        self.style = style
        self.custom_instructions = custom_instructions
        self.custom_script = custom_script
        self.global_dub = global_dub
        self.demo = demo


class ShortsStudioApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("🎌 Anime Shorts Studio Pro — AI Video & Monetisasi AdSense")
        self.geometry("980x730")
        self.minsize(800, 560)

        # Muat daftar topik awal
        self.topics = []
        topics_file = ROOT / "data" / "topics.json"
        if topics_file.exists():
            try:
                self.topics = [t["title"] for t in json.loads(topics_file.read_text(encoding="utf-8"))]
            except Exception:
                pass

        self.last_final_video = None
        self.last_out_dir = None

        self._build_ui()

    def _build_ui(self):
        # 1. Header Banner Tema Animasi
        header = ctk.CTkFrame(self, corner_radius=14, fg_color="#111827", border_width=1.5, border_color="#0284c7")
        header.pack(fill="x", padx=18, pady=(12, 8))

        top_bar = ctk.CTkFrame(header, fg_color="transparent")
        top_bar.pack(fill="x", padx=15, pady=(10, 2))

        title_lbl = ctk.CTkLabel(
            top_bar,
            text="🎌 ANIME SHORTS STUDIO PRO • アニメスタジオ",
            font=ctk.CTkFont(size=21, weight="bold"),
            text_color="#38bdf8"
        )
        title_lbl.pack(side="left")

        badge_lbl = ctk.CTkLabel(
            top_bar,
            text="⭐ Edisi Doraemon & Cel Anime",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#facc15",
            fg_color="#1e293b",
            corner_radius=6,
            padx=8,
            pady=2
        )
        badge_lbl.pack(side="right")

        sub_lbl = ctk.CTkLabel(
            header,
            text="Studio Shorts Otomatis • Subtitle Karaoke Hormozi (Kata Menyala) • Suara Neural • Optimasi 5 Platform Cuan",
            font=ctk.CTkFont(size=12),
            text_color="#94a3b8"
        )
        sub_lbl.pack(anchor="w", padx=15, pady=(0, 10))

        # 2. Main Content Grid (2 Kolom: Kiri Kontrol Scrollable, Kanan Hasil)
        content = ctk.CTkFrame(self, corner_radius=12, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=18, pady=4)

        # KOLOM KIRI: Form Pengaturan (Scrollable tema anime)
        left_card = ctk.CTkScrollableFrame(
            content,
            corner_radius=14,
            fg_color="#0f172a",
            border_width=1,
            border_color="#1e293b",
            scrollbar_button_color="#f59e0b",
            scrollbar_button_hover_color="#fbbf24"
        )
        left_card.pack(side="left", fill="both", expand=True, padx=(0, 8), pady=4)

        # Section 1: Input Topik
        ctk.CTkLabel(
            left_card,
            text="🎏 1. PILIH ATAU KETIK TOPIK VIRAL",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#38bdf8"
        ).pack(anchor="w", padx=15, pady=(12, 4))

        # Dropdown Topik Siap Pakai
        topic_options = ["-- Pilih dari Bank 20 Topik Viral --"] + self.topics
        self.combo_topic = ctk.CTkComboBox(
            left_card,
            values=topic_options,
            command=self._on_combo_select,
            height=36,
            fg_color="#1e293b",
            border_color="#334155",
            dropdown_fg_color="#1e293b"
        )
        self.combo_topic.set(topic_options[0])
        self.combo_topic.pack(fill="x", padx=15, pady=(0, 6))

        # Frame Tombol Radar Tren Google & Wikipedia
        radar_box = ctk.CTkFrame(left_card, fg_color="transparent")
        radar_box.pack(fill="x", padx=15, pady=(0, 8))

        self.btn_radar = ctk.CTkButton(
            radar_box,
            text="📡 RADAR TREN GOOGLE",
            font=ctk.CTkFont(size=10, weight="bold"),
            height=30,
            fg_color="#059669",
            hover_color="#047857",
            command=self._fetch_viral_idea
        )
        self.btn_radar.pack(side="left", fill="x", expand=True, padx=(0, 4))

        self.btn_wiki = ctk.CTkButton(
            radar_box,
            text="🌐 WIKIPEDIA ID",
            font=ctk.CTkFont(size=10, weight="bold"),
            height=30,
            fg_color="#7c3aed",
            hover_color="#6d28d9",
            command=self._fetch_wiki_idea
        )
        self.btn_wiki.pack(side="right", fill="x", expand=True, padx=(0, 0))

        # Text Input Topik Bebas
        self.entry_topic = ctk.CTkEntry(
            left_card,
            placeholder_text="Atau ketik ide / pertanyaan bebas (Contoh: Kenapa kucing takut air?)...",
            height=38,
            fg_color="#1e293b",
            border_color="#334155"
        )
        self.entry_topic.pack(fill="x", padx=15, pady=(0, 12))

        # Section 2: Gaya Visual Animasi
        ctk.CTkLabel(
            left_card,
            text="🎨 2. GAYA ART ANIME & ILUSTRASI",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#facc15"
        ).pack(anchor="w", padx=15, pady=(4, 4))

        self.style_var = tk.IntVar(value=6)
        style_frame = ctk.CTkFrame(left_card, fg_color="#1e293b", corner_radius=10, border_width=1, border_color="#334155")
        style_frame.pack(fill="x", padx=15, pady=(0, 12))

        styles = [
            (6, "✨ Motion Graphics 2D Viral (Kurzgesagt/Kok Bisa 1080p) — Utama"),
            (5, "🎭 3D Toon Remotion (Karakter 2D di Dunia 3D Three.js)"),
            (2, "🎌 Anime Edukasi (Butuh API Gambar Aktif)"),
            (3, "🎨 Kartun 2D Datar (Butuh API Gambar Aktif)"),
            (1, "🧊 3D Low-poly Indonesia (Butuh API Gambar Aktif)"),
            (4, "🎬 Sinematik Sains 4K (Butuh API Gambar Aktif)"),
        ]
        for val, label in styles:
            rb = ctk.CTkRadioButton(
                style_frame,
                text=label,
                value=val,
                variable=self.style_var,
                font=ctk.CTkFont(size=12),
                fg_color="#0284c7",
                hover_color="#38bdf8"
            )
            rb.pack(anchor="w", padx=12, pady=5)

        # Section 3: Pilihan Suara
        ctk.CTkLabel(
            left_card,
            text="🎙️ 3. PENGISI SUARA (Microsoft Edge Neural Gratis)",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#34d399"
        ).pack(anchor="w", padx=15, pady=(4, 4))

        self.combo_voice = ctk.CTkComboBox(
            left_card,
            values=[
                "id-ID-ArdiNeural (Pria — Jelas & Artikulatif)",
                "id-ID-GadisNeural (Wanita — Hangat & Bersahabat)",
                "en-US-ChristopherNeural (Pria English — Target Cuan US RPM Tinggi)",
                "en-US-JennyNeural (Wanita English — Narasi Global)"
            ],
            height=36,
            fg_color="#1e293b",
            border_color="#334155",
            dropdown_fg_color="#1e293b"
        )
        self.combo_voice.pack(fill="x", padx=15, pady=(0, 12))

        # Section 4: Kustomisasi Prompt & Naskah Bebas
        ctk.CTkLabel(
            left_card,
            text="📜 4. PROMPT KHUSUS & NASKAH SENDIRI (OPSIONAL)",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#fb7185"
        ).pack(anchor="w", padx=15, pady=(4, 4))

        self.entry_instructions = ctk.CTkEntry(
            left_card,
            placeholder_text="Instruksi tambahan (Contoh: Gaya komedi santai, sebut tokoh si Kucing Oren)...",
            height=36,
            fg_color="#1e293b",
            border_color="#334155"
        )
        self.entry_instructions.pack(fill="x", padx=15, pady=(0, 8))

        self.use_custom_script_var = tk.BooleanVar(value=False)
        self.chk_custom_script = ctk.CTkCheckBox(
            left_card,
            text="Gunakan Naskah Sendiri (Paste naskah Anda di bawah)",
            variable=self.use_custom_script_var,
            font=ctk.CTkFont(size=12),
            fg_color="#0284c7",
            hover_color="#0ea5e9",
            command=self._toggle_custom_script
        )
        self.chk_custom_script.pack(anchor="w", padx=15, pady=(0, 8))

        self.txt_custom_script = ctk.CTkTextbox(
            left_card,
            height=75,
            fg_color="#1e293b",
            border_color="#334155",
            font=ctk.CTkFont(size=12)
        )
        # Belum di-pack sampai dicentang

        # Section 5: Fitur Pro Tambahan
        ctk.CTkLabel(
            left_card,
            text="⚡ 5. FITUR PRO (VIRAL RETENTION & MASCOT)",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#f59e0b"
        ).pack(anchor="w", padx=15, pady=(4, 4))

        pro_frame = ctk.CTkFrame(left_card, fg_color="#1e293b", corner_radius=10, border_width=1, border_color="#334155")
        pro_frame.pack(fill="x", padx=15, pady=(0, 10))

        self.use_splitscreen_var = tk.BooleanVar(value=False)
        self.chk_splitscreen = ctk.CTkCheckBox(
            pro_frame,
            text="Mode Layar Ganda (Split-Screen Satisfying)",
            variable=self.use_splitscreen_var,
            font=ctk.CTkFont(size=12),
            fg_color="#f59e0b",
            hover_color="#fbbf24"
        )
        self.chk_splitscreen.pack(anchor="w", padx=12, pady=5)

        self.use_mascot_var = tk.BooleanVar(value=False)
        self.chk_mascot = ctk.CTkCheckBox(
            pro_frame,
            text="Maskot Anime Chibi (Lip-Sync Suara)",
            variable=self.use_mascot_var,
            font=ctk.CTkFont(size=12),
            fg_color="#38bdf8",
            hover_color="#0ea5e9"
        )
        self.chk_mascot.pack(anchor="w", padx=12, pady=5)

        self.use_global_dub_var = tk.BooleanVar(value=False)
        self.chk_global_dub = ctk.CTkCheckBox(
            pro_frame,
            text="🌎 Auto-Dubbing Global (US & ES — CPM 10x)",
            variable=self.use_global_dub_var,
            font=ctk.CTkFont(size=12),
            fg_color="#10b981",
            hover_color="#059669"
        )
        self.chk_global_dub.pack(anchor="w", padx=12, pady=5)

        # TOMBOL GENERATE UTAMA (Anime Cyan Highlight)
        self.btn_generate = ctk.CTkButton(
            left_card,
            text="🚀 BUAT 1 VIDEO ANIME (1-KLIK CEPAT)",
            font=ctk.CTkFont(size=14, weight="bold"),
            height=44,
            fg_color="#0284c7",
            hover_color="#0369a1",
            command=self._start_generation
        )
        self.btn_generate.pack(fill="x", padx=15, pady=(8, 5))

        # TOMBOL BATCH GENERATOR & PABRIK 7 HARI
        batch_box = ctk.CTkFrame(left_card, fg_color="transparent")
        batch_box.pack(fill="x", padx=15, pady=(0, 6))

        self.btn_batch = ctk.CTkButton(
            batch_box,
            text="⚡ BATCH 3 VIDEO",
            font=ctk.CTkFont(size=11, weight="bold"),
            height=34,
            fg_color="#6366f1",
            hover_color="#4f46e5",
            command=self._start_batch_generation
        )
        self.btn_batch.pack(side="left", fill="x", expand=True, padx=(0, 4))

        self.btn_weekly = ctk.CTkButton(
            batch_box,
            text="🏭 PABRIK 7 HARI (21 VIDEO)",
            font=ctk.CTkFont(size=11, weight="bold"),
            height=34,
            fg_color="#d97706",
            hover_color="#b45309",
            command=self._start_weekly_factory
        )
        self.btn_weekly.pack(side="right", fill="x", expand=True, padx=(0, 0))

        # Tombol Buka Web Remote Seluler
        self.btn_web_remote = ctk.CTkButton(
            left_card,
            text="📱 BUKA WEB REMOTE (KONTROL DARI HP)",
            font=ctk.CTkFont(size=11, weight="bold"),
            height=32,
            fg_color="#0f766e",
            hover_color="#115e59",
            command=self._launch_web_remote
        )
        self.btn_web_remote.pack(fill="x", padx=15, pady=(0, 10))

        # Progress Bar & Status Text
        self.progress_bar = ctk.CTkProgressBar(left_card, height=10, fg_color="#1e293b", progress_color="#f59e0b")
        self.progress_bar.pack(fill="x", padx=15, pady=(4, 4))
        self.progress_bar.set(0)

        self.lbl_status = ctk.CTkLabel(
            left_card,
            text="Siap beraksi! Masukkan topik lalu klik tombol di atas.",
            font=ctk.CTkFont(size=11),
            text_color="#94a3b8"
        )
        self.lbl_status.pack(padx=15, pady=(0, 15))

        # KOLOM KANAN: Hasil, Pratinjau & Multi-Platform Tabs
        right_card = ctk.CTkFrame(content, corner_radius=14, fg_color="#0f172a", border_width=1, border_color="#1e293b")
        right_card.pack(side="right", fill="both", expand=True, padx=(8, 0), pady=4)

        header_right = ctk.CTkFrame(right_card, fg_color="transparent")
        header_right.pack(fill="x", padx=15, pady=(12, 6))

        ctk.CTkLabel(
            header_right,
            text="HASIL VIDEO & KONTEN MULTI-PLATFORM",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#e2e8f0"
        ).pack(side="left")

        # Action Buttons (Putar Video, Cover, Folder)
        btn_box = ctk.CTkFrame(right_card, fg_color="transparent")
        btn_box.pack(fill="x", padx=15, pady=(0, 8))

        self.btn_play = ctk.CTkButton(
            btn_box,
            text="▶️ Putar Video",
            font=ctk.CTkFont(size=12, weight="bold"),
            height=36,
            fg_color="#10b981",
            hover_color="#059669",
            state="disabled",
            command=self._play_video
        )
        self.btn_play.pack(side="left", fill="x", expand=True, padx=(0, 4))

        self.btn_cover = ctk.CTkButton(
            btn_box,
            text="🖼️ Cover",
            font=ctk.CTkFont(size=12),
            height=36,
            fg_color="#6366f1",
            hover_color="#4f46e5",
            state="disabled",
            command=self._open_cover_image
        )
        self.btn_cover.pack(side="left", fill="x", expand=True, padx=(0, 4))

        self.btn_carousel = ctk.CTkButton(
            btn_box,
            text="📸 Carousel",
            font=ctk.CTkFont(size=12),
            height=36,
            fg_color="#0284c7",
            hover_color="#0369a1",
            state="disabled",
            command=self._open_carousel_folder
        )
        self.btn_carousel.pack(side="left", fill="x", expand=True, padx=(0, 4))

        self.btn_folder = ctk.CTkButton(
            btn_box,
            text="📁 Folder",
            font=ctk.CTkFont(size=12),
            height=36,
            fg_color="#334155",
            hover_color="#475569",
            command=self._open_output_folder
        )
        self.btn_folder.pack(side="right", fill="x", expand=True, padx=(0, 0))

        # Tabs Multi-Platform (TikTok, YouTube, IG, Threads, X & Panduan Cuan)
        self.tabview = ctk.CTkTabview(
            right_card,
            fg_color="#1e293b",
            segmented_button_selected_color="#0284c7",
            segmented_button_selected_hover_color="#0369a1"
        )
        self.tabview.pack(fill="both", expand=True, padx=15, pady=(0, 8))

        self.tab_script = self.tabview.add("Naskah")
        self.tab_tiktok = self.tabview.add("TikTok")
        self.tab_youtube = self.tabview.add("YouTube")
        self.tab_instagram = self.tabview.add("Instagram")
        self.tab_threads = self.tabview.add("Threads")
        self.tab_x = self.tabview.add("X (Twitter)")
        self.tab_affiliate = self.tabview.add("💰 Affiliate")
        self.tab_analytics = self.tabview.add("📊 Analitik & Sekuel")
        self.tab_cuan = self.tabview.add("💡 Panduan Cuan")

        self.txt_script = ctk.CTkTextbox(self.tab_script, fg_color="#0f172a", font=ctk.CTkFont(size=12))
        self.txt_script.pack(fill="both", expand=True, padx=5, pady=5)

        self.txt_tiktok = ctk.CTkTextbox(self.tab_tiktok, fg_color="#0f172a", font=ctk.CTkFont(size=12))
        self.txt_tiktok.pack(fill="both", expand=True, padx=5, pady=5)

        self.txt_youtube = ctk.CTkTextbox(self.tab_youtube, fg_color="#0f172a", font=ctk.CTkFont(size=12))
        self.txt_youtube.pack(fill="both", expand=True, padx=5, pady=5)

        self.txt_instagram = ctk.CTkTextbox(self.tab_instagram, fg_color="#0f172a", font=ctk.CTkFont(size=12))
        self.txt_instagram.pack(fill="both", expand=True, padx=5, pady=5)

        self.txt_threads = ctk.CTkTextbox(self.tab_threads, fg_color="#0f172a", font=ctk.CTkFont(size=12))
        self.txt_threads.pack(fill="both", expand=True, padx=5, pady=5)

        self.txt_x = ctk.CTkTextbox(self.tab_x, fg_color="#0f172a", font=ctk.CTkFont(size=12))
        self.txt_x.pack(fill="both", expand=True, padx=5, pady=5)

        self.txt_affiliate = ctk.CTkTextbox(self.tab_affiliate, fg_color="#0f172a", font=ctk.CTkFont(size=12))
        self.txt_affiliate.pack(fill="both", expand=True, padx=5, pady=5)

        # Tab Analitik & Sekuel
        an_top = ctk.CTkFrame(self.tab_analytics, fg_color="transparent")
        an_top.pack(fill="x", padx=5, pady=4)

        self.btn_part2 = ctk.CTkButton(
            an_top,
            text="🔮 Rancang Sekuel Part 2 dari Topik Ini",
            font=ctk.CTkFont(size=11, weight="bold"),
            height=30,
            fg_color="#7c3aed",
            hover_color="#6d28d9",
            command=self._generate_part2_sequel
        )
        self.btn_part2.pack(side="left", fill="x", expand=True, padx=(0, 4))

        self.txt_analytics = ctk.CTkTextbox(self.tab_analytics, fg_color="#0f172a", font=ctk.CTkFont(size=11))
        self.txt_analytics.pack(fill="both", expand=True, padx=5, pady=5)
        try:
            self.txt_analytics.insert("1.0", format_daily_dispatch_report())
        except Exception:
            pass

        self.txt_cuan = ctk.CTkTextbox(self.tab_cuan, fg_color="#0b1120", font=ctk.CTkFont(size=11), text_color="#f8fafc")
        self.txt_cuan.pack(fill="both", expand=True, padx=5, pady=5)
        self.txt_cuan.insert("1.0", MONETIZATION_GUIDE_TEXT)

        # Tombol Salin Caption
        self.btn_copy = ctk.CTkButton(
            right_card,
            text="📋 Salin Teks / Caption Tab Aktif ke Clipboard",
            font=ctk.CTkFont(size=12),
            height=34,
            fg_color="#334155",
            hover_color="#475569",
            command=self._copy_caption
        )
        self.btn_copy.pack(fill="x", padx=15, pady=(0, 14))

    def _toggle_custom_script(self):
        if self.use_custom_script_var.get():
            self.txt_custom_script.pack(fill="x", padx=15, pady=(0, 10), before=self.btn_generate)
        else:
            self.txt_custom_script.pack_forget()

    def _on_combo_select(self, value):
        if value and not value.startswith("--"):
            self.entry_topic.delete(0, tk.END)
            self.entry_topic.insert(0, value)

    def _fetch_viral_idea(self):
        try:
            from .radar import get_random_viral_idea
            idea = get_random_viral_idea()
            title = idea.get("title", "")
            if title:
                self.entry_topic.delete(0, tk.END)
                self.entry_topic.insert(0, title)
                cat = idea.get("category", "umum").upper()
                self.lbl_status.configure(text=f"[Radar] Dimuat topik [{cat}]: {title[:40]}...")
        except Exception as exc:
            messagebox.showerror("Radar Error", f"Gagal memuat ide radar: {exc}")

    def _fetch_wiki_idea(self):
        try:
            from .radar import fetch_wikipedia_did_you_know
            ideas = fetch_wikipedia_did_you_know(limit=6)
            import random
            if ideas:
                chosen = random.choice(ideas)
                title = chosen.get("title", "")
                self.entry_topic.delete(0, tk.END)
                self.entry_topic.insert(0, title)
                self.lbl_status.configure(text=f"[Wiki] Dimuat: {title[:40]}...")
            else:
                messagebox.showinfo("Wikipedia", "Tidak ada fakta Wikipedia baru saat ini.")
        except Exception as exc:
            messagebox.showerror("Wikipedia Error", f"Gagal memuat fakta Wikipedia: {exc}")

    def _start_generation(self):
        topic = self.entry_topic.get().strip()
        if not topic:
            messagebox.showwarning("Peringatan", "Silakan masukkan atau pilih topik terlebih dahulu.")
            return

        # Ambil pilihan suara dan set ke env
        voice_choice = self.combo_voice.get()
        if "Gadis" in voice_choice:
            os.environ["EDGE_TTS_VOICE"] = "id-ID-GadisNeural"
        elif "Christopher" in voice_choice:
            os.environ["EDGE_TTS_VOICE"] = "en-US-ChristopherNeural"
        elif "Jenny" in voice_choice:
            os.environ["EDGE_TTS_VOICE"] = "en-US-JennyNeural"
        else:
            os.environ["EDGE_TTS_VOICE"] = "id-ID-ArdiNeural"

        style = self.style_var.get()
        custom_instructions = self.entry_instructions.get().strip()
        custom_script = ""
        if self.use_custom_script_var.get():
            custom_script = self.txt_custom_script.get("1.0", tk.END).strip()

        # Nonaktifkan tombol selama proses
        self.btn_generate.configure(state="disabled", text="⏳ Sedang Merakit Video Anime...")
        self.btn_batch.configure(state="disabled")
        self.progress_bar.set(0.1)
        self.lbl_status.configure(text="Menyiapkan naskah cerdas & prompt scene...")

        # Jalankan di background thread agar UI tidak macet
        threading.Thread(
            target=self._run_generation,
            args=(topic, style, custom_instructions, custom_script),
            daemon=True
        ).start()

    def _run_generation(self, topic: str, style: int, custom_instructions: str, custom_script: str):
        try:
            self._update_status(0.25, "Memproses suara narator Edge TTS...")
            args = _Args(
                topic=topic,
                style=style,
                custom_instructions=custom_instructions,
                custom_script=custom_script,
                global_dub=self.use_global_dub_var.get()
            )
            out_dir = cmd_auto(args)

            self.last_out_dir = out_dir
            final_video = out_dir / "video-final.mp4"
            if final_video.exists():
                # Terapkan Split-Screen jika opsi aktif
                if self.use_splitscreen_var.get():
                    self._update_status(0.92, "Merakit mode layar ganda (Split-Screen)...")
                    try:
                        from .splitscreen import make_split_screen_video
                        split_out = out_dir / "video-splitscreen.mp4"
                        make_split_screen_video(final_video, split_out)
                        final_video = split_out
                    except Exception as exc:
                        print(f"[SplitScreen] Skip ({exc})")

                # Terapkan Maskot Chibi Lip-Sync jika opsi aktif
                if self.use_mascot_var.get():
                    self._update_status(0.96, "Menempelkan maskot anime lip-sync...")
                    try:
                        from .mascot import overlay_talking_mascot
                        mascot_out = out_dir / "video-mascot.mp4"
                        voice_file = out_dir / "voiceover.mp3"
                        if voice_file.exists():
                            overlay_talking_mascot(final_video, voice_file, mascot_out)
                            final_video = mascot_out
                    except Exception as exc:
                        print(f"[Mascot] Skip ({exc})")

                self.last_final_video = final_video
                self._update_status(1.0, f"Selesai! Video siap di {out_dir.name}")
                self.after(0, self._on_success, out_dir)
            else:
                self.after(0, self._on_error, "File video final tidak ditemukan setelah proses selesai.")
        except Exception as exc:
            self.after(0, self._on_error, str(exc))

    def _update_status(self, progress: float, text: str):
        self.after(0, lambda: self.progress_bar.set(progress))
        self.after(0, lambda: self.lbl_status.configure(text=text))

    def _on_success(self, out_dir: Path):
        self.btn_generate.configure(state="normal", text="🚀 BUAT 1 VIDEO ANIME (1-KLIK CEPAT)")
        self.btn_batch.configure(state="normal", text="⚡ BATCH GENERATE (BUAT 3 VIDEO SEKALIGUS)")
        self.btn_play.configure(state="normal")
        self.btn_cover.configure(state="normal")
        if (out_dir / "carousel").exists():
            self.btn_carousel.configure(state="normal")

        # Muat isi naskah & caption ke semua tab platform
        try:
            script_file = out_dir / "voice_script.txt"
            if script_file.exists():
                self.txt_script.delete("1.0", tk.END)
                self.txt_script.insert("1.0", script_file.read_text(encoding="utf-8"))

            tiktok_file = out_dir / "caption_tiktok.txt"
            if tiktok_file.exists():
                self.txt_tiktok.delete("1.0", tk.END)
                self.txt_tiktok.insert("1.0", tiktok_file.read_text(encoding="utf-8"))

            yt_file = out_dir / "caption_youtube.txt"
            if yt_file.exists():
                self.txt_youtube.delete("1.0", tk.END)
                self.txt_youtube.insert("1.0", yt_file.read_text(encoding="utf-8"))

            ig_file = out_dir / "caption_instagram.txt"
            if ig_file.exists():
                self.txt_instagram.delete("1.0", tk.END)
                self.txt_instagram.insert("1.0", ig_file.read_text(encoding="utf-8"))

            threads_file = out_dir / "caption_threads.txt"
            if threads_file.exists():
                self.txt_threads.delete("1.0", tk.END)
                self.txt_threads.insert("1.0", threads_file.read_text(encoding="utf-8"))

            x_file = out_dir / "caption_x.txt"
            if x_file.exists():
                self.txt_x.delete("1.0", tk.END)
                self.txt_x.insert("1.0", x_file.read_text(encoding="utf-8"))

            affiliate_file = out_dir / "pinned_comment.txt"
            if affiliate_file.exists():
                self.txt_affiliate.delete("1.0", tk.END)
                self.txt_affiliate.insert("1.0", affiliate_file.read_text(encoding="utf-8"))

            self.txt_analytics.delete("1.0", tk.END)
            self.txt_analytics.insert("1.0", format_daily_dispatch_report())
        except Exception:
            pass

        # Siapkan paket manifest upload otomatis
        try:
            from .uploader import prepare_upload_manifest
            prepare_upload_manifest(out_dir)
        except Exception:
            pass

        # Buka dialog konfirmasi pemutaran
        tanya = messagebox.askyesno(
            "Berhasil!",
            f"Video Anime Shorts & Cover '{out_dir.name}' berhasil dirakit sempurna!\n\nIngin langsung memutar videonya sekarang?"
        )
        if tanya:
            self._play_video()

    def _on_error(self, err_msg: str):
        self.btn_generate.configure(state="normal", text="🚀 BUAT 1 VIDEO ANIME (1-KLIK CEPAT)")
        self.btn_batch.configure(state="normal", text="⚡ BATCH GENERATE (BUAT 3 VIDEO SEKALIGUS)")
        messagebox.showerror("Error", f"Terjadi kesalahan:\n{err_msg}")

    def _play_video(self):
        if self.last_final_video and self.last_final_video.exists():
            try:
                os.startfile(str(self.last_final_video))
            except Exception as exc:
                messagebox.showerror("Error", f"Gagal memutar video: {exc}")
        else:
            messagebox.showinfo("Info", "File video belum tersedia. Buat video terlebih dahulu.")

    def _open_cover_image(self):
        if self.last_out_dir:
            cover = self.last_out_dir / "cover.jpg"
            if cover.exists():
                try:
                    os.startfile(str(cover))
                except Exception as exc:
                    messagebox.showerror("Error", f"Gagal membuka cover: {exc}")
            else:
                messagebox.showinfo("Info", "Cover thumbnail belum tersedia.")

    def _start_batch_generation(self):
        if not self.topics:
            messagebox.showwarning("Peringatan", "Tidak ada topik di data/topics.json.")
            return

        tanya = messagebox.askyesno(
            "Konfirmasi Batch",
            "Sistem akan membuat 3 video Anime Shorts pertama secara berurutan.\n\nLanjutkan?"
        )
        if not tanya:
            return

        self.btn_generate.configure(state="disabled")
        self.btn_batch.configure(state="disabled", text="⏳ Sedang Render Batch...")
        self.progress_bar.set(0.1)
        self.lbl_status.configure(text="Memulai Batch Generator...")

        threading.Thread(target=self._run_batch, daemon=True).start()

    def _run_batch(self):
        try:
            batch_topics = self.topics[:3]
            for i, topic in enumerate(batch_topics, 1):
                self._update_status(i / len(batch_topics), f"Batch [{i}/3]: Memproses '{topic[:30]}...'")
                args = _Args(topic=topic, style=self.style_var.get())
                out_dir = cmd_auto(args)
                self.last_out_dir = out_dir
                self.last_final_video = out_dir / "video-final.mp4"

            self._update_status(1.0, f"Batch Sukses! {len(batch_topics)} video anime siap.")
            self.after(0, lambda: messagebox.showinfo("Batch Selesai", f"3 video anime berhasil dirakit sempurna di folder output!"))
            self.after(0, self._on_success, self.last_out_dir)
        except Exception as exc:
            self.after(0, self._on_error, str(exc))

    def _start_weekly_factory(self):
        tanya = messagebox.askyesno(
            "Konfirmasi Pabrik Konten 7 Hari",
            "Sistem akan memproduksi 21 video berturut-turut untuk stok 1 minggu penuh:\n"
            "• 7 Fakta Sains & Pengetahuan Umum\n"
            "• 7 Tips & Trik Sehari-hari\n"
            "• 7 Kuis 3 Detik Interaktif\n\n"
            "Seluruh video akan otomatis dijadwalkan ke jam emas FYP (07:30, 12:15, 19:45 WIB).\n\n"
            "Mulai sekarang di background?"
        )
        if not tanya:
            return

        self.btn_generate.configure(state="disabled")
        self.btn_batch.configure(state="disabled")
        self.btn_weekly.configure(state="disabled", text="⏳ Pabrik 7 Hari Aktif...")
        self.progress_bar.set(0.05)
        self.lbl_status.configure(text="Pabrik Konten 7 Hari aktif memproses 21 video...")

        threading.Thread(target=self._run_weekly_factory, daemon=True).start()

    def _run_weekly_factory(self):
        from .main import cmd_batch
        class _BatchArgs:
            def __init__(self, s):
                self.count = 21
                self.weekly = True
                self.style = s

        try:
            cmd_batch(_BatchArgs(self.style_var.get()))
            self._update_status(1.0, "Pabrik Selesai! 21 video terjadwal untuk 7 hari.")
            self.after(0, lambda: messagebox.showinfo("Pabrik Konten Sukses", "21 video berhasil diproduksi dan antrean upload 7 hari telah disimpan di data/upload_queue.json!"))
            self.after(0, self._reset_buttons)
        except Exception as exc:
            self.after(0, self._on_error, str(exc))

    def _reset_buttons(self):
        self.btn_generate.configure(state="normal", text="🚀 BUAT 1 VIDEO ANIME (1-KLIK CEPAT)")
        self.btn_batch.configure(state="normal", text="⚡ BATCH 3 VIDEO")
        self.btn_weekly.configure(state="normal", text="🏭 PABRIK 7 HARI (21 VIDEO)")

    def _open_output_folder(self):
        folder = self.last_out_dir if self.last_out_dir and self.last_out_dir.exists() else OUTPUT
        folder.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(str(folder))
        except Exception as exc:
            messagebox.showerror("Error", f"Gagal membuka folder: {exc}")

    def _launch_web_remote(self):
        try:
            import webbrowser
            from .web_ui import run_server
            threading.Thread(target=lambda: run_server(port=5000), daemon=True).start()
            webbrowser.open("http://localhost:5000")
            messagebox.showinfo(
                "Web Remote Aktif",
                "Dashboard Web Remote telah aktif!\n\n"
                "• Di Komputer: http://localhost:5000\n"
                "• Di Smartphone (Wi-Fi sama): http://<IP_KOMPUTER>:5000\n\n"
                "Halaman browser telah dibuka otomatis."
            )
        except Exception as exc:
            messagebox.showerror("Error", f"Gagal menjalankan web remote: {exc}")

    def _open_carousel_folder(self):
        if self.last_out_dir:
            c_dir = self.last_out_dir / "carousel"
            if c_dir.exists():
                try:
                    os.startfile(str(c_dir))
                    return
                except Exception as exc:
                    messagebox.showerror("Error", f"Gagal membuka folder carousel: {exc}")
        messagebox.showinfo("Info", "Folder carousel belum tersedia.")

    def _generate_part2_sequel(self):
        current_topic = self.entry_topic.get().strip()
        if not current_topic:
            messagebox.showwarning("Peringatan", "Silakan masukkan topik terlebih dahulu.")
            return
        sequel = generate_sequel_topic(current_topic)
        self.entry_topic.delete(0, tk.END)
        self.entry_topic.insert(0, sequel)
        self.lbl_status.configure(text=f"[Sekuel Part 2] Dimuat: {sequel[:40]}...")
        messagebox.showinfo(
            "Sekuel Part 2 Siap",
            f"Topik Sekuel Part 2 telah dirancang otomatis:\n\n\"{sequel}\"\n\nKlik 'BUAT 1 VIDEO' untuk langsung merakit Part 2!"
        )

    def _copy_caption(self):
        current_tab = self.tabview.get()
        text_widget = {
            "Naskah": self.txt_script,
            "TikTok": self.txt_tiktok,
            "YouTube": self.txt_youtube,
            "Instagram": self.txt_instagram,
            "Threads": self.txt_threads,
            "X (Twitter)": self.txt_x,
            "💰 Affiliate": self.txt_affiliate,
            "📊 Analitik & Sekuel": self.txt_analytics,
            "💡 Panduan Cuan": self.txt_cuan,
        }.get(current_tab, self.txt_tiktok)

        content = text_widget.get("1.0", tk.END).strip()
        if content:
            self.clipboard_clear()
            self.clipboard_append(content)
            self.update()
            messagebox.showinfo("Tersalin", f"Teks dari tab '{current_tab}' berhasil disalin ke Clipboard!")
        else:
            messagebox.showwarning("Kosong", "Tidak ada teks untuk disalin.")


def main():
    app = ShortsStudioApp()
    app.mainloop()


if __name__ == "__main__":
    main()
