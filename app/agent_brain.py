"""Muse-Style Autonomous AI Agent untuk Studio Shorts & Clipper 24/7.

Mampu diajak bicara bebas dalam Bahasa Indonesia, menyusun rencana multi-langkah,
melakukan riset internet gratis (Wikipedia ID/EN + DuckDuckGo Instant Answer),
mengeksekusi 14 tool studio berantai, menyimpan memori jangka panjang pengguna,
serta meminta persetujuan manusia 1-klik sebelum publikasi LIVE ke publik.

100% gratis: berjalan di atas cascade Gemini 2.5 Pro -> Flash -> Flash-Lite ->
Groq / OpenRouter / HF Qwen2.5 + fallback planner deterministik saat AI limit.
"""

from __future__ import annotations

import html
import json
import re
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Optional

import requests

from .ai import AIProviderError, _clean_json_response, chat_completion, check_ai_health
from .analytics import analyze_video_package, generate_sequel_topic
from .carousel import generate_carousel_slides
from .clipper import analyze_viral_clips, extract_youtube_id, is_youtube_url, render_clipped_short
from .config import ROOT
from .publishers import get_monetization_platforms_status, publish_video_package
from .radar import (
    fetch_google_trends_id,
    fetch_wikipedia_did_you_know,
    get_curated_knowledge_bank,
)
from .uploader import (
    generate_affiliate_and_thread_assets,
    load_upload_queue,
    schedule_weekly_batch,
)
from .voice import ELEVENLABS_VOICE_PRESETS, HUMAN_VOICE_PRESETS, get_voice_status

E = html.escape
OUTPUT_DIR = ROOT / "data" / "output"
CALENDAR_FILE = ROOT / "data" / "content_calendar.md"

MAX_MEMORY_ITEMS = 25
MAX_MEMORY_CHARS = 240
MAX_HISTORY_MESSAGES = 12
MAX_HISTORY_CHARS = 600
MAX_AGENT_STEPS = 6

STYLE_NAMES = {
    11: "HTML 3D Diorama (Three.js Gaya Contoh HTML)",
    7: "HTML Whiteboard Mewah (Zoom In/Out & 12 Arketipe)",
    8: "HTML Stickman Dinamis (Zoom In/Out & Lip-Sync)",
    12: "HTML Motion Infografis Modern",
    13: "HTML Kartun 2D",
    14: "HTML Chibi Anime",
    15: "HTML Maskot Hewan",
    16: "HTML Robot Tech",
    17: "HTML Paper Cutout",
    18: "HTML Pixel Art",
    19: "HTML Clay Plastisin",
    20: "HTML Komik Panel",
    21: "HTML Peta Perjalanan",
    9: "3D Blender AI (Kalau Boleh Tau & Jalanan, ZeroGPU)",
    1: "3D Diorama AI (Kalau Boleh Tau, ZeroGPU)",
    2: "Anime 2D AI (ZeroGPU SFW)",
    6: "Momo Motion Graphics 2D (Remotion)",
}


# ---------------------------------------------------------------------------
# Tool riset internet 100% gratis (tanpa API key)
# ---------------------------------------------------------------------------
def _strip_html_tags(text: str) -> str:
    clean = re.sub(r"<[^>]+>", "", text or "")
    return re.sub(r"\s+", " ", html.unescape(clean)).strip()


def _search_wikipedia(lang: str, query: str, limit: int = 3) -> list[dict]:
    base_api = f"https://{lang}.wikipedia.org/w/api.php"
    headers = {"User-Agent": "MuseStudioAgent/1.0 (https://github.com/renaldylh/social-shorts-automation)"}
    results: list[dict] = []
    try:
        r = requests.get(
            base_api,
            params={
                "action": "query",
                "list": "search",
                "srsearch": query,
                "srlimit": limit,
                "utf8": 1,
                "format": "json",
            },
            headers=headers,
            timeout=6,
        )
        if r.status_code != 200:
            return []
        hits = (r.json().get("query") or {}).get("search") or []
        for idx, hit in enumerate(hits[:limit]):
            title = str(hit.get("title") or "").strip()
            snippet = _strip_html_tags(str(hit.get("snippet") or ""))
            if idx == 0 and title:
                try:
                    rx = requests.get(
                        base_api,
                        params={
                            "action": "query",
                            "prop": "extracts",
                            "exintro": 1,
                            "explaintext": 1,
                            "titles": title,
                            "format": "json",
                        },
                        headers=headers,
                        timeout=6,
                    )
                    if rx.status_code == 200:
                        pages = (rx.json().get("query") or {}).get("pages") or {}
                        for pdata in pages.values():
                            extract = str(pdata.get("extract") or "").strip()
                            if len(extract) > len(snippet):
                                snippet = re.sub(r"\s+", " ", extract)[:520]
                            break
                except Exception:
                    pass
            if title:
                results.append({
                    "title": title,
                    "snippet": snippet[:520],
                    "url": f"https://{lang}.wikipedia.org/wiki/{title.replace(' ', '_')}",
                    "source": f"wikipedia_{lang}",
                })
    except Exception:
        return []
    return results


def _search_duckduckgo_instant(query: str, limit: int = 3) -> list[dict]:
    results: list[dict] = []
    try:
        r = requests.get(
            "https://api.duckduckgo.com/",
            params={"q": query, "format": "json", "no_html": 1, "skip_disambig": 1},
            headers={"User-Agent": "MuseStudioAgent/1.0"},
            timeout=6,
        )
        if r.status_code != 200:
            return []
        data = r.json()
        abstract = str(data.get("AbstractText") or "").strip()
        if abstract:
            results.append({
                "title": str(data.get("Heading") or query).strip(),
                "snippet": abstract[:520],
                "url": str(data.get("AbstractURL") or "").strip(),
                "source": "duckduckgo",
            })
        for topic in (data.get("RelatedTopics") or []):
            if len(results) >= limit:
                break
            if isinstance(topic, dict) and topic.get("Text"):
                results.append({
                    "title": str(topic.get("Text") or "")[:90],
                    "snippet": str(topic.get("Text") or "")[:400],
                    "url": str(topic.get("FirstURL") or "").strip(),
                    "source": "duckduckgo",
                })
    except Exception:
        return []
    return results


def web_research(query: str, max_results: int = 5) -> dict:
    """Riset fakta & info dari Wikipedia ID (+ fallback EN) dan DuckDuckGo secara gratis."""
    q = (query or "").strip()
    if not q:
        return {"query": q, "summary": "Query kosong.", "sources": []}
    cap = max(1, min(8, int(max_results or 5)))

    sources: list[dict] = []
    sources.extend(_search_wikipedia("id", q, limit=3))
    sources.extend(_search_duckduckgo_instant(q, limit=3))
    if not sources:
        sources.extend(_search_wikipedia("en", q, limit=3))

    sources = sources[:cap]
    if not sources:
        return {
            "query": q,
            "summary": f"Belum ditemukan ringkasan instan untuk '{q}'. Coba kata kunci yang lebih umum.",
            "sources": [],
        }

    summary_parts = [f"{s['title']}: {s['snippet'][:220]}" for s in sources[:3] if s.get("snippet")]
    return {
        "query": q,
        "summary": " | ".join(summary_parts)[:900] if summary_parts else sources[0]["title"],
        "sources": sources,
    }


# ---------------------------------------------------------------------------
# Helpers manajemen memori & riwayat
# ---------------------------------------------------------------------------
def _safe_load_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def _parse_int(val: Any, default: int, lo: int, hi: int) -> int:
    try:
        n = int(val)
    except Exception:
        return default
    return max(lo, min(hi, n))


# ---------------------------------------------------------------------------
# Toolbox 14 Tool Otonom
# ---------------------------------------------------------------------------
class StudioToolbox:
    """Kumpulan 14 tool otonom yang bisa dipanggil Muse AI Agent."""

    TOOL_SPECS = [
        ("web_research", '{"query": "kata kunci", "max_results": 5}', "Riset fakta dari Wikipedia ID/EN & DuckDuckGo ($0)."),
        ("find_trending_topics", '{"category": "all|sains|tips|quiz|uang", "limit": 5}', "Ambil tren Google Trends ID + fakta Wikipedia + kurasi viral."),
        ("create_video", '{"topic": "...", "style": 11|7|8|12|9|1|2|6, "preset": "fast|balanced|ultra", "custom_instructions": ""}', "Rakit & kirim video Shorts + cover + caption ke Telegram."),
        ("clip_youtube_video", '{"url": "https://youtu.be/...", "max_clips": 3, "auto_render": true, "mode": "cinema|zoomcrop|splitscreen"}', "Bedah & potong klip video asli YouTube + hook + subtitle karaoke."),
        ("audit_video", '{"video_id": "latest|<folder_id>"}', "Audit skor viral (0-100) dan kualitas teknis sebuah video."),
        ("generate_carousel_and_captions", '{"video_id": "latest|<folder_id>", "send_to_chat": true}', "Buat 6 slide carousel + judul A/B + komentar pertama + thread."),
        ("plan_sequel", '{"video_id": "latest|<folder_id>"}', "Rancang ide sekuel Part 2 dari video yang ada."),
        ("schedule_videos", '{"count": 3}', "Jadwalkan video terbaru (1-9) ke jam emas 07:30/12:15/19:45 WIB."),
        ("publish_video", '{"video_id": "latest|<folder_id>", "live": false}', "Dry-run upload atau MINTA KONFIRMASI 1-klik sebelum upload LIVE."),
        ("update_studio_settings", '{"style": null, "preset": null, "voice_engine": null, "voice": null, "el_voice": null, "dialogue": null}', "Ubah gaya visual, preset render, mesin suara, voice, atau mode duet."),
        ("list_library_and_report", '{}', "Cek daftar video, status AI, suara, sosmed, antrean jadwal, & memori."),
        ("remember_preference", '{"note": "..."}', "Simpan preferensi/gaya/niche pengguna ke memori permanen."),
        ("forget_memory", '{"target": "all|<kata_kunci_atau_nomor>"}', "Hapus semua atau sebagian item memori permanen."),
        ("create_content_calendar", '{"niche": "", "days": 7}', "Buat kalender konten 3-14 hari lengkap jam emas, hook, gaya & CTA."),
        ("run_autopilot_mission", '{"niche": "", "style": null, "count": 1}', "Misi penuh: riset tren -> buat 1-2 video -> audit -> carousel -> jadwal -> tombol approve LIVE."),
    ]

    def __init__(
        self,
        bot: Any,
        chat_id: int | str,
        on_progress: Optional[Callable[[str], None]] = None,
    ):
        self.bot = bot
        self.chat_id = chat_id
        self.on_progress = on_progress

    def _emit(self, text: str) -> None:
        if self.on_progress:
            try:
                self.on_progress(text)
            except Exception:
                pass

    def _resolve_video_dir(self, video_id: str = "latest") -> Optional[Path]:
        vid = (video_id or "latest").strip()
        if vid.lower() in ("latest", "terbaru", "last", ""):
            vids = self.bot.list_videos(1)
            return vids[0] if vids else None
        resolved = self.bot._resolve_vdir(vid)
        if resolved:
            return resolved
        # Fallback pencocokan substring aman di OUTPUT_DIR
        if OUTPUT_DIR.exists():
            low = vid.lower()
            for d in sorted(OUTPUT_DIR.iterdir(), reverse=True):
                if d.is_dir() and (d / "video-final.mp4").exists() and low in d.name.lower():
                    return d
        return None

    def _memory_list(self) -> list[str]:
        raw = self.bot.state.get("agent_memory")
        if not isinstance(raw, list):
            return []
        return [str(x).strip() for x in raw if str(x).strip()]

    def execute(self, action: str, args: Optional[dict] = None) -> dict:
        args = args if isinstance(args, dict) else {}
        handlers = {
            "web_research": self._t_web_research,
            "find_trending_topics": self._t_find_trending_topics,
            "create_video": self._t_create_video,
            "clip_youtube_video": self._t_clip_youtube_video,
            "audit_video": self._t_audit_video,
            "generate_carousel_and_captions": self._t_generate_carousel_and_captions,
            "plan_sequel": self._t_plan_sequel,
            "schedule_videos": self._t_schedule_videos,
            "publish_video": self._t_publish_video,
            "update_studio_settings": self._t_update_studio_settings,
            "list_library_and_report": self._t_list_library_and_report,
            "remember_preference": self._t_remember_preference,
            "forget_memory": self._t_forget_memory,
            "create_content_calendar": self._t_create_content_calendar,
            "run_autopilot_mission": self._t_run_autopilot_mission,
        }
        fn = handlers.get(action)
        if not fn:
            return {"status": "error", "error": f"Tool '{action}' tidak dikenal."}
        try:
            return fn(args)
        except Exception as exc:
            return {"status": "error", "tool": action, "error": str(exc)[:400]}

    # ------------------------------------------------------------ tools
    def _t_web_research(self, args: dict) -> dict:
        query = str(args.get("query") or "").strip()
        max_results = _parse_int(args.get("max_results"), 5, 1, 8)
        self._emit(f"🌐 Meriset internet: {query[:60]}")
        res = web_research(query, max_results=max_results)
        res["status"] = "ok"
        return res

    def _t_find_trending_topics(self, args: dict) -> dict:
        category = str(args.get("category") or "all").strip().lower()
        limit = _parse_int(args.get("limit"), 5, 1, 12)
        self._emit("📡 Memindai Google Trends ID & fakta unik Wikipedia...")
        trends = fetch_google_trends_id(limit=min(5, limit))
        wiki = [w["title"] for w in fetch_wikipedia_did_you_know(limit=min(5, limit))]
        curated = [c["title"] for c in get_curated_knowledge_bank(category)[:limit]]
        return {
            "status": "ok",
            "category": category,
            "google_trends_id": trends,
            "wikipedia_did_you_know": wiki,
            "curated_viral": curated,
        }

    def _t_create_video(self, args: dict) -> dict:
        from .main import cmd_auto
        from .telegram_bot import _Args

        topic = str(args.get("topic") or "").strip()
        if not topic:
            return {"status": "error", "error": "Parameter 'topic' wajib diisi."}

        raw_style = args.get("style")
        chosen_style = _parse_int(raw_style, self.bot.active_style, 1, 21) if raw_style is not None else self.bot.active_style
        if chosen_style not in STYLE_NAMES:
            chosen_style = self.bot.active_style

        raw_preset = str(args.get("preset") or "").strip().lower()
        chosen_preset = raw_preset if raw_preset in ("fast", "balanced", "ultra") else self.bot.preset

        extra_instr = str(args.get("custom_instructions") or "").strip()
        mem = self._memory_list()
        if mem:
            mem_note = "Preferensi permanen kreator: " + "; ".join(mem[-5:])
            merged_instr = f"{extra_instr}\n{mem_note}".strip() if extra_instr else mem_note
        else:
            merged_instr = extra_instr

        if not self.bot._job_lock.acquire(blocking=False):
            return {
                "status": "busy",
                "error": f"Studio sedang merender: {self.bot.current_job or 'job lain'}. Tunggu selesai dulu.",
            }

        self.bot.current_job = f"[Muse Agent] {topic[:60]}"
        used_demo = False
        try:
            self._emit(f"🎬 Merakit video ({STYLE_NAMES[chosen_style]}, {chosen_preset.upper()}): {topic[:55]}")
            allow_fb = chosen_style not in (1, 2, 9)
            try:
                out_dir = Path(
                    cmd_auto(
                        _Args(
                            topic=topic,
                            style=chosen_style,
                            demo=False,
                            preset=chosen_preset,
                            allow_image_fallback=allow_fb,
                            custom_instructions=merged_instr,
                        )
                    )
                )
            except Exception as first_exc:
                if chosen_style in (1, 2, 9):
                    raise
                print(f"[Muse Agent] AI cloud gagal ({first_exc}), fallback demo...")
                used_demo = True
                out_dir = Path(
                    cmd_auto(
                        _Args(
                            topic=topic,
                            style=chosen_style,
                            demo=True,
                            preset=chosen_preset,
                            allow_image_fallback=allow_fb,
                            custom_instructions=merged_instr,
                        )
                    )
                )

            audit = {}
            try:
                audit = analyze_video_package(out_dir)
            except Exception:
                audit = {}

            final_video = out_dir / "video-final.mp4"
            title = self.bot._video_title(out_dir)
            score = audit.get("viral_score")
            audit_line = (
                f"⭐ Skor Viral <b>{score}/100</b> • {E(str(audit.get('resolution', '-')))} • "
                f"{audit.get('duration_sec', '-')}s • {audit.get('size_mb', '-')} MB"
                if audit
                else ""
            )

            if (out_dir / "cover.jpg").exists():
                self.bot.send_photo(self.chat_id, out_dir / "cover.jpg", caption=f"🖼️ <b>Cover</b> — {E(title)}")
            if final_video.exists():
                self.bot.send_video(
                    self.chat_id,
                    final_video,
                    caption=f"🎬 <b>{E(title)}</b>\n{audit_line}",
                    reply_markup=self.bot.video_hub_keyboard(out_dir),
                )

            return {
                "status": "ok",
                "video_id": out_dir.name,
                "title": title,
                "style": chosen_style,
                "style_name": STYLE_NAMES[chosen_style],
                "preset": chosen_preset,
                "viral_score": score,
                "duration_sec": audit.get("duration_sec"),
                "size_mb": audit.get("size_mb"),
                "used_demo_fallback": used_demo,
            }
        finally:
            self.bot.current_job = None
            self.bot._job_lock.release()

    def _t_clip_youtube_video(self, args: dict) -> dict:
        url = str(args.get("url") or "").strip()
        vid = extract_youtube_id(url)
        if not vid:
            return {"status": "error", "error": "URL YouTube tidak valid."}
        max_clips = _parse_int(args.get("max_clips"), 3, 1, 3)
        auto_render = bool(args.get("auto_render", True))
        mode = str(args.get("mode") or "cinema").strip().lower()
        if mode not in ("cinema", "zoomcrop", "splitscreen"):
            mode = "cinema"

        self._emit(f"🔍 Membedah video YouTube {vid}...")
        intel = analyze_viral_clips(vid, max_clips=max_clips)
        self.bot._save_clipper_intel(vid, intel)
        clips = intel.get("clips") or []

        if not auto_render:
            rows = []
            for c in clips:
                idx = c["clip_index"]
                pk = f"{vid}|{idx}"
                rows.append([
                    self.bot._btn(f"🎬 Klip #{idx}: {c['hook_title'][:28]}", "clip_hd", pk),
                    self.bot._btn("🔍 Zoom", "clip_fast", pk),
                ])
            rows.append([self.bot._btn("🔥 Potong Semua Klip", "clip_all", vid)])
            self.bot.send_message(
                self.chat_id,
                f"✂️ <b>Kandidat Klip dari:</b> {E(intel['title'][:80])}\nPilih klip untuk dipotong:",
                reply_markup={"inline_keyboard": rows},
            )
            return {
                "status": "ok",
                "mode": "awaiting_selection",
                "source_title": intel["title"],
                "clips": [{"index": c["clip_index"], "hook": c["hook_title"], "time": c["timestamp_label"]} for c in clips],
            }

        if not self.bot._job_lock.acquire(blocking=False):
            return {"status": "busy", "error": f"Studio sedang merender: {self.bot.current_job or 'job lain'}."}

        rendered = []
        self.bot.current_job = f"[Muse Clipper] {intel['title'][:50]}"
        try:
            for c in clips[:max_clips]:
                self._emit(f"✂️ Memotong klip {c['clip_index']}/{len(clips[:max_clips])}: {c['hook_title'][:45]}")
                out_dir = Path(render_clipped_short(intel, c, preset="fast", mode=mode))
                final_mp4 = out_dir / "video-final.mp4"
                if final_mp4.exists():
                    self.bot.send_video(
                        self.chat_id,
                        final_mp4,
                        caption=(
                            f"🎬 <b>[Klip #{c['clip_index']}] {E(c['hook_title'])}</b>\n"
                            f"⏱️ <code>{E(c['timestamp_label'])}</code> ({E(intel['channel'])})\n"
                            "🛡️ Video &amp; Audio Asli Utuh + Hook Banner + Subtitle Karaoke"
                        ),
                        reply_markup=self.bot.video_hub_keyboard(out_dir),
                    )
                rendered.append({
                    "video_id": out_dir.name,
                    "hook_title": c["hook_title"],
                    "timestamp": c["timestamp_label"],
                })
            return {
                "status": "ok",
                "source_title": intel["title"],
                "channel": intel["channel"],
                "rendered_count": len(rendered),
                "clips": rendered,
            }
        finally:
            self.bot.current_job = None
            self.bot._job_lock.release()

    def _t_audit_video(self, args: dict) -> dict:
        vdir = self._resolve_video_dir(str(args.get("video_id") or "latest"))
        if not vdir:
            return {"status": "error", "error": "Belum ada video di perpustakaan untuk diaudit."}
        self._emit(f"🔬 Mengaudit video: {vdir.name[:45]}")
        audit = analyze_video_package(vdir)
        return {
            "status": "ok",
            "video_id": vdir.name,
            "title": audit.get("title") or self.bot._video_title(vdir),
            "viral_score": audit.get("viral_score"),
            "resolution": audit.get("resolution"),
            "fps": audit.get("fps"),
            "duration_sec": audit.get("duration_sec"),
            "size_mb": audit.get("size_mb"),
            "tips": audit.get("tips") or audit.get("recommendations") or [],
        }

    def _t_generate_carousel_and_captions(self, args: dict) -> dict:
        vdir = self._resolve_video_dir(str(args.get("video_id") or "latest"))
        if not vdir:
            return {"status": "error", "error": "Video tidak ditemukan untuk membuat carousel/caption."}
        send_to_chat = bool(args.get("send_to_chat", True))
        self._emit(f"📸 Membuat carousel & caption: {vdir.name[:45]}")
        meta = _safe_load_json(vdir / "metadata.json", {})
        title = meta.get("title") or self.bot._video_title(vdir)
        script_data = meta.get("script_data") if isinstance(meta.get("script_data"), dict) else {}
        if not script_data.get("script"):
            try:
                script_data["script"] = (vdir / "voice_script.txt").read_text(encoding="utf-8")
            except Exception:
                script_data["script"] = title
        script_data.setdefault("hook", title)
        script_data.setdefault("facts", [title])
        script_data.setdefault("twist", "Fakta tak terduga!")
        script_data.setdefault("closing", "Follow untuk fakta seru lainnya!")

        slides = generate_carousel_slides(vdir, title, script_data)
        pinned, thread = generate_affiliate_and_thread_assets(vdir, title, script_data)
        if send_to_chat and slides:
            self.bot.send_media_group(
                self.chat_id,
                slides,
                caption=f"<b>Carousel 3D (6 Slide)</b> — {E(title)}",
            )
            self.bot.send_caption_pack(self.chat_id, vdir)
        return {
            "status": "ok",
            "video_id": vdir.name,
            "title": title,
            "slides_count": len(slides),
            "pinned_comment_file": pinned.name,
            "thread_file": thread.name,
        }

    def _t_plan_sequel(self, args: dict) -> dict:
        vdir = self._resolve_video_dir(str(args.get("video_id") or "latest"))
        parent_title = self.bot._video_title(vdir) if vdir else str(args.get("video_id") or "Fakta unik sehari-hari")
        self._emit(f"🔮 Merancang sekuel Part 2: {parent_title[:45]}")
        sequel = generate_sequel_topic(parent_title)
        return {"status": "ok", "parent_title": parent_title, "sequel": sequel}

    def _t_schedule_videos(self, args: dict) -> dict:
        count = _parse_int(args.get("count"), 3, 1, 9)
        vids = list(reversed(self.bot.list_videos(count)))
        if not vids:
            return {"status": "error", "error": "Belum ada video untuk dijadwalkan."}
        self._emit(f"📅 Menjadwalkan {len(vids)} video ke jam emas...")
        manifests = schedule_weekly_batch(vids)
        return {
            "status": "ok",
            "scheduled_count": len(manifests),
            "schedule": [
                {"title": m.get("title", "")[:60], "publish_at": m.get("publish_at", "")}
                for m in manifests
            ],
        }

    def _t_publish_video(self, args: dict) -> dict:
        vdir = self._resolve_video_dir(str(args.get("video_id") or "latest"))
        if not vdir:
            return {"status": "error", "error": "Video tidak ditemukan."}
        live = bool(args.get("live", False))
        title = self.bot._video_title(vdir)

        if live:
            # GERBANG PERSETUJUAN MANUSIA (seperti Meta Muse AI):
            # Agent TIDAK PERNAH mempublikasikan ke publik tanpa klik persetujuan pemilik.
            self._emit("🛡️ Menyiapkan tombol persetujuan upload LIVE...")
            self.bot.send_message(
                self.chat_id,
                f"🛡️ <b>PERSETUJUAN UPLOAD LIVE (MUSE AI AGENT)</b>\n\n"
                f"Saya sudah menyiapkan video:\n<b>{E(title)}</b>\n\n"
                "Demi keamanan akunmu, saya tidak pernah memposting otomatis tanpa izinmu. "
                "Klik tombol di bawah untuk menerbitkan ke semua platform yang sudah tersambung:",
                reply_markup={
                    "inline_keyboard": [
                        [self.bot._btn("✅ Setujui Upload LIVE Sekarang", "vupl", vdir.name)],
                        [{"text": "❌ Batal", "callback_data": "main_menu"}],
                    ]
                },
            )
            return {
                "status": "awaiting_user_approval",
                "video_id": vdir.name,
                "title": title,
                "note": "Menunggu klik persetujuan pengguna di Telegram sebelum publikasi LIVE.",
            }

        self._emit(f"🧪 Menguji upload (dry-run): {vdir.name[:45]}")
        results = publish_video_package(vdir, live=False, post_first_comment=False)
        return {
            "status": "ok",
            "mode": "dry-run",
            "video_id": vdir.name,
            "platforms": [
                {"platform": r.get("platform"), "status": r.get("status"), "note": str(r.get("note", ""))[:120]}
                for r in results
            ],
        }

    def _t_update_studio_settings(self, args: dict) -> dict:
        self._emit("⚙️ Memperbarui pengaturan studio...")
        changed: dict[str, Any] = {}
        if args.get("style") is not None:
            sid = _parse_int(args.get("style"), self.bot.active_style, 1, 21)
            if sid in STYLE_NAMES:
                self.bot.state["style"] = sid
                changed["style"] = f"{sid} ({STYLE_NAMES[sid]})"
        if args.get("preset") in ("fast", "balanced", "ultra"):
            self.bot.state["preset"] = args["preset"]
            changed["preset"] = args["preset"]
        if args.get("voice_engine") in ("auto", "edge", "gemini"):
            self.bot.state["voice_engine"] = args["voice_engine"]
            changed["voice_engine"] = args["voice_engine"]
        if args.get("voice") in HUMAN_VOICE_PRESETS:
            self.bot.state["voice"] = args["voice"]
            changed["voice"] = args["voice"]
        if args.get("el_voice") in ELEVENLABS_VOICE_PRESETS:
            self.bot.state["el_voice"] = args["el_voice"]
            changed["el_voice"] = args["el_voice"]
        if isinstance(args.get("dialogue"), bool):
            self.bot.state["dialogue"] = args["dialogue"]
            changed["dialogue"] = args["dialogue"]
        if changed:
            self.bot._save_state()
            self.bot._apply_voice_env()
        return {
            "status": "ok",
            "changed": changed,
            "current": {
                "style": self.bot.active_style,
                "style_name": STYLE_NAMES.get(self.bot.active_style, str(self.bot.active_style)),
                "preset": self.bot.preset,
                "voice_engine": self.bot.voice_engine,
                "voice": self.bot.voice_key,
                "el_voice": self.bot.el_voice_key,
                "dialogue": self.bot.dialogue_enabled,
            },
        }

    def _t_list_library_and_report(self, _args: dict) -> dict:
        self._emit("📊 Mengumpulkan laporan studio & status sistem...")
        vids = self.bot.list_videos(8)
        vid_list = [{"video_id": v.name, "title": self.bot._video_title(v)} for v in vids]
        platforms = []
        try:
            platforms = [
                {"platform": p["label"], "connected": bool(p["connected"])}
                for p in get_monetization_platforms_status()
            ]
        except Exception:
            pass
        ai_info = check_ai_health()
        voice_info = get_voice_status()
        queue = load_upload_queue()
        return {
            "status": "ok",
            "videos_count": len(self.bot.list_videos(999)),
            "recent_videos": vid_list,
            "active_style": f"{self.bot.active_style} ({STYLE_NAMES.get(self.bot.active_style, '')})",
            "preset": self.bot.preset,
            "ai_ready": ai_info.get("ready"),
            "ai_model": ai_info.get("model"),
            "voice_engine": voice_info.get("provider"),
            "elevenlabs_ready": voice_info.get("elevenlabs_ready"),
            "gemini_tts_ready": voice_info.get("gemini_tts_ready"),
            "platforms": platforms,
            "queued_schedules": len(queue),
            "memory": self._memory_list(),
        }

    def _t_remember_preference(self, args: dict) -> dict:
        note = re.sub(r"\s+", " ", str(args.get("note") or "")).strip()[:MAX_MEMORY_CHARS]
        if not note:
            return {"status": "error", "error": "Catatan memori kosong."}
        self._emit("🧠 Menyimpan ke memori permanen...")
        mem = self._memory_list()
        if note.lower() not in [m.lower() for m in mem]:
            mem.append(note)
        mem = mem[-MAX_MEMORY_ITEMS:]
        self.bot.state["agent_memory"] = mem
        self.bot._save_state()
        return {"status": "ok", "saved": note, "total_memory": len(mem)}

    def _t_forget_memory(self, args: dict) -> dict:
        target = str(args.get("target") or "all").strip()
        self._emit("🧹 Mengelola memori permanen...")
        mem = self._memory_list()
        if target.lower() in ("all", "semua", "*"):
            removed = len(mem)
            self.bot.state["agent_memory"] = []
            self.bot._save_state()
            return {"status": "ok", "removed": removed, "remaining": 0}
        if target.isdigit():
            idx = int(target) - 1
            if 0 <= idx < len(mem):
                deleted = mem.pop(idx)
                self.bot.state["agent_memory"] = mem
                self.bot._save_state()
                return {"status": "ok", "removed_item": deleted, "remaining": len(mem)}
        low = target.lower()
        new_mem = [m for m in mem if low not in m.lower()]
        removed = len(mem) - len(new_mem)
        self.bot.state["agent_memory"] = new_mem
        self.bot._save_state()
        return {"status": "ok", "removed": removed, "remaining": len(new_mem)}

    def _t_create_content_calendar(self, args: dict) -> dict:
        days = _parse_int(args.get("days"), 7, 3, 14)
        mem = self._memory_list()
        niche = str(args.get("niche") or "").strip()
        if not niche:
            niche = mem[-1] if mem else "Edukasi fakta unik, sains harian, & arsitektur rumah minimalis"
        self._emit(f"🗓️ Menyusun kalender konten {days} hari...")
        trends = fetch_google_trends_id(limit=5)
        curated = [c["title"] for c in get_curated_knowledge_bank()[:days]]

        calendar_text = ""
        try:
            prompt = (
                f"Buatkan kalender konten Shorts/TikTok selama {days} hari dalam Bahasa Indonesia.\n"
                f"Niche: {niche}\n"
                f"Tren Indonesia saat ini: {', '.join(trends) if trends else 'evergreen'}\n"
                f"Memori kreator: {'; '.join(mem[-5:]) if mem else 'belum ada'}\n"
                "Untuk setiap hari sertakan: Tanggal/Hari, Jam Emas (07:30/12:15/19:45 WIB), "
                "Hook Viral (<=12 kata), Gaya Optimal (3D Cutaway/Diorama AI/Stickman/Whiteboard), dan CTA singkat.\n"
                "Tulis ringkas dalam markdown bersih."
            )
            raw, _used = chat_completion(
                [{"role": "system", "content": "Kamu adalah strategi konten Shorts viral Indonesia."},
                 {"role": "user", "content": prompt}],
                json_mode=False,
                temperature=0.6,
                timeout_base=50,
            )
            calendar_text = raw.strip()
        except Exception:
            slots = ["07:30 WIB", "12:15 WIB", "19:45 WIB"]
            styles = ["3D Cutaway", "Diorama AI", "Stickman (B1)", "Whiteboard (B9)"]
            lines = [f"# Kalender Konten {days} Hari — {niche}", ""]
            base_dt = datetime.now()
            for i in range(days):
                dt = (base_dt + timedelta(days=i)).strftime("%d %b")
                topic = (trends[i] if i < len(trends) else curated[i % len(curated)])
                lines.append(
                    f"- **Hari {i+1} ({dt}, {slots[i % 3]})** [{styles[i % len(styles)]}]: "
                    f"Hook: \"{topic}\" | CTA: Tulis pendapatmu di komentar!"
                )
            calendar_text = "\n".join(lines)

        CALENDAR_FILE.parent.mkdir(parents=True, exist_ok=True)
        CALENDAR_FILE.write_text(calendar_text, encoding="utf-8")
        return {
            "status": "ok",
            "days": days,
            "niche": niche,
            "file": str(CALENDAR_FILE.relative_to(ROOT)),
            "preview": calendar_text[:1800],
        }

    def _t_run_autopilot_mission(self, args: dict) -> dict:
        niche = str(args.get("niche") or "").strip()
        count = _parse_int(args.get("count"), 1, 1, 2)
        raw_style = args.get("style")
        chosen_style = _parse_int(raw_style, self.bot.active_style, 1, 21) if raw_style is not None else self.bot.active_style
        if chosen_style not in STYLE_NAMES:
            chosen_style = self.bot.active_style

        self._emit("🚀 Memulai misi autopilot penuh...")
        topics: list[str] = []
        if niche:
            res = self._t_web_research({"query": niche, "max_results": 3})
            sources = res.get("sources") or []
            if sources:
                topics.append(f"Fakta menarik tentang {sources[0]['title']}")
            if count > 1 and len(sources) > 1:
                topics.append(f"Rahasia di balik {sources[1]['title']}")
        if len(topics) < count:
            tr = self._t_find_trending_topics({"category": "all", "limit": 5})
            pool = tr.get("curated_viral") or tr.get("wikipedia_did_you_know") or []
            for t in pool:
                if t not in topics:
                    topics.append(t)
                if len(topics) >= count:
                    break
        if not topics:
            topics = ["Kenapa rumah di Indonesia sering memakai genteng tanah liat?"]

        created = []
        for topic in topics[:count]:
            v = self._t_create_video({"topic": topic, "style": chosen_style})
            if v.get("status") != "ok":
                return {"status": v.get("status", "error"), "step": "create_video", "detail": v}
            vid = v["video_id"]
            aud = self._t_audit_video({"video_id": vid})
            car = self._t_generate_carousel_and_captions({"video_id": vid, "send_to_chat": True})
            created.append({"video": v, "audit": aud, "carousel": car})

        sched = self._t_schedule_videos({"count": len(created)})
        latest_vid = created[-1]["video"]["video_id"]
        approval = self._t_publish_video({"video_id": latest_vid, "live": True})
        return {
            "status": "ok",
            "missions_completed": len(created),
            "videos": created,
            "schedule": sched,
            "approval_gate": approval,
        }


# ---------------------------------------------------------------------------
# Orkestrator ReAct JSON + Fallback Planner Deterministik
# ---------------------------------------------------------------------------
class MuseAgentOrchestrator:
    """Otak otonom Muse AI Studio (ReAct multi-step + memori + fallback gratis)."""

    def __init__(self, toolbox: StudioToolbox, max_steps: int = MAX_AGENT_STEPS):
        self.toolbox = toolbox
        self.bot = toolbox.bot
        self.max_steps = max_steps

    def _build_system_prompt(self) -> str:
        tools_doc = "\n".join(
            f"- {name}({schema}) -> {desc}" for name, schema, desc in StudioToolbox.TOOL_SPECS
        )
        mem = self.toolbox._memory_list()
        mem_txt = "\n".join(f"  {i+1}. {m}" for i, m in enumerate(mem)) if mem else "  (belum ada memori tersimpan)"
        recent_vids = [
            f"{v.name}: {self.bot._video_title(v)[:60]}" for v in self.bot.list_videos(5)
        ]
        vids_txt = "\n".join(f"  - {x}" for x in recent_vids) if recent_vids else "  (belum ada video)"

        return (
            "Kamu adalah MUSE STUDIO AGENT — asisten AI pribadi otonom (bergaya Meta Muse AI) "
            "untuk studio produksi YouTube Shorts / TikTok / Reels otomatis milik pengguna. "
            "Selalu berkomunikasi dalam Bahasa Indonesia yang ramah, cerdas, padat, dan berorientasi hasil.\n\n"
            "STATUS STUDIO SAAT INI:\n"
            f"- Gaya aktif: {self.bot.active_style} ({STYLE_NAMES.get(self.bot.active_style, '')})\n"
            f"- Preset render: {self.bot.preset}\n"
            f"- Mesin suara: {self.bot.voice_engine} | Edge voice: {self.bot.voice_key} | Duet: {self.bot.dialogue_enabled}\n"
            f"- Video terbaru:\n{vids_txt}\n\n"
            f"MEMORI PERMANEN PENGGUNA:\n{mem_txt}\n\n"
            "DAFTAR TOOL YANG TERSEDIA:\n"
            f"{tools_doc}\n\n"
            "ATURAN WAJIB:\n"
            "1. Selalu keluarkan SATU objek JSON valid (tanpa teks di luar JSON) dengan skema:\n"
            '   {"thought": "penalaran singkat", "plan": ["langkah 1", "..."], '
            '"action": "<nama_tool atau final_answer>", "args": {...}, '
            '"reply": "jawaban akhir ramah bila action=final_answer", '
            '"quick_actions": [{"label": "teks tombol <=30 huruf", "prompt": "perintah lanjutan"}]}\n'
            "2. Jika perintah pengguna butuh beberapa langkah (mis. riset -> buat video -> audit -> jadwalkan), "
            "jalankan satu tool per iterasi sampai semua langkah selesai, baru pilih action=\"final_answer\".\n"
            "3. Jika pengguna mengetik topik/pertanyaan ide video Shorts langsung (mis. 'Kenapa langit berwarna biru?' atau "
            "'Bagaimana mobil stabil di jalan raya?'), default-nya langsung panggil tool `create_video` — bukan hanya "
            "`web_research` teks! Hanya pakai `web_research` bila pengguna jelas meminta 'cari di internet'/'riset'/'jelaskan saja'.\n"
            "4. JANGAN PERNAH mengklaim sudah upload LIVE ke publik — selalu gunakan publish_video(live=true) "
            "yang otomatis mengirim tombol persetujuan 1-klik kepada pemilik.\n"
            "5. Jika action=\"final_answer\", isi field \"reply\" dengan ringkasan hasil nyata yang jelas "
            "dan sertakan maksimal 3 \"quick_actions\" yang relevan."
        )

    def _get_history(self) -> list[dict]:
        raw = self.bot.state.get("agent_history")
        if not isinstance(raw, list):
            return []
        out = []
        for item in raw[-MAX_HISTORY_MESSAGES:]:
            if isinstance(item, dict) and item.get("role") in ("user", "assistant") and item.get("content"):
                out.append({"role": item["role"], "content": str(item["content"])[:MAX_HISTORY_CHARS]})
        return out

    def _append_history(self, user_msg: str, reply_msg: str) -> None:
        hist = self._get_history()
        hist.append({"role": "user", "content": (user_msg or "")[:MAX_HISTORY_CHARS]})
        hist.append({"role": "assistant", "content": (reply_msg or "")[:MAX_HISTORY_CHARS]})
        self.bot.state["agent_history"] = hist[-MAX_HISTORY_MESSAGES:]
        self.bot._save_state()

    def _detect_style_from_text(self, low: str) -> Optional[int]:
        if any(k in low for k in ("html diorama", "html 3d", "tanah l", "diorama html")):
            return 11
        if any(k in low for k in ("infografis", "html infografis", "motion infografis")):
            return 12
        if "stickman" in low:
            return 8
        if any(k in low for k in ("whiteboard", "sketsa", "papan tulis")):
            return 7
        if "chibi" in low:
            return 14
        if "kartun" in low:
            return 13
        if any(k in low for k in ("maskot", "hewan")):
            return 15
        if "robot" in low:
            return 16
        if any(k in low for k in ("paper cutout", "papercut", "potongan kertas")):
            return 17
        if any(k in low for k in ("pixel", "8-bit", "retro")):
            return 18
        if any(k in low for k in ("clay", "plastisin")):
            return 19
        if any(k in low for k in ("komik", "comic")):
            return 20
        if any(k in low for k in ("peta", "perjalanan", "rute")):
            return 21
        if any(k in low for k in ("diorama ai", "kalau boleh tau", "kbt")):
            return 1
        if any(k in low for k in ("blender", "3d blender", "3d", "cutaway", "kilas60detik", "jalanan")):
            return 9
        if "anime" in low:
            return 2
        if any(k in low for k in ("2d", "momo", "motion graphic")):
            return 6
        return None

    def _fallback_plan_action(self, user_message: str) -> tuple[str, dict, str]:
        """Planner deterministik saat seluruh API LLM sedang limit/offline."""
        msg = (user_message or "").strip()
        low = msg.lower()

        if is_youtube_url(msg):
            return "clip_youtube_video", {"url": msg, "max_clips": 3, "auto_render": True}, "Memotong klip dari link YouTube."

        if any(low.startswith(p) for p in ("ingat ", "catat ", "simpan memori ", "remember ")):
            note = re.sub(r"^(ingat|catat|simpan memori|remember)\s+(bahwa\s+)?", "", msg, flags=re.IGNORECASE).strip()
            return "remember_preference", {"note": note or msg}, "Menyimpan preferensi ke memori permanen."
        if "ingat " in low and any(k in low for k in ("niche", "channel", "gaya", "saya", "aku")):
            idx = low.find("ingat ")
            note = msg[idx + 6:].strip()
            return "remember_preference", {"note": note or msg}, "Menyimpan preferensi ke memori permanen."

        if any(k in low for k in ("hapus memori", "lupakan semua", "reset memori")):
            return "forget_memory", {"target": "all"}, "Menghapus memori permanen."

        if any(k in low for k in ("autopilot", "misi penuh", "jalankan semua", "kerjakan semua")):
            return "run_autopilot_mission", {"style": self._detect_style_from_text(low), "count": 1}, "Menjalankan misi autopilot penuh."

        if any(k in low for k in ("kalender", "rencana konten", "content plan")):
            m_days = re.search(r"(\d+)\s*hari", low)
            days = int(m_days.group(1)) if m_days else 7
            return "create_content_calendar", {"days": days}, f"Membuat kalender konten {days} hari."

        # Pengaturan studio
        if any(k in low for k in ("ganti suara", "ubah suara", "hemat kuota", "pakai edge", "pakai elevenlabs", "pakai gemini tts", "ganti gaya", "ubah gaya", "ganti preset", "ubah preset")):
            s_args: dict[str, Any] = {}
            st = self._detect_style_from_text(low)
            if st is not None:
                s_args["style"] = st
            if any(k in low for k in ("edge", "hemat kuota")):
                s_args["voice_engine"] = "edge"
            elif "gemini tts" in low:
                s_args["voice_engine"] = "gemini"
            elif "elevenlabs" in low or "auto" in low:
                s_args["voice_engine"] = "auto"
            if "fast" in low or "cepat" in low or "kilat" in low:
                s_args["preset"] = "fast"
            elif "ultra" in low:
                s_args["preset"] = "ultra"
            elif "balanced" in low or "hd" in low:
                s_args["preset"] = "balanced"
            if "solo" in low:
                s_args["dialogue"] = False
            elif "duet" in low:
                s_args["dialogue"] = True
            return "update_studio_settings", s_args, "Memperbarui pengaturan studio."

        if any(k in low for k in ("upload live", "posting live", "terbitkan")):
            return "publish_video", {"video_id": "latest", "live": True}, "Menyiapkan gerbang persetujuan upload LIVE."
        if any(k in low for k in ("uji upload", "dry-run", "dry run", "cek upload")):
            return "publish_video", {"video_id": "latest", "live": False}, "Menjalankan uji upload (dry-run)."

        if any(k in low for k in ("audit", "skor viral", "nilai video", "cek kualitas")):
            return "audit_video", {"video_id": "latest"}, "Mengaudit video terbaru."

        if any(k in low for k in ("carousel", "slide", "caption", "utas", "thread")):
            return "generate_carousel_and_captions", {"video_id": "latest", "send_to_chat": True}, "Membuat carousel & paket caption."

        if any(k in low for k in ("sekuel", "part 2", "lanjutan")):
            return "plan_sequel", {"video_id": "latest"}, "Merancang sekuel Part 2."

        if any(k in low for k in ("jadwalkan", "jadwal tayang", "slot jam emas")):
            m_cnt = re.search(r"(\d+)\s*video", low)
            return "schedule_videos", {"count": int(m_cnt.group(1)) if m_cnt else 3}, "Menjadwalkan video ke jam emas."

        if any(k in low for k in ("laporan", "status", "daftar video", "cek studio", "memori saya")):
            return "list_library_and_report", {}, "Memeriksa status studio."

        if any(k in low for k in ("tren", "trending", "ide viral", "topik viral")):
            return "find_trending_topics", {"category": "all", "limit": 5}, "Mencari topik viral & tren."

        if any(k in low for k in ("buatkan", "buat ", "bikin ", "bikinin", "render ")):
            topic = re.sub(r"^(tolong\s+)?(buatkan|buat|bikin|bikinin|render)\s+(saya\s+)?(video\s+)?(html\s+)?(3d|diorama|stickman|whiteboard|infografis|kartun|chibi|maskot|robot|papercut|pixel|clay|plastisin|komik|peta|blender|anime|2d|kilat|hd)?\s*(tentang|soal)?\s*", "", msg, flags=re.IGNORECASE).strip()
            st = self._detect_style_from_text(low)
            preset = "fast" if any(k in low for k in ("kilat", "cepat", "fast")) else None
            return "create_video", {"topic": topic or msg, "style": st, "preset": preset}, "Merakit video Shorts."

        if any(k in low for k in ("cari ", "riset ", "apa itu", "jelaskan")):
            return "web_research", {"query": msg, "max_results": 4}, "Meriset informasi di internet."

        # Ide topik video standalone pendek langsung diarahkan ke create_video
        if 2 <= len(msg.split()) <= 16 and not any(
            k in low for k in ("status", "laporan", "video saya", "memori", "jadwal", "audit", "upload", "pengaturan", "preset", "gaya", "suara")
        ):
            return "create_video", {"topic": msg, "style": self._detect_style_from_text(low), "preset": None}, "Merakit video Shorts sesuai topik."

        return "list_library_and_report", {}, "Memeriksa status studio."

    def _format_fallback_reply(self, action: str, result: dict, note: str) -> str:
        if result.get("status") not in ("ok", "awaiting_user_approval"):
            return f"⚠️ {note} belum berhasil: {result.get('error', 'terjadi kendala')}."
        if action == "remember_preference":
            return f"🧠 Siap! Sudah saya ingat permanen: \"{result.get('saved', '')}\" (total {result.get('total_memory', 0)} memori)."
        if action == "forget_memory":
            return f"🧹 Memori berhasil diperbarui (dihapus: {result.get('removed', result.get('removed_item', 0))}, tersisa: {result.get('remaining', 0)})."
        if action == "update_studio_settings":
            cur = result.get("current") or {}
            return (
                f"⚙️ Pengaturan studio diperbarui!\n"
                f"• Gaya: {cur.get('style_name')}\n"
                f"• Preset: {str(cur.get('preset', '')).upper()}\n"
                f"• Mesin suara: {str(cur.get('voice_engine', '')).upper()} ({cur.get('voice')})"
            )
        if action == "create_content_calendar":
            return f"🗓️ Kalender konten {result.get('days')} hari tersimpan di `{result.get('file')}`:\n\n{result.get('preview', '')}"
        if action == "web_research":
            lines = [f"🌐 Hasil riset untuk \"{result.get('query')}\":"]
            for s in (result.get("sources") or [])[:4]:
                lines.append(f"• {s.get('title')}: {str(s.get('snippet', ''))[:180]}")
            return "\n".join(lines)
        if action == "find_trending_topics":
            lines = ["📡 Rekomendasi topik viral hari ini:"]
            if result.get("google_trends_id"):
                lines.append("• Google Trends ID: " + ", ".join(result["google_trends_id"][:5]))
            for t in (result.get("curated_viral") or [])[:4]:
                lines.append(f"• {t}")
            return "\n".join(lines)
        if action == "audit_video":
            return (
                f"🔬 Hasil audit \"{result.get('title')}\":\n"
                f"• Skor Viral: {result.get('viral_score')}/100\n"
                f"• Teknis: {result.get('resolution')} @ {result.get('fps')}fps, {result.get('duration_sec')}s, {result.get('size_mb')} MB"
            )
        if action == "create_video":
            return (
                f"🎬 Video selesai dibuat!\n"
                f"• Judul: {result.get('title')}\n"
                f"• Gaya: {result.get('style_name')}\n"
                f"• Skor Viral: {result.get('viral_score')}/100"
            )
        if action == "schedule_videos":
            lines = [f"📅 {result.get('scheduled_count')} video dijadwalkan ke jam emas:"]
            for s in result.get("schedule") or []:
                lines.append(f"• {s.get('publish_at')} — {s.get('title')}")
            return "\n".join(lines)
        if action == "publish_video":
            if result.get("status") == "awaiting_user_approval":
                return "🛡️ Tombol persetujuan Upload LIVE sudah dikirim di atas. Klik Setujui bila siap terbit!"
            return "🧪 Uji upload (dry-run) selesai. Cek status platform di /sosmed."
        if action == "list_library_and_report":
            return (
                f"📊 Status Studio:\n"
                f"• Video siap: {result.get('videos_count')}\n"
                f"• Gaya aktif: {result.get('active_style')}\n"
                f"• Preset: {str(result.get('preset', '')).upper()}\n"
                f"• Mesin suara: {str(result.get('voice_engine', '')).upper()}\n"
                f"• Antrean jadwal: {result.get('queued_schedules')}\n"
                f"• Memori tersimpan: {len(result.get('memory') or [])} item"
            )
        return f"✅ {note} selesai! ({json.dumps(result, ensure_ascii=False)[:400]})"

    def run(self, user_message: str) -> dict:
        """Jalankan loop agen otonom hingga final_answer atau max_steps."""
        t0 = time.time()
        steps_log: list[dict] = []
        used_ai = "fallback_rule_planner"
        quick_actions: list[dict] = []
        final_reply = ""

        messages: list[dict] = [{"role": "system", "content": self._build_system_prompt()}]
        messages.extend(self._get_history())
        messages.append({"role": "user", "content": (user_message or "").strip()})

        for step_idx in range(1, self.max_steps + 1):
            try:
                raw_text, model_label = chat_completion(
                    messages,
                    json_mode=True,
                    temperature=0.35,
                    timeout_base=60,
                )
                used_ai = model_label
                cleaned = _clean_json_response(raw_text)
                parsed = json.loads(cleaned)
                if not isinstance(parsed, dict):
                    raise ValueError("Respons agen bukan objek JSON.")
            except (AIProviderError, ValueError, json.JSONDecodeError) as exc:
                # Jika sudah ada langkah sukses dari LLM, susun ringkasan langsung
                if steps_log:
                    lines = ["✅ Tugas selesai dikerjakan (fallback ringkasan):"]
                    for st in steps_log:
                        lines.append(f"• {st['action']}: {st['status']}")
                    final_reply = "\n".join(lines)
                    break
                # Jika LLM belum bisa dihubungi sejak awal, pakai fallback planner deterministik
                action, args, note = self._fallback_plan_action(user_message)
                self.toolbox._emit(f"⚡ Mode cepat (fallback): {note}")
                result = self.toolbox.execute(action, args)
                steps_log.append({
                    "step": 1,
                    "action": action,
                    "args": args,
                    "status": result.get("status", "ok"),
                    "summary": str(result)[:220],
                })
                final_reply = self._format_fallback_reply(action, result, note)
                if isinstance(exc, AIProviderError):
                    final_reply += "\n\n(Tips: isi GEMINI_API_KEY gratis agar penalaran multi-langkah Gemini 2.5 Pro aktif penuh.)"
                quick_actions = [
                    {"label": "🚀 Misi Autopilot", "prompt": "Jalankan misi autopilot penuh"},
                    {"label": "📊 Status Studio", "prompt": "Cek status studio dan laporan"},
                ]
                break

            action = str(parsed.get("action") or "final_answer").strip()
            args = parsed.get("args") if isinstance(parsed.get("args"), dict) else {}
            thought = str(parsed.get("thought") or "").strip()
            raw_qa = parsed.get("quick_actions") if isinstance(parsed.get("quick_actions"), list) else []

            if action == "final_answer":
                final_reply = str(parsed.get("reply") or thought or "Selesai!").strip()
                quick_actions = [
                    {
                        "label": str(q.get("label") or "")[:30],
                        "prompt": str(q.get("prompt") or "")[:200],
                    }
                    for q in raw_qa[:3]
                    if isinstance(q, dict) and q.get("label") and q.get("prompt")
                ]
                break

            self.toolbox._emit(f"🔄 Langkah {step_idx}: {action}")
            result = self.toolbox.execute(action, args)
            compact_result = json.dumps(result, ensure_ascii=False)[:1800]
            steps_log.append({
                "step": step_idx,
                "action": action,
                "args": args,
                "status": result.get("status", "ok"),
                "summary": compact_result[:220],
            })

            messages.append({"role": "assistant", "content": json.dumps(parsed, ensure_ascii=False)[:1400]})
            messages.append({
                "role": "user",
                "content": (
                    f"[HASIL TOOL {action}]: {compact_result}\n"
                    "Lanjutkan ke langkah berikutnya jika tugas belum lengkap, atau jawab dengan action=\"final_answer\"."
                ),
            })

        if not final_reply:
            summary_lines = ["✅ Seluruh langkah sudah dijalankan:"]
            for st in steps_log:
                summary_lines.append(f"• {st['action']} → {st['status']}")
            final_reply = "\n".join(summary_lines)

        self._append_history(user_message, final_reply)
        return {
            "reply": final_reply,
            "steps": steps_log,
            "quick_actions": quick_actions,
            "used_ai": used_ai,
            "elapsed_sec": round(time.time() - t0, 1),
        }
