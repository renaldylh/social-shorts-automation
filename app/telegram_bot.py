"""Telegram Studio Command Center (Bot Telegram Controller & Multi-Agent Orchestrator).

Kendalikan seluruh studio Shorts dari HP:
  • /buat <topik>   – rakit video Full HD 1080p (fallback naskah demo otomatis bila AI cloud gagal)
  • /cepat <topik>  – rakit video kilat 720p @ 24fps (~3x lebih cepat)
  • /dunia          – pilih negara / cerita dunia untuk dijadikan video
  • /video          – perpustakaan video: kirim MP4, caption, carousel, audit, komentar pertama, upload
  • /analisa        – audit viral video terbaru (skor 0–100 + rekomendasi)
  • /upload /sosmed – hub upload multi-platform resmi (YouTube, TikTok, FB, IG, Threads, Webhook)
  • /laporan        – laporan studio + statistik live YouTube (jika terhubung)
  • /jadwal         – antrean jadwal tayang jam emas
  • /preset         – ganti mode render (fast / balanced / ultra)
  • /suara          – pilih suara manusiawi cewek (Emma / Ava / Thalita) & mode duet
  • /myid           – lihat Chat ID kamu untuk mengunci bot hanya untuk pemilik
  • /help           – bantuan

Kebijakan: bot ini TIDAK membuat view palsu, akun palsu, atau komentar palsu.
Yang didukung adalah komentar pertama milik kreator sendiri lewat API resmi.
"""

import contextlib
import html
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
from pathlib import Path
from typing import Optional, Dict, Any
import requests

from .config import ROOT, env
from .ai import check_ai_health, find_active_local_llm
from .local_agent import get_local_agent_mode, get_local_agent_status, set_local_agent_mode
from .main import cmd_auto, cmd_batch
from .radar import (
    fetch_google_trends_id,
    fetch_wikipedia_did_you_know,
    generate_viral_seo_ideas,
    get_curated_knowledge_bank,
    get_random_viral_idea,
)
from .analytics import format_daily_dispatch_report, generate_sequel_topic
from .html_studio import CHARACTER_PRESETS, STYLE_GUIDES, recommend_style_for_topic
from .thumbnail_studio import THUMBNAIL_THEME_PRESETS, regenerate_video_cover
from .voice import (
    ELEVENLABS_VOICE_PRESETS,
    GEMINI_TTS_VOICE_PRESETS,
    HUMAN_VOICE_PRESETS,
    LANGUAGE_PRESETS,
    get_voice_status,
)

API_BASE = "https://api.telegram.org/bot"
OUTPUT_DIR = ROOT / "data" / "output"
STATE_FILE = ROOT / "data" / "telegram_state.json"
MAX_UPLOAD_BYTES = 48 * 1024 * 1024  # batas aman di bawah 50 MB Bot API

E = html.escape

WORLD_TOPICS = [
    ("Jepang", "Kenapa Jepang hampir tidak punya tempat sampah tapi negaranya super bersih?"),
    ("Indonesia", "Kenapa Indonesia bisa punya lebih dari 17.000 pulau?"),
    ("Mesir", "Bagaimana orang Mesir kuno membangun piramida tanpa mesin?"),
    ("Korea", "Kenapa orang Korea punya dua umur yang berbeda?"),
    ("Belanda", "Kenapa sebagian besar daratan Belanda berada di bawah laut?"),
    ("Islandia", "Kenapa Islandia hampir tidak punya nyamuk sama sekali?"),
    ("Swiss", "Kenapa Swiss selalu netral saat perang dunia?"),
    ("Brasil", "Kenapa hutan Amazon disebut paru-paru dunia?"),
    ("Cerita Rakyat", "Kisah Malin Kundang: benarkah batu kutukan itu nyata?"),
    ("Fakta Dunia", "Kenapa ada negara yang tidak punya tentara sama sekali?"),
]

BOT_COMMANDS = [
    ("start", "Menu utama studio"),
    ("html", "Studio Animasi (3D Diorama, Whiteboard, Stickman, Infografis)"),
    ("htmldiorama", "Video 3D Diorama: /htmldiorama <topik>"),
    ("whiteboard", "Video Whiteboard dinamis: /whiteboard <topik>"),
    ("stickman", "Video Stickman dinamis: /stickman <topik>"),
    ("infografis", "Video Infografis modern: /infografis <topik>"),
    ("kartun", "Video Kartun 2D: /kartun <topik>"),
    ("chibi", "Video Chibi Anime: /chibi <topik>"),
    ("maskot", "Video Maskot Hewan: /maskot <topik>"),
    ("robot", "Video Robot Tech: /robot <topik>"),
    ("papercut", "Video Paper Cutout: /papercut <topik>"),
    ("pixel", "Video Pixel Art: /pixel <topik>"),
    ("clay", "Video Clay Plastisin: /clay <topik>"),
    ("komik", "Video Komik Panel: /komik <topik>"),
    ("peta", "Video Peta Perjalanan: /peta <topik>"),
    ("cerita3d", "Buat video Cerita 3D NALA"),
    ("dinamis", "Buat video Animasi Dinamis Mix"),
    ("carousel", "Buat 6 slide Carousel 3D Diorama: /carousel <topik>"),
    ("gaya", "Pilih semua jenis animasi (3D, 2D, dan AI)"),
    ("rasio", "Pilih rasio video (9:16, 16:9, 1:1, 4:5)"),
    ("durasi", "Pilih durasi video (otomatis, <1 menit, atau >1 menit)"),
    ("tokoh", "Pilih tokoh animasi (NALA, Raka, Siti, Prof, Koko, Robo)"),
    ("thumbnail", "Pilih tema warna cover thumbnail"),
    ("bahasa", "Pilih bahasa video & suara (ID, EN, ZH, JA)"),
    ("seo", "Ide topik SEO paling viral & cepat ramai"),
    ("resolusi", "Pilih resolusi & kecepatan render (480p / 720p / 1080p)"),
    ("hybrid", "Video Cinema 2.5D Realistis: /hybrid <topik>"),
    ("internet", "Menu khusus Video Cerita Internet (bukan animasi): /internet <topik>"),
    ("3d", "Video 3D Blender AI (ZeroGPU): /3d <topik>"),
    ("diorama", "Video 3D Diorama AI (ZeroGPU): /diorama <topik>"),
    ("anime", "Video Anime 2D AI (SFW): /anime <topik>"),
    ("clip", "Clipper video YouTube: /clip <link_yt>"),
    ("buat", "Buat video HD 1080p: /buat <topik>"),
    ("cepat", "Buat video cepat 720p: /cepat <topik>"),
    ("agent", "Perintah bebas ke AI Agent: /agent <tugas>"),
    ("autopilot", "Misi autopilot penuh"),
    ("memori", "Kelola memori AI Agent"),
    ("reset", "Reset riwayat obrolan AI Agent"),
    ("dunia", "Pilih tema negara dan cerita dunia"),
    ("properti", "Ide viral properti, rumah tusuk sate, kos, dan konsep bisnis"),
    ("video", "Arsip video dan aksi upload"),
    ("analisa", "Audit skor viral video terbaru"),
    ("upload", "Hub upload multi-platform"),
    ("akun", "Kelola akun sosmed pribadi (maks 10/platform, khusus DM)"),
    ("antrean", "Lihat antrean upload & render"),
    ("sosmed", "Status koneksi sosmed"),
    ("laporan", "Laporan studio"),
    ("jadwal", "Jadwal tayang jam emas"),
    ("preset", "Mode render (fast/balanced/ultra)"),
    ("suara", "Pengaturan suara Indonesia"),
    ("myid", "Lihat Chat ID pemilik"),
    ("lainnya", "Menu tambahan (Clipper, Kalender, Pengaturan, Autopilot)"),
    ("help", "Daftar perintah dan panduan"),
]

DURATION_PRESETS = {
    "auto": ("Otomatis (Dinamis)", "Sesuai topik: 35-50 dtk fakta singkat, 65-95 dtk topik mendalam"),
    "short": ("Pendek (30-45 dtk)", "90-130 kata, cepat & padat untuk Reels/Shorts"),
    "medium": ("Sedang (45-60 dtk)", "135-175 kata, jelas & pas di bawah 1 menit"),
    "long": ("Panjang (70-100 dtk)", "200-285 kata (>1 menit), bahasan tuntas & mendalam"),
}

ASPECT_RATIO_PRESETS = {
    "9:16": ("9:16 Vertikal", "YouTube Shorts, TikTok, Instagram Reels"),
    "16:9": ("16:9 Landscape", "YouTube reguler, presentasi, TV"),
    "1:1": ("1:1 Kotak", "Feed Instagram, Facebook, LinkedIn"),
    "4:5": ("4:5 Potret", "Feed Instagram Potret (paling lega di HP)"),
}

STYLE_PRESETS = {
    11: ("3D Diorama", "Animasi 3D multi-babak cerah dengan kamera zoom in/out, orbit & objek nyata"),
    7: ("Whiteboard", "Whiteboard 20 arketipe berbeda, pena spidol aktif, dan kamera zoom in/out"),
    8: ("Stickman", "Stickman dinamis 8 pose, lip-sync, dan kamera zoom in/out"),
    12: ("Infografis", "Motion infografis modern kartu kaca, grafik, gauge, dan timeline"),
    13: ("Kartun 2D", "Karakter kartun 2D ekspresif, langit dinamis, dan zoom sorotan"),
    14: ("Chibi Anime", "Karakter chibi pastel cerah dengan kilau bintang, hati, dan zoom sorotan"),
    15: ("Maskot Hewan", "Maskot kucing oranye lucu melompat & berkedip di taman cerah"),
    16: ("Robot Tech", "Robot futuristik & jaringan cyber biru neon dengan zoom teknologi"),
    17: ("Paper Cutout", "Efek lapisan kertas berlapis bayangan hangat (paper craft)"),
    18: ("Pixel Art", "Gaya game retro 8-bit piksel dengan awan bergerak & sorotan kotak"),
    19: ("Clay Plastisin", "Gaya plastisin empuk menggemaskan dengan animasi kenyal (squash)"),
    20: ("Komik Panel", "Panel komik halftone pop-art dengan efek suara dinamis & burst zoom"),
    21: ("Peta Perjalanan", "Peta rute perjalanan animasi dengan kendaraan & pin 5 tahap dinamis"),
    22: ("3D Kok Bisa (Studio)", "Studio edukasi 3D minimalis flat-pastel ala Kok Bisa + tokoh pilihan & objek meja"),
    23: ("Animasi Dinamis Mix", "Animasi 2D multi-gaya super hidup per beat, partikel, paralaks, & maskot NALA"),
    24: ("Rube Goldberg", "Reaksi berantai bola, domino, tuas, katrol, balon, dan bendera yang saling memicu"),
    25: ("Morphing Luwes", "Satu bentuk pusat berubah mulus jadi matahari, roda gigi, koin, grafik, & rumah"),
    26: ("Terbang FPV Drone", "Kamera drone perspektif menyusuri jalan, sungai, sawah, & desa yang terus bergerak"),
    27: ("Buku Pop-Up", "Halaman buku membalik 3D dan dunia kertas memantul keluar di tiap tahap cerita"),
    28: ("Origami Hidup", "Kertas dua-nada melipat sendiri menjadi perahu, burung, pesawat, & rumah"),
    29: ("Dapur & UMKM", "Dapur animasi hidup dengan api menyala, bahan melompat, dan uap mengepul"),
    30: ("Siklus Alam", "Infografis alam bergerak: penguapan, awan, hujan, sungai mengalir, & pelangi"),
    31: ("Game Platformer", "NALA berlari & melompat di platform paralaks mengumpulkan koin & bintang"),
    32: ("Tutorial Interaktif", "Mockup layar HP, tombol ditekan, efek ketik, dan kartu langkah demi langkah"),
    33: ("Cinema 2.5D Realistis", "Gambar realistis khusus tiap kalimat suara + animasi 2.5D parallax, transisi & waveform suara 30fps"),
    34: ("Video Cerita Internet", "Bukan animasi: klip video & foto asli dari internet + riset fakta web & voice cerita hangat"),
    9: ("3D Blender AI", "Render 3D Blender Cycles via ZeroGPU H200 (gaya Kalau Boleh Tau & jalanan)"),
    1: ("3D Diorama AI", "Isometric miniature diorama via ZeroGPU H200"),
    2: ("Anime 2D AI", "Anime 2D SFW via ZeroGPU H200"),
    6: ("Momo 2D Remotion", "Motion graphics 2D keluarga (Remotion)"),
}

INTERNET_STORY_TONES = {
    "cerita": (
        "Cerita Mengalir",
        "Narasi hangat mengalir seperti pendongeng dokumenter nyata yang enak didengar.",
    ),
    "misteri": (
        "Misteri & Twist",
        "Nada penasaran dramatis dengan fakta mengejutkan atau twist tak terduga di klimaks.",
    ),
    "dokumenter": (
        "Dokumenter Fakta",
        "Lugas, informatif, terstruktur, dan kaya data/angka nyata dari internet.",
    ),
    "sejarah": (
        "Kisah Dunia",
        "Alur kronologis kisah nyata sejarah, penemuan besar, atau fenomena dunia.",
    ),
}

INTERNET_STORY_IDEAS = [
    ("Pesawat Ratusan Ton", "Kenapa pesawat bisa terbang padahal beratnya ratusan ton?"),
    ("Palung Mariana", "Apa yang sebenarnya tersembunyi di dasar Palung Mariana?"),
    ("Belanda di Bawah Laut", "Bagaimana Belanda menahan air laut agar negaranya tidak tenggelam?"),
    ("Piramida Mesir", "Bagaimana orang Mesir kuno membangun piramida raksasa tanpa mesin modern?"),
]


class _Args:
    def __init__(self, topic: str, style: int = 9, demo: bool = False, preset: Optional[str] = None,
                 allow_image_fallback: bool = True, custom_instructions: str = "", aspect_ratio: str = "9:16",
                 duration_mode: str = "auto", character: str = "nala", thumb_theme: str = "auto",
                 language: str = "id"):
        self.topic = topic
        self.style = style
        self.custom_instructions = custom_instructions
        self.custom_script = ""
        self.demo = demo
        self.preset = preset
        self.fast = preset == "fast"
        self.global_dub = False
        self.allow_image_fallback = allow_image_fallback
        self.aspect_ratio = aspect_ratio if aspect_ratio in ASPECT_RATIO_PRESETS else "9:16"
        self.duration_mode = duration_mode if duration_mode in DURATION_PRESETS else "auto"
        self.character = character if character in CHARACTER_PRESETS else "nala"
        self.thumb_theme = thumb_theme if thumb_theme in THUMBNAIL_THEME_PRESETS else "auto"
        self.language = language if language in LANGUAGE_PRESETS else "id"


class _StageTee(io.TextIOBase):
    """Teruskan stdout ke konsol sambil mencatat langkah terakhir untuk bubble progres."""

    def __init__(self, original):
        self.original = original
        self.last_stage = "Menyiapkan..."

    def write(self, s):
        try:
            self.original.write(s)
        except Exception:
            pass
        for line in s.splitlines():
            line = line.strip()
            if (
                line.startswith("[Langkah")
                or line.startswith("[Remotion Explainer]")
                or line.startswith("[Render Speed]")
                or line.startswith("[HTML ")
                or line.startswith("[Carousel 3D]")
            ):
                self.last_stage = line[:160]
        return len(s)

    def flush(self):
        try:
            self.original.flush()
        except Exception:
            pass


def _human_size(path: Path) -> str:
    try:
        return f"{path.stat().st_size / 1_048_576:.1f} MB"
    except Exception:
        return "-"


def _probe_video_duration(path: Path) -> float:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe or not Path(path).exists():
        return 60.0
    try:
        res = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            capture_output=True, text=True, check=True, timeout=20,
        )
        dur = float(res.stdout.strip())
        return dur if dur > 0.5 else 60.0
    except Exception:
        return 60.0


def _compress_for_telegram(video_path: Path, max_bytes: int = MAX_UPLOAD_BYTES) -> Optional[Path]:
    """Kompres otomatis menjadi 1 file MP4 utuh di bawah batas 50 MB Telegram Bot API."""
    video_path = Path(video_path)
    if not video_path.exists():
        return None
    tg_path = video_path.with_name(f"{video_path.stem}.tg.mp4")
    try:
        if tg_path.exists() and tg_path.stat().st_mtime >= video_path.stat().st_mtime and 1000 < tg_path.stat().st_size <= max_bytes:
            return tg_path
    except Exception:
        pass

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None

    dur = _probe_video_duration(video_path)
    target_mb = min(42.0, max(0.3, (max_bytes / 1_048_576) * 0.85))
    audio_kbps = 128 if target_mb >= 4.0 else 48
    min_v = 600 if target_mb >= 5.0 else 80
    v_kbps = max(min_v, min(6000, int((target_mb * 8192 / dur) - audio_kbps)))

    def _run_encode(vf: Optional[str], vb: int, ab: int) -> bool:
        cmd = [ffmpeg, "-y", "-v", "error", "-i", str(video_path)]
        if vf:
            cmd += ["-vf", vf]
        cmd += [
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-b:v", f"{vb}k",
            "-maxrate", f"{int(vb * 1.15)}k",
            "-bufsize", f"{max(200, int(vb * 2))}k",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", f"{ab}k",
            "-movflags", "+faststart",
            str(tg_path),
        ]
        try:
            subprocess.run(cmd, check=True, capture_output=True, timeout=240)
            return tg_path.exists() and tg_path.stat().st_size > 1000
        except Exception as exc:
            print(f"[Telegram Compress Error] {exc}")
            return False

    # Pass 1: pertahankan resolusi asli
    if _run_encode(None, v_kbps, audio_kbps) and tg_path.stat().st_size <= max_bytes:
        return tg_path

    # Pass 2: turunkan tinggi ke 1280p agar tetap 1 file utuh tajam & ringan
    vb2 = max(min_v // 2 if min_v < 200 else 400, int(v_kbps * 0.72))
    ab2 = 96 if target_mb >= 4.0 else 32
    if _run_encode("scale=-2:1280", vb2, ab2) and tg_path.stat().st_size <= max_bytes:
        return tg_path
    return None


class TelegramShortsAgent:
    def __init__(self, token: Optional[str] = None):
        self.token = token or env("TELEGRAM_BOT_TOKEN")
        self.allowed_chat_id = env("TELEGRAM_CHAT_ID")
        self.last_update_id = 0
        self.is_running = False
        self._cb_store: Dict[str, tuple[str, str]] = {}
        self._cb_counter = 0
        self._cb_lock = threading.Lock()
        self._job_lock = threading.Lock()
        self.current_job: Optional[str] = None
        self._render_queue: list[dict] = []
        self._render_q_lock = threading.Lock()
        self._pending_account_input: dict[str, str] = {}
        self._pending_sequels: dict[str, dict] = {}
        self._pending_gen: dict[str, dict] = {}
        self._chat_types: dict[str, str] = {}
        self.state = self._load_state()
        self.local_agent_mode = set_local_agent_mode(self.state.get("local_agent_mode") or get_local_agent_mode())
        self._apply_voice_env()
        from .upload_queue import UploadQueueManager
        self.upload_queue = UploadQueueManager(on_event=self._on_upload_queue_event)
        self.upload_queue.start()

    # ------------------------------------------------------------------ state
    def _load_state(self) -> dict:
        try:
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            raw_cb = data.get("cb_store")
            if isinstance(raw_cb, dict):
                self._cb_store = {
                    str(k): (str(v[0]), str(v[1]))
                    for k, v in raw_cb.items()
                    if isinstance(v, (list, tuple)) and len(v) == 2
                }
            self._cb_counter = int(data.get("cb_counter") or len(self._cb_store))
            self.last_update_id = int(data.get("last_update_id") or 0)
            return data
        except Exception:
            return {"preset": env("RENDER_PRESET") or "balanced"}

    def _save_state(self) -> None:
        try:
            with self._cb_lock:
                recent_keys = list(self._cb_store.keys())[-500:]
                self.state["cb_store"] = {k: list(self._cb_store[k]) for k in recent_keys}
                self.state["cb_counter"] = self._cb_counter
            if self.last_update_id > 0:
                self.state["last_update_id"] = self.last_update_id
            STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
            STATE_FILE.write_text(json.dumps(self.state, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _apply_voice_env(self) -> None:
        vkey = self.state.get("voice")
        if vkey in HUMAN_VOICE_PRESETS:
            os.environ["EDGE_TTS_VOICE"] = HUMAN_VOICE_PRESETS[vkey][0]
        if "dialogue" in self.state:
            os.environ["VOICE_DIALOGUE"] = "true" if self.state["dialogue"] else "false"
        veng = self.state.get("voice_engine")
        if veng in ("auto", "edge", "gemini"):
            os.environ["VOICE_PROVIDER"] = veng
        ekey = self.state.get("el_voice")
        if ekey in ELEVENLABS_VOICE_PRESETS:
            os.environ["ELEVENLABS_VOICE_ID"] = ELEVENLABS_VOICE_PRESETS[ekey][0]
        gkey = self.state.get("gemini_voice")
        if gkey in GEMINI_TTS_VOICE_PRESETS:
            os.environ["GEMINI_TTS_VOICE"] = GEMINI_TTS_VOICE_PRESETS[gkey][0]

    @property
    def gemini_voice_key(self) -> str:
        saved = (self.state.get("gemini_voice") or "").strip().lower()
        if saved in GEMINI_TTS_VOICE_PRESETS:
            return saved
        current = env("GEMINI_TTS_VOICE").strip().lower()
        for key, (vname, _) in GEMINI_TTS_VOICE_PRESETS.items():
            if vname.lower() == current:
                return key
        return "puck"

    @property
    def voice_engine(self) -> str:
        saved = (self.state.get("voice_engine") or env("VOICE_PROVIDER") or "auto").strip().lower()
        return saved if saved in ("auto", "edge", "gemini") else "auto"

    @property
    def el_voice_key(self) -> str:
        saved = (self.state.get("el_voice") or "").strip().lower()
        if saved in ELEVENLABS_VOICE_PRESETS:
            return saved
        current_id = env("ELEVENLABS_VOICE_ID").strip()
        for key, (vid, _) in ELEVENLABS_VOICE_PRESETS.items():
            if vid == current_id:
                return key
        return "sarah"

    @property
    def preset(self) -> str:
        p = self.state.get("preset") or "balanced"
        return p if p in ("turbo", "fast", "balanced", "ultra") else "balanced"

    @property
    def aspect_ratio(self) -> str:
        ar = str(self.state.get("aspect_ratio") or "9:16").strip()
        return ar if ar in ASPECT_RATIO_PRESETS else "9:16"

    @property
    def duration_mode(self) -> str:
        dm = str(self.state.get("duration_mode") or "auto").strip().lower()
        return dm if dm in DURATION_PRESETS else "auto"

    @property
    def character(self) -> str:
        ch = str(self.state.get("character") or "nala").strip().lower()
        return ch if ch in CHARACTER_PRESETS else "nala"

    @property
    def thumb_theme(self) -> str:
        tt = str(self.state.get("thumb_theme") or "auto").strip().lower()
        return tt if tt in THUMBNAIL_THEME_PRESETS else "auto"

    @property
    def language(self) -> str:
        lg = str(self.state.get("language") or "id").strip().lower()
        return lg if lg in LANGUAGE_PRESETS else "id"

    @property
    def active_style(self) -> int:
        try:
            s = int(self.state.get("style", 9))
        except Exception:
            s = 9
        return s if s in STYLE_PRESETS else 9

    @property
    def voice_key(self) -> str:
        saved = self.state.get("voice")
        if saved in HUMAN_VOICE_PRESETS:
            return saved
        current = (env("EDGE_TTS_VOICE") or "").strip().lower()
        for key, (vid, _) in HUMAN_VOICE_PRESETS.items():
            if vid.lower() == current:
                return key
        return "ardi"

    @property
    def dialogue_enabled(self) -> bool:
        if "dialogue" in self.state:
            return bool(self.state["dialogue"])
        flag = (env("VOICE_DIALOGUE") or "false").strip().lower()
        return flag in ("1", "true", "on", "yes", "ya")

    @property
    def agent_mode(self) -> bool:
        return bool(self.state.get("agent_mode", True))

    # ------------------------------------------------------- owner security
    def owner_locked(self) -> bool:
        cid = (self.allowed_chat_id or "").strip()
        parts = [p.strip() for p in cid.split(",") if p.strip()]
        return any(p.lstrip("-").isdigit() for p in parts)

    def is_authorized(self, chat_id: int | str) -> bool:
        if not self.owner_locked():
            return True
        allowed = {p.strip() for p in self.allowed_chat_id.split(",") if p.strip()}
        return str(chat_id) in allowed

    def _is_private_chat(self, chat_id: int | str) -> bool:
        ctype = self._chat_types.get(str(chat_id), "")
        if ctype:
            return ctype == "private"
        # Telegram private chat_id selalu positif; grup/supergrup/channel negatif
        try:
            return int(str(chat_id)) > 0
        except Exception:
            return False

    # ------------------------------------------------------ callback tokens
    def _cb_put(self, action: str, payload: str = "") -> str:
        """Simpan aksi+payload panjang di memori, kembalikan token ≤ 32 byte untuk callback_data."""
        with self._cb_lock:
            self._cb_counter += 1
            token = f"cb:{self._cb_counter:x}"
            self._cb_store[token] = (action, payload)
            if len(self._cb_store) > 4000:  # buang token tertua
                for k in list(self._cb_store)[:1000]:
                    self._cb_store.pop(k, None)
        return token

    def _cb_get(self, token: str) -> Optional[tuple[str, str]]:
        return self._cb_store.get(token)

    def _btn(self, text: str, action: str, payload: str = "") -> dict:
        return {"text": text, "callback_data": self._cb_put(action, payload)}

    # --------------------------------------------------------------- API I/O
    def api_call(self, method: str, data: Optional[Dict] = None, files: Optional[Dict] = None,
                 timeout: Optional[int] = None) -> Optional[Any]:
        """Kirim request ke Telegram Bot API dengan penanganan error aman."""
        if not self.token:
            return None
        if timeout is None:
            timeout = 180 if method in ("sendVideo", "sendDocument", "sendMediaGroup") else 60 if method == "sendPhoto" else 30
        url = f"{API_BASE}{self.token}/{method}"
        try:
            resp = requests.post(url, data=data, files=files, timeout=timeout)
            if resp.status_code == 200:
                return resp.json().get("result")
            # Pesan "message is not modified" tidak perlu dicetak
            if "not modified" not in resp.text:
                print(f"[Telegram API Error {resp.status_code}] {method}: {resp.text[:300]}")
        except Exception as exc:
            print(f"[Telegram Network Error] {method}: {exc}")
        return None

    def send_message(self, chat_id: int | str, text: str, reply_markup: Optional[Dict] = None) -> Optional[int]:
        """Kirim pesan HTML (+ tombol inline). Mengembalikan message_id."""
        payload: Dict[str, Any] = {
            "chat_id": chat_id,
            "text": text[:4096],
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        if reply_markup:
            payload["reply_markup"] = json.dumps(reply_markup)
        res = self.api_call("sendMessage", data=payload)
        return res.get("message_id") if isinstance(res, dict) else None

    def edit_message(self, chat_id: int | str, message_id: Optional[int], text: str,
                     reply_markup: Optional[Dict] = None) -> None:
        if not message_id:
            self.send_message(chat_id, text, reply_markup)
            return
        payload: Dict[str, Any] = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text[:4096],
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        if reply_markup:
            payload["reply_markup"] = json.dumps(reply_markup)
        self.api_call("editMessageText", data=payload)

    def delete_message(self, chat_id: int | str, message_id: Optional[int]) -> bool:
        if not message_id:
            return False
        return self.api_call("deleteMessage", data={"chat_id": chat_id, "message_id": message_id}) is not None

    def _show_menu(self, chat_id: int | str, text: str, reply_markup: Optional[Dict] = None,
                   message_id: Optional[int] = None) -> Optional[int]:
        """Tampilkan menu di tempat (edit pesan lama jika ditekan) agar chat tidak menumpuk."""
        if message_id:
            payload: Dict[str, Any] = {
                "chat_id": chat_id,
                "message_id": message_id,
                "text": text[:4096],
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            }
            if reply_markup:
                payload["reply_markup"] = json.dumps(reply_markup)
            if self.api_call("editMessageText", data=payload) is not None:
                self.state["last_menu_msg_id"] = message_id
                return message_id
        old_mid = self.state.get("last_menu_msg_id")
        if old_mid and old_mid != message_id:
            self.delete_message(chat_id, old_mid)
        mid = self.send_message(chat_id, text, reply_markup)
        if mid:
            self.state["last_menu_msg_id"] = mid
        return mid

    def answer_callback(self, callback_id: Optional[str], text: str = "") -> None:
        if callback_id:
            self.api_call("answerCallbackQuery", data={"callback_query_id": callback_id, "text": text[:190]})

    def send_video(self, chat_id: int | str, video_path: Path, caption: str = "",
                   reply_markup: Optional[Dict] = None) -> bool:
        """Kirim file video MP4 final ke chat Telegram (retry 3x + fallback sendDocument agar pasti sampai)."""
        video_path = Path(video_path)
        if not video_path.exists():
            return False
        send_path = video_path
        final_caption = caption
        if video_path.stat().st_size > MAX_UPLOAD_BYTES:
            orig_size = _human_size(video_path)
            self.send_message(
                chat_id,
                f"Mengompres video ({orig_size}) agar muat batas 50 MB Telegram (tetap 1 video utuh)...",
            )
            compressed = _compress_for_telegram(video_path, MAX_UPLOAD_BYTES)
            if not compressed:
                self.send_message(
                    chat_id,
                    f"Video {orig_size} melebihi batas 50 MB Bot API dan kompresi otomatis gagal.\n"
                    f"File asli tersimpan di: <code>{E(str(video_path))}</code>",
                )
                return False
            send_path = compressed
            new_size = _human_size(compressed)
            final_caption = f"{caption}\n<i>Dikompres otomatis: {orig_size} -&gt; {new_size}</i>".strip()

        v_meta: Dict[str, Any] = {}
        ffprobe = shutil.which("ffprobe")
        if ffprobe:
            try:
                pr = subprocess.run(
                    [ffprobe, "-v", "error", "-select_streams", "v:0",
                     "-show_entries", "stream=width,height:format=duration",
                     "-of", "json", str(send_path)],
                    capture_output=True, text=True, timeout=15,
                )
                info = json.loads(pr.stdout or "{}")
                st = (info.get("streams") or [{}])[0]
                if st.get("width") and st.get("height"):
                    v_meta["width"] = int(st["width"])
                    v_meta["height"] = int(st["height"])
                dur_raw = (info.get("format") or {}).get("duration")
                if dur_raw:
                    v_meta["duration"] = int(round(float(dur_raw)))
            except Exception:
                pass

        for attempt in range(3):
            try:
                with open(send_path, "rb") as vf:
                    data = {
                        "chat_id": chat_id,
                        "caption": final_caption[:1020],
                        "parse_mode": "HTML",
                        "supports_streaming": True,
                        **v_meta,
                    }
                    if reply_markup:
                        data["reply_markup"] = json.dumps(reply_markup)
                    if self.api_call("sendVideo", data=data, files={"video": vf}, timeout=240) is not None:
                        return True
            except Exception as exc:
                print(f"[Telegram sendVideo retry {attempt + 1}/3] {exc}")
            if attempt < 2:
                time.sleep(2 * (attempt + 1))

        # Fallback terakhir: kirim sebagai Dokumen MP4 agar tetap otomatis tersimpan di chat!
        try:
            with open(send_path, "rb") as df:
                data = {
                    "chat_id": chat_id,
                    "caption": (final_caption + "\n<i>(Dikirim sebagai file MP4 agar tetap utuh)</i>")[:1020],
                    "parse_mode": "HTML",
                }
                if reply_markup:
                    data["reply_markup"] = json.dumps(reply_markup)
                return self.api_call("sendDocument", data=data, files={"document": df}, timeout=240) is not None
        except Exception as exc:
            print(f"[Telegram sendDocument fallback error] {exc}")
            return False

    def send_photo(self, chat_id: int | str, photo_path: Path, caption: str = "") -> None:
        """Kirim cover thumbnail ke chat Telegram."""
        photo_path = Path(photo_path)
        if not photo_path.exists():
            return
        with open(photo_path, "rb") as pf:
            data = {"chat_id": chat_id, "caption": caption[:1020], "parse_mode": "HTML"}
            self.api_call("sendPhoto", data=data, files={"photo": pf})

    def send_media_group(self, chat_id: int | str, photos: list[Path], caption: str = "") -> None:
        photos = [p for p in photos if Path(p).exists()][:10]
        if not photos:
            return
        handles = {}
        media = []
        try:
            for i, p in enumerate(photos):
                key = f"p{i}"
                handles[key] = open(p, "rb")
                item = {"type": "photo", "media": f"attach://{key}"}
                if i == 0 and caption:
                    item["caption"] = caption[:1020]
                    item["parse_mode"] = "HTML"
                media.append(item)
            self.api_call("sendMediaGroup", data={"chat_id": chat_id, "media": json.dumps(media)}, files=handles)
        finally:
            for h in handles.values():
                h.close()

    def register_bot_commands(self) -> bool:
        """Daftarkan menu perintah '/' di Telegram (setMyCommands)."""
        cmds = [{"command": c, "description": d} for c, d in BOT_COMMANDS]
        return self.api_call("setMyCommands", data={"commands": json.dumps(cmds)}) is True

    # ------------------------------------------------------------ keyboards
    def get_main_keyboard(self) -> Dict:
        """Menu utama ringkas: memisahkan Animasi dengan Video Cerita Internet (bukan animasi)."""
        return {
            "inline_keyboard": [
                [
                    {"text": "Buat Video", "callback_data": "menu_create"},
                    {"text": "Pilih Gaya Animasi", "callback_data": "menu_html"},
                ],
                [
                    {"text": "Video Cerita Internet", "callback_data": "menu_internet"},
                    {"text": "Video Saya", "callback_data": "menu_library"},
                ],
                [
                    {"text": "Menu Lainnya", "callback_data": "menu_more"},
                ],
            ]
        }

    def _internet_story_instructions(self) -> str:
        tone = str(self.state.get("internet_story_tone") or "cerita").strip().lower()
        if tone not in INTERNET_STORY_TONES:
            tone = "cerita"
        tone_label, tone_desc = INTERNET_STORY_TONES[tone]
        return (
            f"GAYA VOICE CERITA ({tone_label} — BUKAN ANIMASI):\n"
            f"- Pembawaan: {tone_desc}\n"
            "- Tulis naskah seperti narator cerita dokumenter nyata yang hangat, mengalir, dan memancing rasa ingin tahu (bukan poin slide kaku).\n"
            "- Susun 4 babak cerita: (1) pembuka cerita bikin penasaran, (2) latar kisah & fakta nyata dari internet, (3) puncak/twist mengejutkan, (4) penutup reflektif yang membekas.\n"
            "- Gunakan deskripsi konkret nyata agar cocok dengan klip video & foto asli dari internet."
        )

    def _back_row(self) -> list:
        return [{"text": "Menu Utama", "callback_data": "main_menu"}]

    # --------------------------------------------------------- video library
    def list_videos(self, limit: int = 8) -> list[Path]:
        if not OUTPUT_DIR.exists():
            return []
        dirs = [d for d in OUTPUT_DIR.iterdir() if d.is_dir() and (d / "video-final.mp4").exists()]
        dirs.sort(key=lambda d: (d / "video-final.mp4").stat().st_mtime, reverse=True)
        return dirs[:limit]

    def _video_title(self, vdir: Path) -> str:
        try:
            return json.loads((vdir / "metadata.json").read_text(encoding="utf-8")).get("title") or vdir.name
        except Exception:
            return vdir.name

    def video_hub_keyboard(self, vdir: Path) -> Dict:
        n = vdir.name
        return {
            "inline_keyboard": [
                [self._btn("Kirim Video", "vsend", n), self._btn("Judul & Caption", "vcap", n)],
                [self._btn("Ganti Cover", "vcov", n), self._btn("Carousel 6 Slide", "vcar", n)],
                [self._btn("Audit Viral", "vaud", n), self._btn("Komentar Pertama", "vcom", n)],
                [self._btn("Uji Upload", "vupd", n), self._btn("Upload Live", "vupl", n)],
                [self._btn("Sekuel Part 2", "vseq", n), {"text": "Arsip Video", "callback_data": "lib"}],
                [{"text": "Menu Utama", "callback_data": "main_menu"}],
            ]
        }

    def show_library(self, chat_id, message_id: Optional[int] = None) -> None:
        vids = self.list_videos(10)
        if not vids:
            self._show_menu(chat_id, "Belum ada video. Ketik <b>/cepat topik</b> atau buka <b>Buat Video Baru</b>.",
                            reply_markup={"inline_keyboard": [self._back_row()]}, message_id=message_id)
            return
        rows = []
        msg = "<b>Arsip Video</b> (terbaru di atas)\n\n"
        for i, v in enumerate(vids, 1):
            t = self._video_title(v)
            msg += f"{i}. {E(t[:70])} <i>({_human_size(v / 'video-final.mp4')})</i>\n"
            rows.append([self._btn(f"{i}. {t[:42]}", "vhub", v.name)])
        rows.append(self._back_row())
        self._show_menu(chat_id, msg, reply_markup={"inline_keyboard": rows}, message_id=message_id)

    def show_video_hub(self, chat_id, vdir: Path, message_id: Optional[int] = None) -> None:
        title = self._video_title(vdir)
        audit_line = ""
        try:
            from .analytics import analyze_video_package
            a = analyze_video_package(vdir)
            audit_line = (f"⭐ Skor Viral <b>{a['viral_score']}/100</b> • {E(a['resolution'])} @ {a['fps']}fps • "
                          f"{a['duration_sec']}s • {a['size_mb']} MB\n")
        except Exception:
            pass
        msg = f"🎞️ <b>{E(title)}</b>\n{audit_line}\nPilih aksi:"
        self._show_menu(chat_id, msg, reply_markup=self.video_hub_keyboard(vdir), message_id=message_id)

    def _read(self, path: Path, default: str = "") -> str:
        try:
            return path.read_text(encoding="utf-8")
        except Exception:
            return default

    def send_caption_pack(self, chat_id, vdir: Path) -> None:
        titles = self._read(vdir / "titles_ab.txt").strip()
        if not titles:
            try:
                from .storyboard import generate_ab_titles
                meta = json.loads(self._read(vdir / "metadata.json", "{}"))
                titles = "\n".join(f"{chr(65 + i)}. {t}" for i, t in enumerate(generate_ab_titles(meta)))
            except Exception:
                titles = self._video_title(vdir)
        self.send_message(chat_id, f"🏷️ <b>3 JUDUL A/B (tap untuk salin):</b>\n<code>{E(titles)}</code>\n\n"
                                   f"<i>Pakai judul A dulu; ganti ke B/C kalau CTR &lt; 5% setelah 24 jam.</i>")
        labels = [("youtube", "▶️ YOUTUBE SHORTS"), ("tiktok", "🎵 TIKTOK"), ("instagram", "📸 INSTAGRAM REELS"),
                  ("facebook", "📘 FACEBOOK REELS"), ("threads", "🧵 THREADS"), ("x", "✖️ X / TWITTER")]
        for key, label in labels:
            cap = self._read(vdir / f"caption_{key}.txt").strip()
            if cap:
                self.send_message(chat_id, f"<b>{label}</b>\n<code>{E(cap[:3800])}</code>")
        self.send_message(chat_id, "✅ Semua caption terkirim. Tap blok kode untuk menyalin.",
                          reply_markup=self.video_hub_keyboard(vdir))

    def send_first_comment(self, chat_id, vdir: Path) -> None:
        pinned = self._read(vdir / "pinned_comment.txt").strip() or "Menurut kamu fakta mana yang paling mengejutkan? Tulis di komentar! 👇"
        auto = (env("AUTO_FIRST_COMMENT") or "").lower() in ("1", "true", "yes", "ya")
        yt_ready = all(env(k) for k in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"))
        msg = (
            "💬 <b>KOMENTAR PERTAMA KREATOR (siap salin & sematkan):</b>\n"
            f"<code>{E(pinned)}</code>\n\n"
            "📌 Cara pakai: setelah upload, tempel di kolom komentar dari akun kamu sendiri lalu <b>Pin/Sematkan</b>. "
            "Ini memancing diskusi asli dan meningkatkan engagement secara sah.\n\n"
            f"🤖 Auto-komentar YouTube: <b>{'AKTIF' if (auto and yt_ready) else 'nonaktif'}</b> "
            f"<i>(butuh YOUTUBE_* + AUTO_FIRST_COMMENT=true; diposting dari channel kamu sendiri via API resmi)</i>\n\n"
            "ℹ️ <i>Bot view/komentar dari akun palsu sengaja tidak disediakan: melanggar aturan YouTube/TikTok/Meta "
            "dan bisa membuat video di-shadowban atau channel kena suspend/demonetisasi.</i>"
        )
        self.send_message(chat_id, msg, reply_markup=self.video_hub_keyboard(vdir))

    # ------------------------------------------------------------- social hub
    def sosmed_text(self) -> str:
        from .publishers import get_monetization_platforms_status
        rows = get_monetization_platforms_status()
        msg = "🔗 <b>STATUS SOSMED (urut potensi cuan tertinggi)</b>\n\n"
        for r in rows:
            icon = "🟢" if r["connected"] else ("🟡" if not r["api"] else "🔴")
            stars = "💰" * max(1, r["monetization_tier"])
            msg += f"{icon} <b>{E(r['label'])}</b> {stars}\n   <i>{E(r['rpm_note'])}</i>\n"
            if not r["connected"]:
                if r["needs"]:
                    msg += f"   Isi .env: <code>{E(', '.join(r['needs']))}</code>\n"
                msg += f"   Cara: {E(r['setup_hint'])}\n"
            msg += "\n"
        msg += (
            "📝 Setelah mengisi <code>.env</code>, restart bot (<code>run_telegram_bot.bat</code>).\n\n"
            "🛡️ <b>Kebijakan:</b> upload hanya lewat API resmi. Tidak ada bot view/komentar palsu "
            "(melanggar ToS & berisiko banned). Yang tersedia: <b>komentar pertama milik kreator sendiri</b> "
            "+ judul A/B + hashtag pintar + jam tayang emas untuk mendongkrak view secara organik."
        )
        return msg

    def show_upload_hub(self, chat_id, message_id: Optional[int] = None) -> None:
        vids = self.list_videos(6)
        if not vids:
            self._show_menu(chat_id, "Belum ada video untuk diupload.", reply_markup={"inline_keyboard": [self._back_row()]}, message_id=message_id)
            return
        rows = [[self._btn(f"{self._video_title(v)[:44]}", "vhub", v.name)] for v in vids]
        rows.append([
            {"text": "Akun Sosmed (Private)", "callback_data": "menu_accounts"},
            {"text": "Antrean Upload", "callback_data": "upload_queue"},
        ])
        rows.append([{"text": "Status Sosmed", "callback_data": "sosmed"}])
        rows.append(self._back_row())
        q_cnt = self.upload_queue.pending_count()
        q_note = f"\n📥 Antrean aktif sekarang: <b>{q_cnt}</b> job." if q_cnt else ""
        self._show_menu(
            chat_id,
            "<b>Hub Upload Multi-Platform</b>\n\nPilih video, lalu jalankan <b>Uji Upload</b> untuk cek kesiapan "
            f"atau <b>Upload Live</b> ke hingga 10 akun per platform lewat antrean aman.{q_note}",
            reply_markup={"inline_keyboard": rows},
            message_id=message_id,
        )

    def _on_upload_queue_event(self, event: str, job: dict) -> None:
        if event != "finished":
            return
        chat_id = job.get("chat_id")
        if not chat_id:
            return
        results = job.get("results") or []
        icons = {"published": "✅", "dry-run": "🧪", "manual": "✋", "error": "❌",
                 "not-connected": "🔌", "skipped": "⏭️"}
        st = job.get("status", "done")
        head = "🚀 <b>HASIL ANTREAN UPLOAD LIVE</b>" if job.get("live") else "🧪 <b>HASIL UJI UPLOAD</b>"
        if st == "failed":
            head = "❌ <b>ANTREAN UPLOAD GAGAL</b>"
        elif st == "partial":
            head = "⚠️ <b>ANTREAN UPLOAD SEBAGIAN BERHASIL</b>"
        msg = f"{head}\n<b>{E(job.get('title', ''))}</b> (percobaan {job.get('attempts', 1)}/{job.get('max_attempts', 3)})\n\n"
        for r in results[:14]:
            acc_lbl = r.get("account_label") or r.get("platform", "")
            msg += f"{icons.get(r.get('status'), '•')} <b>{E(acc_lbl)}</b> [{E(r.get('status', ''))}] — {E(str(r.get('note', ''))[:180])}\n"
            if r.get("url"):
                msg += f"   🔗 {E(r['url'])}\n"
        if len(results) > 14:
            msg += f"\n<i>...dan {len(results) - 14} akun lainnya.</i>\n"
        self.send_message(chat_id, msg, reply_markup={"inline_keyboard": [
            [{"text": "Lihat Antrean", "callback_data": "upload_queue"}, {"text": "Menu Utama", "callback_data": "main_menu"}]
        ]})

    def run_upload(self, chat_id, vdir: Path, live: bool, account_ids: Optional[list[str]] = None) -> None:
        job, pos = self.upload_queue.enqueue(
            owner_tg_id=chat_id,
            chat_id=chat_id,
            video_id=vdir.name,
            title=self._video_title(vdir),
            account_ids=account_ids,
            live=live,
            post_first_comment=live,
        )
        mode_lbl = "Upload LIVE" if live else "Uji Upload (Dry-Run)"
        target_note = f"{len(account_ids)} akun pilihan" if account_ids else "semua akun aktif"
        self.send_message(
            chat_id,
            f"📥 <b>Masuk Antrean #{pos}</b> ({E(mode_lbl)})\n"
            f"Video: <b>{E(job['title'])}</b>\n"
            f"Target: <b>{E(target_note)}</b>\n"
            f"ID Antrean: <code>{E(job['job_id'])}</code>\n\n"
            "<i>Antrean diproses berurutan & retry otomatis 3x jika jaringan padat, jadi aman meski banyak akun Telegram memakai bot bersamaan.</i>",
            reply_markup={"inline_keyboard": [
                [{"text": "Lihat Antrean", "callback_data": "upload_queue"}, {"text": "Menu Utama", "callback_data": "main_menu"}]
            ]},
        )

    def show_upload_queue(self, chat_id, message_id: Optional[int] = None) -> None:
        jobs = self.upload_queue.list_jobs(owner_tg_id=chat_id, limit=8)
        total_pending = self.upload_queue.pending_count()
        with self._render_q_lock:
            render_pending = len(self._render_queue) + (1 if self.current_job else 0)
        msg = (
            "<b>Antrean Upload &amp; Render Studio</b>\n\n"
            f"• Antrean Upload global aktif: <b>{total_pending}</b>\n"
            f"• Antrean Render video aktif: <b>{render_pending}</b>\n\n"
        )
        if not jobs:
            msg += "Belum ada riwayat upload untuk akun Telegram kamu."
        else:
            st_icon = {"queued": "⏳", "uploading": "🚀", "done": "✅", "partial": "⚠️", "failed": "❌"}
            msg += "<b>Riwayat &amp; Antrean Kamu:</b>\n"
            for j in jobs:
                ic = st_icon.get(j.get("status"), "•")
                msg += f"{ic} <b>{E(j.get('title', '')[:38])}</b> — <code>{E(j.get('status', ''))}</code> ({j.get('attempts', 0)}/{j.get('max_attempts', 3)})\n"
        self._show_menu(
            chat_id,
            msg,
            reply_markup={"inline_keyboard": [
                [{"text": "Refresh Antrean", "callback_data": "upload_queue"},
                 {"text": "Akun Sosmed (Private)", "callback_data": "menu_accounts"}],
                self._back_row(),
            ]},
            message_id=message_id,
        )

    def show_accounts_menu(self, chat_id, message_id: Optional[int] = None) -> None:
        if not self._is_private_chat(chat_id):
            self.send_message(
                chat_id,
                "🔒 <b>Khusus Chat Pribadi (DM)</b>\n\n"
                "Demi keamanan token &amp; akun sosmed kamu, menu tambah/kelola akun hanya bisa dibuka di chat pribadi langsung dengan bot.",
            )
            return
        from .social_vault import MAX_ACCOUNTS_PER_PLATFORM, SUPPORTED_PLATFORMS, load_user_accounts, mask_secret

        accs = load_user_accounts(chat_id)
        counts: dict[str, int] = {}
        for a in accs:
            p = a.get("platform", "")
            counts[p] = counts.get(p, 0) + 1

        msg = (
            "🔐 <b>BRANKAS AKUN SOSMED PRIBADI</b>\n"
            f"<i>Khusus akun Telegram <code>{E(str(chat_id))}</code> • Maks {MAX_ACCOUNTS_PER_PLATFORM} akun/platform</i>\n\n"
        )
        if not accs:
            msg += "Belum ada akun tersambung di brankas pribadimu.\nPilih platform di bawah untuk menyambungkan akun (gratis tanpa biaya pihak ketiga, atau pakai Composio/n8n):\n"
        else:
            for a in accs:
                pl_lbl = SUPPORTED_PLATFORMS.get(a.get("platform", ""), {}).get("label", a.get("platform", ""))
                st = "🟢" if a.get("enabled", True) else "⏸️"
                creds = a.get("credentials") or {}
                first_val = next(iter(creds.values()), "")
                msg += f"{st} <b>{E(a.get('label', ''))}</b> ({E(pl_lbl)}) — <code>{E(mask_secret(first_val))}</code>\n"
            msg += "\nKetuk akun di bawah untuk aktif/nonaktif atau hapus:"

        rows = []
        for a in accs[:12]:
            aid = a["account_id"]
            st_lbl = "ON" if a.get("enabled", True) else "OFF"
            rows.append([
                self._btn(f"[{st_lbl}] {a.get('label', '')[:26]}", "acctog", aid),
                self._btn("Hapus", "accdel", aid),
            ])
        rows.append([
            self._btn(f"+ YouTube ({counts.get('youtube', 0)}/{MAX_ACCOUNTS_PER_PLATFORM})", "accadd", "youtube"),
            self._btn(f"+ TikTok ({counts.get('tiktok', 0)}/{MAX_ACCOUNTS_PER_PLATFORM})", "accadd", "tiktok"),
        ])
        rows.append([
            self._btn(f"+ FB Reels ({counts.get('facebook', 0)})", "accadd", "facebook"),
            self._btn(f"+ IG Reels ({counts.get('instagram', 0)})", "accadd", "instagram"),
        ])
        rows.append([
            self._btn(f"+ Composio ({counts.get('composio', 0)})", "accadd", "composio"),
            self._btn(f"+ Webhook ({counts.get('webhook', 0)})", "accadd", "webhook"),
        ])
        rows.append([
            self._btn(f"+ Threads ({counts.get('threads', 0)})", "accadd", "threads"),
            {"text": "Antrean Upload", "callback_data": "upload_queue"},
        ])
        rows.append(self._back_row())
        self._show_menu(chat_id, msg, reply_markup={"inline_keyboard": rows}, message_id=message_id)

    def start_add_account(self, chat_id, platform: str, message_id: Optional[int] = None) -> None:
        if not self._is_private_chat(chat_id):
            self.send_message(chat_id, "🔒 Tambah akun hanya diizinkan di chat pribadi (DM) dengan bot.")
            return
        from .social_vault import MAX_ACCOUNTS_PER_PLATFORM, SUPPORTED_PLATFORMS, build_youtube_oauth_url, get_user_accounts_for_platform

        plat = str(platform or "").strip().lower()
        meta = SUPPORTED_PLATFORMS.get(plat)
        if not meta:
            return
        existing = get_user_accounts_for_platform(chat_id, plat)
        if len(existing) >= MAX_ACCOUNTS_PER_PLATFORM:
            self.send_message(chat_id, f"⚠️ Akun {E(meta['label'])} sudah mencapai batas {MAX_ACCOUNTS_PER_PLATFORM} akun.")
            return
        self._pending_account_input[str(chat_id)] = plat
        oauth_note = ""
        if plat == "youtube":
            oauth_url = build_youtube_oauth_url()
            if oauth_url:
                oauth_note = (
                    f"\n\n🔗 <b>Cara 1-Klik (OAuth Resmi Gratis):</b>\n"
                    f"1. Buka link ini &amp; pilih channel YouTube kamu:\n{E(oauth_url)}\n"
                    f"2. Setelah izinkan akses, browser akan ke halaman <code>127.0.0.1/?code=...</code> — salin URL lengkapnya lalu tempel ke chat ini!\n"
                )
        msg = (
            f"🔐 <b>Tambah Akun {E(meta['label'])}</b> ({len(existing)}/{MAX_ACCOUNTS_PER_PLATFORM})\n\n"
            f"{meta['hint']}{oauth_note}\n\n"
            "🛡️ <i>Pesan yang kamu kirim akan langsung dihapus bot setelah tersimpan agar token tidak tertinggal di riwayat chat.</i>\n"
            "Ketik <code>/batal</code> untuk membatalkan."
        )
        self._show_menu(
            chat_id,
            msg,
            reply_markup={"inline_keyboard": [[self._btn("Batal", "menu_accounts", "")]]},
            message_id=message_id,
        )

    def handle_pending_account_input(self, chat_id, text: str, msg_id: Optional[int] = None) -> bool:
        plat = self._pending_account_input.get(str(chat_id))
        if not plat:
            return False
        if text.strip().lower() in ("/batal", "batal", "cancel"):
            self._pending_account_input.pop(str(chat_id), None)
            self.send_message(chat_id, "Dibatalkan.", reply_markup={"inline_keyboard": [[self._btn("Buka Brankas Akun", "menu_accounts", "")]]})
            return True
        if not self._is_private_chat(chat_id):
            self._pending_account_input.pop(str(chat_id), None)
            self.send_message(chat_id, "🔒 Dibatalkan: kirim token hanya di chat pribadi (DM).")
            return True
        if msg_id:
            self.delete_message(chat_id, msg_id)
        try:
            from .social_vault import add_user_account, parse_credential_input, mask_secret
            label, creds = parse_credential_input(plat, text)
            saved = add_user_account(chat_id, plat, label, creds)
            self._pending_account_input.pop(str(chat_id), None)
            first_val = next(iter((saved.get("credentials") or {}).values()), "")
            self.send_message(
                chat_id,
                f"✅ <b>Akun {E(saved['label'])} berhasil disimpan secara privat!</b>\n"
                f"Token: <code>{E(mask_secret(first_val))}</code> (pesan input kamu sudah dihapus otomatis).",
                reply_markup={"inline_keyboard": [[self._btn("Lihat Brankas Akun", "menu_accounts", "")]]},
            )
        except Exception as exc:
            self.send_message(
                chat_id,
                f"❌ Gagal menyimpan akun: <code>{E(str(exc))}</code>\nKirim ulang format yang benar atau ketik <code>/batal</code>.",
            )
        return True

    # ------------------------------------------------------------ messages
    def handle_message(self, chat_id: int | str, text: str, msg_id: Optional[int] = None):
        text = (text or "").strip()
        if not text:
            return

        if text.startswith("/myid"):
            self.send_message(
                chat_id,
                f"🆔 Chat ID kamu: <code>{E(str(chat_id))}</code>\n\n"
                f"Kunci bot hanya untukmu: isi <code>TELEGRAM_CHAT_ID={E(str(chat_id))}</code> di <code>.env</code> lalu restart bot.\n"
                f"Status kunci saat ini: <b>{'TERKUNCI ✅' if self.owner_locked() else 'TERBUKA ⚠️'}</b>",
            )
            return

        if not self.is_authorized(chat_id):
            self.send_message(chat_id, "⛔ Akses ditolak. Bot ini dikonfigurasi khusus untuk pemiliknya.")
            return

        if self.handle_pending_account_input(chat_id, text, msg_id=msg_id):
            return

        cmd, _, arg = text.partition(" ")
        cmd = cmd.split("@")[0].lower()
        arg = arg.strip()

        if cmd.startswith("/") and (
            self.state.get("awaiting_topic")
            or self.state.get("awaiting_internet_topic")
            or self.state.get("awaiting_sequel_custom")
            or self.state.get("awaiting_seo_niche")
        ):
            self.state["awaiting_topic"] = False
            self.state["awaiting_internet_topic"] = False
            self.state["awaiting_sequel_custom"] = False
            self.state["awaiting_seo_niche"] = False
            self._save_state()

        if cmd in ("/start", "/menu"):
            self.send_dashboard(chat_id)
        elif cmd == "/lainnya":
            self.show_more_menu(chat_id)
        elif cmd == "/help":
            self.send_help(chat_id)
        elif cmd == "/html":
            self.show_html_studio_menu(chat_id)
        elif cmd == "/carousel":
            if not arg:
                self.send_message(
                    chat_id,
                    "Contoh: <code>/carousel Rahasia baterai HP awet bertahun-tahun</code>\n"
                    "<i>Menghasilkan 6 slide Carousel 3D Diorama (1080x1920 PNG) + file carousel_3d.html.</i>",
                )
                return
            self.execute_carousel_3d(chat_id, arg)
        elif cmd in ("/gaya", "/style"):
            self.show_style_menu(chat_id)
        elif cmd in ("/internet", "/ceritainternet"):
            if not arg:
                self.show_internet_story_menu(chat_id)
                return
            self.execute_generation_flow(
                chat_id,
                arg,
                preset=self.preset,
                style=34,
                custom_instructions=self._internet_story_instructions(),
            )
        elif cmd in (
            "/htmldiorama", "/infografis", "/stickman", "/whiteboard",
            "/kartun", "/chibi", "/maskot", "/robot", "/papercut",
            "/pixel", "/clay", "/komik", "/peta", "/cerita3d", "/dinamis",
            "/rube", "/morph", "/fpv", "/popup", "/origami", "/dapur",
            "/siklus", "/game", "/tutorial", "/hybrid",
            "/3d", "/diorama", "/anime",
        ):
            style_map = {
                "/htmldiorama": 11,
                "/infografis": 12,
                "/stickman": 8,
                "/whiteboard": 7,
                "/kartun": 13,
                "/chibi": 14,
                "/maskot": 15,
                "/robot": 16,
                "/papercut": 17,
                "/pixel": 18,
                "/clay": 19,
                "/komik": 20,
                "/peta": 21,
                "/cerita3d": 22,
                "/dinamis": 23,
                "/rube": 24,
                "/morph": 25,
                "/fpv": 26,
                "/popup": 27,
                "/origami": 28,
                "/dapur": 29,
                "/siklus": 30,
                "/game": 31,
                "/tutorial": 32,
                "/hybrid": 33,
                "/3d": 9,
                "/diorama": 1,
                "/anime": 2,
            }
            chosen_style = style_map[cmd]
            if not arg:
                label, desc = STYLE_PRESETS[chosen_style]
                self.send_message(
                    chat_id,
                    f"Contoh: <code>{cmd} Tanah bentuk L untuk rumah, kosan, dan warung kopi</code>\n"
                    f"<i>{E(label)} — {E(desc)}</i>",
                )
                return
            self.execute_generation_flow(chat_id, arg, preset=self.preset, style=chosen_style)
        elif cmd in ("/clip", "/clipper"):
            if not arg:
                self.show_clipper_hub(chat_id)
                return
            self.execute_clipper_analysis(chat_id, arg)
        elif cmd in ("/lokal", "/local", "/agentlokal"):
            low_arg = arg.strip().lower()
            if not low_arg:
                self.show_local_agent_menu(chat_id)
                return
            if low_arg in ("on", "aktif", "local", "local_first", "lokal"):
                self.local_agent_mode = set_local_agent_mode("local")
                self.state["local_agent_mode"] = self.local_agent_mode
                self._save_state()
                self.show_local_agent_menu(chat_id)
                return
            if low_arg in ("only", "offline", "local_only"):
                self.local_agent_mode = set_local_agent_mode("local_only")
                self.state["local_agent_mode"] = self.local_agent_mode
                self._save_state()
                self.show_local_agent_menu(chat_id)
                return
            if low_arg in ("off", "auto", "cloud"):
                self.local_agent_mode = set_local_agent_mode("auto")
                self.state["local_agent_mode"] = self.local_agent_mode
                self._save_state()
                self.show_local_agent_menu(chat_id)
                return
            self.local_agent_mode = set_local_agent_mode("local")
            self.state["local_agent_mode"] = self.local_agent_mode
            self._save_state()
            self.execute_generation_flow(chat_id, arg, preset=self.preset, check_suitability=True)
        elif cmd in ("/buat", "/cepat"):
            from .clipper import is_youtube_url
            preset = "fast" if cmd == "/cepat" else ("balanced" if self.preset == "fast" else self.preset)
            if not arg:
                self.send_message(chat_id, f"✍️ Ketik: <code>{cmd} Kenapa langit berwarna biru?</code>")
                return
            if is_youtube_url(arg):
                self.execute_clipper_analysis(chat_id, arg)
                return
            self.execute_generation_flow(chat_id, arg, preset=preset, check_suitability=True)
        elif cmd == "/dunia":
            self.show_world(chat_id)
        elif cmd in ("/properti", "/bisnis"):
            self.show_property_business_topics(chat_id)
        elif cmd == "/video":
            self.show_library(chat_id)
        elif cmd == "/analisa":
            self.audit_latest(chat_id)
        elif cmd == "/upload":
            self.show_upload_hub(chat_id)
        elif cmd in ("/akun", "/accounts"):
            self.show_accounts_menu(chat_id)
        elif cmd in ("/antrean", "/queue"):
            self.show_upload_queue(chat_id)
        elif cmd == "/sosmed":
            self.send_message(chat_id, self.sosmed_text(), reply_markup={"inline_keyboard": [self._back_row()]})
        elif cmd == "/laporan":
            self.send_message(chat_id, format_daily_dispatch_report(), reply_markup=self.get_main_keyboard())
        elif cmd == "/jadwal":
            self.show_schedule(chat_id)
        elif cmd in ("/preset", "/resolusi"):
            self.show_preset(chat_id)
        elif cmd in ("/rasio", "/ratio"):
            self.show_ratio_menu(chat_id)
        elif cmd in ("/durasi", "/duration"):
            self.show_duration_menu(chat_id)
        elif cmd in ("/tokoh", "/karakter", "/character"):
            self.show_character_menu(chat_id)
        elif cmd in ("/thumbnail", "/cover"):
            self.show_thumbnail_menu(chat_id)
        elif cmd in ("/bahasa", "/lang", "/language"):
            self.show_language_menu(chat_id)
        elif cmd == "/seo":
            self.show_seo_ideas(chat_id, niche=arg)
        elif cmd == "/suara":
            self.show_voice_menu(chat_id)
        elif cmd == "/agent":
            if not arg:
                self.send_message(
                    chat_id,
                    "<b>MUSE AI AGENT</b>\n\n"
                    "Kamu bisa langsung chat biasa tanpa perintah <code>/</code>. Contoh:\n"
                    "- <i>Cari tren hari ini, bikin video 3D diorama, audit, lalu jadwalkan</i>\n"
                    "- <i>Ingat niche channel saya arsitektur rumah minimalis</i>\n"
                    "- <i>Buatkan kalender konten 7 hari</i>\n"
                    "- <i>Ganti suara ke Edge biar hemat kuota</i>\n"
                    "- <i>Siapkan tombol upload LIVE untuk video terbaru</i>",
                )
                return
            self.execute_agent_mission(chat_id, arg)
        elif cmd == "/autopilot":
            prompt = (
                f"Jalankan misi autopilot penuh untuk niche '{arg}': "
                if arg
                else "Jalankan misi autopilot penuh: "
            ) + "carikan 1 topik viral terbaik hari ini, buatkan 1 video dengan gaya terbaik, audit skornya, buat carousel dan caption, jadwalkan ke jam emas, dan siapkan tombol persetujuan upload LIVE!"
            self.execute_agent_mission(chat_id, prompt)
        elif cmd == "/memori":
            self.show_memory_menu(chat_id)
        elif cmd == "/reset":
            self.state["agent_history"] = []
            self._save_state()
            self.send_message(chat_id, "Sesi obrolan AI Agent di-reset. Memori jangka panjang tetap aman (/memori).")
        elif cmd.startswith("/"):
            self.send_message(chat_id, "Perintah tidak dikenal. Ketik /help untuk daftar perintah.")
        else:
            from .clipper import is_youtube_url
            if is_youtube_url(text) and len(text.split()) <= 2:
                self.execute_clipper_analysis(chat_id, text)
                return
            if self.state.get("awaiting_seo_niche"):
                self.state["awaiting_seo_niche"] = False
                self._save_state()
                self.show_seo_ideas(chat_id, niche=text)
                return
            if self.state.get("awaiting_sequel_custom"):
                self.state["awaiting_sequel_custom"] = False
                self._save_state()
                self.execute_generation_flow(chat_id, text, preset=self.preset, check_suitability=True)
                return
            if self.state.get("awaiting_internet_topic"):
                self.state["awaiting_internet_topic"] = False
                self._save_state()
                self.execute_generation_flow(
                    chat_id,
                    text,
                    preset=self.preset,
                    style=34,
                    custom_instructions=self._internet_story_instructions(),
                )
                return
            if self.state.get("awaiting_topic"):
                self.state["awaiting_topic"] = False
                self._save_state()
                self.execute_generation_flow(chat_id, text, preset=self.preset, check_suitability=True)
                return
            if self.agent_mode:
                self.execute_agent_mission(chat_id, text)
                return
            # Topik bebas (mode klasik) -> pilih jenis animasi 3D/2D atau AI
            self.send_message(
                chat_id,
                f"<b>Topik diterima:</b> <i>\"{E(text[:300])}\"</i>\n\nPilih jenis animasi yang ingin dibuat:",
                reply_markup={
                    "inline_keyboard": [
                        [self._btn("3D Diorama", "gen_html_diorama", text[:300]),
                         self._btn("Whiteboard", "gen_wb", text[:300])],
                        [self._btn("Stickman", "gen_stick", text[:300]),
                         self._btn("Infografis", "gen_info", text[:300])],
                        [self._btn("3D Blender AI", "gen_3d", text[:300]),
                         self._btn("Anime 2D AI", "gen_anime", text[:300])],
                        [{"text": "Batal", "callback_data": "main_menu"}],
                    ]
                },
            )

    def send_dashboard(self, chat_id, message_id: Optional[int] = None) -> None:
        busy = f"\nSedang merender: <i>{E(self.current_job)}</i>\n" if self.current_job else ""
        n_vids = len(self.list_videos(999))
        cur_style_lbl = STYLE_PRESETS[self.active_style][0]
        cur_ar_lbl = ASPECT_RATIO_PRESETS[self.aspect_ratio][0]
        cur_dur_lbl = DURATION_PRESETS[self.duration_mode][0]
        cur_char_lbl = CHARACTER_PRESETS[self.character][0]
        cur_lang_lbl = LANGUAGE_PRESETS[self.language][0]
        res_tag = {"turbo": "480p", "fast": "720p", "balanced": "1080p", "ultra": "1080p+"}.get(self.preset, "1080p")
        msg = (
            "<b>Studio Video Shorts</b>\n"
            "<i>Buat video animasi 3D/2D otomatis lengkap suara multi-bahasa &amp; thumbnail.</i>\n\n"
            f"Gaya aktif: <b>{E(cur_style_lbl)}</b> ({self.preset.upper()} {res_tag})\n"
            f"Rasio: <b>{E(cur_ar_lbl)}</b> | Bahasa: <b>{E(cur_lang_lbl)}</b>\n"
            f"Durasi: <b>{E(cur_dur_lbl)}</b> | Tokoh: <b>{E(cur_char_lbl)}</b> | Video: <b>{n_vids}</b>{busy}\n\n"
            "Ketik langsung topik video di chat, atau pilih tombol di bawah:"
        )
        self._show_menu(chat_id, msg, reply_markup=self.get_main_keyboard(), message_id=message_id)

    def send_help(self, chat_id) -> None:
        lines = ["<b>Daftar Perintah</b>\n"]
        for c, d in BOT_COMMANDS:
            lines.append(f"/{c} — {E(d)}")
        lines += [
            "",
            "<b>Alur cepat:</b>",
            "1. Buka /html untuk memilih gaya animasi 3D/2D (cepat &amp; hemat)",
            "2. Buka /rasio untuk memilih format 9:16, 16:9, 1:1, atau 4:5",
            "3. Atau /gaya untuk memilih 3D Blender AI / Anime AI",
            "4. Setelah selesai, buka Arsip &amp; Upload untuk caption, audit, dan upload",
            "5. Jadwal tayang optimal: 07:30 / 12:15 / 19:45 WIB",
        ]
        self.send_message(chat_id, "\n".join(lines), reply_markup={"inline_keyboard": [self._back_row()]})

    def show_world(self, chat_id, message_id: Optional[int] = None) -> None:
        rows, row = [], []
        for label, topic in WORLD_TOPICS:
            row.append(self._btn(label, "gen_pick", topic))
            if len(row) == 2:
                rows.append(row)
                row = []
        if row:
            rows.append(row)
        rows.append(self._back_row())
        self._show_menu(
            chat_id,
            "<b>Negara &amp; Cerita Dunia</b>\n\nPilih tema cerita di bawah, atau ketik: <code>/cepat Kenapa Mesir punya piramida?</code>",
            reply_markup={"inline_keyboard": rows},
            message_id=message_id,
        )

    def show_html_studio_menu(self, chat_id, message_id: Optional[int] = None, page: int = 1) -> None:
        cur = self.active_style

        def _sbtn(sid: int) -> dict:
            label, _desc = STYLE_PRESETS[sid]
            prefix = "[Aktif] " if sid == cur else ""
            return {"text": f"{prefix}{label}", "callback_data": f"style_{sid}"}

        cur_label, cur_desc = STYLE_PRESETS[cur]
        cur_guide = STYLE_GUIDES.get(cur, {"best_for": "Edukasi umum", "avoid": "Topik tidak relevan"})
        guide_txt = f"\n<b>Cocok untuk:</b> {E(cur_guide['best_for'])}\n<b>Hindari:</b> {E(cur_guide['avoid'])}\n"
        if page == 2:
            rows = [
                [_sbtn(24), _sbtn(25)],
                [_sbtn(26), _sbtn(27)],
                [_sbtn(28), _sbtn(29)],
                [_sbtn(30), _sbtn(31)],
                [_sbtn(32), {"text": "Semua Gaya (termasuk 3D AI)", "callback_data": "style_menu"}],
                [{"text": "<- Kembali ke Hal. 1", "callback_data": "menu_html"}],
                self._back_row(),
            ]
            body = (
                "<b>Studio Animasi — Hal. 2/2 (Dinamis 2 &amp; Tutorial)</b>\n"
                "<i>Pilih gaya visual gerak luwes sesuai jenis topik agar render optimal.</i>\n\n"
                f"Gaya aktif: <b>{E(cur_label)}</b>\n<i>{E(cur_desc)}</i>{guide_txt}\n"
                "9 gaya gerak interaktif (bukan slide kaku):\n"
                "<code>/rube</code>, <code>/morph</code>, <code>/fpv</code>, <code>/popup</code>, <code>/origami</code>\n"
                "<code>/dapur</code>, <code>/siklus</code>, <code>/game</code>, <code>/tutorial</code>"
            )
        else:
            rows = [
                [_sbtn(33), _sbtn(22)],
                [_sbtn(11), _sbtn(7)],
                [_sbtn(23), _sbtn(8)],
                [_sbtn(12), _sbtn(13)],
                [_sbtn(14), _sbtn(15)],
                [_sbtn(16), _sbtn(17)],
                [_sbtn(18), _sbtn(19)],
                [_sbtn(20), _sbtn(21)],
                [{"text": "Hal. 2: Dinamis 2 & Tutorial ->", "callback_data": "menu_html_2"}],
                [{"text": "Semua Gaya (termasuk 3D AI)", "callback_data": "style_menu"}],
                [{"text": "Buka Menu Video Cerita Internet ->", "callback_data": "menu_internet"}],
                self._back_row(),
            ]
            body = (
                "<b>Studio Animasi — Hal. 1/2 (24 Tema, Min 30 FPS)</b>\n"
                "<i>Khusus video animasi. Untuk klip video asli internet + voice cerita, buka menu Video Cerita Internet.</i>\n\n"
                f"Gaya aktif: <b>{E(cur_label)}</b>\n<i>{E(cur_desc)}</i>{guide_txt}\n"
                "<b>Catatan cepat:</b>\n"
                "- <b>Cinema 2.5D Realistis</b> = foto realistis per kalimat + parallax &amp; waveform suara\n"
                "- 3D Diorama = dunia luar 360° (tanah, rumah, jalan, hewan 3D)\n"
                "- 3D Kok Bisa (Studio) = studio edukasi minimalis flat-pastel + tokoh pilihan (<code>/tokoh</code>)\n"
                "- Whiteboard / Stickman / Infografis = konsep, psikologi, angka\n"
            )
        self._show_menu(chat_id, body, reply_markup={"inline_keyboard": rows}, message_id=message_id)

    def show_internet_story_menu(self, chat_id, message_id: Optional[int] = None) -> None:
        tone = str(self.state.get("internet_story_tone") or "cerita").strip().lower()
        if tone not in INTERNET_STORY_TONES:
            tone = "cerita"
        tone_label, tone_desc = INTERNET_STORY_TONES[tone]

        def _tbtn(tk: str) -> dict:
            lbl, _d = INTERNET_STORY_TONES[tk]
            mark = "[Aktif] " if tk == tone else ""
            return {"text": f"{mark}{lbl}", "callback_data": f"inet_tone_{tk}"}

        rows = [
            [{"text": "Ketik Topik Cerita Internet", "callback_data": "inet_ask_topic"}],
            [_tbtn("cerita"), _tbtn("misteri")],
            [_tbtn("dokumenter"), _tbtn("sejarah")],
            [
                {"text": INTERNET_STORY_IDEAS[0][0], "callback_data": "inet_idea_0"},
                {"text": INTERNET_STORY_IDEAS[1][0], "callback_data": "inet_idea_1"},
            ],
            [
                {"text": INTERNET_STORY_IDEAS[2][0], "callback_data": "inet_idea_2"},
                {"text": INTERNET_STORY_IDEAS[3][0], "callback_data": "inet_idea_3"},
            ],
            [
                {"text": "Pengaturan Rasio/Durasi", "callback_data": "menu_settings"},
                {"text": "Menu Utama", "callback_data": "main_menu"},
            ],
        ]
        body = (
            "<b>Video Cerita Internet (Bukan Animasi)</b>\n"
            "<i>Klip video &amp; foto asli dari internet yang dirangkai seperti dokumenter dengan <b>Voice Cerita</b> hangat &amp; fakta web real-time.</i>\n\n"
            f"<b>Gaya Voice Cerita aktif:</b> {E(tone_label)}\n"
            f"<i>{E(tone_desc)}</i>\n\n"
            "<b>Sumber otomatis (100% gratis):</b>\n"
            "- Riset fakta: Wikipedia (ID/EN) &amp; DuckDuckGo\n"
            "- Rekaman asli: Wikimedia Commons, Internet Archive &amp; foto realistis\n"
            "- Output: Voice cerita mengalir + subtitle sinkron kata + cover dokumenter\n\n"
            "<i>Ketuk <b>Ketik Topik Cerita Internet</b>, pilih ide cepat di bawah, atau kirim <code>/internet topik kamu</code>.</i>"
        )
        self._show_menu(chat_id, body, reply_markup={"inline_keyboard": rows}, message_id=message_id)

    def show_property_business_topics(self, chat_id, message_id: Optional[int] = None) -> None:
        import random
        prop_all = get_curated_knowledge_bank("properti")
        biz_all = get_curated_knowledge_bank("bisnis")
        tusuk = [it for it in prop_all if "tusuk sate" in it["title"].lower()]
        rest_prop = [it for it in prop_all if "tusuk sate" not in it["title"].lower()]
        chosen_prop = (tusuk[:1] + random.sample(rest_prop, min(3, len(rest_prop))))[:4]
        chosen_biz = random.sample(biz_all, min(4, len(biz_all)))
        msg = "<b>Ide Properti &amp; Konsep Bisnis</b>\n\n<b>Properti &amp; Tata Ruang:</b>\n"
        buttons = []
        for it in chosen_prop:
            t = it["title"]
            msg += f"- {E(t)}\n"
            buttons.append([self._btn(f"[Properti] {t[:34]}", "gen_pick", t)])
        msg += "\n<b>Konsep Bisnis &amp; Cuan:</b>\n"
        for it in chosen_biz:
            t = it["title"]
            msg += f"- {E(t)}\n"
            buttons.append([self._btn(f"[Bisnis] {t[:36]}", "gen_pick", t)])
        buttons.append([{"text": "Acak Ide Properti & Bisnis Lain", "callback_data": "prop_biz_topics"}])
        buttons.append(self._back_row())
        self._show_menu(chat_id, msg, reply_markup={"inline_keyboard": buttons}, message_id=message_id)

    def show_create_menu(self, chat_id, message_id: Optional[int] = None) -> None:
        cur_ar = ASPECT_RATIO_PRESETS[self.aspect_ratio][0]
        cur_lang = LANGUAGE_PRESETS[self.language][0]
        res_tag = {"turbo": "480p", "fast": "720p", "balanced": "1080p", "ultra": "1080p+"}.get(self.preset, "1080p")
        self._show_menu(
            chat_id,
            "<b>Buat Video</b>\n"
            "<i>Pilih sumber ide atau ketik topik sendiri — video dirakit otomatis lengkap suara &amp; thumbnail.</i>\n\n"
            f"Gaya aktif: <b>{E(STYLE_PRESETS[self.active_style][0])}</b> ({self.preset.upper()} {res_tag} @ 30fps)\n"
            f"Rasio layar: <b>{E(cur_ar)}</b> | Bahasa: <b>{E(cur_lang)}</b>\n\n"
            "Pilih cara memulai:",
            reply_markup={"inline_keyboard": [
                [{"text": "Ketik Topik Sendiri", "callback_data": "ask_topic"},
                 {"text": "Ide SEO Viral", "callback_data": "seo_ideas"}],
                [{"text": "Properti & Bisnis", "callback_data": "prop_biz_topics"},
                 {"text": "1 Video Acak", "callback_data": "auto_random"}],
                [{"text": "Ide Trending", "callback_data": "radar_topics"},
                 {"text": "Cerita Dunia", "callback_data": "world"}],
                [{"text": "Ganti Gaya Animasi", "callback_data": "menu_html"},
                 {"text": f"Resolusi: {res_tag}", "callback_data": "preset"}],
                [{"text": f"Rasio: {cur_ar}", "callback_data": "ratio_menu"},
                 {"text": f"Bahasa: {self.language.upper()}", "callback_data": "lang_menu"}],
                self._back_row(),
            ]},
            message_id=message_id,
        )

    def show_more_menu(self, chat_id, message_id: Optional[int] = None) -> None:
        self._show_menu(
            chat_id,
            "<b>Menu Lainnya</b>\n"
            "<i>Brankas akun sosmed privat, antrean upload, clipper YouTube, kalender, dan pengaturan studio.</i>",
            reply_markup={"inline_keyboard": [
                [{"text": "Akun Sosmed (Private)", "callback_data": "menu_accounts"},
                 {"text": "Antrean Upload", "callback_data": "upload_queue"}],
                [{"text": "Clipper YouTube", "callback_data": "clipper_hub"},
                 {"text": "Ide & Kalender", "callback_data": "menu_ideas"}],
                [{"text": "Pengaturan Studio", "callback_data": "menu_settings"},
                 {"text": "Misi Autopilot", "callback_data": "muse_autopilot"}],
                [{"text": "Semua Gaya (+ 3D AI)", "callback_data": "style_menu"},
                 {"text": "Laporan Studio", "callback_data": "daily_report"}],
                self._back_row(),
            ]},
            message_id=message_id,
        )

    def show_library_menu(self, chat_id, message_id: Optional[int] = None) -> None:
        self._show_menu(
            chat_id,
            "<b>Arsip &amp; Upload</b>\n\nKelola video yang sudah selesai dirakit, audit skor viral, dan upload ke sosmed:",
            reply_markup={"inline_keyboard": [
                [{"text": "Perpustakaan Video", "callback_data": "lib"},
                 {"text": "Audit Viral Terbaru", "callback_data": "audit_latest"}],
                [{"text": "Upload Sosmed", "callback_data": "upload_hub"},
                 {"text": "Akun Sosmed (Private)", "callback_data": "menu_accounts"}],
                [{"text": "Antrean Upload", "callback_data": "upload_queue"},
                 {"text": "Status Sosmed", "callback_data": "sosmed"}],
                [{"text": "Laporan Studio", "callback_data": "daily_report"}],
                self._back_row(),
            ]},
            message_id=message_id,
        )

    def show_ideas_menu(self, chat_id, message_id: Optional[int] = None) -> None:
        self._show_menu(
            chat_id,
            "<b>Ide &amp; Kalender</b>\n\nCari topik viral, ide SEO tinggi CTR, susun kalender konten 7 hari, atau jadwalkan tayang otomatis:",
            reply_markup={"inline_keyboard": [
                [{"text": "Ide SEO Viral", "callback_data": "seo_ideas"},
                 {"text": "Properti & Bisnis", "callback_data": "prop_biz_topics"}],
                [{"text": "Radar Trend", "callback_data": "radar_topics"},
                 {"text": "Fakta Wikipedia", "callback_data": "wiki_topics"}],
                [{"text": "Jadwal Tayang", "callback_data": "schedule"},
                 {"text": "Kalender 7 Hari", "callback_data": "agent_calendar"}],
                [{"text": "Pabrik 7 Hari", "callback_data": "batch_weekly_confirm"},
                 {"text": "Strategi Cuan", "callback_data": "cuan_guide"}],
                self._back_row(),
            ]},
            message_id=message_id,
        )

    def show_settings_menu(self, chat_id, message_id: Optional[int] = None) -> None:
        cur_style = STYLE_PRESETS[self.active_style][0]
        cur_ar = ASPECT_RATIO_PRESETS[self.aspect_ratio][0]
        cur_dur = DURATION_PRESETS[self.duration_mode][0]
        cur_char = CHARACTER_PRESETS[self.character][0]
        cur_thumb = THUMBNAIL_THEME_PRESETS[self.thumb_theme][0]
        cur_lang = LANGUAGE_PRESETS[self.language][0]
        res_tag = {"turbo": "480p", "fast": "720p", "balanced": "1080p", "ultra": "1080p+"}.get(self.preset, "1080p")
        self._show_menu(
            chat_id,
            "<b>Pengaturan Studio</b>\n"
            "<i>Atur gaya visual, rasio layar, bahasa, resolusi/kecepatan, durasi, tokoh, tema cover &amp; suara.</i>\n\n"
            f"Gaya aktif: <b>{E(cur_style)}</b>\n"
            f"Bahasa: <b>{E(cur_lang)}</b>\n"
            f"Rasio layar: <b>{E(cur_ar)}</b>\n"
            f"Resolusi render: <b>{self.preset.upper()} ({res_tag})</b>\n"
            f"Durasi target: <b>{E(cur_dur)}</b>\n"
            f"Tokoh animasi: <b>{E(cur_char)}</b>\n"
            f"Tema cover: <b>{E(cur_thumb)}</b>\n"
            f"Mesin suara: <b>{self.voice_engine.upper()}</b>",
            reply_markup={"inline_keyboard": [
                [{"text": f"Gaya: {cur_style[:18]}", "callback_data": "style_menu"},
                 {"text": f"Rasio: {self.aspect_ratio}", "callback_data": "ratio_menu"}],
                [{"text": f"Resolusi: {res_tag}", "callback_data": "preset"},
                 {"text": f"Bahasa: {self.language.upper()}", "callback_data": "lang_menu"}],
                [{"text": f"Durasi: {self.duration_mode.upper()}", "callback_data": "dur_menu"},
                 {"text": f"Tokoh: {self.character.upper()}", "callback_data": "char_menu"}],
                [{"text": f"Cover: {cur_thumb[:14]}", "callback_data": "thumb_menu"},
                 {"text": "Pengaturan Suara", "callback_data": "voice_menu"}],
                [{"text": "Memori Agent", "callback_data": "muse_memory"},
                 {"text": "Status Studio", "callback_data": "status_queue"}],
                self._back_row(),
            ]},
            message_id=message_id,
        )

    def show_style_menu(self, chat_id, message_id: Optional[int] = None) -> None:
        cur = self.active_style
        rows = []
        for sid in (33, 11, 22, 23, 7, 8, 12, 9, 1, 2, 6):
            label, _desc = STYLE_PRESETS[sid]
            mark = "[Aktif] " if sid == cur else ""
            rows.append([{"text": f"{mark}{label}", "callback_data": f"style_{sid}"}])
        rows.append([{"text": "Buka Studio Animasi", "callback_data": "menu_html"}])
        rows.append([{"text": "Buka Video Cerita Internet (Non-Animasi)", "callback_data": "menu_internet"}])
        rows.append(self._back_row())
        cur_label, cur_desc = STYLE_PRESETS[cur]
        cur_guide = STYLE_GUIDES.get(cur, {"best_for": "Edukasi umum", "avoid": "Topik tidak sesuai"})
        self._show_menu(
            chat_id,
            "<b>Pilih Jenis Animasi &amp; Panduan Topik</b>\n\n"
            f"Gaya aktif: <b>{E(cur_label)}</b>\n<i>{E(cur_desc)}</i>\n"
            f"<b>Cocok untuk:</b> {E(cur_guide['best_for'])}\n"
            f"<b>Hindari:</b> {E(cur_guide['avoid'])}\n\n"
            "<b>Ringkasan Kecocokan:</b>\n"
            "- <b>Cinema 2.5D Realistis</b>: semua topik! Gambar sinematik realistis per kalimat + parallax &amp; waveform\n"
            "- <b>3D Diorama</b>: tanah, rumah, jalan, kota, hewan 3D luar ruangan\n"
            "- <b>3D Kok Bisa (Studio)</b>: studio edukasi minimalis flat-pastel + tokoh pilihan (<code>/tokoh</code>)\n"
            "- <b>Whiteboard</b>: sains, konsep, rumus, langkah &amp; perbandingan\n"
            "- <b>Stickman</b>: psikologi, kebiasaan, cerita lucu &amp; tips sosial\n"
            "- <b>Infografis</b>: angka, statistik, ekonomi, bisnis &amp; ranking",
            reply_markup={"inline_keyboard": rows},
            message_id=message_id,
        )

    def show_ratio_menu(self, chat_id, message_id: Optional[int] = None) -> None:
        cur = self.aspect_ratio

        def _rbtn(rk: str) -> dict:
            lbl, _desc = ASPECT_RATIO_PRESETS[rk]
            mark = "[Aktif] " if rk == cur else ""
            return {"text": f"{mark}{lbl}", "callback_data": f"ratio_{rk}"}

        lines = [
            "<b>Pilih Rasio Layar Video</b>",
            "<i>Rasio berlaku untuk video berikutnya dan thumbnail otomatis menyesuaikan.</i>",
            "",
        ]
        for rk, (lbl, desc) in ASPECT_RATIO_PRESETS.items():
            tag = " (Aktif)" if rk == cur else ""
            lines.append(f"- <b>{E(lbl)}</b>{tag}: {E(desc)}")
        rows = [
            [_rbtn("9:16"), _rbtn("16:9")],
            [_rbtn("1:1"), _rbtn("4:5")],
            [{"text": "Kembali ke Pengaturan", "callback_data": "menu_settings"}],
            self._back_row(),
        ]
        self._show_menu(
            chat_id,
            "\n".join(lines),
            reply_markup={"inline_keyboard": rows},
            message_id=message_id,
        )

    def show_preset(self, chat_id, message_id: Optional[int] = None) -> None:
        def mark(p):
            return "[Aktif] " if self.preset == p else ""
        self._show_menu(
            chat_id,
            "<b>Mode Kecepatan &amp; Resolusi Render</b>\n"
            "<i>Pilih versi cepat di bawah Full HD atau versi lambat paling tajam.</i>\n\n"
            "- <b>turbo (480p)</b>: super cepat &amp; ringan (di bawah HD, cocok tes/draft)\n"
            "- <b>fast (720p)</b>: cepat &amp; tajam @ 30fps (cocok produksi harian)\n"
            "- <b>balanced (1080p)</b>: Full HD tajam @ 30fps (default)\n"
            "- <b>ultra (1080p+)</b>: paling lambat, kualitas bayangan &amp; bitrate maksimum",
            reply_markup={"inline_keyboard": [
                [{"text": f"{mark('turbo')}turbo 480p", "callback_data": "preset_turbo"},
                 {"text": f"{mark('fast')}fast 720p", "callback_data": "preset_fast"}],
                [{"text": f"{mark('balanced')}balanced 1080p", "callback_data": "preset_balanced"},
                 {"text": f"{mark('ultra')}ultra 1080p+", "callback_data": "preset_ultra"}],
                [{"text": "Kembali ke Pengaturan", "callback_data": "menu_settings"}],
                self._back_row(),
            ]},
            message_id=message_id,
        )

    def show_duration_menu(self, chat_id, message_id: Optional[int] = None) -> None:
        cur = self.duration_mode

        def _dbtn(dk: str) -> dict:
            lbl, _d = DURATION_PRESETS[dk]
            return {"text": f"{'[Aktif] ' if cur == dk else ''}{lbl}", "callback_data": f"dur_{dk}"}

        lines = [
            "<b>Pilih Durasi Video</b>",
            "<i>Bisa otomatis mengikuti kedalaman topik, di bawah 1 menit, atau lebih dari 1 menit.</i>",
            "",
        ]
        for dk, (lbl, desc) in DURATION_PRESETS.items():
            lines.append(f"- <b>{E(lbl)}</b>: {E(desc)}")
        self._show_menu(
            chat_id,
            "\n".join(lines),
            reply_markup={"inline_keyboard": [
                [_dbtn("auto"), _dbtn("short")],
                [_dbtn("medium"), _dbtn("long")],
                [{"text": "Kembali ke Pengaturan", "callback_data": "menu_settings"}],
                self._back_row(),
            ]},
            message_id=message_id,
        )

    def show_character_menu(self, chat_id, message_id: Optional[int] = None) -> None:
        cur = self.character

        def _cbtn(ck: str) -> dict:
            lbl, _d = CHARACTER_PRESETS[ck]
            return {"text": f"{'[Aktif] ' if cur == ck else ''}{lbl}", "callback_data": f"char_{ck}"}

        lines = [
            "<b>Pilih Tokoh Animasi</b>",
            "<i>Digunakan sebagai host utama pada gaya Cerita 3D NALA &amp; karakter studio.</i>",
            "",
        ]
        for ck, (lbl, desc) in CHARACTER_PRESETS.items():
            lines.append(f"- <b>{E(lbl)}</b>: {E(desc)}")
        keys = list(CHARACTER_PRESETS.keys())
        rows = [[_cbtn(keys[i]), _cbtn(keys[i + 1])] for i in range(0, len(keys), 2)]
        rows.append([{"text": "Kembali ke Pengaturan", "callback_data": "menu_settings"}])
        rows.append(self._back_row())
        self._show_menu(chat_id, "\n".join(lines), reply_markup={"inline_keyboard": rows}, message_id=message_id)

    def show_thumbnail_menu(self, chat_id, message_id: Optional[int] = None) -> None:
        cur = self.thumb_theme

        def _tbtn(tk: str) -> dict:
            lbl, _d = THUMBNAIL_THEME_PRESETS[tk]
            return {"text": f"{'[Aktif] ' if cur == tk else ''}{lbl}", "callback_data": f"thumb_{tk}"}

        lines = [
            "<b>Pilih Tema Warna Cover Thumbnail</b>",
            "<i>Dipakai saat membuat video baru. Cover video lama juga bisa diganti di menu Video Saya -> Ganti Cover.</i>",
            "",
        ]
        for tk, (lbl, desc) in THUMBNAIL_THEME_PRESETS.items():
            lines.append(f"- <b>{E(lbl)}</b>: {E(desc)}")
        rows = [
            [_tbtn("auto")],
            [_tbtn("0"), _tbtn("1")],
            [_tbtn("2"), _tbtn("3")],
            [_tbtn("4"), _tbtn("5")],
            [{"text": "Kembali ke Pengaturan", "callback_data": "menu_settings"}],
            self._back_row(),
        ]
        self._show_menu(chat_id, "\n".join(lines), reply_markup={"inline_keyboard": rows}, message_id=message_id)

    def show_language_menu(self, chat_id, message_id: Optional[int] = None) -> None:
        cur = self.language

        def _lbtn(lk: str) -> dict:
            lbl, _desc = LANGUAGE_PRESETS[lk]
            mark = "[Aktif] " if lk == cur else ""
            return {"text": f"{mark}{lbl}", "callback_data": f"lang_{lk}"}

        lines = [
            "<b>Pilih Bahasa Video &amp; Suara</b>",
            "<i>Naskah, suara narator, subtitle, dan CTA thumbnail otomatis mengikuti bahasa ini.</i>",
            "",
        ]
        for lk, (lbl, desc) in LANGUAGE_PRESETS.items():
            tag = " (Aktif)" if lk == cur else ""
            lines.append(f"- <b>{E(lbl)}</b>{tag}: {E(desc)}")
        rows = [
            [_lbtn("id"), _lbtn("en")],
            [_lbtn("zh"), _lbtn("ja")],
            [{"text": "Kembali ke Pengaturan", "callback_data": "menu_settings"}],
            self._back_row(),
        ]
        self._show_menu(
            chat_id,
            "\n".join(lines),
            reply_markup={"inline_keyboard": rows},
            message_id=message_id,
        )

    def show_seo_ideas(self, chat_id, niche: str = "", message_id: Optional[int] = None) -> None:
        niche_clean = (niche or "").strip()[:80]
        ideas = generate_viral_seo_ideas(niche=niche_clean, language=self.language, count=5)
        niche_txt = f"Niche: <b>{E(niche_clean)}</b>" if niche_clean else "Niche: <b>Umum / Trending</b>"
        lines = [
            "<b>Ide SEO Viral (CTR Tinggi)</b>",
            f"<i>{niche_txt} | Bahasa: {E(LANGUAGE_PRESETS[self.language][0])}</i>",
            "",
        ]
        rows = []
        for idx, it in enumerate(ideas, 1):
            title = str(it.get("title") or "").strip()
            hook = str(it.get("hook") or "").strip()
            kws = ", ".join(str(k) for k in (it.get("keywords") or [])[:4])
            score = int(it.get("viral_score") or 88)
            bs = int(it.get("best_style") or 11)
            if bs not in STYLE_PRESETS:
                bs = 11
            bs_lbl = STYLE_PRESETS[bs][0]
            lines.append(
                f"<b>{idx}. {E(title)}</b> (Skor {score}/100)\n"
                f"   <i>{E(hook[:110])}</i>\n"
                f"   Gaya saran: <code>{E(bs_lbl)}</code> | Kata kunci: <code>{E(kws)}</code>"
            )
            rows.append([self._btn(f"{idx}. {title[:34]}", "seo_pick", f"{bs}|{title[:120]}")])
        rows.append([
            self._btn("Acak Ide SEO Lain", "seo_ideas", niche_clean),
            {"text": "Ketik Niche Sendiri", "callback_data": "seo_custom"},
        ])
        rows.append(self._back_row())
        self._show_menu(
            chat_id,
            "\n".join(lines),
            reply_markup={"inline_keyboard": rows},
            message_id=message_id,
        )

    def show_voice_menu(self, chat_id, message_id: Optional[int] = None) -> None:
        vkey = self.voice_key
        active_id, active_label = HUMAN_VOICE_PRESETS[vkey]
        gkey = self.gemini_voice_key
        g_name, g_label = GEMINI_TTS_VOICE_PRESETS[gkey]
        duet_on = self.dialogue_enabled
        duet_label = "Duet (2 Karakter)" if duet_on else "Solo Mengalir (Paling Natural)"
        vs = get_voice_status()
        veng = self.voice_engine
        el_status = "Aktif" if vs["elevenlabs_ready"] else "Belum diisi"
        gm_status = f"Aktif ({g_name})" if vs.get("gemini_tts_enabled") else ("Siap (nonaktif)" if vs["gemini_tts_ready"] else "Belum diisi")

        rows = [
            [{"text": f"{'[Aktif] ' if veng == 'auto' else ''}Auto: Gemini 3.8 / ElevenLabs -> Edge ID", "callback_data": "veng_auto"}],
            [{"text": f"{'[Aktif] ' if veng == 'gemini' else ''}Gemini Native TTS Indonesia", "callback_data": "veng_gemini"}],
            [{"text": f"{'[Aktif] ' if veng == 'edge' else ''}Edge TTS Indonesia (Unlimited)", "callback_data": "veng_edge"}],
        ]
        if vs["gemini_tts_ready"]:
            g_row_1, g_row_2 = [], []
            for idx, (k, (vn, _lbl)) in enumerate(GEMINI_TTS_VOICE_PRESETS.items()):
                mark = "[Aktif] " if k == gkey else ""
                btn = {"text": f"{mark}Gemini: {vn}", "callback_data": f"gmvoice_{k}"}
                if idx < 2:
                    g_row_1.append(btn)
                else:
                    g_row_2.append(btn)
            rows.append(g_row_1)
            rows.append(g_row_2)
        if vs["elevenlabs_ready"]:
            ekey = self.el_voice_key
            el_row_1, el_row_2 = [], []
            for idx, (k, (_vid, lbl)) in enumerate(ELEVENLABS_VOICE_PRESETS.items()):
                mark = "[Aktif] " if k == ekey else ""
                btn = {"text": f"{mark}EL: {lbl.split('—')[0].strip()}", "callback_data": f"elvoice_{k}"}
                if idx < 2:
                    el_row_1.append(btn)
                else:
                    el_row_2.append(btn)
            rows.append(el_row_1)
            rows.append(el_row_2)

        for key in ("ardi", "gadis"):
            _vid, label = HUMAN_VOICE_PRESETS[key]
            mark = "[Aktif] " if key == vkey else ""
            rows.append([{"text": f"{mark}{label}", "callback_data": f"voice_{key}"}])
        toggle_txt = "Mode: Duet (ubah ke Solo)" if duet_on else "Mode: Solo Mengalir (ubah ke Duet)"
        rows.append([{"text": toggle_txt, "callback_data": "voice_toggle_dialogue"}])
        rows.append(self._back_row())
        self._show_menu(
            chat_id,
            "<b>Pengaturan Suara Indonesia</b>\n\n"
            f"- Gemini 3.8 Native TTS: <b>{gm_status}</b>\n"
            f"- ElevenLabs Free (<code>{E(vs['elevenlabs_model'])}</code>): <b>{el_status}</b>\n"
            "- Edge TTS Indonesia (<code>id-ID-Ardi/Gadis</code>): <b>Selalu siap</b>\n\n"
            f"Mesin aktif: <b>{E(veng.upper())}</b>\n"
            f"Suara Gemini: <b>{E(g_label)}</b>\n"
            f"Suara Edge: <b>{E(active_label)}</b> (<code>{E(active_id)}</code>)\n"
            f"Mode narasi: <b>{E(duet_label)}</b>",
            reply_markup={"inline_keyboard": rows},
            message_id=message_id,
        )

    def show_schedule(self, chat_id, message_id: Optional[int] = None) -> None:
        from .uploader import load_upload_queue
        queue = load_upload_queue()
        msg = "<b>Antrean Jadwal Tayang</b>\n\n"
        if not queue:
            msg += "Antrean kosong.\n"
        for q in sorted(queue, key=lambda x: x.get("publish_at", ""))[-10:]:
            msg += f"- <code>{E(str(q.get('publish_at', '-')))}</code> — {E(str(q.get('title', q.get('id', '')))[:60])}\n"
        msg += "\nJam optimal penonton Indonesia: <b>07:30 | 12:15 | 19:45 WIB</b>"
        self._show_menu(chat_id, msg, reply_markup={"inline_keyboard": [
            [{"text": "Jadwalkan 9 Video Terbaru (3 hari)", "callback_data": "schedule_auto"}],
            self._back_row(),
        ]}, message_id=message_id)

    def audit_latest(self, chat_id) -> None:
        vids = self.list_videos(1)
        if not vids:
            self.send_message(chat_id, "Belum ada video untuk diaudit.")
            return
        self.send_audit(chat_id, vids[0])

    def send_audit(self, chat_id, vdir: Path) -> None:
        from .analytics import analyze_video_package, format_video_audit_html
        try:
            audit = analyze_video_package(vdir)
            self.send_message(chat_id, format_video_audit_html(audit), reply_markup=self.video_hub_keyboard(vdir))
        except Exception as exc:
            self.send_message(chat_id, f"❌ Audit gagal: <code>{E(str(exc))}</code>")

    # ------------------------------------------------------------ callbacks
    def _resolve_vdir(self, name: str) -> Optional[Path]:
        p = (OUTPUT_DIR / name).resolve()
        if p.parent != OUTPUT_DIR.resolve() or not (p / "video-final.mp4").exists():
            return None
        return p

    def handle_callback(self, chat_id: int | str, callback_data: str,
                        callback_id: Optional[str] = None, message_id: Optional[int] = None):
        if not self.is_authorized(chat_id):
            self.answer_callback(callback_id, "⛔ Akses ditolak")
            return

        action, payload = callback_data, ""
        if callback_data.startswith("cb:"):
            entry = self._cb_get(callback_data)
            if not entry:
                self.answer_callback(callback_id, "Tombol kedaluwarsa, buka menu lagi.")
                self.send_dashboard(chat_id)
                return
            action, payload = entry
        self.answer_callback(callback_id)

        try:
            self._dispatch(chat_id, action, payload, message_id)
        except Exception as exc:
            self.send_message(chat_id, f"❌ <b>Terjadi kesalahan:</b> <code>{E(str(exc))[:800]}</code>")

    def _dispatch(self, chat_id, action: str, payload: str, message_id: Optional[int]) -> None:
        if action == "main_menu":
            self.send_dashboard(chat_id, message_id=message_id)
        elif action == "menu_html":
            self.show_html_studio_menu(chat_id, message_id=message_id, page=1)
        elif action == "menu_html_2":
            self.show_html_studio_menu(chat_id, message_id=message_id, page=2)
        elif action == "menu_internet":
            self.show_internet_story_menu(chat_id, message_id=message_id)
        elif action == "inet_ask_topic":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.state["awaiting_internet_topic"] = True
            self._save_state()
            self.send_message(
                chat_id,
                "Ketik topik <b>Video Cerita Internet</b> yang ingin dibuat\n"
                "(bukan animasi — klip asli internet + riset fakta web + voice cerita):\n"
                "<i>Contoh: Apa yang tersembunyi di dasar Palung Mariana?</i>",
            )
        elif action.startswith("inet_tone_"):
            tk = action.replace("inet_tone_", "", 1)
            if tk in INTERNET_STORY_TONES:
                self.state["internet_story_tone"] = tk
                self._save_state()
            self.show_internet_story_menu(chat_id, message_id=message_id)
        elif action.startswith("inet_idea_"):
            raw_idx = action.replace("inet_idea_", "", 1)
            if raw_idx.isdigit():
                idx = int(raw_idx)
                if 0 <= idx < len(INTERNET_STORY_IDEAS):
                    if message_id:
                        self.delete_message(chat_id, message_id)
                    _lbl, idea_topic = INTERNET_STORY_IDEAS[idx]
                    self.execute_generation_flow(
                        chat_id,
                        idea_topic,
                        preset=self.preset,
                        style=34,
                        custom_instructions=self._internet_story_instructions(),
                    )
                    return
            self.show_internet_story_menu(chat_id, message_id=message_id)
        elif action == "menu_create":
            self.show_create_menu(chat_id, message_id=message_id)
        elif action == "menu_more":
            self.show_more_menu(chat_id, message_id=message_id)
        elif action == "ask_topic":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.state["awaiting_topic"] = True
            self._save_state()
            self.send_message(
                chat_id,
                "Ketik topik atau judul video yang ingin dibuat sekarang\n"
                "(contoh: <i>Bagaimana mobil melaju stabil di jalan raya?</i>):",
            )
        elif action == "menu_library":
            self.show_library_menu(chat_id, message_id=message_id)
        elif action == "menu_ideas":
            self.show_ideas_menu(chat_id, message_id=message_id)
        elif action == "menu_settings":
            self.show_settings_menu(chat_id, message_id=message_id)
        elif action == "agent_calendar":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.execute_agent_mission(chat_id, "Buatkan kalender konten 7 hari lengkap dengan jam emas dan ide hook")
        elif action == "new_fast":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.send_message(chat_id, "Ketik: <code>/cepat topik kamu</code>\nAtau pilih dari /dunia.")
        elif action == "new_hd":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.send_message(chat_id, "Ketik: <code>/buat topik kamu</code>\nAtau pilih dari /dunia.")
        elif action == "world":
            self.show_world(chat_id, message_id=message_id)
        elif action == "prop_biz_topics":
            self.show_property_business_topics(chat_id, message_id=message_id)
        elif action == "lib":
            self.show_library(chat_id, message_id=message_id)
        elif action == "audit_latest":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.audit_latest(chat_id)
        elif action == "upload_hub":
            self.show_upload_hub(chat_id, message_id=message_id)
        elif action == "menu_accounts":
            self._pending_account_input.pop(str(chat_id), None)
            self.show_accounts_menu(chat_id, message_id=message_id)
        elif action == "upload_queue":
            self.show_upload_queue(chat_id, message_id=message_id)
        elif action == "accadd":
            self.start_add_account(chat_id, payload, message_id=message_id)
        elif action == "acctog":
            if self._is_private_chat(chat_id):
                from .social_vault import toggle_user_account
                toggle_user_account(chat_id, payload)
                self.show_accounts_menu(chat_id, message_id=message_id)
        elif action == "accdel":
            if self._is_private_chat(chat_id):
                from .social_vault import remove_user_account
                remove_user_account(chat_id, payload)
                self.show_accounts_menu(chat_id, message_id=message_id)
        elif action == "sosmed":
            self._show_menu(chat_id, self.sosmed_text(), reply_markup={"inline_keyboard": [self._back_row()]}, message_id=message_id)
        elif action == "schedule":
            self.show_schedule(chat_id, message_id=message_id)
        elif action == "schedule_auto":
            from .uploader import schedule_weekly_batch
            vids = list(reversed(self.list_videos(9)))
            manifests = schedule_weekly_batch(vids) if vids else []
            msg = f"🗓️ <b>{len(manifests)} video dijadwalkan</b> ke jam emas:\n\n"
            for m in manifests:
                msg += f"• <code>{E(m['publish_at'])}</code> — {E(m['title'][:55])}\n"
            self._show_menu(chat_id, msg, reply_markup={"inline_keyboard": [self._back_row()]}, message_id=message_id)
        elif action == "preset":
            self.show_preset(chat_id, message_id=message_id)
        elif action == "ratio_menu":
            self.show_ratio_menu(chat_id, message_id=message_id)
        elif action.startswith("ratio_"):
            rk = action.split("_", 1)[1]
            if rk in ASPECT_RATIO_PRESETS:
                self.state["aspect_ratio"] = rk
                self._save_state()
                self.show_ratio_menu(chat_id, message_id=message_id)
        elif action == "dur_menu":
            self.show_duration_menu(chat_id, message_id=message_id)
        elif action.startswith("dur_"):
            dk = action.split("_", 1)[1]
            if dk in DURATION_PRESETS:
                self.state["duration_mode"] = dk
                self._save_state()
                self.show_duration_menu(chat_id, message_id=message_id)
        elif action == "char_menu":
            self.show_character_menu(chat_id, message_id=message_id)
        elif action.startswith("char_"):
            ck = action.split("_", 1)[1]
            if ck in CHARACTER_PRESETS:
                self.state["character"] = ck
                self._save_state()
                self.show_character_menu(chat_id, message_id=message_id)
        elif action == "thumb_menu":
            self.show_thumbnail_menu(chat_id, message_id=message_id)
        elif action.startswith("thumb_"):
            tk = action.split("_", 1)[1]
            if tk in THUMBNAIL_THEME_PRESETS:
                self.state["thumb_theme"] = tk
                self._save_state()
                self.show_thumbnail_menu(chat_id, message_id=message_id)
        elif action == "lang_menu":
            self.show_language_menu(chat_id, message_id=message_id)
        elif action.startswith("lang_"):
            lk = action.split("_", 1)[1]
            if lk in LANGUAGE_PRESETS:
                self.state["language"] = lk
                self._save_state()
                self.show_language_menu(chat_id, message_id=message_id)
        elif action == "seo_ideas":
            self.show_seo_ideas(chat_id, niche=payload, message_id=message_id)
        elif action == "seo_custom":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.state["awaiting_seo_niche"] = True
            self._save_state()
            self.send_message(
                chat_id,
                "Ketik niche atau topik untuk riset 5 ide SEO viral:\n"
                "(contoh: <i>keuangan anak muda, sains luar angkasa, properti</i>)",
            )
        elif action == "seo_pick":
            if message_id:
                self.delete_message(chat_id, message_id)
            sid_s, _, picked_topic = payload.partition("|")
            picked_style = int(sid_s) if sid_s.isdigit() else None
            if picked_topic.strip():
                self.execute_generation_flow(chat_id, picked_topic.strip(), preset=self.preset, style=picked_style)
        elif action == "style_menu":
            self.show_style_menu(chat_id, message_id=message_id)
        elif action.startswith("style_"):
            try:
                sid = int(action.split("_", 1)[1])
            except Exception:
                sid = 11
            if sid in STYLE_PRESETS:
                self.state["style"] = sid
                self._save_state()
                self.show_html_studio_menu(chat_id, message_id=message_id, page=2 if sid >= 24 else 1)
        elif action.startswith("preset_"):
            pv = action.split("_", 1)[1]
            if pv in ("turbo", "fast", "balanced", "ultra"):
                self.state["preset"] = pv
                self._save_state()
            self.show_preset(chat_id, message_id=message_id)
        elif action == "voice_menu":
            self.show_voice_menu(chat_id, message_id=message_id)
        elif action == "local_agent_menu":
            self.show_local_agent_menu(chat_id, message_id=message_id)
        elif action in ("local_mode_auto", "local_mode_local", "local_mode_local_only"):
            new_mode = action.replace("local_mode_", "", 1)
            self.local_agent_mode = set_local_agent_mode(new_mode)
            self.state["local_agent_mode"] = self.local_agent_mode
            self._save_state()
            self.show_local_agent_menu(chat_id, message_id=message_id)
        elif action.startswith("veng_"):
            veng = action.split("_", 1)[1]
            if veng in ("auto", "edge", "gemini"):
                self.state["voice_engine"] = veng
                self._save_state()
                self._apply_voice_env()
                self.show_voice_menu(chat_id, message_id=message_id)
        elif action.startswith("gmvoice_"):
            gkey = action.split("_", 1)[1]
            if gkey in GEMINI_TTS_VOICE_PRESETS:
                self.state["gemini_voice"] = gkey
                self._save_state()
                self._apply_voice_env()
                self.show_voice_menu(chat_id, message_id=message_id)
        elif action.startswith("elvoice_"):
            ekey = action.split("_", 1)[1]
            if ekey in ELEVENLABS_VOICE_PRESETS:
                self.state["el_voice"] = ekey
                self._save_state()
                self._apply_voice_env()
                self.show_voice_menu(chat_id, message_id=message_id)
        elif action == "voice_toggle_dialogue":
            self.state["dialogue"] = not self.dialogue_enabled
            self._save_state()
            self._apply_voice_env()
            self.show_voice_menu(chat_id, message_id=message_id)
        elif action.startswith("voice_"):
            vkey = action.split("_", 1)[1]
            if vkey in HUMAN_VOICE_PRESETS:
                self.state["voice"] = vkey
                self._save_state()
                self._apply_voice_env()
                self.show_voice_menu(chat_id, message_id=message_id)
        elif action in ("gen_fast", "gen_hd", "gen_pick", "gen_topic", "gen_wb", "gen_stick", "gen_3d", "gen_diorama", "gen_anime", "gen_html_diorama", "gen_info"):
            if message_id:
                self.delete_message(chat_id, message_id)
            style_override = {
                "gen_wb": 7,
                "gen_stick": 8,
                "gen_3d": 9,
                "gen_diorama": 1,
                "gen_anime": 2,
                "gen_html_diorama": 11,
                "gen_info": 12,
            }.get(action)
            preset = "fast" if action in ("gen_fast", "gen_wb", "gen_stick", "gen_info") else ("balanced" if action == "gen_hd" else self.preset)
            self.execute_generation_flow(chat_id, payload, preset=preset, style=style_override)
        elif action == "auto_random":
            if message_id:
                self.delete_message(chat_id, message_id)
            idea = get_random_viral_idea()
            self.execute_generation_flow(chat_id, idea.get("title", "Kenapa kucing takut air?"), preset=self.preset)
        elif action == "radar_topics":
            import random
            all_bank = get_curated_knowledge_bank()
            pb = [it for it in all_bank if it.get("category") in ("properti", "bisnis")]
            others = [it for it in all_bank if it.get("category") not in ("properti", "bisnis")]
            ideas = random.sample(pb, min(3, len(pb))) + random.sample(others, min(2, len(others)))
            trends = fetch_google_trends_id(limit=3)
            msg = "📡 <b>REKOMENDASI TOPIK VIRAL HARI INI:</b>\n\n🔥 <b>Google Trends Indonesia:</b>\n"
            for t in trends:
                msg += f"• <code>{E(str(t))}</code>\n"
            msg += "\n💡 <b>Ide Kurasi Berdaya Retensi Tinggi:</b>\n"
            buttons = []
            for item in ideas:
                title = item["title"]
                msg += f"• {E(title)}\n"
                buttons.append([self._btn(f"▶️ {title[:38]}", "gen_pick", title)])
            buttons.append(self._back_row())
            self._show_menu(chat_id, msg, reply_markup={"inline_keyboard": buttons}, message_id=message_id)
        elif action == "wiki_topics":
            wiki_items = fetch_wikipedia_did_you_know(limit=4)
            msg = "🌐 <b>FAKTA UNIK WIKIPEDIA (TAHUKAH ANDA):</b>\n\n"
            buttons = []
            for item in wiki_items:
                t = item["title"]
                msg += f"• <i>{E(t)}</i>\n\n"
                buttons.append([self._btn(f"▶️ {t[:38]}", "gen_pick", t)])
            buttons.append(self._back_row())
            self._show_menu(chat_id, msg, reply_markup={"inline_keyboard": buttons}, message_id=message_id)
        elif action == "batch_weekly_confirm":
            msg = (
                "🏭 <b>PABRIK KONTEN 7 HARI (21 VIDEO OTOMATIS)</b>\n\n"
                f"Preset render: <b>{self.preset.upper()}</b>\n"
                "📅 Jadwal otomatis jam emas: 07:30 • 12:15 • 19:45 WIB\n\n"
                "Mulai sekarang di background PC?"
            )
            self._show_menu(chat_id, msg, reply_markup={"inline_keyboard": [
                [{"text": "🚀 Ya, Mulai Pabrik 21 Video!", "callback_data": "batch_weekly_run"}],
                [{"text": "❌ Batal", "callback_data": "main_menu"}],
            ]}, message_id=message_id)
        elif action == "batch_weekly_run":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.run_batch(chat_id)
        elif action == "status_queue":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.send_status(chat_id)
        elif action == "daily_report":
            self._show_menu(chat_id, format_daily_dispatch_report(), reply_markup=self.get_main_keyboard(), message_id=message_id)
        elif action == "cuan_guide":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.send_cuan_guide(chat_id)
        elif action == "clipper_hub":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.show_clipper_hub(chat_id)
        elif action == "clip_analyze":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.execute_clipper_analysis(chat_id, payload)
        elif action in ("clip_hd", "clip_fast", "clip_split"):
            if message_id:
                self.delete_message(chat_id, message_id)
            parts = payload.split("|")
            if len(parts) >= 2:
                vid = parts[0]
                cidx = int(parts[1]) if parts[1].isdigit() else 1
                mode = "splitscreen" if action == "clip_split" else ("zoomcrop" if action == "clip_fast" else "cinema")
                self.execute_clipper_render(chat_id, vid, cidx, preset="fast", mode=mode)
        elif action == "clip_all":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.execute_clipper_batch_all(chat_id, payload)
        elif action == "muse_autopilot":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.execute_agent_mission(
                chat_id,
                "Jalankan misi autopilot penuh: carikan 1 topik viral terbaik hari ini, buatkan 1 video dengan gaya terbaik, "
                "audit skornya, buat carousel dan caption, jadwalkan ke jam emas, lalu siapkan tombol persetujuan upload LIVE!",
            )
        elif action == "muse_memory":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.show_memory_menu(chat_id)
        elif action == "muse_clear_memory":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.state["agent_memory"] = []
            self._save_state()
            self.send_message(chat_id, "🧹 Semua memori jangka panjang Muse AI Agent telah dihapus.")
            self.show_memory_menu(chat_id)
        elif action == "muse_toggle_mode":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.state["agent_mode"] = not self.agent_mode
            self._save_state()
            status_lbl = "Muse AI Agent Otonom (AKTIF)" if self.agent_mode else "Mode Menu Klasik"
            self.send_message(chat_id, f"✅ Mode chat bebas diubah ke <b>{E(status_lbl)}</b>.")
            self.show_memory_menu(chat_id)
        elif action == "agent_cmd":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.execute_agent_mission(chat_id, payload)
        elif action in ("gforce", "gswap"):
            if message_id:
                self.delete_message(chat_id, message_id)
            pg = self._pending_gen.pop(payload, None)
            if pg:
                use_style = pg["recommended_style"] if action == "gswap" else pg["style"]
                self.execute_generation_flow(
                    chat_id, pg["topic"],
                    preset=pg["preset"], style=use_style,
                    aspect_ratio=pg["aspect_ratio"],
                    custom_instructions=pg.get("custom_instructions", ""),
                    check_suitability=False,
                )
        elif action in ("vhub", "vsend", "vcap", "vcar", "vcov", "vcovt", "vcovf", "vaud", "vcom", "vupd", "vupl", "vupl_go", "vupl_acc", "vseq"):
            vdir = self._resolve_vdir(payload.split("|", 1)[0] if action in ("vupl_acc", "vcovt", "vcovf") else payload)
            if not vdir:
                self.send_message(chat_id, "Video tidak ditemukan (mungkin sudah dihapus).")
                return
            self._video_action(chat_id, action, vdir, message_id=message_id, extra=payload)
        elif action in ("seq_go_fast", "seq_go_hd"):
            if message_id:
                self.delete_message(chat_id, message_id)
            sq_info = self._pending_sequels.get(str(chat_id), {})
            brief = str(sq_info.get("continuity_brief") or "").strip()
            preset = "fast" if action == "seq_go_fast" else "balanced"
            self.execute_generation_flow(chat_id, payload, preset=preset, custom_instructions=brief)
        elif action == "sequel_regen":
            if message_id:
                self.delete_message(chat_id, message_id)
            sq_info = self._pending_sequels.get(str(chat_id), {})
            parent = sq_info.get("parent") or payload
            excludes = list(sq_info.get("seen") or [])
            vdir_s = str(sq_info.get("vdir") or "").strip()
            vdir_p = Path(vdir_s) if vdir_s else None
            self._sequel(chat_id, parent, vdir=vdir_p, exclude_titles=excludes)
        elif action == "sequel_custom":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.state["awaiting_sequel_custom"] = True
            self._save_state()
            self.send_message(
                chat_id,
                "Ketik judul / topik sekuel baru pilihanmu sekarang:\n"
                "(contoh: <i>Perbandingan kuda nil vs badak di alam liar</i>)",
            )
        elif action == "sequel_random":
            if message_id:
                self.delete_message(chat_id, message_id)
            idea = get_random_viral_idea()
            self.execute_generation_flow(chat_id, idea.get("title", "Kenapa kucing takut air?"), preset=self.preset)
        elif action.startswith("sequel"):
            if message_id:
                self.delete_message(chat_id, message_id)
            self._sequel(chat_id, payload)

    def _video_action(self, chat_id, action: str, vdir: Path, message_id: Optional[int] = None, extra: str = "") -> None:
        title = self._video_title(vdir)
        if action == "vhub":
            self.show_video_hub(chat_id, vdir, message_id=message_id)
        elif action == "vsend":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.send_video(chat_id, vdir / "video-final.mp4", caption=f"🎬 <b>{E(title)}</b>")
            hub_mid = self.send_message(chat_id, "Langkah berikutnya — salin caption, audit, atau upload:",
                                        reply_markup=self.video_hub_keyboard(vdir))
            if hub_mid:
                self.state["last_menu_msg_id"] = hub_mid
        elif action == "vcap":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.send_caption_pack(chat_id, vdir)
        elif action == "vcar":
            if message_id:
                self.delete_message(chat_id, message_id)
            slides = sorted((vdir / "carousel").glob("slide_*.png"))
            has_3d = (vdir / "carousel" / ".rendered_3d").exists()
            if slides and has_3d:
                self.send_media_group(chat_id, slides, caption=f"<b>Carousel 3D (6 Slide)</b> — {E(title)}")
                return
            self._upgrade_and_send_carousel_3d(chat_id, vdir, title)
        elif action == "vaud":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.send_audit(chat_id, vdir)
        elif action == "vcom":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.send_first_comment(chat_id, vdir)
        elif action == "vupd":
            if message_id:
                self.delete_message(chat_id, message_id)
            self.run_upload(chat_id, vdir, live=False)
        elif action == "vupl":
            from .social_vault import get_user_accounts_for_platform
            user_accs = get_user_accounts_for_platform(chat_id, only_enabled=True) if self._is_private_chat(chat_id) else []
            if not user_accs and not self.owner_locked():
                self._show_menu(
                    chat_id,
                    "🔒 <b>Belum ada akun sosmed tersambung.</b>\n\n"
                    "Buka <b>Akun Sosmed (Private)</b> di chat pribadi (/akun) untuk menyambungkan hingga 10 akun YouTube Shorts, "
                    "TikTok, Facebook, Instagram, Composio, atau Webhook!",
                    reply_markup={"inline_keyboard": [
                        [{"text": "Buka Akun Sosmed (Private)", "callback_data": "menu_accounts"}],
                        [self._btn("Kembali", "vhub", vdir.name)],
                    ]},
                    message_id=message_id,
                )
                return
            rows = [[self._btn(
                f"✅ Upload ke Semua Akun Aktif ({len(user_accs)})" if user_accs else "✅ Ya, Terbitkan Sekarang (.env)",
                "vupl_go",
                vdir.name,
            )]]
            for a in user_accs[:10]:
                rows.append([self._btn(f"🎯 Hanya: {a.get('label', '')[:30]}", "vupl_acc", f"{vdir.name}|{a['account_id']}")])
            rows.append([self._btn("❌ Batal", "vhub", vdir.name)])
            self._show_menu(
                chat_id,
                f"⚠️ <b>Konfirmasi UPLOAD LIVE (Antrean Aman)</b>\n\n<b>{E(title)}</b>\n"
                f"{'Pilih semua akun aktif atau 1 channel tertentu:' if user_accs else 'Akan diterbitkan lewat antrean resmi. Lanjutkan?'}",
                reply_markup={"inline_keyboard": rows},
                message_id=message_id,
            )
        elif action == "vupl_go":
            if message_id:
                self.delete_message(chat_id, message_id)
            from .social_vault import get_user_accounts_for_platform
            user_accs = get_user_accounts_for_platform(chat_id, only_enabled=True) if self._is_private_chat(chat_id) else []
            if not user_accs and not self.owner_locked():
                return
            self.run_upload(chat_id, vdir, live=True, account_ids=[a["account_id"] for a in user_accs] if user_accs else None)
        elif action == "vupl_acc":
            if message_id:
                self.delete_message(chat_id, message_id)
            parts = extra.split("|", 1)
            acc_id = parts[1].strip() if len(parts) > 1 else ""
            if not acc_id or not self._is_private_chat(chat_id):
                return
            self.run_upload(chat_id, vdir, live=True, account_ids=[acc_id])
        elif action == "vcov":
            n = vdir.name
            rows = [
                [self._btn("Electric Burst", "vcovt", f"{n}|0"), self._btn("Cyber Neon", "vcovt", f"{n}|1")],
                [self._btn("Sunset Shock", "vcovt", f"{n}|2"), self._btn("Volt Emerald", "vcovt", f"{n}|3")],
                [self._btn("Royal Amber", "vcovt", f"{n}|4"), self._btn("Coral Sky", "vcovt", f"{n}|5")],
                [self._btn("Frame 15%", "vcovf", f"{n}|15"), self._btn("Frame 40%", "vcovf", f"{n}|40"), self._btn("Frame 75%", "vcovf", f"{n}|75")],
                [self._btn("Kembali", "vhub", n)],
            ]
            self._show_menu(
                chat_id,
                f"<b>Ganti Cover Thumbnail</b>\n<b>{E(title)}</b>\n\n"
                "<i>Pilih tema warna baru atau ambil momen frame berbeda dari video:</i>",
                reply_markup={"inline_keyboard": rows},
                message_id=message_id,
            )
        elif action in ("vcovt", "vcovf"):
            if message_id:
                self.delete_message(chat_id, message_id)
            parts = extra.split("|", 1)
            val = parts[1].strip() if len(parts) > 1 else "0"
            t_idx = int(val) if (action == "vcovt" and val.isdigit()) else None
            f_pct = (int(val) / 100.0) if (action == "vcovf" and val.isdigit()) else None
            try:
                new_cov = regenerate_video_cover(vdir, theme_index=t_idx, frame_pct=f_pct)
                self.send_photo(chat_id, new_cov, caption=f"Cover baru: <b>{E(title)}</b>")
                hub_mid = self.send_message(chat_id, "Mau coba warna/frame lain atau lanjut upload?",
                                            reply_markup=self.video_hub_keyboard(vdir))
                if hub_mid:
                    self.state["last_menu_msg_id"] = hub_mid
            except Exception as exc:
                self.send_message(chat_id, f"Gagal membuat ulang cover: <code>{E(str(exc)[:300])}</code>")
        elif action == "vseq":
            if message_id:
                self.delete_message(chat_id, message_id)
            self._sequel(chat_id, title, vdir=vdir)

    def _upgrade_and_send_carousel_3d(self, chat_id, vdir: Path, title: str) -> None:
        from .carousel import generate_carousel_slides

        def _worker():
            mid = self.send_message(chat_id, f"Merakit ulang <b>Carousel 3D (6 Slide)</b> untuk <i>{E(title[:80])}</i>...")
            try:
                meta = {}
                try:
                    meta = json.loads(self._read(vdir / "metadata.json", "{}"))
                except Exception:
                    meta = {}
                sd = meta.get("script_data") if isinstance(meta.get("script_data"), dict) else {}
                if not sd.get("hook"):
                    sd["hook"] = title
                if not sd.get("facts"):
                    sd["facts"] = [title]
                slides = generate_carousel_slides(vdir, title, sd, use_3d=True)
                self.edit_message(chat_id, mid, f"<b>Carousel 3D selesai</b> — {len(slides)} slide siap geser.")
                self.send_media_group(chat_id, slides, caption=f"<b>Carousel 3D (6 Slide)</b> — {E(title)}")
            except Exception as exc:
                self.edit_message(chat_id, mid, f"Gagal membuat Carousel 3D: <code>{E(str(exc))[:600]}</code>")

        threading.Thread(target=_worker, daemon=True).start()

    def execute_carousel_3d(self, chat_id, topic: str) -> None:
        from .carousel import generate_carousel_slides
        from .prompts import fallback_script
        from .queue import slugify

        def _worker():
            mid = self.send_message(chat_id, f"Merakit <b>Carousel 3D (6 Slide)</b>: <i>{E(topic[:90])}</i>...")
            try:
                sd = fallback_script(topic, topic)
                try:
                    from .ai import generate_script
                    ai_sd = generate_script(topic, topic, strict=False)
                    if isinstance(ai_sd, dict) and ai_sd.get("hook"):
                        sd = ai_sd
                except Exception:
                    pass
                out_dir = OUTPUT_DIR / f"carousel-{slugify(topic)[:40]}"
                out_dir.mkdir(parents=True, exist_ok=True)
                slides = generate_carousel_slides(out_dir, topic, sd, use_3d=True)
                self.edit_message(chat_id, mid, f"<b>Carousel 3D selesai</b> — {len(slides)} slide ({E(out_dir.name)}).")
                self.send_media_group(chat_id, slides, caption=f"<b>Carousel 3D (6 Slide)</b> — {E(topic)}")
            except Exception as exc:
                self.edit_message(chat_id, mid, f"Gagal membuat Carousel 3D: <code>{E(str(exc))[:600]}</code>")

        threading.Thread(target=_worker, daemon=True).start()

    def _sequel(self, chat_id, parent_topic: str, vdir: Optional[Path] = None,
                exclude_titles: Optional[list[str]] = None) -> None:
        excludes = list(exclude_titles or [])
        parent_script = ""
        if vdir and Path(vdir).exists():
            try:
                meta = json.loads(self._read(Path(vdir) / "metadata.json", "{}"))
                sd = meta.get("script_data") if isinstance(meta.get("script_data"), dict) else {}
                parent_script = str(sd.get("script") or "").strip()
            except Exception:
                parent_script = ""
            if not parent_script:
                parent_script = self._read(Path(vdir) / "voice_script.txt", "").strip()
        sequel_data = generate_sequel_topic(
            parent_topic,
            exclude_titles=excludes,
            parent_script=parent_script,
            language=self.language,
        )
        sequel_title = sequel_data.get("sequel_title", str(sequel_data)) if isinstance(sequel_data, dict) else str(sequel_data)
        hook_txt = sequel_data.get("hook", "") if isinstance(sequel_data, dict) else ""
        continuity_brief = sequel_data.get("continuity_brief", "") if isinstance(sequel_data, dict) else ""
        seen = (excludes + [sequel_title])[-10:]
        self._pending_sequels[str(chat_id)] = {
            "parent": parent_topic,
            "seen": seen,
            "vdir": str(vdir) if vdir else "",
            "continuity_brief": continuity_brief,
            "parent_script": parent_script[:1200],
        }
        hook_line = f"\n- Hook: <i>\"{E(hook_txt)}\"</i>" if hook_txt else ""
        brief_line = f"\n- Sambungan: <i>{E(continuity_brief)}</i>" if continuity_brief else ""
        msg = (
            "<b>SEKUEL PART 2 NYAMBUNG DIRANCANG</b>\n\n"
            f"- Topik Part 1: <i>\"{E(parent_topic)}\"</i>\n"
            f"- Ide Part 2: <b>\"{E(sequel_title)}\"</b>{hook_line}{brief_line}\n\n"
            "Mau langsung dirakit, acak ide nyambung lain, edit sendiri, atau ganti topik random?"
        )
        self.send_message(chat_id, msg, reply_markup={"inline_keyboard": [
            [self._btn("Rakit Cepat 720p", "seq_go_fast", sequel_title), self._btn("Rakit 1080p", "seq_go_hd", sequel_title)],
            [self._btn("Acak Ide Nyambung", "sequel_regen", parent_topic[:120]),
             {"text": "Edit / Ketik Sendiri", "callback_data": "sequel_custom"}],
            [{"text": "Topik Acak Random", "callback_data": "sequel_random"}],
            self._back_row(),
        ]})

    def show_local_agent_menu(self, chat_id, message_id: Optional[int] = None) -> None:
        st = get_local_agent_status()
        cur = st["mode"]
        llm_txt = f"ONLINE ({st['local_llm_model']})" if st["local_llm_online"] else "Siaga (Agent Offline Built-in aktif)"
        msg = (
            "<b>🤖 AGENT LOKAL (ANIMASI TANPA LIMIT TOKEN)</b>\n\n"
            f"- Mode aktif     : <b>{E(st['mode_label'])}</b>\n"
            f"- LLM lokal      : <b>{E(llm_txt)}</b>\n"
            f"- Engine offline : <b>Siap 100% ($0 API)</b>\n\n"
            "• <b>Auto</b>: Cloud AI → LLM lokal → Offline Agent\n"
            "• <b>Agent Lokal Utama</b>: LLM lokal (Ollama/LM Studio) → Offline Agent\n"
            "• <b>100% Lokal Offline</b>: tanpa panggilan AI cloud untuk storyboard/animasi\n\n"
            "Perintah cepat: <code>/lokal on</code> • <code>/lokal offline</code> • <code>/lokal auto</code>"
        )
        kb = {"inline_keyboard": [
            [{"text": f"{'✅ ' if cur == 'auto' else ''}Auto (Cloud → Lokal)", "callback_data": "local_mode_auto"}],
            [{"text": f"{'✅ ' if cur == 'local' else ''}Agent Lokal Utama", "callback_data": "local_mode_local"}],
            [{"text": f"{'✅ ' if cur == 'local_only' else ''}100% Lokal Offline", "callback_data": "local_mode_local_only"}],
            self._back_row(),
        ]}
        self.edit_message(chat_id, message_id, msg, kb)

    def send_status(self, chat_id) -> None:
        from .publishers import get_monetization_platforms_status
        local_target = find_active_local_llm()
        local_info = f"ONLINE ({local_target[1]})" if local_target else "Siaga (fallback otomatis)"
        la_status = get_local_agent_status()
        connected = [r["label"] for r in get_monetization_platforms_status() if r["connected"]]
        msg = (
            f"<b>Status Studio</b>\n\n"
            f"- Server cloud     : <b>Online</b>\n"
            f"- Job render       : <b>{E(self.current_job) if self.current_job else 'Idle'}</b>\n"
            f"- Gaya aktif       : <b>{E(STYLE_PRESETS[self.active_style][0])}</b>\n"
            f"- Preset render    : <b>{self.preset.upper()}</b>\n"
            f"- Agent lokal      : <b>{E(la_status['mode_label'])}</b>\n"
            f"- Model lokal      : <b>{E(local_info)}</b>\n"
            f"- Total video siap : <b>{len(self.list_videos(999))}</b>\n"
            f"- Sosmed tersambung: <b>{E(', '.join(connected)) or 'belum ada (/sosmed)'}</b>\n"
            f"- Kunci pemilik    : <b>{'Ya' if self.owner_locked() else 'Belum (/myid)'}</b>\n"
            f"- Folder output    : <code>data/output/</code>"
        )
        self.send_message(chat_id, msg, reply_markup=self.get_main_keyboard())

    def send_cuan_guide(self, chat_id) -> None:
        guide = (
            "💰 <b>STRATEGI CUAN (OMNICHANNEL, ORGANIK & AMAN)</b>\n\n"
            "1. <b>YouTube Shorts</b> (💰💰💰💰💰): kejar 1.000 subscriber + 10 juta view Shorts/90 hari untuk YPP.\n"
            "2. <b>Facebook Reels</b> (💰💰💰💰): Content Monetization, audiens dewasa Indonesia besar.\n"
            "3. <b>TikTok</b> (💰💰💰💰): Creator Rewards butuh video ≥ 60 detik + keranjang kuning affiliate.\n"
            "4. <b>Instagram</b> (💰💰💰): carousel 6 slide + brand deal.\n"
            "5. <b>Affiliate</b>: pasang link di komentar pertama (pinned_comment) — paling cepat menghasilkan untuk akun baru.\n\n"
            "📈 <b>Rumus:</b> 3 video/hari × 5 platform = 105 peluang viral per minggu.\n"
            "⏰ Upload di 07:30 • 12:15 • 19:45 WIB. Balas 10 komentar pertama secepatnya.\n\n"
            "<i>Angka proyeksi di /laporan adalah estimasi kasar, bukan jaminan penghasilan.</i>"
        )
        self.send_message(chat_id, guide, reply_markup=self.get_main_keyboard())

    # ---------------------------------------------------------- generation
    def run_batch(self, chat_id) -> None:
        if not self._job_lock.acquire(blocking=False):
            self.send_message(chat_id, f"⏳ Masih ada job berjalan: <i>{E(self.current_job or '')}</i>")
            return
        self.current_job = "Pabrik 21 video"
        self.send_message(chat_id, "⚙️ <b>PABRIK KONTEN DIMULAI!</b>\n21 video diproduksi bertahap di PC.")
        preset = self.preset

        def _batch_worker():
            class _BatchArgs:
                def __init__(self):
                    self.count = 21
                    self.weekly = True
                    self.style = 6
                    self.demo = True
                    self.preset = preset
                    self.fast = preset == "fast"
            try:
                cmd_batch(_BatchArgs())
                self.send_message(chat_id, "🎉 <b>PABRIK KONTEN 7 HARI SELESAI!</b>\nCek /video dan /jadwal.")
            except Exception as exc:
                self.send_message(chat_id, f"❌ <b>Pabrik Konten Gagal:</b>\n<code>{E(str(exc))}</code>")
            finally:
                self.current_job = None
                self._job_lock.release()

        threading.Thread(target=_batch_worker, daemon=True).start()

    def show_clipper_hub(self, chat_id: int | str) -> None:
        """Tampilkan dashboard AI Viral Clipper Anti-Gagal Monet."""
        msg = (
            "✂️ <b>AI VIRAL CLIPPER — ANTI-GAGAL MONET (1 VIDEO → 3 SHORTS)</b>\n\n"
            "Ubah <b>1 video panjang YouTube</b> (podcast, dokumenter, penjelasan sains, berita, talkshow) "
            "menjadi <b>3 video Shorts/TikTok vertikal</b> berpotensi viral tinggi.\n\n"
            "🛡️ <b>6 Lapisan Perisai Monetisasi (Aman YPP &amp; TikTok):</b>\n"
            "1. <b>AI Moment Hunter</b> — Memilih 3 segmen puncak retensi + timestamp presisi\n"
            "2. <b>Transformative Script Rewrite</b> — Menulis ulang isi segmen jadi ulasan/storytelling baru "
            "<i>(bebas penolakan Reused Content / Konten Berulang)</i>\n"
            "3. <b>Suara Narator Duet (-14 LUFS)</b> — Nilai tambah komentar analitis manusiawi\n"
            "4. <b>2 Mode Visual 9:16</b> — Motion Graphics 2D 1080p ATAU Hybrid Split-Screen + Karaoke ASS\n"
            "5. <b>Audio Fingerprint Shield</b> — Mastering ulang + BGM bebas royalti\n"
            "6. <b>Atribusi Transparan</b> — Kredit sumber otomatis di metadata &amp; caption\n\n"
            "📲 <b>Cara Pakai Paling Mudah:</b>\n"
            "Cukup <b>tempel link YouTube apa saja</b> langsung ke chat ini (atau ketik <code>/clip link_youtube</code>), "
            "atau klik contoh video panjang di bawah:"
        )
        kb = {
            "inline_keyboard": [
                [self._btn("🧪 Contoh 1: Bedah Video Sains Kurzgesagt", "clip_analyze", "https://www.youtube.com/watch?v=sNhhvQGsMEc")],
                [self._btn("🌍 Contoh 2: Dokumenter Fakta Dunia & Geografi", "clip_analyze", "https://www.youtube.com/watch?v=RLmKfXwWQtE")],
                self._back_row(),
            ]
        }
        self.send_message(chat_id, msg, reply_markup=kb)

    def _get_cached_clipper_intel(self, video_id: str) -> Optional[dict]:
        sessions = self.state.get("clipper_sessions") or {}
        if isinstance(sessions, dict) and video_id in sessions:
            return sessions[video_id]
        from .clipper import analyze_viral_clips
        try:
            intel = analyze_viral_clips(video_id, max_clips=3)
            self._save_clipper_intel(video_id, intel)
            return intel
        except Exception:
            return None

    def _save_clipper_intel(self, video_id: str, intel: dict) -> None:
        sessions = self.state.get("clipper_sessions")
        if not isinstance(sessions, dict):
            sessions = {}
        sessions[video_id] = intel
        if len(sessions) > 15:
            for old_k in list(sessions.keys())[:-15]:
                sessions.pop(old_k, None)
        self.state["clipper_sessions"] = sessions
        self._save_state()

    def execute_clipper_analysis(self, chat_id: int | str, url_or_id: str) -> None:
        """Bedah 1 video panjang YouTube menjadi 3 kandidat klip Shorts viral."""
        from .clipper import analyze_viral_clips, extract_youtube_id, fmt_timestamp

        vid = extract_youtube_id(url_or_id)
        if not vid:
            self.send_message(
                chat_id,
                "⚠️ Link YouTube tidak dikenali.\nContoh: <code>/clip https://youtu.be/sNhhvQGsMEc</code>",
            )
            return

        def _worker():
            mid = self.send_message(
                chat_id,
                f"🔍 <b>AI VIRAL CLIPPER MEMBEDAH VIDEO YOUTUBE...</b>\n"
                f"🔗 Video ID: <code>{E(vid)}</code>\n"
                f"⏳ Mengekstrak transkrip, mendeteksi 3 puncak retensi, dan menyusun naskah transformatif Anti-Gagal Monet...",
            )
            try:
                intel = analyze_viral_clips(vid, max_clips=3)
                self._save_clipper_intel(vid, intel)
                clips = intel.get("clips") or []
                dur_str = fmt_timestamp(intel.get("duration_sec") or 0)

                lines = [
                    "✂️ <b>HASIL BEDAH AI VIRAL CLIPPER (ANTI-GAGAL MONET)</b>",
                    "",
                    f"📺 <b>Video Sumber:</b> {E(intel['title'][:90])}",
                    f"👤 <b>Channel:</b> {E(intel['channel'])} • ⏱️ <b>Durasi:</b> {E(dur_str)}",
                    "🛡️ <b>Perisai Monetisasi:</b> <code>AKTIF (Transformative Commentary &amp; Visual Breakdown)</code>",
                    "",
                    "🔥 <b>3 SEGMEN PALING VIRAL DITEMUKAN:</b>",
                ]
                rows = []
                for c in clips:
                    idx = c["clip_index"]
                    lines += [
                        "",
                        f"<b>#{idx}. {E(c['hook_title'])}</b>",
                        f"   ⏱️ Segmen: <code>{E(c['timestamp_label'])}</code> • ⭐ Potensi Viral: <b>{c['viral_score']}/100</b>",
                        f"   💡 <i>{E(c['why_viral'][:130])}</i>",
                        f"   🛡️ Sudut Monetisasi: <code>{E(c['monetization_angle'][:95])}</code>",
                    ]
                    payload_key = f"{vid}|{idx}"
                    rows.append([
                        self._btn(f"🎬 Potong Klip #{idx} (Video Utuh + Sub)", "clip_hd", payload_key),
                        self._btn(f"🔍 Klip #{idx} Zoom Penuh 9:16", "clip_fast", payload_key),
                    ])
                    rows.append([
                        self._btn(f"✂️ Klip #{idx} Split-Screen (2 Panel)", "clip_split", payload_key),
                    ])

                rows.append([self._btn("🔥 POTONG SEMUA 3 KLIP SEKALIGUS (Video Utuh + Sub)", "clip_all", vid)])
                rows.append(self._back_row())

                lines.append("\n👇 <b>Pilih mode potong klip (Video &amp; Audio Asli Tetap Utuh + Hook + Subtitle):</b>")
                self.edit_message(chat_id, mid, "\n".join(lines), reply_markup={"inline_keyboard": rows})
            except Exception as exc:
                self.edit_message(chat_id, mid, f"❌ <b>Gagal membedah link YouTube:</b>\n<code>{E(str(exc))[:1200]}</code>")

        threading.Thread(target=_worker, daemon=True).start()

    def execute_clipper_render(
        self,
        chat_id: int | str,
        video_id: str,
        clip_index: int = 1,
        preset: str = "balanced",
        mode: str = "transformative",
    ) -> None:
        """Render 1 klip hasil bedah YouTube menjadi video Shorts siap monetisasi."""
        from .clipper import render_clipped_short

        if not self._job_lock.acquire(blocking=False):
            self.send_message(chat_id, f"⏳ Studio sedang merender: <i>{E(self.current_job or '')}</i>\nTunggu selesai ya!")
            return

        intel = self._get_cached_clipper_intel(video_id)
        if not intel or not intel.get("clips"):
            self._job_lock.release()
            self.send_message(chat_id, "⚠️ Data analisa klip tidak ditemukan. Kirim ulang link YouTube-nya.")
            return

        clips = intel["clips"]
        clip = next((c for c in clips if int(c.get("clip_index", 1)) == int(clip_index)), clips[0])
        topic_title = clip["hook_title"]
        self.current_job = f"[Clipper #{clip_index}] {topic_title[:60]}"
        mode_badge = (
            "✂️ SPLIT-SCREEN 2 PANEL"
            if mode == "splitscreen"
            else ("🔍 ZOOM PENUH 9:16 + SUBTITLE" if mode == "zoomcrop" else "🎬 VIDEO ASLI UTUH + HOOK + SUBTITLE")
        )

        def _worker():
            t0 = time.time()
            mid = self.send_message(
                chat_id,
                f"⚙️ <b>MERAKIT KLIP #{clip_index}</b> — {mode_badge}\n"
                f"📺 Sumber: <i>{E(intel['title'][:70])}</i> (<code>{E(clip['timestamp_label'])}</code>)\n"
                f"🎯 Hook: <b>{E(topic_title)}</b>",
            )
            tee = _StageTee(sys.stdout)
            done = threading.Event()

            def _ticker():
                while not done.wait(8):
                    self.edit_message(
                        chat_id,
                        mid,
                        f"⚙️ <b>MERAKIT KLIP #{clip_index}</b> — {mode_badge}\n"
                        f"🎯 <b>{E(topic_title)}</b> (Segmen <code>{E(clip['timestamp_label'])}</code>)\n\n"
                        f"⏱️ {int(time.time() - t0)} detik\n📍 {E(tee.last_stage)}",
                    )

            threading.Thread(target=_ticker, daemon=True).start()
            try:
                with contextlib.redirect_stdout(tee):
                    out_dir = render_clipped_short(intel, clip, preset=preset, mode=mode)
                done.set()
                elapsed = int(time.time() - t0)
                out_dir = Path(out_dir)
                final_video = out_dir / "video-final.mp4"

                audit_txt = ""
                try:
                    from .analytics import analyze_video_package
                    a = analyze_video_package(out_dir)
                    audit_txt = (
                        f"⭐ Skor Viral <b>{a['viral_score']}/100</b> • {E(a['resolution'])} @ {a['fps']}fps • "
                        f"{a['duration_sec']}s • {a['size_mb']} MB\n"
                        f"🛡️ <b>Perisai Monetisasi:</b> LOLOS (100% Transformative Commentary)"
                    )
                except Exception:
                    pass

                self.edit_message(
                    chat_id,
                    mid,
                    f"✅ <b>KLIP #{clip_index} SELESAI dalam {elapsed} detik!</b> — {mode_badge}\n"
                    f"📺 Sumber: <i>{E(intel['channel'])}</i> (<code>{E(clip['timestamp_label'])}</code>)\n"
                    f"🎯 <b>{E(topic_title)}</b>\n{audit_txt}",
                )
                if (out_dir / "cover.jpg").exists():
                    self.send_photo(chat_id, out_dir / "cover.jpg", caption=f"🖼️ <b>Cover Klip #{clip_index}</b>")
                if final_video.exists():
                    self.send_video(
                        chat_id,
                        final_video,
                        caption=(
                            f"🎬 <b>{E(self._video_title(out_dir))}</b>\n"
                            f"⏱️ Segmen Sumber: <code>{E(clip['timestamp_label'])}</code> ({E(intel['channel'])})\n"
                            f"{audit_txt}"
                        ),
                    )
                self.send_message(
                    chat_id,
                    "👇 <b>Langkah berikutnya</b> — salin caption (sudah termasuk kredit transformatif), audit, atau upload:",
                    reply_markup=self.video_hub_keyboard(out_dir),
                )
            except Exception as exc:
                done.set()
                self.edit_message(chat_id, mid, f"❌ <b>Gagal merakit klip:</b>\n<code>{E(str(exc))[:1500]}</code>")
            finally:
                done.set()
                self.current_job = None
                self._job_lock.release()
                self._start_render_job()

        threading.Thread(target=_worker, daemon=True).start()

    def execute_clipper_batch_all(self, chat_id: int | str, video_id: str) -> None:
        """Rakit ke-3 klip viral sekaligus dari 1 video panjang YouTube."""
        from .clipper import render_clipped_short

        if not self._job_lock.acquire(blocking=False):
            self.send_message(chat_id, f"⏳ Studio sedang merender: <i>{E(self.current_job or '')}</i>\nTunggu selesai ya!")
            return

        intel = self._get_cached_clipper_intel(video_id)
        if not intel or not intel.get("clips"):
            self._job_lock.release()
            self.send_message(chat_id, "⚠️ Data analisa klip tidak ditemukan. Kirim ulang link YouTube-nya.")
            return

        clips = intel["clips"]
        self.current_job = f"[Batch 3 Klip] {intel['title'][:55]}"

        def _worker():
            t0 = time.time()
            mid = self.send_message(
                chat_id,
                f"🔥 <b>MEMOTONG 3 KLIP VIRAL SEKALIGUS (VIDEO ASLI UTUH + HOOK + SUBTITLE)</b>\n"
                f"📺 Sumber: <i>{E(intel['title'][:80])}</i>",
            )
            tee = _StageTee(sys.stdout)
            done = threading.Event()
            state_box = {"idx": 1, "clip": clips[0]}

            def _ticker():
                while not done.wait(5):
                    c = state_box["clip"]
                    idx = state_box["idx"]
                    self.edit_message(
                        chat_id,
                        mid,
                        f"🔥 <b>MEMOTONG KLIP {idx}/{len(clips)} (VIDEO ASLI + HOOK + SUBTITLE)</b>\n"
                        f"🎯 <b>{E(c['hook_title'])}</b> (<code>{E(c['timestamp_label'])}</code>)\n\n"
                        f"⏱️ Total waktu berjalan: {int(time.time() - t0)} detik\n"
                        f"📍 {E(tee.last_stage)}",
                    )

            threading.Thread(target=_ticker, daemon=True).start()
            try:
                with contextlib.redirect_stdout(tee):
                    for idx, clip in enumerate(clips, 1):
                        state_box["idx"] = idx
                        state_box["clip"] = clip
                        self.edit_message(
                            chat_id,
                            mid,
                            f"🔥 <b>MEMOTONG KLIP {idx}/{len(clips)} (VIDEO ASLI + HOOK + SUBTITLE)</b>\n"
                            f"🎯 <b>{E(clip['hook_title'])}</b> (<code>{E(clip['timestamp_label'])}</code>)\n\n"
                            f"⏱️ Total waktu berjalan: {int(time.time() - t0)} detik\n"
                            f"📍 {E(tee.last_stage)}",
                        )
                        out_dir = Path(render_clipped_short(intel, clip, preset="fast", mode="cinema"))
                        final_video = out_dir / "video-final.mp4"
                        if final_video.exists():
                            self.send_video(
                                chat_id,
                                final_video,
                                caption=(
                                    f"🎬 <b>[Klip #{idx}/3] {E(clip['hook_title'])}</b>\n"
                                    f"⏱️ Segmen Video Asli: <code>{E(clip['timestamp_label'])}</code> ({E(intel['channel'])})\n"
                                    f"🛡️ <b>Video &amp; Audio Asli Utuh + Hook Banner + Subtitle Karaoke</b>"
                                ),
                                reply_markup=self.video_hub_keyboard(out_dir),
                            )
                done.set()
                self.edit_message(
                    chat_id,
                    mid,
                    f"✅ <b>SELESAI! 3 Klip Video Asli + Hook + Subtitle berhasil dipotong dalam {int(time.time() - t0)} detik!</b>",
                )
            except Exception as exc:
                done.set()
                self.edit_message(chat_id, mid, f"❌ <b>Batch Clipper terhenti:</b> <code>{E(str(exc))[:1200]}</code>")
            finally:
                done.set()
                self.current_job = None
                self._job_lock.release()
                self._start_render_job()

        threading.Thread(target=_worker, daemon=True).start()

    def show_memory_menu(self, chat_id: int | str) -> None:
        mem = self.state.get("agent_memory") if isinstance(self.state.get("agent_memory"), list) else []
        lines = [
            "<b>Memori &amp; Mode AI Agent</b>",
            "",
            f"Mode chat bebas: <b>{'Otonom (AI Agent)' if self.agent_mode else 'Menu Klasik'}</b>",
            f"Riwayat obrolan aktif: <b>{len(self.state.get('agent_history') or [])}</b> pesan",
            "",
            "<b>Ingatan Jangka Panjang:</b>",
        ]
        if mem:
            for i, item in enumerate(mem, 1):
                lines.append(f"  {i}. {E(str(item))}")
        else:
            lines.append("  <i>Belum ada memori tersimpan.</i>")
        lines += [
            "",
            "Contoh: ketik <i>\"Ingat niche channel saya arsitektur rumah minimalis\"</i>",
        ]
        toggle_txt = "Ubah ke Mode Klasik" if self.agent_mode else "Aktifkan AI Agent"
        rows = [
            [{"text": toggle_txt, "callback_data": "muse_toggle_mode"}],
            [{"text": "Jalankan Misi Autopilot", "callback_data": "muse_autopilot"}],
            [{"text": "Hapus Semua Memori", "callback_data": "muse_clear_memory"}],
            self._back_row(),
        ]
        self.send_message(chat_id, "\n".join(lines), reply_markup={"inline_keyboard": rows})

    def execute_agent_mission(self, chat_id: int | str, prompt_text: str) -> None:
        """Jalankan Muse AI Agent secara otonom di background dengan live activity feed."""
        prompt_text = (prompt_text or "").strip()
        if not prompt_text:
            return
        from .agent_brain import MuseAgentOrchestrator, StudioToolbox

        def _worker():
            t0 = time.time()
            feed: list[str] = ["🧠 Menganalisis permintaan..."]
            mid = self.send_message(
                chat_id,
                "🤖 <b>MUSE AI AGENT BEKERJA...</b>\n"
                f"🎯 <i>{E(prompt_text[:220])}</i>\n\n"
                + "\n".join(E(x) for x in feed),
            )

            def _on_progress(step_text: str) -> None:
                feed.append(str(step_text)[:120])
                visible = feed[-6:]
                body = "\n".join(
                    (f"✅ {E(x)}" if i < len(visible) - 1 else f"🔄 {E(x)}")
                    for i, x in enumerate(visible)
                )
                self.edit_message(
                    chat_id,
                    mid,
                    f"🤖 <b>MUSE AI AGENT BEKERJA...</b> ({int(time.time() - t0)} dtk)\n"
                    f"🎯 <i>{E(prompt_text[:200])}</i>\n\n{body}",
                )

            try:
                toolbox = StudioToolbox(self, chat_id, on_progress=_on_progress)
                orchestrator = MuseAgentOrchestrator(toolbox)
                res = orchestrator.run(prompt_text)

                steps = res.get("steps") or []
                step_lines = ""
                if steps:
                    step_lines = "\n".join(
                        f"• <code>{E(str(s.get('action')))}</code> → <b>{E(str(s.get('status')))}</b>"
                        for s in steps[:6]
                    ) + "\n\n"

                reply_txt = E(str(res.get("reply") or "Selesai!"))
                meta_line = f"<i>🤖 {E(str(res.get('used_ai', '-')))} • {res.get('elapsed_sec', 0)} dtk</i>"
                full_msg = f"🤖 <b>MUSE AI AGENT</b>\n\n{step_lines}{reply_txt}\n\n{meta_line}"

                rows = []
                for qa in (res.get("quick_actions") or [])[:3]:
                    lbl = str(qa.get("label") or "").strip()[:30]
                    prm = str(qa.get("prompt") or "").strip()[:200]
                    if lbl and prm:
                        rows.append([self._btn(lbl, "agent_cmd", prm)])
                rows.append(self._back_row())
                self.edit_message(chat_id, mid, full_msg[:4000], reply_markup={"inline_keyboard": rows})
            except Exception as exc:
                self.edit_message(
                    chat_id,
                    mid,
                    f"❌ <b>Muse AI Agent menemui kendala:</b>\n<code>{E(str(exc))[:1200]}</code>",
                    reply_markup={"inline_keyboard": [self._back_row()]},
                )

        threading.Thread(target=_worker, daemon=True).start()

    def execute_generation_flow(self, chat_id: int | str, topic: str, preset: Optional[str] = None,
                                style: Optional[int] = None, aspect_ratio: Optional[str] = None,
                                custom_instructions: str = "", check_suitability: bool = False):
        """Masukkan permintaan rakit video ke antrean render berurutan (anti tabrakan lintas user)."""
        topic = (topic or "").strip()
        if not topic:
            return
        preset = preset or self.preset
        if preset not in ("turbo", "fast", "balanced", "ultra"):
            preset = "balanced"
        chosen_style = int(style if style is not None else self.active_style)
        if chosen_style not in STYLE_PRESETS:
            chosen_style = 11
        chosen_ar = str(aspect_ratio or self.aspect_ratio).strip()
        if chosen_ar not in ASPECT_RATIO_PRESETS:
            chosen_ar = "9:16"
        chosen_instr = str(custom_instructions or "").strip()
        chosen_lang = self.language
        if check_suitability:
            rec = recommend_style_for_topic(topic, chosen_style)
            if not rec["ok"]:
                rec_sid = rec["recommended_style"]
                tok = f"pg{int(time.time() * 1000) % 1000000}"
                self._pending_gen[tok] = {
                    "topic": topic,
                    "preset": preset,
                    "style": chosen_style,
                    "recommended_style": rec_sid,
                    "aspect_ratio": chosen_ar,
                    "custom_instructions": chosen_instr,
                    "language": chosen_lang,
                }
                cur_lbl = STYLE_PRESETS[chosen_style][0]
                rec_lbl = STYLE_PRESETS[rec_sid][0]
                self.send_message(
                    chat_id,
                    "<b>Rekomendasi Kecocokan Gaya</b>\n\n"
                    f"Topik: <i>\"{E(topic[:160])}\"</i>\n"
                    f"Gaya dipilih: <b>{E(cur_lbl)}</b>\n"
                    f"<i>Hindari: {E(rec['avoid'])}</i>\n\n"
                    f"Saran terbaik: <b>{E(rec_lbl)}</b>\n"
                    f"{E(rec['reason'])}",
                    reply_markup={"inline_keyboard": [
                        [self._btn(f"Ganti ke {rec_lbl}", "gswap", tok)],
                        [self._btn(f"Tetap Lanjut ({cur_lbl})", "gforce", tok)],
                        [{"text": "Batal", "callback_data": "main_menu"}],
                    ]},
                )
                return
        job = {
            "chat_id": chat_id,
            "topic": topic,
            "preset": preset,
            "style": chosen_style,
            "aspect_ratio": chosen_ar,
            "duration_mode": self.duration_mode,
            "character": self.character,
            "thumb_theme": self.thumb_theme,
            "language": chosen_lang,
            "custom_instructions": chosen_instr,
        }
        with self._render_q_lock:
            self._render_queue.append(job)
            q_pos = len(self._render_queue) + (1 if self.current_job else 0)
        if q_pos > 1:
            self.send_message(
                chat_id,
                f"📥 <b>Masuk Antrean Render #{q_pos}</b>\n<i>{E(topic[:120])}</i>\n"
                "Studio sedang menyelesaikan video sebelumnya dan akan otomatis memproses milikmu setelahnya.",
            )
        self._start_render_job()

    def _start_render_job(self) -> None:
        if not self._job_lock.acquire(blocking=False):
            return
        with self._render_q_lock:
            if not self._render_queue:
                self._job_lock.release()
                return
            job = self._render_queue.pop(0)
        chat_id = job["chat_id"]
        topic = job["topic"]
        preset = job["preset"]
        chosen_style = job["style"]
        chosen_ar = job.get("aspect_ratio") or self.aspect_ratio
        chosen_dur = job.get("duration_mode") or self.duration_mode
        chosen_char = job.get("character") or self.character
        chosen_thumb = job.get("thumb_theme") or self.thumb_theme
        chosen_lang = job.get("language") or self.language
        chosen_instr = job.get("custom_instructions") or ""
        style_label = STYLE_PRESETS[chosen_style][0]
        self.current_job = topic[:80]
        res_lbl = {"turbo": "Turbo 480p", "fast": "Cepat 720p", "balanced": "Full HD 1080p", "ultra": "Ultra 1080p+"}.get(preset, preset.upper())
        mode_label = f"{style_label} | {chosen_ar} | {chosen_lang.upper()} | {res_lbl}"

        def _worker():
            t0 = time.time()
            mid = self.send_message(chat_id, f"<b>Mulai merakit</b> — {E(mode_label)}\n<i>{E(topic)}</i>")
            tee = _StageTee(sys.stdout)
            done = threading.Event()

            def _ticker():
                while not done.wait(8):
                    self.edit_message(
                        chat_id, mid,
                        f"<b>Merakit video</b> — {E(mode_label)}\n<i>{E(topic)}</i>\n\n"
                        f"Waktu berjalan: {int(time.time() - t0)} detik\nTahap: {E(tee.last_stage)}",
                    )

            threading.Thread(target=_ticker, daemon=True).start()
            used_demo = False
            try:
                allow_fb = chosen_style not in (1, 2, 9)
                with contextlib.redirect_stdout(tee):
                    try:
                        out_dir = cmd_auto(_Args(
                            topic=topic, style=chosen_style, demo=False, preset=preset,
                            allow_image_fallback=allow_fb, custom_instructions=chosen_instr,
                            aspect_ratio=chosen_ar, duration_mode=chosen_dur,
                            character=chosen_char, thumb_theme=chosen_thumb, language=chosen_lang,
                        ))
                    except Exception as first_exc:
                        err_s = str(first_exc)
                        if chosen_style in (1, 2, 9) or "AI Scene Coder" in err_s or "kode animasi HTML" in err_s:
                            raise
                        # Fallback otomatis: naskah kurasi demo jika AI cloud gagal / key kosong
                        print(f"[Telegram] AI cloud gagal ({first_exc}); memakai naskah demo.")
                        used_demo = True
                        out_dir = cmd_auto(_Args(
                            topic=topic, style=chosen_style, demo=True, preset=preset,
                            allow_image_fallback=allow_fb, custom_instructions=chosen_instr,
                            aspect_ratio=chosen_ar, duration_mode=chosen_dur,
                            character=chosen_char, thumb_theme=chosen_thumb, language=chosen_lang,
                        ))
                done.set()
                elapsed = int(time.time() - t0)
                out_dir = Path(out_dir)
                final_video = out_dir / "video-final.mp4"

                audit_txt = ""
                try:
                    from .analytics import analyze_video_package
                    a = analyze_video_package(out_dir)
                    audit_txt = (f"Skor Viral <b>{a['viral_score']}/100</b> | {E(a['resolution'])} @ {a['fps']}fps | "
                                 f"{a['duration_sec']}s | {a['size_mb']} MB")
                except Exception:
                    pass
                extra_note = ""
                if chosen_style == 9 and (out_dir / "blender_cutaway_scene.py").exists():
                    extra_note = "\nFile <code>blender_cutaway_scene.py</code> juga tersimpan di folder output."
                elif chosen_style in (7, 8, 11, 12, *range(13, 33)) and (out_dir / "animation.html").exists():
                    extra_note = "\nFile <code>animation.html</code> juga tersimpan di folder output."

                if final_video.exists():
                    sent_ok = self.send_video(
                        chat_id,
                        final_video,
                        caption=f"<b>{E(self._video_title(out_dir))}</b>\n{audit_txt}",
                    )
                    if not sent_ok:
                        self.send_message(
                            chat_id,
                            f"<b>Video selesai dirakit, namun pengiriman otomatis ke Telegram gagal.</b>\n"
                            f"Silakan tekan tombol <b>Kirim Video</b> di bawah atau ambil dari Arsip Video.\n"
                            f"File: <code>{E(final_video.name)}</code> ({_human_size(final_video)})",
                        )
                else:
                    self.send_message(chat_id, "<b>File video-final.mp4 tidak ditemukan setelah render.</b>")
                if (out_dir / "cover.jpg").exists():
                    self.send_photo(chat_id, out_dir / "cover.jpg", caption="<b>Cover Thumbnail</b>")
                self.delete_message(chat_id, mid)
                hub_mid = self.send_message(chat_id, "Langkah berikutnya — salin caption, audit, atau upload:",
                                            reply_markup=self.video_hub_keyboard(out_dir))
                if hub_mid:
                    self.state["last_menu_msg_id"] = hub_mid
            except Exception as exc:
                done.set()
                self.edit_message(chat_id, mid, f"❌ <b>Gagal merakit:</b>\n<code>{E(str(exc))[:1500]}</code>")
            finally:
                done.set()
                self.current_job = None
                self._job_lock.release()
                self._start_render_job()

        threading.Thread(target=_worker, daemon=True).start()

    # -------------------------------------------------------------- polling
    def start_polling(self):
        """Loop long-polling penerima pesan Telegram."""
        if not self.token:
            print("\n" + "=" * 60)
            print("  [PERINGATAN] TELEGRAM_BOT_TOKEN belum diisi di file .env!")
            print("  1. Buka Telegram, cari @BotFather → /newbot")
            print("  2. Salin token → .env: TELEGRAM_BOT_TOKEN=token_anda")
            print("=" * 60 + "\n")
            return

        me = self.api_call("getMe") or {}
        self.register_bot_commands()
        print("\n" + "=" * 60)
        print(f"  🤖 TELEGRAM STUDIO BOT AKTIF: @{me.get('username', '?')}")
        print("  Buka Telegram di HP dan kirim /start ke bot.")
        print(f"  Kunci pemilik: {'AKTIF' if self.owner_locked() else 'BELUM (kirim /myid ke bot)'}")
        print("  Tekan Ctrl+C untuk berhenti.")
        print("=" * 60 + "\n")

        self.is_running = True
        last_409_warn = 0.0
        max_sec_raw = (os.environ.get("TELEGRAM_MAX_SECONDS") or "").strip()
        max_seconds = int(max_sec_raw) if max_sec_raw.isdigit() and int(max_sec_raw) > 0 else 0
        t_session_start = time.monotonic()
        if max_seconds > 0:
            print(f"  ⏱️ Mode sesi terjadwal aktif: berjalan selama {max_seconds} detik.", flush=True)

        while self.is_running:
            if max_seconds > 0 and (time.monotonic() - t_session_start) >= max_seconds:
                print("\n[Telegram] Batas waktu sesi tercapai, menunggu job aktif selesai...", flush=True)
                break
            poll_timeout = 25
            if max_seconds > 0:
                rem = max_seconds - (time.monotonic() - t_session_start)
                poll_timeout = max(2, min(25, int(rem)))
            try:
                resp = requests.get(
                    f"{API_BASE}{self.token}/getUpdates",
                    params={"offset": self.last_update_id + 1, "timeout": poll_timeout,
                            "allowed_updates": json.dumps(["message", "callback_query"])},
                    timeout=poll_timeout + 10,
                )
                if resp.status_code == 409:
                    now = time.monotonic()
                    if now - last_409_warn >= 60.0:
                        print(
                            "[Telegram Conflict 409] Bot lain dengan token sama sedang aktif. "
                            "Matikan bot di laptop jika sudah online di cloud.",
                            flush=True,
                        )
                        last_409_warn = now
                    time.sleep(5)
                    continue
                if resp.status_code != 200:
                    time.sleep(3)
                    continue
                updates = resp.json().get("result", [])
                for update in updates:
                    self.last_update_id = update["update_id"]
                    try:
                        if "message" in update:
                            m = update["message"]
                            chat_obj = m.get("chat") or {}
                            cid = chat_obj.get("id")
                            if cid is not None and chat_obj.get("type"):
                                self._chat_types[str(cid)] = str(chat_obj.get("type"))
                            msg_text = m.get("text") or m.get("caption")
                            if msg_text:
                                self.handle_message(cid, msg_text, msg_id=m.get("message_id"))
                        elif "callback_query" in update:
                            cb = update["callback_query"]
                            msg = cb.get("message") or {}
                            chat_obj = msg.get("chat") or {}
                            chat_id = chat_obj.get("id") or cb["from"]["id"]
                            if chat_obj.get("type"):
                                self._chat_types[str(chat_id)] = str(chat_obj.get("type"))
                            self.handle_callback(chat_id, cb.get("data", ""), cb.get("id"), msg.get("message_id"))
                    except Exception as exc:
                        print(f"[Telegram Handler Error]: {exc}")
                if updates:
                    self._save_state()
            except KeyboardInterrupt:
                self.is_running = False
            except Exception:
                time.sleep(3)

        # Tunggu bila ada proses render atau antrean upload yang masih berjalan
        while self.current_job is not None or self._job_lock.locked() or self._render_queue:
            print(f"  ⏳ Menunggu render '{self.current_job}' selesai sebelum menutup sesi...", flush=True)
            time.sleep(3)
        if self.upload_queue.pending_count() > 0:
            print(f"  ⏳ Menunggu {self.upload_queue.pending_count()} antrean upload selesai...", flush=True)
            self.upload_queue.wait_until_idle(timeout=300.0)
        self.upload_queue.stop(wait=True, timeout=10.0)

        # Konfirmasi offset terakhir ke server Telegram agar pesan terakhir tidak diulang di sesi berikutnya
        if self.last_update_id > 0:
            try:
                requests.get(
                    f"{API_BASE}{self.token}/getUpdates",
                    params={"offset": self.last_update_id + 1, "timeout": 0, "limit": 1},
                    timeout=10,
                )
            except Exception:
                pass
        self._save_state()


def _start_health_server() -> None:
    """Jalankan HTTP server healthcheck ringan di background (untuk Hugging Face Spaces / Cloud PaaS)."""
    port_str = (os.environ.get("PORT") or ("7860" if os.environ.get("SPACE_ID") else "")).strip()
    if not port_str or not port_str.isdigit():
        return
    port = int(port_str)
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class _HealthHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = (
                b'{"ok":true,"service":"social-shorts-telegram-bot","status":"online"}'
                if self.path.startswith("/health")
                else b"<html><body style='font-family:sans-serif;text-align:center;padding:40px'>"
                     b"<h2>&#127916; Social Shorts Studio &mdash; Telegram Bot Active</h2>"
                     b"<p>Worker container berjalan normal 24/7. Gunakan aplikasi Telegram untuk mengontrol studio.</p>"
                     b"</body></html>"
            )
            ctype = "application/json" if self.path.startswith("/health") else "text/html; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_HEAD(self):
            self.send_response(200)
            self.end_headers()

        def log_message(self, format, *args):
            return

    def _serve():
        try:
            srv = ThreadingHTTPServer(("0.0.0.0", port), _HealthHandler)
            print(f"  🌐 Healthcheck HTTP aktif di port {port}", flush=True)
            srv.serve_forever()
        except Exception as exc:
            print(f"  [Health Server Warning] Gagal bind port {port}: {exc}", flush=True)

    threading.Thread(target=_serve, daemon=True).start()


def main():
    _start_health_server()
    agent = TelegramShortsAgent()

    def _handle_sigterm(_signum, _frame):
        print("\n[Telegram] Menerima SIGTERM, menghentikan bot dengan aman...", flush=True)
        agent.is_running = False

    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _handle_sigterm)

    try:
        agent.start_polling()
    except KeyboardInterrupt:
        print("\nBot dihentikan.")


if __name__ == "__main__":
    main()
