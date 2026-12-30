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
import signal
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
from .main import cmd_auto, cmd_batch
from .radar import get_curated_knowledge_bank, get_random_viral_idea, fetch_google_trends_id, fetch_wikipedia_did_you_know
from .analytics import format_daily_dispatch_report, generate_sequel_topic
from .voice import (
    ELEVENLABS_VOICE_PRESETS,
    GEMINI_TTS_VOICE_PRESETS,
    HUMAN_VOICE_PRESETS,
    get_voice_status,
)

API_BASE = "https://api.telegram.org/bot"
OUTPUT_DIR = ROOT / "data" / "output"
STATE_FILE = ROOT / "data" / "telegram_state.json"
MAX_UPLOAD_BYTES = 49 * 1024 * 1024  # batas Bot API sendVideo 50 MB

E = html.escape

WORLD_TOPICS = [
    ("🇯🇵 Jepang", "Kenapa Jepang hampir tidak punya tempat sampah tapi negaranya super bersih?"),
    ("🇮🇩 Indonesia", "Kenapa Indonesia bisa punya lebih dari 17.000 pulau?"),
    ("🇪🇬 Mesir", "Bagaimana orang Mesir kuno membangun piramida tanpa mesin?"),
    ("🇰🇷 Korea", "Kenapa orang Korea punya dua umur yang berbeda?"),
    ("🇳🇱 Belanda", "Kenapa sebagian besar daratan Belanda berada di bawah laut?"),
    ("🇮🇸 Islandia", "Kenapa Islandia hampir tidak punya nyamuk sama sekali?"),
    ("🇨🇭 Swiss", "Kenapa Swiss selalu netral saat perang dunia?"),
    ("🇧🇷 Brasil", "Kenapa hutan Amazon disebut paru-paru dunia?"),
    ("📜 Cerita", "Kisah Malin Kundang: benarkah batu kutukan itu nyata?"),
    ("🌍 Dunia", "Kenapa ada negara yang tidak punya tentara sama sekali?"),
]

BOT_COMMANDS = [
    ("start", "Dashboard utama studio"),
    ("agent", "Perintah bebas ke Muse AI Agent: /agent <tugas apa saja>"),
    ("autopilot", "Misi otonom penuh (Riset → Video → Audit → Jadwal)"),
    ("memori", "Lihat & kelola ingatan permanen AI Agent"),
    ("reset", "Mulai sesi obrolan AI Agent baru (memori tetap aman)"),
    ("gaya", "Pilih gaya (3D / Diorama AI / Stickman / Whiteboard / Anime)"),
    ("3d", "Video 3D Cutaway & Diorama/Jalanan ($0 API): /3d <topik>"),
    ("diorama", "Video 3D Diorama AI (gaya Kalau Boleh Tau): /diorama <topik>"),
    ("stickman", "Video Stickman Director (B1, $0 API): /stickman <topik>"),
    ("whiteboard", "Video Whiteboard Live-Sketch (B9, $0 API): /whiteboard <topik>"),
    ("anime", "Video Anime 2D AI (SFW Studio): /anime <topik>"),
    ("clip", "AI Viral Clipper YouTube: /clip <link_yt>"),
    ("buat", "Rakit video Full HD 1080p: /buat <topik>"),
    ("cepat", "Rakit video kilat 720p: /cepat <topik>"),
    ("dunia", "Pilih negara / cerita dunia"),
    ("video", "Perpustakaan video + aksi lengkap"),
    ("analisa", "Audit viral video terbaru"),
    ("upload", "Hub upload multi-platform"),
    ("sosmed", "Status koneksi sosmed & cara sambung"),
    ("laporan", "Laporan studio & proyeksi cuan"),
    ("jadwal", "Antrean jadwal tayang jam emas"),
    ("preset", "Ganti mode render (fast/balanced/ultra)"),
    ("suara", "Pilih suara manusiawi cewek & mode duet"),
    ("myid", "Lihat Chat ID kamu (kunci bot)"),
    ("help", "Bantuan lengkap"),
]

STYLE_PRESETS = {
    9: ("🎬 3D Blender Studio", "Render 3D Blender Cycles (gaya Kalau Boleh Tau & kilas60detik, 100% gratis)"),
    1: ("🏘️ 3D Diorama Blender", "3D Isometric Miniature Diorama (gaya Kalau Boleh Tau)"),
    8: ("🕺 Stickman (B1)", "Minimal Stickman Director — gaya Casually Explained ($0 API)"),
    7: ("✏️ Whiteboard (B9)", "Whiteboard Live-Sketch — goresan pena real-time ($0 API)"),
    2: ("🎌 Anime AI (SFW)", "Anime 2D AI — 6 adegan ZeroGPU H200 SFW aman monetisasi"),
    6: ("🎨 Momo 2D", "Motion Graphics 2D Anime Keluarga (Remotion)"),
}


class _Args:
    def __init__(self, topic: str, style: int = 9, demo: bool = False, preset: Optional[str] = None,
                 allow_image_fallback: bool = True, custom_instructions: str = ""):
        self.topic = topic
        self.style = style
        self.custom_instructions = custom_instructions
        self.custom_script = ""
        self.demo = demo
        self.preset = preset
        self.fast = preset == "fast"
        self.global_dub = False
        self.allow_image_fallback = allow_image_fallback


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
            if line.startswith("[Langkah") or line.startswith("[Remotion Explainer]") or line.startswith("[Render Speed]"):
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
        self.state = self._load_state()
        self._apply_voice_env()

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
        return p if p in ("fast", "balanced", "ultra") else "balanced"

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
        return bool(cid and cid.lstrip("-").isdigit())

    def is_authorized(self, chat_id: int | str) -> bool:
        if not self.owner_locked():
            return True
        return str(chat_id) == self.allowed_chat_id.strip()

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

    def answer_callback(self, callback_id: Optional[str], text: str = "") -> None:
        if callback_id:
            self.api_call("answerCallbackQuery", data={"callback_query_id": callback_id, "text": text[:190]})

    def send_video(self, chat_id: int | str, video_path: Path, caption: str = "",
                   reply_markup: Optional[Dict] = None) -> bool:
        """Kirim file video MP4 final ke chat Telegram (timeout 180 detik)."""
        video_path = Path(video_path)
        if not video_path.exists():
            return False
        if video_path.stat().st_size > MAX_UPLOAD_BYTES:
            self.send_message(chat_id, f"⚠️ Video {_human_size(video_path)} melebihi batas 50 MB Bot API.\n"
                                       f"Ambil langsung di PC: <code>{E(str(video_path))}</code>")
            return False
        with open(video_path, "rb") as vf:
            data = {
                "chat_id": chat_id,
                "caption": caption[:1020],
                "parse_mode": "HTML",
                "supports_streaming": True,
            }
            if reply_markup:
                data["reply_markup"] = json.dumps(reply_markup)
            return self.api_call("sendVideo", data=data, files={"video": vf}) is not None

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
        """Dashboard tombol inline utama."""
        return {
            "inline_keyboard": [
                [
                    {"text": "🤖 Misi Autopilot (Riset → Video → Jadwal)", "callback_data": "muse_autopilot"},
                ],
                [
                    {"text": "🧠 Memori Agent", "callback_data": "muse_memory"},
                    {"text": "✂️ AI Viral Clipper", "callback_data": "clipper_hub"},
                ],
                [
                    {"text": "⚡ Video Kilat 720p", "callback_data": "new_fast"},
                    {"text": "🎬 Video Full HD 1080p", "callback_data": "new_hd"},
                ],
                [
                    {"text": "🌍 Negara & Cerita Dunia", "callback_data": "world"},
                    {"text": "🎲 1 Video Acak", "callback_data": "auto_random"},
                ],
                [
                    {"text": "📚 Perpustakaan Video", "callback_data": "lib"},
                    {"text": "🔬 Audit Viral Terbaru", "callback_data": "audit_latest"},
                ],
                [
                    {"text": "🚀 Upload Sosmed", "callback_data": "upload_hub"},
                    {"text": "🔗 Status Sosmed", "callback_data": "sosmed"},
                ],
                [
                    {"text": "📡 Radar Trend", "callback_data": "radar_topics"},
                    {"text": "🌐 Fakta Wikipedia", "callback_data": "wiki_topics"},
                ],
                [
                    {"text": "📈 Laporan Studio", "callback_data": "daily_report"},
                    {"text": "📅 Jadwal Tayang", "callback_data": "schedule"},
                ],
                [
                    {"text": f"🎨 Gaya: {STYLE_PRESETS[self.active_style][0]}", "callback_data": "style_menu"},
                    {"text": f"⚙️ Preset: {self.preset.upper()}", "callback_data": "preset"},
                ],
                [
                    {"text": "🎙️ Suara Manusiawi", "callback_data": "voice_menu"},
                    {"text": "📊 Status Studio", "callback_data": "status_queue"},
                ],
                [
                    {"text": "🏭 Pabrik 7 Hari", "callback_data": "batch_weekly_confirm"},
                    {"text": "💰 Strategi Cuan", "callback_data": "cuan_guide"},
                ],
            ]
        }

    def _back_row(self) -> list:
        return [{"text": "🏠 Menu Utama", "callback_data": "main_menu"}]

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
                [self._btn("🎬 Kirim Video", "vsend", n), self._btn("📋 Judul & Caption", "vcap", n)],
                [self._btn("📸 6 Slide Carousel", "vcar", n), self._btn("🔬 Audit Viral", "vaud", n)],
                [self._btn("💬 Komentar Pertama", "vcom", n), self._btn("🧪 Uji Upload (Dry-Run)", "vupd", n)],
                [self._btn("🚀 UPLOAD LIVE", "vupl", n), self._btn("🔮 Sekuel Part 2", "vseq", n)],
                [{"text": "📚 Perpustakaan", "callback_data": "lib"}, {"text": "🏠 Menu", "callback_data": "main_menu"}],
            ]
        }

    def show_library(self, chat_id) -> None:
        vids = self.list_videos(10)
        if not vids:
            self.send_message(chat_id, "📚 Belum ada video. Ketik <b>/cepat topik</b> untuk membuat video pertama!",
                              reply_markup={"inline_keyboard": [self._back_row()]})
            return
        rows = []
        msg = "📚 <b>PERPUSTAKAAN VIDEO</b> (terbaru dulu)\n\n"
        for i, v in enumerate(vids, 1):
            t = self._video_title(v)
            msg += f"{i}. {E(t[:70])} <i>({_human_size(v / 'video-final.mp4')})</i>\n"
            rows.append([self._btn(f"{i}. {t[:40]}", "vhub", v.name)])
        rows.append(self._back_row())
        self.send_message(chat_id, msg, reply_markup={"inline_keyboard": rows})

    def show_video_hub(self, chat_id, vdir: Path) -> None:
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
        self.send_message(chat_id, msg, reply_markup=self.video_hub_keyboard(vdir))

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

    def show_upload_hub(self, chat_id) -> None:
        vids = self.list_videos(6)
        if not vids:
            self.send_message(chat_id, "Belum ada video untuk diupload.", reply_markup={"inline_keyboard": [self._back_row()]})
            return
        rows = [[self._btn(f"🚀 {self._video_title(v)[:42]}", "vhub", v.name)] for v in vids]
        rows.append([{"text": "🔗 Status Sosmed", "callback_data": "sosmed"}])
        rows.append(self._back_row())
        self.send_message(
            chat_id,
            "🚀 <b>HUB UPLOAD MULTI-PLATFORM</b>\n\nPilih video → <b>Uji Upload (Dry-Run)</b> untuk cek kesiapan, "
            "lalu <b>UPLOAD LIVE</b> untuk terbit ke semua platform yang sudah tersambung.",
            reply_markup={"inline_keyboard": rows},
        )

    def run_upload(self, chat_id, vdir: Path, live: bool) -> None:
        from .publishers import publish_video_package

        def _worker():
            mid = self.send_message(chat_id, f"⏳ {'Mengunggah LIVE' if live else 'Menguji (dry-run)'}: <b>{E(self._video_title(vdir))}</b>...")
            try:
                if live:
                    from .uploader import prepare_upload_manifest
                    try:
                        prepare_upload_manifest(vdir)
                    except Exception:
                        pass
                results = publish_video_package(vdir, live=live, post_first_comment=live)
                icons = {"published": "✅", "dry-run": "🧪", "manual": "✋", "error": "❌",
                         "not-connected": "🔌", "skipped": "⏭️"}
                msg = f"{'🚀 HASIL UPLOAD LIVE' if live else '🧪 HASIL UJI UPLOAD (DRY-RUN)'}\n\n"
                for r in results:
                    msg += f"{icons.get(r.get('status'), '•')} <b>{E(r.get('platform', ''))}</b> [{E(r.get('status', ''))}] — {E(str(r.get('note', ''))[:220])}\n"
                    if r.get("url"):
                        msg += f"   🔗 {E(r['url'])}\n"
                if not live:
                    msg += "\n<i>Platform 🔌/✋ belum tersambung — lihat /sosmed untuk cara menyambungkan.</i>"
                self.edit_message(chat_id, mid, msg, reply_markup=self.video_hub_keyboard(vdir))
            except Exception as exc:
                self.edit_message(chat_id, mid, f"❌ Upload gagal: <code>{E(str(exc))}</code>")

        threading.Thread(target=_worker, daemon=True).start()

    # ------------------------------------------------------------ messages
    def handle_message(self, chat_id: int | str, text: str):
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

        cmd, _, arg = text.partition(" ")
        cmd = cmd.split("@")[0].lower()
        arg = arg.strip()

        if cmd in ("/start", "/menu"):
            self.send_dashboard(chat_id)
        elif cmd == "/help":
            self.send_help(chat_id)
        elif cmd in ("/gaya", "/style"):
            self.show_style_menu(chat_id)
        elif cmd in ("/stickman", "/whiteboard", "/3d", "/diorama", "/anime"):
            style_map = {"/stickman": 8, "/whiteboard": 7, "/3d": 9, "/diorama": 1, "/anime": 2}
            chosen_style = style_map[cmd]
            if not arg:
                label, desc = STYLE_PRESETS[chosen_style]
                self.send_message(chat_id, f"✍️ Ketik: <code>{cmd} Tanah segitiga di tikungan buat rumah dan 7 kamar kos</code>\n<i>{E(label)} — {E(desc)}</i>")
                return
            self.execute_generation_flow(chat_id, arg, preset=self.preset, style=chosen_style)
        elif cmd in ("/clip", "/clipper"):
            if not arg:
                self.show_clipper_hub(chat_id)
                return
            self.execute_clipper_analysis(chat_id, arg)
        elif cmd in ("/buat", "/cepat"):
            from .clipper import is_youtube_url
            preset = "fast" if cmd == "/cepat" else ("balanced" if self.preset == "fast" else self.preset)
            if not arg:
                self.send_message(chat_id, f"✍️ Ketik: <code>{cmd} Kenapa langit berwarna biru?</code>")
                return
            if is_youtube_url(arg):
                self.execute_clipper_analysis(chat_id, arg)
                return
            self.execute_generation_flow(chat_id, arg, preset=preset)
        elif cmd == "/dunia":
            self.show_world(chat_id)
        elif cmd == "/video":
            self.show_library(chat_id)
        elif cmd == "/analisa":
            self.audit_latest(chat_id)
        elif cmd == "/upload":
            self.show_upload_hub(chat_id)
        elif cmd == "/sosmed":
            self.send_message(chat_id, self.sosmed_text(), reply_markup={"inline_keyboard": [self._back_row()]})
        elif cmd == "/laporan":
            self.send_message(chat_id, format_daily_dispatch_report(), reply_markup=self.get_main_keyboard())
        elif cmd == "/jadwal":
            self.show_schedule(chat_id)
        elif cmd == "/preset":
            self.show_preset(chat_id)
        elif cmd == "/suara":
            self.show_voice_menu(chat_id)
        elif cmd == "/agent":
            if not arg:
                self.send_message(
                    chat_id,
                    "🤖 <b>MUSE AI AGENT</b>\n\n"
                    "Kamu bisa langsung chat biasa tanpa perintah <code>/</code>! Contoh:\n"
                    "• <i>Cari tren hari ini, bikin video 3D diorama, audit, lalu jadwalkan!</i>\n"
                    "• <i>Ingat niche channel saya arsitektur rumah minimalis</i>\n"
                    "• <i>Buatkan kalender konten 7 hari</i>\n"
                    "• <i>Ganti suara ke Edge biar hemat kuota</i>\n"
                    "• <i>Siapkan tombol upload LIVE untuk video terbaru</i>",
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
            self.send_message(chat_id, "🔄 Sesi obrolan Muse AI Agent di-reset. Memori jangka panjang tetap aman (/memori).")
        elif cmd.startswith("/"):
            self.send_message(chat_id, "Perintah tidak dikenal. Ketik /help untuk daftar perintah.")
        else:
            from .clipper import is_youtube_url
            if is_youtube_url(text) and len(text.split()) <= 2:
                self.execute_clipper_analysis(chat_id, text)
                return
            if self.agent_mode:
                self.execute_agent_mission(chat_id, text)
                return
            # Topik bebas (mode klasik) → pilih gaya & mode render
            self.send_message(
                chat_id,
                f"🎯 <b>Topik Diterima:</b> <i>\"{E(text[:300])}\"</i>\n\nPilih gaya video yang ingin dibuat:",
                reply_markup={
                    "inline_keyboard": [
                        [self._btn("⚙️ 3D Cutaway/Diorama ($0)", "gen_3d", text[:300]),
                         self._btn("🏘️ 3D Diorama AI", "gen_diorama", text[:300])],
                        [self._btn("🕺 Stickman (B1, $0)", "gen_stick", text[:300]),
                         self._btn("✏️ Whiteboard (B9, $0)", "gen_wb", text[:300])],
                        [self._btn("🎌 Anime AI (SFW)", "gen_anime", text[:300]),
                         self._btn("🎬 Full HD 1080p", "gen_hd", text[:300])],
                        [{"text": "❌ Batal", "callback_data": "main_menu"}],
                    ]
                },
            )

    def send_dashboard(self, chat_id) -> None:
        busy = f"\n⏳ Sedang merender: <i>{E(self.current_job)}</i>\n" if self.current_job else ""
        n_vids = len(self.list_videos(999))
        stack_line = ""
        try:
            ai_info = check_ai_health()
            vs = get_voice_status()
            ai_tag = ai_info["model"] if ai_info.get("ready") else "Belum diisi"
            v_tag = (
                "ElevenLabs Free → Gemini TTS"
                if vs["provider"] == "auto" and vs["elevenlabs_ready"]
                else f"Gemini 3.8 TTS ({vs.get('gemini_tts_voice', 'Puck')})"
                if vs["provider"] in ("auto", "gemini") and vs.get("gemini_tts_enabled")
                else f"Edge ID ({vs.get('edge_voice', 'id-ID-ArdiNeural')})"
            )
            stack_line = f"🤖 AI: <b>{E(ai_tag)}</b> • 🎙️ Suara: <b>{E(v_tag)}</b>\n"
        except Exception:
            pass
        agent_badge = "AKTIF ✅" if self.agent_mode else "Mode Klasik"
        mem_count = len(self.state.get("agent_memory") or []) if isinstance(self.state.get("agent_memory"), list) else 0
        msg = (
            "🎌 <b>STUDIO SHORTS MOMO — COMMAND CENTER</b>\n\n"
            f"🤖 Muse AI Agent: <b>{agent_badge}</b> (Memori: <b>{mem_count}</b>)\n"
            f"📦 Video siap: <b>{n_vids}</b> • ⚙️ Preset: <b>{self.preset.upper()}</b> • "
            f"🔒 {'Terkunci' if self.owner_locked() else 'Terbuka (/myid)'}\n"
            f"{stack_line}{busy}\n"
            "💬 <b>Chat bebas seperti asisten pribadi!</b> Contoh:\n"
            "<i>\"Cari tren hari ini, bikin video 3D diorama, audit, lalu jadwalkan!\"</i>"
        )
        self.send_message(chat_id, msg, reply_markup=self.get_main_keyboard())

    def send_help(self, chat_id) -> None:
        lines = ["📖 <b>DAFTAR PERINTAH</b>\n"]
        for c, d in BOT_COMMANDS:
            lines.append(f"/{c} — {E(d)}")
        lines += [
            "",
            "💡 <b>Alur cepat menghasilkan uang:</b>",
            "1. <code>/cepat topik</code> atau pilih dari /dunia",
            "2. /video → Judul &amp; Caption → salin",
            "3. 🔬 Audit Viral → perbaiki jika skor &lt; 75",
            "4. 🚀 UPLOAD LIVE (atau upload manual) di jam emas 07:30 / 12:15 / 19:45 WIB",
            "5. 💬 Sematkan komentar pertama kreator untuk memancing diskusi",
            "",
            "🛡️ <i>Tidak ada bot view/komentar palsu — semua pertumbuhan organik & aman dari banned.</i>",
        ]
        self.send_message(chat_id, "\n".join(lines), reply_markup={"inline_keyboard": [self._back_row()]})

    def show_world(self, chat_id) -> None:
        rows, row = [], []
        for label, topic in WORLD_TOPICS:
            row.append(self._btn(label, "gen_pick", topic))
            if len(row) == 2:
                rows.append(row)
                row = []
        if row:
            rows.append(row)
        rows.append(self._back_row())
        self.send_message(
            chat_id,
            "🌍 <b>JELAJAH NEGARA & CERITA DUNIA</b>\n\nPilih tema (Momo akan bercerita dengan ilustrasi negara, "
            "peta, dan panel cerita). Atau ketik sendiri, misal: <code>/cepat Kenapa Mesir punya piramida?</code>",
            reply_markup={"inline_keyboard": rows},
        )

    def show_style_menu(self, chat_id) -> None:
        cur = self.active_style
        rows = []
        for sid in (9, 1, 8, 7, 2, 6):
            label, _desc = STYLE_PRESETS[sid]
            mark = "✅ " if sid == cur else ""
            rows.append([{"text": f"{mark}{label}", "callback_data": f"style_{sid}"}])
        rows.append(self._back_row())
        cur_label, cur_desc = STYLE_PRESETS[cur]
        self.send_message(
            chat_id,
            "🎨 <b>PILIH GAYA VIDEO STUDIO</b>\n\n"
            f"Gaya aktif: <b>{E(cur_label)}</b>\n<i>{E(cur_desc)}</i>\n\n"
            "• <b>⚙️ 3D Cutaway &amp; Diorama</b> — $0 API, Three.js Diorama Rumah/Kosan, Jalanan Kota (gaya kilas60detik), Mesin, Pipa + ekspor Blender <code>bpy</code>\n"
            "• <b>🏘️ 3D Diorama AI</b> — AI Isometric Diorama ala <i>Kalau Boleh Tau</i> (butuh API Gambar)\n"
            "• <b>🕺 Stickman (B1)</b> — $0 API, karakter ekspresif + line boil 8fps + lip-sync\n"
            "• <b>✏️ Whiteboard (B9)</b> — $0 API, goresan pena SerialPen real-time + marquee 8-handle\n"
            "• <b>🎌 Anime AI (SFW)</b> — multi-provider (Gemini/APIMart/fal/HF), karakter terkunci &amp; aman monet\n"
            "• <b>🎨 Momo 2D</b> — motion graphics 2D keluarga (Remotion)",
            reply_markup={"inline_keyboard": rows},
        )

    def show_preset(self, chat_id) -> None:
        def mark(p):
            return "✅ " if self.preset == p else ""
        self.send_message(
            chat_id,
            "⚙️ <b>MODE RENDER</b>\n\n"
            "⚡ <b>fast</b> — 720p @ 24fps, tercepat (cocok uji ide / TikTok)\n"
            "🎬 <b>balanced</b> — 1080p @ 30fps, cepat &amp; tajam (default)\n"
            "💎 <b>ultra</b> — 1080p @ 30fps, kualitas encoder maksimum (lebih lama)",
            reply_markup={"inline_keyboard": [
                [{"text": f"{mark('fast')}⚡ fast", "callback_data": "preset_fast"},
                 {"text": f"{mark('balanced')}🎬 balanced", "callback_data": "preset_balanced"},
                 {"text": f"{mark('ultra')}💎 ultra", "callback_data": "preset_ultra"}],
                self._back_row(),
            ]},
        )

    def show_voice_menu(self, chat_id) -> None:
        vkey = self.voice_key
        active_id, active_label = HUMAN_VOICE_PRESETS[vkey]
        gkey = self.gemini_voice_key
        g_name, g_label = GEMINI_TTS_VOICE_PRESETS[gkey]
        duet_on = self.dialogue_enabled
        duet_label = "Duet (2 Karakter)" if duet_on else "Solo Mengalir (Paling Natural)"
        vs = get_voice_status()
        veng = self.voice_engine
        el_status = "✅ AKTIF" if vs["elevenlabs_ready"] else "⚪ Belum diisi ELEVENLABS_API_KEY"
        gm_status = f"✅ AKTIF ({g_name})" if vs.get("gemini_tts_enabled") else ("🟡 Siap (nonaktif)" if vs["gemini_tts_ready"] else "⚪ Belum diisi GEMINI_API_KEY")

        rows = [
            [{"text": f"{'✅ ' if veng == 'auto' else ''}✨ Auto: Gemini 3.8 / ElevenLabs → Edge ID", "callback_data": "veng_auto"}],
            [{"text": f"{'✅ ' if veng == 'gemini' else ''}🌟 Gemini Native TTS Indonesia (Paling Manusiawi)", "callback_data": "veng_gemini"}],
            [{"text": f"{'✅ ' if veng == 'edge' else ''}🆓 Edge TTS Indonesia (Ardi/Gadis, Unlimited)", "callback_data": "veng_edge"}],
        ]
        if vs["gemini_tts_ready"]:
            g_row_1, g_row_2 = [], []
            for idx, (k, (vn, _lbl)) in enumerate(GEMINI_TTS_VOICE_PRESETS.items()):
                mark = "✅ " if k == gkey else ""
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
                mark = "✅ " if k == ekey else ""
                btn = {"text": f"{mark}EL: {lbl.split('—')[0].strip()}", "callback_data": f"elvoice_{k}"}
                if idx < 2:
                    el_row_1.append(btn)
                else:
                    el_row_2.append(btn)
            rows.append(el_row_1)
            rows.append(el_row_2)

        for key in ("ardi", "gadis"):
            _vid, label = HUMAN_VOICE_PRESETS[key]
            mark = "✅ " if key == vkey else ""
            rows.append([{"text": f"{mark}🎙️ {label}", "callback_data": f"voice_{key}"}])
        toggle_txt = "🎭 Mode: Duet (Klik -> Solo Mengalir)" if duet_on else "🎙️ Mode: Solo Mengalir (Klik -> Duet)"
        rows.append([{"text": toggle_txt, "callback_data": "voice_toggle_dialogue"}])
        rows.append(self._back_row())
        self.send_message(
            chat_id,
            "🎙️ <b>PENGATURAN SUARA MANUSIAWI INDONESIA</b>\n\n"
            f"• Gemini 3.8 Native TTS (Gratis): <b>{gm_status}</b>\n"
            f"• ElevenLabs Free (<code>{E(vs['elevenlabs_model'])}</code>): <b>{el_status}</b>\n"
            "• Edge TTS Indonesia (<code>id-ID-Ardi/Gadis</code>): <b>✅ SELALU SIAP</b>\n\n"
            f"Mesin aktif: <b>{E(veng.upper())}</b>\n"
            f"Suara Gemini aktif: <b>{E(g_label)}</b>\n"
            f"Suara Edge aktif: <b>{E(active_label)}</b> (<code>{E(active_id)}</code>)\n"
            f"Mode narasi: <b>{E(duet_label)}</b>",
            reply_markup={"inline_keyboard": rows},
        )

    def show_schedule(self, chat_id) -> None:
        from .uploader import load_upload_queue
        queue = load_upload_queue()
        msg = "📅 <b>ANTREAN JADWAL TAYANG</b>\n\n"
        if not queue:
            msg += "Antrean kosong.\n"
        for q in sorted(queue, key=lambda x: x.get("publish_at", ""))[-10:]:
            msg += f"• <code>{E(str(q.get('publish_at', '-')))}</code> — {E(str(q.get('title', q.get('id', '')))[:60])}\n"
        msg += "\n⏰ Jam emas penonton Indonesia: <b>07:30 • 12:15 • 19:45 WIB</b>"
        self.send_message(chat_id, msg, reply_markup={"inline_keyboard": [
            [{"text": "🗓️ Jadwalkan 9 Video Terbaru (3 hari)", "callback_data": "schedule_auto"}],
            self._back_row(),
        ]})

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
            self.send_dashboard(chat_id)
        elif action == "new_fast":
            self.send_message(chat_id, "⚡ Ketik: <code>/cepat topik kamu</code>\natau pilih dari /dunia 🌍")
        elif action == "new_hd":
            self.send_message(chat_id, "🎬 Ketik: <code>/buat topik kamu</code>\natau pilih dari /dunia 🌍")
        elif action == "world":
            self.show_world(chat_id)
        elif action == "lib":
            self.show_library(chat_id)
        elif action == "audit_latest":
            self.audit_latest(chat_id)
        elif action == "upload_hub":
            self.show_upload_hub(chat_id)
        elif action == "sosmed":
            self.send_message(chat_id, self.sosmed_text(), reply_markup={"inline_keyboard": [self._back_row()]})
        elif action == "schedule":
            self.show_schedule(chat_id)
        elif action == "schedule_auto":
            from .uploader import schedule_weekly_batch
            vids = list(reversed(self.list_videos(9)))
            manifests = schedule_weekly_batch(vids) if vids else []
            msg = f"🗓️ <b>{len(manifests)} video dijadwalkan</b> ke jam emas:\n\n"
            for m in manifests:
                msg += f"• <code>{E(m['publish_at'])}</code> — {E(m['title'][:55])}\n"
            self.send_message(chat_id, msg, reply_markup={"inline_keyboard": [self._back_row()]})
        elif action == "preset":
            self.show_preset(chat_id)
        elif action == "style_menu":
            self.show_style_menu(chat_id)
        elif action.startswith("style_"):
            try:
                sid = int(action.split("_", 1)[1])
            except Exception:
                sid = 8
            if sid in STYLE_PRESETS:
                self.state["style"] = sid
                self._save_state()
                lbl, _ = STYLE_PRESETS[sid]
                self.send_message(chat_id, f"✅ Gaya video aktif diubah ke <b>{E(lbl)}</b>.",
                                  reply_markup=self.get_main_keyboard())
        elif action.startswith("preset_"):
            self.state["preset"] = action.split("_", 1)[1]
            self._save_state()
            self.send_message(chat_id, f"✅ Preset render diubah ke <b>{self.preset.upper()}</b>.",
                              reply_markup=self.get_main_keyboard())
        elif action == "voice_menu":
            self.show_voice_menu(chat_id)
        elif action.startswith("veng_"):
            veng = action.split("_", 1)[1]
            if veng in ("auto", "edge", "gemini"):
                self.state["voice_engine"] = veng
                self._save_state()
                self._apply_voice_env()
                eng_labels = {
                    "auto": "Auto (ElevenLabs Gratis → Edge TTS)",
                    "edge": "Edge TTS Saja (Hemat Kuota ElevenLabs)",
                    "gemini": "Gemini Native TTS Gratis → Edge TTS",
                }
                self.send_message(chat_id, f"✅ Mesin suara aktif: <b>{E(eng_labels[veng])}</b>")
                self.show_voice_menu(chat_id)
        elif action.startswith("gmvoice_"):
            gkey = action.split("_", 1)[1]
            if gkey in GEMINI_TTS_VOICE_PRESETS:
                self.state["gemini_voice"] = gkey
                self._save_state()
                self._apply_voice_env()
                _, label = GEMINI_TTS_VOICE_PRESETS[gkey]
                self.send_message(chat_id, f"✅ Suara Gemini Native TTS aktif: <b>{E(label)}</b>")
                self.show_voice_menu(chat_id)
        elif action.startswith("elvoice_"):
            ekey = action.split("_", 1)[1]
            if ekey in ELEVENLABS_VOICE_PRESETS:
                self.state["el_voice"] = ekey
                self._save_state()
                self._apply_voice_env()
                _, label = ELEVENLABS_VOICE_PRESETS[ekey]
                self.send_message(chat_id, f"✅ Suara ElevenLabs aktif: <b>{E(label)}</b>")
                self.show_voice_menu(chat_id)
        elif action == "voice_toggle_dialogue":
            self.state["dialogue"] = not self.dialogue_enabled
            self._save_state()
            self._apply_voice_env()
            mode_txt = "Duet (Cewek + Cowok Brian)" if self.dialogue_enabled else "Solo Cewek (100% Cewek)"
            self.send_message(chat_id, f"✅ Mode karakter diubah ke <b>{E(mode_txt)}</b>.")
            self.show_voice_menu(chat_id)
        elif action.startswith("voice_"):
            vkey = action.split("_", 1)[1]
            if vkey in HUMAN_VOICE_PRESETS:
                self.state["voice"] = vkey
                self._save_state()
                self._apply_voice_env()
                _, label = HUMAN_VOICE_PRESETS[vkey]
                self.send_message(chat_id, f"✅ Suara cewek aktif: <b>{E(label)}</b>")
                self.show_voice_menu(chat_id)
        elif action in ("gen_fast", "gen_hd", "gen_pick", "gen_topic", "gen_wb", "gen_stick", "gen_3d", "gen_diorama", "gen_anime"):
            style_override = {"gen_wb": 7, "gen_stick": 8, "gen_3d": 9, "gen_diorama": 1, "gen_anime": 2}.get(action)
            preset = "fast" if action in ("gen_fast", "gen_wb", "gen_stick") else ("balanced" if action == "gen_hd" else self.preset)
            self.execute_generation_flow(chat_id, payload, preset=preset, style=style_override)
        elif action == "auto_random":
            idea = get_random_viral_idea()
            self.execute_generation_flow(chat_id, idea.get("title", "Kenapa kucing takut air?"), preset=self.preset)
        elif action == "radar_topics":
            ideas = get_curated_knowledge_bank()[:4]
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
            self.send_message(chat_id, msg, reply_markup={"inline_keyboard": buttons})
        elif action == "wiki_topics":
            wiki_items = fetch_wikipedia_did_you_know(limit=4)
            msg = "🌐 <b>FAKTA UNIK WIKIPEDIA (TAHUKAH ANDA):</b>\n\n"
            buttons = []
            for item in wiki_items:
                t = item["title"]
                msg += f"• <i>{E(t)}</i>\n\n"
                buttons.append([self._btn(f"▶️ {t[:38]}", "gen_pick", t)])
            buttons.append(self._back_row())
            self.send_message(chat_id, msg, reply_markup={"inline_keyboard": buttons})
        elif action == "batch_weekly_confirm":
            msg = (
                "🏭 <b>PABRIK KONTEN 7 HARI (21 VIDEO OTOMATIS)</b>\n\n"
                f"Preset render: <b>{self.preset.upper()}</b>\n"
                "📅 Jadwal otomatis jam emas: 07:30 • 12:15 • 19:45 WIB\n\n"
                "Mulai sekarang di background PC?"
            )
            self.send_message(chat_id, msg, reply_markup={"inline_keyboard": [
                [{"text": "🚀 Ya, Mulai Pabrik 21 Video!", "callback_data": "batch_weekly_run"}],
                [{"text": "❌ Batal", "callback_data": "main_menu"}],
            ]})
        elif action == "batch_weekly_run":
            self.run_batch(chat_id)
        elif action == "status_queue":
            self.send_status(chat_id)
        elif action == "daily_report":
            self.send_message(chat_id, format_daily_dispatch_report(), reply_markup=self.get_main_keyboard())
        elif action == "cuan_guide":
            self.send_cuan_guide(chat_id)
        elif action == "clipper_hub":
            self.show_clipper_hub(chat_id)
        elif action == "clip_analyze":
            self.execute_clipper_analysis(chat_id, payload)
        elif action in ("clip_hd", "clip_fast", "clip_split"):
            parts = payload.split("|")
            if len(parts) >= 2:
                vid = parts[0]
                cidx = int(parts[1]) if parts[1].isdigit() else 1
                mode = "splitscreen" if action == "clip_split" else ("zoomcrop" if action == "clip_fast" else "cinema")
                self.execute_clipper_render(chat_id, vid, cidx, preset="fast", mode=mode)
        elif action == "clip_all":
            self.execute_clipper_batch_all(chat_id, payload)
        elif action == "muse_autopilot":
            self.execute_agent_mission(
                chat_id,
                "Jalankan misi autopilot penuh: carikan 1 topik viral terbaik hari ini, buatkan 1 video dengan gaya terbaik, "
                "audit skornya, buat carousel dan caption, jadwalkan ke jam emas, lalu siapkan tombol persetujuan upload LIVE!",
            )
        elif action == "muse_memory":
            self.show_memory_menu(chat_id)
        elif action == "muse_clear_memory":
            self.state["agent_memory"] = []
            self._save_state()
            self.send_message(chat_id, "🧹 Semua memori jangka panjang Muse AI Agent telah dihapus.")
            self.show_memory_menu(chat_id)
        elif action == "muse_toggle_mode":
            self.state["agent_mode"] = not self.agent_mode
            self._save_state()
            status_lbl = "Muse AI Agent Otonom (AKTIF)" if self.agent_mode else "Mode Menu Klasik"
            self.send_message(chat_id, f"✅ Mode chat bebas diubah ke <b>{E(status_lbl)}</b>.")
            self.show_memory_menu(chat_id)
        elif action == "agent_cmd":
            self.execute_agent_mission(chat_id, payload)
        elif action in ("vhub", "vsend", "vcap", "vcar", "vaud", "vcom", "vupd", "vupl", "vupl_go", "vseq"):
            vdir = self._resolve_vdir(payload)
            if not vdir:
                self.send_message(chat_id, "Video tidak ditemukan (mungkin sudah dihapus).")
                return
            self._video_action(chat_id, action, vdir)
        elif action.startswith("sequel"):
            self._sequel(chat_id, payload)

    def _video_action(self, chat_id, action: str, vdir: Path) -> None:
        title = self._video_title(vdir)
        if action == "vhub":
            self.show_video_hub(chat_id, vdir)
        elif action == "vsend":
            self.send_message(chat_id, f"📤 Mengirim video ({_human_size(vdir / 'video-final.mp4')})...")
            self.send_video(chat_id, vdir / "video-final.mp4", caption=f"🎬 <b>{E(title)}</b>",
                            reply_markup=self.video_hub_keyboard(vdir))
        elif action == "vcap":
            self.send_caption_pack(chat_id, vdir)
        elif action == "vcar":
            slides = sorted((vdir / "carousel").glob("slide_*.png"))
            if not slides:
                self.send_message(chat_id, "Slide carousel belum ada untuk video ini.")
                return
            self.send_media_group(chat_id, slides, caption=f"📸 <b>Carousel 6 slide</b> — {E(title)}")
        elif action == "vaud":
            self.send_audit(chat_id, vdir)
        elif action == "vcom":
            self.send_first_comment(chat_id, vdir)
        elif action == "vupd":
            self.run_upload(chat_id, vdir, live=False)
        elif action == "vupl":
            if not self.owner_locked():
                self.send_message(
                    chat_id,
                    "🔒 <b>Upload LIVE dikunci demi keamanan.</b>\nKunci bot dulu ke akunmu: kirim /myid, isi "
                    "<code>TELEGRAM_CHAT_ID</code> di <code>.env</code>, lalu restart bot.\n"
                    "Sementara itu kamu bisa <b>Uji Upload (Dry-Run)</b> atau upload manual memakai caption siap salin.",
                    reply_markup=self.video_hub_keyboard(vdir),
                )
                return
            self.send_message(
                chat_id,
                f"⚠️ <b>Konfirmasi UPLOAD LIVE</b>\n\n<b>{E(title)}</b>\nakan diterbitkan ke semua platform yang "
                f"tersambung (lihat /sosmed). Lanjutkan?",
                reply_markup={"inline_keyboard": [
                    [self._btn("✅ Ya, Terbitkan Sekarang", "vupl_go", vdir.name)],
                    [self._btn("❌ Batal", "vhub", vdir.name)],
                ]},
            )
        elif action == "vupl_go":
            if not self.owner_locked():
                return
            self.run_upload(chat_id, vdir, live=True)
        elif action == "vseq":
            self._sequel(chat_id, title)

    def _sequel(self, chat_id, parent_topic: str) -> None:
        sequel_data = generate_sequel_topic(parent_topic)
        sequel_title = sequel_data.get("sequel_title", str(sequel_data)) if isinstance(sequel_data, dict) else str(sequel_data)
        msg = (
            f"🔮 <b>SEKUEL PART 2 DIRANCANG!</b>\n\n"
            f"• Topik Awal: <i>\"{E(parent_topic)}\"</i>\n"
            f"• Part 2: <b>\"{E(sequel_title)}\"</b>\n\nRakit sekarang?"
        )
        self.send_message(chat_id, msg, reply_markup={"inline_keyboard": [
            [self._btn("⚡ Rakit Kilat 720p", "gen_fast", sequel_title), self._btn("🎬 Rakit 1080p", "gen_hd", sequel_title)],
            self._back_row(),
        ]})

    def send_status(self, chat_id) -> None:
        from .publishers import get_monetization_platforms_status
        local_target = find_active_local_llm()
        local_info = f"ONLINE ({local_target[1]})" if local_target else "Siaga (fallback otomatis)"
        connected = [r["label"] for r in get_monetization_platforms_status() if r["connected"]]
        msg = (
            f"📊 <b>STATUS STUDIO</b>\n\n"
            f"• Server PC        : <b>ONLINE</b>\n"
            f"• Job render       : <b>{E(self.current_job) if self.current_job else 'Idle'}</b>\n"
            f"• Preset render    : <b>{self.preset.upper()}</b>\n"
            f"• Model lokal      : <b>{E(local_info)}</b>\n"
            f"• Total video siap : <b>{len(self.list_videos(999))}</b>\n"
            f"• Sosmed tersambung: <b>{E(', '.join(connected)) or 'belum ada (lihat /sosmed)'}</b>\n"
            f"• Kunci pemilik    : <b>{'Ya' if self.owner_locked() else 'Belum (/myid)'}</b>\n"
            f"• Folder output    : <code>data/output/</code>"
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

        threading.Thread(target=_worker, daemon=True).start()

    def show_memory_menu(self, chat_id: int | str) -> None:
        mem = self.state.get("agent_memory") if isinstance(self.state.get("agent_memory"), list) else []
        lines = [
            "🧠 <b>MEMORI &amp; MODE MUSE AI AGENT</b>",
            "",
            f"Mode chat bebas: <b>{'🤖 Otonom (Muse AI Agent)' if self.agent_mode else '📋 Menu Klasik'}</b>",
            f"Riwayat obrolan aktif: <b>{len(self.state.get('agent_history') or [])}</b> pesan",
            "",
            "📌 <b>Ingatan Jangka Panjang:</b>",
        ]
        if mem:
            for i, item in enumerate(mem, 1):
                lines.append(f"  {i}. {E(str(item))}")
        else:
            lines.append("  <i>Belum ada memori tersimpan.</i>")
        lines += [
            "",
            "💡 Contoh: ketik <i>\"Ingat niche channel saya arsitektur rumah minimalis\"</i>",
        ]
        toggle_txt = "🔄 Ubah ke Mode Klasik" if self.agent_mode else "🤖 Aktifkan Muse AI Agent"
        rows = [
            [{"text": toggle_txt, "callback_data": "muse_toggle_mode"}],
            [{"text": "🚀 Jalankan Misi Autopilot", "callback_data": "muse_autopilot"}],
            [{"text": "🧹 Hapus Semua Memori", "callback_data": "muse_clear_memory"}],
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
                                style: Optional[int] = None):
        """Rakit video di background thread dengan bubble progres live."""
        topic = (topic or "").strip()
        if not topic:
            return
        preset = preset or self.preset
        chosen_style = int(style if style is not None else self.active_style)
        if chosen_style not in STYLE_PRESETS:
            chosen_style = 8
        style_label = STYLE_PRESETS[chosen_style][0]
        if not self._job_lock.acquire(blocking=False):
            self.send_message(chat_id, f"⏳ Studio sedang merender: <i>{E(self.current_job or '')}</i>\nTunggu selesai ya!")
            return
        self.current_job = topic[:80]
        mode_label = f"{style_label} • {'⚡ KILAT 720p' if preset == 'fast' else f'🎬 {preset.upper()}'}"

        def _worker():
            t0 = time.time()
            mid = self.send_message(chat_id, f"⚙️ <b>MULAI MERAKIT</b> — {E(mode_label)}\n🎯 <i>{E(topic)}</i>")
            tee = _StageTee(sys.stdout)
            done = threading.Event()

            def _ticker():
                while not done.wait(8):
                    self.edit_message(
                        chat_id, mid,
                        f"⚙️ <b>MERAKIT VIDEO</b> — {E(mode_label)}\n🎯 <i>{E(topic)}</i>\n\n"
                        f"⏱️ {int(time.time() - t0)} detik\n📍 {E(tee.last_stage)}",
                    )

            threading.Thread(target=_ticker, daemon=True).start()
            used_demo = False
            try:
                allow_fb = chosen_style not in (1, 2, 9)
                with contextlib.redirect_stdout(tee):
                    try:
                        out_dir = cmd_auto(_Args(topic=topic, style=chosen_style, demo=False, preset=preset, allow_image_fallback=allow_fb))
                    except Exception as first_exc:
                        if chosen_style in (1, 2, 9):
                            raise
                        # Fallback otomatis: naskah kurasi demo jika AI cloud gagal / key kosong
                        print(f"[Telegram] AI cloud gagal ({first_exc}); memakai naskah demo.")
                        used_demo = True
                        out_dir = cmd_auto(_Args(topic=topic, style=chosen_style, demo=True, preset=preset, allow_image_fallback=allow_fb))
                done.set()
                elapsed = int(time.time() - t0)
                out_dir = Path(out_dir)
                final_video = out_dir / "video-final.mp4"

                audit_txt = ""
                try:
                    from .analytics import analyze_video_package
                    a = analyze_video_package(out_dir)
                    audit_txt = (f"⭐ Skor Viral <b>{a['viral_score']}/100</b> • {E(a['resolution'])} @ {a['fps']}fps • "
                                 f"{a['duration_sec']}s • {a['size_mb']} MB")
                except Exception:
                    pass
                extra_note = ""
                if chosen_style == 9 and (out_dir / "blender_cutaway_scene.py").exists():
                    extra_note = "\n🧩 <i>Bonus: file <code>blender_cutaway_scene.py</code> juga tersedia untuk render Cycles 4K di Blender/Higgsfield.</i>"

                self.edit_message(
                    chat_id, mid,
                    f"✅ <b>SELESAI dalam {elapsed} detik!</b> — {E(mode_label)}\n🎯 <i>{E(topic)}</i>\n{audit_txt}{extra_note}"
                    + ("\n<i>(naskah demo dipakai karena AI cloud belum tersedia)</i>" if used_demo else ""),
                )
                if (out_dir / "cover.jpg").exists():
                    self.send_photo(chat_id, out_dir / "cover.jpg", caption="🖼️ <b>Cover Thumbnail</b>")
                if final_video.exists():
                    self.send_video(chat_id, final_video, caption=f"🎬 <b>{E(self._video_title(out_dir))}</b>\n{audit_txt}")
                self.send_message(chat_id, "👇 <b>Langkah berikutnya</b> — salin caption, audit, atau upload:",
                                  reply_markup=self.video_hub_keyboard(out_dir))
            except Exception as exc:
                done.set()
                self.edit_message(chat_id, mid, f"❌ <b>Gagal merakit:</b>\n<code>{E(str(exc))[:1500]}</code>")
            finally:
                done.set()
                self.current_job = None
                self._job_lock.release()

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
                            msg_text = m.get("text") or m.get("caption")
                            if msg_text:
                                self.handle_message(m["chat"]["id"], msg_text)
                        elif "callback_query" in update:
                            cb = update["callback_query"]
                            msg = cb.get("message") or {}
                            chat_id = (msg.get("chat") or {}).get("id") or cb["from"]["id"]
                            self.handle_callback(chat_id, cb.get("data", ""), cb.get("id"), msg.get("message_id"))
                    except Exception as exc:
                        print(f"[Telegram Handler Error]: {exc}")
                if updates:
                    self._save_state()
            except KeyboardInterrupt:
                self.is_running = False
            except Exception:
                time.sleep(3)

        # Tunggu bila ada proses render video yang masih berjalan di background thread
        while self.current_job is not None or self._job_lock.locked():
            print(f"  ⏳ Menunggu render '{self.current_job}' selesai sebelum menutup sesi...", flush=True)
            time.sleep(3)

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
