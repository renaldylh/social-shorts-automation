"""Modul Autonomous Analytics & Sequel Engine (Pelacak Performa & Pembuat Konten Sekuel Part-2).
Mencatat statistik produksi konten, mengaudit paket video secara nyata (ffprobe + props),
mengestimasi potensi jangkauan omnichannel, membaca statistik live YouTube (jika terhubung),
serta menghasilkan topik lanjutan (Part 2, Part 3) untuk topik berdaya retensi tinggi.
"""

import html
import json
import re
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict

from .config import ROOT, env, has_key

ANALYTICS_FILE = ROOT / "data" / "analytics_history.json"
PUBLISHED_FILE = ROOT / "data" / "published.json"
QUEUE_FILE = ROOT / "data" / "upload_queue.json"


def _load_json(path: Path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def record_production_event(video_id: str, title: str, category: str = "sains",
                            languages: Optional[List[str]] = None,
                            render_seconds: Optional[float] = None,
                            duration_sec: Optional[float] = None,
                            viral_score: Optional[int] = None,
                            preset: Optional[str] = None) -> dict:
    """Catat video baru yang selesai diproduksi ke dalam riwayat analitik lokal."""
    ANALYTICS_FILE.parent.mkdir(parents=True, exist_ok=True)
    history = _load_json(ANALYTICS_FILE, []) if ANALYTICS_FILE.exists() else []

    event = {
        "id": video_id,
        "title": title,
        "category": category,
        "languages": languages or ["id"],
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "estimated_impressions": 15000 * len(languages or ["id"]) * 5,  # 5 platform omnichannel
        "status": "PRODUCED"
    }
    if render_seconds is not None:
        event["render_seconds"] = round(float(render_seconds), 2)
    if duration_sec is not None:
        event["duration_sec"] = round(float(duration_sec), 2)
    if viral_score is not None:
        event["viral_score"] = int(viral_score)
    if preset:
        event["preset"] = preset

    # Hapus duplikat id jika ada
    history = [h for h in history if h.get("id") != video_id]
    history.append(event)
    ANALYTICS_FILE.write_text(json.dumps(history, indent=2, ensure_ascii=False), encoding="utf-8")
    return event


# ---------------------------------------------------------------------------
# Audit nyata 1 paket video
# ---------------------------------------------------------------------------
def _ffprobe(video: Path) -> dict:
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries",
             "format=duration,size,bit_rate:stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels",
             "-of", "json", str(video)],
            capture_output=True, text=True, timeout=30,
        )
        return json.loads(out.stdout or "{}")
    except Exception:
        return {}


def _clamp(v: float, lo: int = 0, hi: int = 100) -> int:
    return int(max(lo, min(hi, round(v))))


def analyze_video_package(video_dir: Path) -> dict:
    """Audit 0–100 sebuah paket video: hook, pacing, variasi visual, kesiapan monetisasi."""
    video_dir = Path(video_dir)
    video = video_dir / "video-final.mp4"
    props = _load_json(video_dir / "explainer_props.json", {})
    words = _load_json(video_dir / "word_timings.json", [])
    meta = _load_json(video_dir / "metadata.json", {})
    title = meta.get("title") or props.get("title") or video_dir.name

    probe = _ffprobe(video) if video.exists() else {}
    fmt = probe.get("format", {})
    streams = probe.get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), {})
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), {})
    duration = float(fmt.get("duration") or props.get("durationSec") or 0.0)
    size_mb = round(int(fmt.get("size") or 0) / 1_048_576, 2)
    fps_raw = v_stream.get("r_frame_rate", "0/1")
    try:
        n, d = fps_raw.split("/")
        fps = round(float(n) / max(1.0, float(d)), 2)
    except Exception:
        fps = 0.0
    width, height = int(v_stream.get("width") or 0), int(v_stream.get("height") or 0)

    beats = props.get("beats", [])
    layouts = [b.get("layout") for b in beats if b.get("layout")]
    illustrations = [b.get("illustration") or b.get("sceneSetting") for b in beats]
    unique_layouts = len(set(layouts))
    unique_illus = len({i for i in illustrations if i})

    # Hook: 3 detik pertama
    first_words = [w for w in words if float(w.get("start", 99)) < 3.0]
    hook_text = " ".join(w.get("word", "") for w in first_words).lower()
    hook_score = 55
    if "?" in (meta.get("script_data", {}).get("hook", "") or title):
        hook_score += 15
    if any(
        k in hook_text
        for k in ("kenapa", "kok", "ternyata", "rahasia", "tahukah", "bagaimana", "benarkah", "apa", "pernah")
    ):
        hook_score += 15
    if layouts and layouts[0] in ("hook_burst", "big_stat", "twist_reveal"):
        hook_score += 10
    if beats and float(beats[0].get("endSec", 9)) <= 3.5:
        hook_score += 5
    hook_score = _clamp(hook_score)

    # Pacing: kata per menit (ideal 150–185 untuk Shorts edukasi)
    wpm = round(len(words) / (duration / 60.0), 1) if duration > 0 and words else 0.0
    if wpm == 0:
        pacing_score = 50
    elif 150 <= wpm <= 185:
        pacing_score = 95
    else:
        pacing_score = _clamp(95 - abs(wpm - 167) * 0.9)
    avg_beat = (duration / len(beats)) if beats else 0
    if beats and avg_beat > 9:
        pacing_score = _clamp(pacing_score - 10)

    # Variasi visual
    variety_score = _clamp(30 + unique_layouts * 8 + unique_illus * 3)

    # Kesiapan monetisasi
    checks = {
        "cover": (video_dir / "cover.jpg").exists(),
        "carousel": len(list((video_dir / "carousel").glob("*.png"))) >= 6 if (video_dir / "carousel").exists() else False,
        "pinned_comment": (video_dir / "pinned_comment.txt").exists(),
        "titles_ab": (video_dir / "titles_ab.txt").exists(),
        "caption_youtube": (video_dir / "caption_youtube.txt").exists(),
        "caption_tiktok": (video_dir / "caption_tiktok.txt").exists(),
        "caption_instagram": (video_dir / "caption_instagram.txt").exists(),
        "subtitle": (video_dir / "subtitle.srt").exists(),
        "audio_44k": str(a_stream.get("sample_rate", "")) == "44100",
    }
    monetization_score = _clamp(sum(checks.values()) / len(checks) * 100)
    shorts_eligible = 0 < duration <= 60.5
    tiktok_rewards_eligible = duration >= 60.0

    viral_score = _clamp(hook_score * 0.35 + pacing_score * 0.25 + variety_score * 0.2 + monetization_score * 0.2)

    recs: list[str] = []
    if not shorts_eligible and duration > 0:
        recs.append(f"Durasi {duration:.1f}s > 60s: pangkas naskah ±{int(duration - 58)}s agar lolos YouTube Shorts klasik (atau biarkan untuk TikTok Creator Rewards ≥ 60s).")
    if wpm and wpm < 150:
        recs.append(f"Tempo bicara {wpm} kata/menit agak lambat — naikkan EDGE_TTS_RATE ke +10% untuk retensi lebih tinggi.")
    if wpm > 190:
        recs.append(f"Tempo {wpm} kata/menit terlalu cepat — turunkan rate agar anak-anak tetap paham.")
    if hook_score < 75:
        recs.append("Hook 3 detik pertama kurang tajam: mulai dengan pertanyaan 'Kenapa…?' atau angka mengejutkan.")
    if unique_layouts < 6 and beats:
        recs.append(f"Hanya {unique_layouts} variasi layout — tambah beat world_spotlight / story_panel / big_stat.")
    for k, ok in checks.items():
        if not ok:
            recs.append(f"Lengkapi aset: {k}.")
    if not recs:
        recs.append("Paket sudah optimal! Upload di jam emas (07:30 / 12:15 / 19:45 WIB) dan pin komentar pertama.")

    # Proyeksi RPM (estimasi kasar pasar Indonesia, bukan janji penghasilan)
    rpm_projection = {
        "youtube_shorts_idr_per_1000": "Rp 300–900",
        "facebook_reels_idr_per_1000": "Rp 1.000–3.000",
        "tiktok_rewards_idr_per_1000": "Rp 1.500–4.000 (video ≥ 60s)" if tiktok_rewards_eligible else "tidak eligible (< 60s)",
        "affiliate_note": "Affiliate (Shopee/TikTok Shop) biasanya penyumbang terbesar untuk akun baru.",
    }

    return {
        "id": video_dir.name,
        "title": title,
        "exists": video.exists(),
        "duration_sec": round(duration, 2),
        "resolution": f"{width}x{height}" if width else "-",
        "fps": fps,
        "video_codec": v_stream.get("codec_name"),
        "audio_codec": a_stream.get("codec_name"),
        "audio_sample_rate": a_stream.get("sample_rate"),
        "size_mb": size_mb,
        "beat_count": len(beats),
        "unique_layouts": unique_layouts,
        "unique_illustrations": unique_illus,
        "word_count": len(words),
        "wpm": wpm,
        "hook_score": hook_score,
        "pacing_score": pacing_score,
        "variety_score": variety_score,
        "monetization_score": monetization_score,
        "viral_score": viral_score,
        "shorts_eligible": shorts_eligible,
        "tiktok_rewards_eligible": tiktok_rewards_eligible,
        "asset_checks": checks,
        "recommendations": recs,
        "rpm_projection": rpm_projection,
    }


def _bar(score: int) -> str:
    filled = max(0, min(10, round(score / 10)))
    return "█" * filled + "░" * (10 - filled)


def format_video_audit_html(audit: dict) -> str:
    """Format hasil audit video untuk Telegram (parse_mode=HTML)."""
    e = html.escape
    lines = [
        f"🔬 <b>AUDIT VIRAL VIDEO</b>",
        f"🎬 <b>{e(str(audit.get('title', '-')))}</b>",
        "",
        f"⭐ Skor Viral: <b>{audit.get('viral_score', 0)}/100</b>",
        f"<code>Hook      {_bar(audit.get('hook_score', 0))} {audit.get('hook_score', 0)}</code>",
        f"<code>Pacing    {_bar(audit.get('pacing_score', 0))} {audit.get('pacing_score', 0)}</code>",
        f"<code>Variasi   {_bar(audit.get('variety_score', 0))} {audit.get('variety_score', 0)}</code>",
        f"<code>Monetisasi{_bar(audit.get('monetization_score', 0))} {audit.get('monetization_score', 0)}</code>",
        "",
        f"📐 {e(str(audit.get('resolution')))} @ {audit.get('fps')}fps • {audit.get('duration_sec')}s • {audit.get('size_mb')} MB",
        f"🗣️ {audit.get('word_count')} kata • {audit.get('wpm')} kata/menit • {audit.get('beat_count')} beat / {audit.get('unique_layouts')} layout",
        f"✅ Shorts ≤60s: {'Ya' if audit.get('shorts_eligible') else 'Tidak'} • TikTok Rewards ≥60s: {'Ya' if audit.get('tiktok_rewards_eligible') else 'Tidak'}",
        "",
        "💡 <b>Rekomendasi:</b>",
    ]
    for r in audit.get("recommendations", [])[:6]:
        lines.append(f"• {e(r)}")
    rpm = audit.get("rpm_projection", {})
    if rpm:
        lines += [
            "",
            "💰 <b>Proyeksi RPM (estimasi):</b>",
            f"• YouTube Shorts: {e(rpm.get('youtube_shorts_idr_per_1000', '-'))} / 1.000 view",
            f"• Facebook Reels: {e(rpm.get('facebook_reels_idr_per_1000', '-'))} / 1.000 view",
            f"• TikTok Rewards: {e(rpm.get('tiktok_rewards_idr_per_1000', '-'))}",
            f"<i>{e(rpm.get('affiliate_note', ''))}</i>",
        ]
    return "\n".join(lines)


def fetch_youtube_live_stats() -> Optional[dict]:
    """Statistik channel YouTube live (subscriber, view, video) jika YOUTUBE_API_KEY + YOUTUBE_CHANNEL_ID diisi."""
    if not (has_key("YOUTUBE_API_KEY") and has_key("YOUTUBE_CHANNEL_ID")):
        return None
    try:
        import requests
        r = requests.get(
            "https://www.googleapis.com/youtube/v3/channels",
            params={"part": "statistics,snippet", "id": env("YOUTUBE_CHANNEL_ID"), "key": env("YOUTUBE_API_KEY")},
            timeout=5,
        )
        if r.status_code != 200:
            return None
        items = r.json().get("items", [])
        if not items:
            return None
        st = items[0].get("statistics", {})
        return {
            "channel_title": items[0].get("snippet", {}).get("title", ""),
            "subscribers": int(st.get("subscriberCount", 0)),
            "views": int(st.get("viewCount", 0)),
            "videos": int(st.get("videoCount", 0)),
        }
    except Exception:
        return None


def get_analytics_summary() -> dict:
    """Ambil ringkasan performa dan estimasi metrik monetisasi studio Shorts."""
    published = _load_json(PUBLISHED_FILE, []) if PUBLISHED_FILE.exists() else []
    queue = _load_json(QUEUE_FILE, []) if QUEUE_FILE.exists() else []
    live_published = sum(1 for p in published if p.get("status") == "published")

    if not ANALYTICS_FILE.exists():
        return {
            "total_videos": 0,
            "total_productions": 0,
            "total_languages": 1,
            "total_languages_tracks": 1,
            "estimated_weekly_views": 0,
            "estimated_total_views": 0,
            "estimated_weekly_cuan_idr": 0,
            "top_categories": {},
            "top_category": "Sains",
            "recent_videos": [],
            "avg_viral_score": 0,
            "avg_render_seconds": 0,
            "live_published": live_published,
            "queue_count": len(queue),
        }

    history = _load_json(ANALYTICS_FILE, [])

    total_vids = len(history)
    cat_counts = {}
    total_lang_tracks = 0

    for h in history:
        cat = h.get("category", "umum")
        cat_counts[cat] = cat_counts.get(cat, 0) + 1
        total_lang_tracks += len(h.get("languages", ["id"]))

    top_cat = max(cat_counts, key=cat_counts.get) if cat_counts else "Sains"

    # Estimasi views realistis: 15.000 views per video di 5 platform (75.000 exposure/video)
    est_views = total_vids * 75000
    # Estimasi cuan: AdSense RPM Rp 300 + Affiliate conversion (Rp 25.000 per 1000 views)
    est_cuan = int((est_views / 1000) * 350) + (total_vids * 45000)

    scores = [h["viral_score"] for h in history if isinstance(h.get("viral_score"), (int, float))]
    renders = [h["render_seconds"] for h in history if isinstance(h.get("render_seconds"), (int, float))]

    return {
        "total_videos": total_vids,
        "total_productions": total_vids,
        "total_languages_tracks": total_lang_tracks,
        "estimated_weekly_views": est_views,
        "estimated_total_views": est_views,
        "estimated_weekly_cuan_idr": est_cuan,
        "top_categories": cat_counts,
        "top_category": top_cat,
        "recent_videos": history[-5:][::-1],
        "avg_viral_score": round(sum(scores) / len(scores), 1) if scores else 0,
        "avg_render_seconds": round(sum(renders) / len(renders), 1) if renders else 0,
        "live_published": live_published,
        "queue_count": len(queue),
    }


def generate_sequel_topic(
    original_topic: str,
    exclude_titles: Optional[list[str]] = None,
    parent_script: str = "",
    language: str = "id",
) -> dict:
    """Hasilkan topik lanjutan sekuel (Part 2) yang BENAR-BENAR nyambung dengan isi naskah Part 1."""
    from .ai import chat_completion, _clean_json_response
    import random

    excludes = [t.strip() for t in (exclude_titles or []) if str(t).strip()]
    excl_note = f"\nJANGAN ulangi/mirip dengan judul sebelumnya: {excludes}" if excludes else ""
    script_ctx = f"\nRINGKASAN ISI PART 1 (WAJIB NYAMBUNG & LANJUTKAN DARI SINI!):\n{parent_script[:900]}\n" if parent_script.strip() else ""
    lang = str(language or "id").strip().lower()
    lang_note = {
        "en": "Write sequel_title, hook, and continuity_brief in natural English.",
        "zh": "请用简体中文写出 sequel_title、hook 和 continuity_brief。",
        "ja": "sequel_title・hook・continuity_briefは自然な日本語で書いてください。",
    }.get(lang, "Tulis sequel_title, hook, dan continuity_brief dalam Bahasa Indonesia natural.")
    prompt = (
        f"Topik video Part 1 sebelumnya: '{original_topic}'.{script_ctx}\n"
        "Buatkan 1 TOPIK SEKUEL PART 2 yang **100% NYAMBUNG** langsung melanjutkan pertanyaan/twist/konsep terakhir dari Part 1 ke level berikutnya (BUKAN topik acak yang putus hubungan!). "
        "Jangan sekadar menambahkan 'Bagian 2:' di depan judul lama."
        f"{excl_note}\n{lang_note}\n"
        'Kembalikan HANYA JSON valid: {"sequel_title": "Judul Part 2 Baru (maks 68 huruf)", "hook": "Hook pembuka yang menyebut singkat Part 1 lalu membuka misteri baru", "continuity_brief": "1-2 kalimat panduan agar naskah Part 2 menyambung langsung dari Part 1"}'
    )
    try:
        raw, _lbl = chat_completion(
            [
                {"role": "system", "content": "Kamu serial content strategist video edukasi pendek. Balas JSON valid saja."},
                {"role": "user", "content": prompt},
            ],
            json_mode=True,
            temperature=0.78,
            timeout_base=30,
        )
        parsed = json.loads(_clean_json_response(raw))
        st = str(parsed.get("sequel_title") or "").strip()
        hk = str(parsed.get("hook") or "").strip()
        cb = str(parsed.get("continuity_brief") or "").strip()
        if st and st.lower() != original_topic.strip().lower():
            return {
                "sequel_title": st[:110],
                "hook": hk[:160],
                "continuity_brief": cb[:260] or f"Lanjutkan langsung fakta utama dari Part 1 '{original_topic}'.",
            }
    except Exception:
        pass

    core = re.sub(r"^(?:mengapa|kenapa|bagaimana|apakah)\s+", "", (original_topic or "").strip(), flags=re.IGNORECASE).rstrip("?!.")
    templates = [
        (f"Lanjutan {core}: Sisi Lain yang Belum Terjawab", f"Di Part 1 kita bahas {core} — tapi masih ada rahasia besar yang belum kita buka!", f"Sambung langsung dari Part 1 tentang {original_topic}; jawab pertanyaan lanjutan yang paling sering ditanyakan penonton."),
        (f"Kesalahan Fatal Soal {core} Setelah Tahu Faktanya", f"Setelah tahu fakta {core} sebelumnya, justru banyak orang melakukan kesalahan ini!", f"Mulai dengan merujuk singkat temuan Part 1 '{original_topic}', lalu bahas kesalahan praktis & solusinya."),
        (f"Bukti Nyata {core} di Dunia yang Jarang Orang Sadari", f"Kalau Part 1 tadi bikin kaget soal {core}, lihat contoh nyatanya sekarang!", f"Lanjutkan langsung konsep Part 1 '{original_topic}' dengan 2-3 contoh nyata sehari-hari."),
    ]
    title, hook, cb = random.choice(templates)
    return {"sequel_title": title[:110], "hook": hook[:160], "continuity_brief": cb}


def format_daily_dispatch_report() -> str:
    """Format teks laporan performa harian untuk notifikasi Telegram atau Web Dashboard."""
    summary = get_analytics_summary()
    vids = summary["total_videos"]
    cuan_formatted = f"Rp {summary['estimated_weekly_cuan_idr']:,}".replace(",", ".")
    views_formatted = f"{summary['estimated_weekly_views']:,}".replace(",", ".")

    report = (
        f"📊 <b>LAPORAN HARIAN STUDIO SHORTS OTONOM</b>\n\n"
        f"• Total Video Siap    : <b>{vids} Video</b>\n"
        f"• Sudah Terbit (live) : <b>{summary.get('live_published', 0)} posting</b>\n"
        f"• Antrean Jadwal      : <b>{summary.get('queue_count', 0)} video</b>\n"
        f"• Rata-rata Skor Viral: <b>{summary.get('avg_viral_score', 0)}/100</b>\n"
        f"• Rata-rata Render    : <b>{summary.get('avg_render_seconds', 0)} detik</b>\n"
        f"• Total Track Bahasa  : <b>{summary['total_languages_tracks']} Track (ID / EN / ES)</b>\n"
        f"• Potensi Jangkauan   : <b>{views_formatted} Tayangan Omnichannel</b>\n"
        f"• Proyeksi Pendapatan : <b>{cuan_formatted} / Minggu</b> <i>(estimasi kasar)</i>\n"
    )

    yt = fetch_youtube_live_stats()
    if yt:
        report += (
            f"\n📺 <b>YouTube Live ({html.escape(yt['channel_title'])}):</b>\n"
            f"  - Subscriber: <b>{yt['subscribers']:,}</b>\n"
            f"  - Total View: <b>{yt['views']:,}</b>\n"
            f"  - Video     : <b>{yt['videos']}</b>\n"
        ).replace(",", ".")

    report += "\n🔥 <b>Kategori Terbanyak:</b>\n"
    top = sorted(summary["top_categories"].items(), key=lambda kv: -kv[1])[:8]
    for cat, count in top:
        report += f"  - {html.escape(str(cat)[:60]).upper()}: {count} Video\n"

    report += (
        f"\n💡 <i>Target mingguan 1 Juta Rupiah sudah berada di jalur yang tepat! "
        f"Pastikan seluruh video di antrean diunggah sesuai jadwal jam emas.</i>"
    )
    return report
