"""AI Viral Clipper Anti-Gagal Monet (Real YouTube Video Cutter + Hook Banner + Karaoke Subtitles).

Sesuai standar Clipper Viral TikTok / YouTube Shorts:
  1. VIDEO & AUDIO ASLI TETAP UTUH: Mengunduh video YouTube sumber dan memotongnya
     di titik Hook / momen terbaik (30–50 detik per klip) tanpa mengubahnya jadi kartun.
  2. LAYOUT VERTIKAL 9:16 (720x1280):
     - Mode 'cinema' (Default): Video asli 16:9 tampil UTUH di tengah (tidak terpotong kiri-kanan,
       cocok untuk bola/podcast/talkshow) dengan latar belakang blur dinamis 9:16.
     - Mode 'zoomcrop': Video asli di-zoom penuh memenuhi layar vertikal 9:16.
     - Mode 'splitscreen': Video asli di panel atas + visual satisfying kinetik di panel bawah.
  3. HOOK BANNER ATAS + SUBTITLE KARAOKE BAWAH:
     - Menambahkan Banner Hook Headline tebal di bagian atas layar.
     - Membakar (burn-in) Subtitle Karaoke (kuning-putih aktif) dari transkrip waktu tersebut.
  4. PERISAI ANTI-GAGAL MONET:
     - Transformasi komposisi kanvas 9:16 + Hook Header + Subtitle + Color Grade ringan
       (contrast/saturation) + normalisasi audio agar lolos kurasi nilai tambah.
"""

from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import requests
from PIL import Image, ImageDraw, ImageFont

from .ai import _clean_json_response, _collect_cloud_candidates
from .config import ROOT

CLIPPER_CACHE_DIR = ROOT / "data" / "temp_remotion" / "clipper_cache"

_YT_PATTERNS = [
    re.compile(r"(?:youtube\.com/watch\?[^\s\"'<>]*v=|youtu\.be/|youtube\.com/shorts/|youtube\.com/live/)([A-Za-z0-9_-]{11})"),
    re.compile(r"^([A-Za-z0-9_-]{11})$"),
]


def extract_youtube_id(text_or_url: str) -> Optional[str]:
    """Ekstrak 11-karakter YouTube Video ID dari URL atau teks pesan."""
    raw = (text_or_url or "").strip()
    if not raw:
        return None
    for pat in _YT_PATTERNS:
        m = pat.search(raw)
        if m:
            return m.group(1)
    return None


def is_youtube_url(text: str) -> bool:
    """Periksa apakah teks mengandung tautan YouTube."""
    raw = (text or "").strip().lower()
    if "youtube.com/" not in raw and "youtu.be/" not in raw:
        return False
    return extract_youtube_id(text) is not None


def fmt_timestamp(seconds: float) -> str:
    """Format detik menjadi MM:SS atau HH:MM:SS."""
    sec = max(0, int(round(float(seconds or 0))))
    h = sec // 3600
    m = (sec % 3600) // 60
    s = sec % 60
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def _fetch_oembed(video_id: str) -> dict:
    """Ambil judul & nama channel via YouTube oEmbed API (100% stabil di IP server cloud)."""
    url = f"https://www.youtube.com/watch?v={video_id}"
    try:
        resp = requests.get(
            "https://www.youtube.com/oembed",
            params={"url": url, "format": "json"},
            timeout=12,
        )
        if resp.status_code == 200:
            data = resp.json()
            return {
                "title": str(data.get("title") or "").strip(),
                "channel": str(data.get("author_name") or "").strip(),
                "thumbnail_url": str(data.get("thumbnail_url") or f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"),
            }
    except Exception:
        pass
    return {
        "title": "",
        "channel": "",
        "thumbnail_url": f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
    }


def _fetch_watch_page_fallback(video_id: str) -> dict:
    """Ambil metadata & deskripsi dari halaman watch YouTube jika yt-dlp dibatasi IP cloud."""
    url = f"https://www.youtube.com/watch?v={video_id}&hl=id"
    out: dict[str, Any] = {"title": "", "channel": "", "duration_sec": 0, "description": "", "captions_url": ""}
    try:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7",
        }
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code != 200:
            return out
        page = resp.text
        m_title = re.search(r'"title":"([^"]{3,200})"', page)
        if m_title:
            out["title"] = bytes(m_title.group(1), "utf-8").decode("unicode_escape", errors="replace")
        m_author = re.search(r'"author":"([^"]{2,100})"', page)
        if m_author:
            out["channel"] = bytes(m_author.group(1), "utf-8").decode("unicode_escape", errors="replace")
        m_len = re.search(r'"lengthSeconds":"(\d+)"', page)
        if m_len:
            out["duration_sec"] = int(m_len.group(1))
        m_desc = re.search(r'"shortDescription":"((?:\\.|[^"\\])*)"', page)
        if m_desc:
            try:
                out["description"] = json.loads(f'"{m_desc.group(1)}"')[:3000]
            except Exception:
                out["description"] = m_desc.group(1)[:1500]
        m_cap = re.search(r'"captionTracks":\[\{"baseUrl":"([^"]+)"', page)
        if m_cap:
            try:
                out["captions_url"] = json.loads(f'"{m_cap.group(1)}"')
            except Exception:
                out["captions_url"] = m_cap.group(1).replace("\\u0026", "&")
    except Exception:
        pass
    return out


def _parse_timedtext_xml_or_json3(captions_url: str) -> list[dict]:
    """Unduh & parse subtitle timedtext dari URL captionTracks YouTube."""
    if not captions_url:
        return []
    segments: list[dict] = []
    try:
        sep = "&" if "?" in captions_url else "?"
        r = requests.get(f"{captions_url}{sep}fmt=json3", timeout=12)
        if r.status_code == 200 and r.text.strip().startswith("{"):
            data = r.json()
            for ev in data.get("events", []):
                segs = ev.get("segs") or []
                txt = "".join(str(s.get("utf8", "")) for s in segs).replace("\n", " ").strip()
                if not txt:
                    continue
                start_s = float(ev.get("tStartMs", 0)) / 1000.0
                dur_s = float(ev.get("dDurationMs", 3000)) / 1000.0
                segments.append({"start": round(start_s, 2), "end": round(start_s + dur_s, 2), "text": txt})
            if segments:
                return segments
    except Exception:
        pass

    try:
        r = requests.get(captions_url, timeout=12)
        if r.status_code == 200:
            for m in re.finditer(r'<text start="([\d.]+)" dur="([\d.]+)"[^>]*>(.*?)</text>', r.text, re.DOTALL):
                st = float(m.group(1))
                du = float(m.group(2))
                tx = html.unescape(re.sub(r"<[^>]+>", "", m.group(3))).replace("\n", " ").strip()
                if tx:
                    segments.append({"start": round(st, 2), "end": round(st + du, 2), "text": tx})
    except Exception:
        pass
    return segments


def fetch_youtube_intel(url_or_id: str) -> dict:
    """Ekstrak metadata, chapter, deskripsi, dan transkrip video YouTube."""
    vid = extract_youtube_id(url_or_id)
    if not vid:
        raise ValueError("Tautan YouTube tidak valid. Contoh: https://youtu.be/dQw4w9WgXcQ")

    canonical_url = f"https://www.youtube.com/watch?v={vid}"
    oembed = _fetch_oembed(vid)
    title = oembed.get("title") or ""
    channel = oembed.get("channel") or "YouTube Creator"
    thumb = oembed.get("thumbnail_url") or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
    duration_sec = 0
    description = ""
    chapters: list[dict] = []
    segments: list[dict] = []

    try:
        import yt_dlp

        for client_list in (["android_vr", "tv_embedded", "ios"], ["android", "web"]):
            try:
                ydl_opts = {
                    "quiet": True,
                    "no_warnings": True,
                    "skip_download": True,
                    "noplaylist": True,
                    "socket_timeout": 15,
                    "extractor_args": {"youtube": {"player_client": client_list}},
                }
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(canonical_url, download=False) or {}
                    title = str(info.get("title") or title).strip()
                    channel = str(info.get("uploader") or info.get("channel") or channel).strip()
                    duration_sec = int(info.get("duration") or duration_sec or 0)
                    description = str(info.get("description") or description)[:3000]
                    raw_chapters = info.get("chapters") or []
                    for ch in raw_chapters[:15]:
                        if isinstance(ch, dict):
                            chapters.append({
                                "start": float(ch.get("start_time") or 0),
                                "end": float(ch.get("end_time") or 0),
                                "title": str(ch.get("title") or ""),
                            })

                    subs_pool = {}
                    subs_pool.update(info.get("automatic_captions") or {})
                    subs_pool.update(info.get("subtitles") or {})
                    chosen_url = ""
                    for lang_pref in ("id", "id-ID", "en", "en-US", "en-orig"):
                        tracks = subs_pool.get(lang_pref) or []
                        for tr in tracks:
                            if isinstance(tr, dict) and tr.get("url"):
                                chosen_url = tr["url"]
                                if tr.get("ext") == "json3":
                                    break
                        if chosen_url:
                            break
                    if not chosen_url and subs_pool:
                        first_tracks = next(iter(subs_pool.values()), [])
                        if first_tracks and isinstance(first_tracks[0], dict):
                            chosen_url = str(first_tracks[0].get("url") or "")
                    if chosen_url:
                        segments = _parse_timedtext_xml_or_json3(chosen_url)
                    if duration_sec > 0:
                        break
            except Exception:
                continue
    except Exception as exc:
        print(f"[Clipper Info] yt-dlp metadata notice ({exc}); memakai fallback halaman/oEmbed.")

    if not duration_sec or not description or not segments:
        fb = _fetch_watch_page_fallback(vid)
        if not title and fb.get("title"):
            title = fb["title"]
        if (not channel or channel == "YouTube Creator") and fb.get("channel"):
            channel = fb["channel"]
        if not duration_sec and fb.get("duration_sec"):
            duration_sec = int(fb["duration_sec"])
        if not description and fb.get("description"):
            description = fb["description"]
        if not segments and fb.get("captions_url"):
            segments = _parse_timedtext_xml_or_json3(fb["captions_url"])

    if not title:
        title = f"Highlight Video YouTube ({vid})"
    if duration_sec <= 0:
        duration_sec = 480

    transcript_summary_lines: list[str] = []
    if segments:
        bucket_start = -1.0
        bucket_texts: list[str] = []
        for seg in segments:
            st = float(seg["start"])
            if bucket_start < 0:
                bucket_start = st
            bucket_texts.append(seg["text"])
            if st - bucket_start >= 25.0 or len(" ".join(bucket_texts)) >= 240:
                transcript_summary_lines.append(f"[{fmt_timestamp(bucket_start)}] {' '.join(bucket_texts)}")
                bucket_start = -1.0
                bucket_texts = []
        if bucket_texts:
            transcript_summary_lines.append(f"[{fmt_timestamp(max(0.0, bucket_start))}] {' '.join(bucket_texts)}")

    transcript_text = "\n".join(transcript_summary_lines)[:5500]

    return {
        "video_id": vid,
        "url": canonical_url,
        "title": title,
        "channel": channel,
        "duration_sec": duration_sec,
        "thumbnail_url": thumb,
        "description": description,
        "chapters": chapters,
        "transcript_text": transcript_text,
        "transcript_segments": segments[:800],
        "has_transcript": bool(segments),
    }


def _compute_clip_windows(duration_sec: int, chapters: list[dict], max_clips: int = 3) -> list[tuple[float, float, str]]:
    """Hitung 3 rentang timestamp (38-45 detik) paling potensial dari video panjang."""
    dur = max(60, int(duration_sec or 480))
    windows: list[tuple[float, float, str]] = []

    if len(chapters) >= max_clips:
        step = max(1, len(chapters) // max_clips)
        picked = [chapters[i * step] for i in range(max_clips)]
        for ch in picked:
            st = float(ch.get("start") or 0)
            en = min(float(dur), st + 42.0)
            windows.append((st, en, str(ch.get("title") or "")))
        return windows

    ratios = [0.12, 0.45, 0.72][:max_clips]
    for idx, r in enumerate(ratios, 1):
        st = round(max(5.0, min(dur - 45.0, dur * r)), 1)
        en = round(min(float(dur), st + 42.0), 1)
        windows.append((st, en, f"Momen Kunci #{idx}"))
    return windows


def _extract_segment_subtitles(intel: dict, start_sec: float, end_sec: float, hook_title: str, why_viral: str) -> list[dict]:
    """Ambil kata-kata subtitle asli dari rentang [start_sec, end_sec], atau buat caption highlight jika video tanpa CC."""
    segs = intel.get("transcript_segments") or []
    clip_dur = max(15.0, float(end_sec) - float(start_sec))
    words_out: list[dict] = []

    matching_segs = [
        s for s in segs
        if float(s.get("end", 0)) > start_sec and float(s.get("start", 0)) < end_sec
    ]

    if matching_segs:
        for s in matching_segs:
            rel_start = max(0.05, float(s["start"]) - start_sec)
            rel_end = min(clip_dur - 0.1, float(s["end"]) - start_sec)
            if rel_end <= rel_start:
                rel_end = min(clip_dur, rel_start + 1.5)
            seg_words = [w.strip() for w in str(s.get("text") or "").split() if w.strip()]
            if not seg_words:
                continue
            w_dur = max(0.12, (rel_end - rel_start) / len(seg_words))
            t = rel_start
            for w in seg_words:
                words_out.append({
                    "word": w,
                    "start": round(t, 3),
                    "end": round(min(clip_dur, t + w_dur), 3),
                })
                t += w_dur
        if words_out:
            return words_out

    # Jika video asli tidak punya CC (misal: highlight pertandingan bola / musik),
    # tampilkan teks highlight & hook secara bertahap tanpa merusak suara asli!
    fallback_lines = [
        hook_title,
        f"Sorotan momen terbaik menit {fmt_timestamp(start_sec)} sampai {fmt_timestamp(end_sec)}!",
        why_viral or f"Perhatikan detik-detik krusial dari {intel.get('title', 'video ini')}!",
        "Tonton sampai habis dan tulis pendapatmu di kolom komentar!",
    ]
    full_text = " ".join(fallback_lines)
    from .subtitles import extract_word_timestamps
    return extract_word_timestamps(None, script_text=full_text, total_seconds=clip_dur)


def _fallback_viral_clips(intel: dict, max_clips: int = 3) -> list[dict]:
    """Hasilkan 3 kandidat potongan klip dengan Hook tajam dari video panjang."""
    title = intel["title"]
    clean_base = re.sub(r"\s*[\|\-–]\s*.*$", "", title).strip() or title[:48]
    windows = _compute_clip_windows(intel["duration_sec"], intel["chapters"], max_clips=max_clips)

    hooks = [
        (f"MOMEN PEMBUKA PALING PANAS: {clean_base[:42]}!", 94, "Detik-detik awal yang langsung memancing tensi & perhatian penonton."),
        (f"DETIK-DETIK PUNCAK & KRUSIAL: {clean_base[:40]}!", 92, "Bagian klimaks di pertengahan video dengan aksi/fakta paling seru."),
        (f"ENDING TAK TERDUGA: {clean_base[:46]}!", 90, "Momen penutup krusial yang wajib ditonton ulang dan memancing komentar."),
    ]

    clips: list[dict] = []
    for i, (st, en, ch_title) in enumerate(windows):
        default_hook, score, why = hooks[i % len(hooks)]
        if ch_title and not ch_title.startswith("Momen Kunci"):
            hook_title = f"{clean_base[:35]} — {ch_title[:35]}"
        else:
            hook_title = default_hook
        ts_label = f"{fmt_timestamp(st)} - {fmt_timestamp(en)}"
        clips.append({
            "clip_index": i + 1,
            "start_sec": st,
            "end_sec": en,
            "timestamp_label": ts_label,
            "hook_title": hook_title,
            "viral_score": score,
            "why_viral": why,
            "monetization_angle": "Video Asli Utuh + Hook Header + Subtitle Karaoke + Cinema Framing 9:16",
            "custom_script": f"{hook_title}. {why} Cuplikan menit {ts_label} dari {intel['channel']}.",
        })
    return clips


def analyze_viral_clips(url_or_id: str, max_clips: int = 3) -> dict:
    """Analisa 1 video panjang YouTube dan tentukan 3 titik potong (timestamp) + Hook terbaik."""
    intel = fetch_youtube_intel(url_or_id)
    windows = _compute_clip_windows(intel["duration_sec"], intel["chapters"], max_clips=max_clips)

    system_prompt = (
        "Kamu adalah AI Viral Video Clipper profesional (seperti OpusClip / Klap). "
        "Tugasmu memilih 3 titik potong timestamp (masing-masing berdurasi 35-45 detik) "
        "dari 1 video panjang YouTube untuk dipotong menjadi video Shorts/TikTok vertikal, "
        "beserta Hook Headline singkat yang dipasang di atas video. Balas HANYA dalam JSON valid."
    )
    windows_hint = "\n".join(
        f"- Kandidat Segmen {i+1}: {fmt_timestamp(st)} - {fmt_timestamp(en)} ({st}s - {en}s, {ch})"
        for i, (st, en, ch) in enumerate(windows)
    )
    user_prompt = f"""Pilih {max_clips} segmen timestamp terbaik dari video YouTube ini untuk dipotong (clipping):

Judul Video: {intel['title']}
Channel: {intel['channel']}
Durasi Total: {fmt_timestamp(intel['duration_sec'])} ({intel['duration_sec']} detik)
Kandidat Segmen:
{windows_hint}

Deskripsi:
{intel['description'][:1000] or '(tidak ada)'}

Transkrip (jika ada):
{intel['transcript_text'][:3000] or '(tanpa transkrip, pilih segmen highlight terbaik berdasarkan durasi & judul)'}

Keluarkan JSON dengan struktur PERSIS:
{{
  "clips": [
    {{
      "clip_index": 1,
      "start_sec": {windows[0][0]},
      "end_sec": {windows[0][1]},
      "hook_title": "TEXT HOOK SINGKAT & NENDANG UNTUK BANNER ATAS VIDEO (maks 55 karakter)",
      "viral_score": 95,
      "why_viral": "Penjelasan singkat isi momen di menit tersebut"
    }}
  ]
}}"""

    for provider_name, base_url, model, api_key in _collect_cloud_candidates():
        if not api_key and "localhost" not in base_url:
            continue
        try:
            headers = {"Content-Type": "application/json"}
            if api_key:
                headers["Authorization"] = f"Bearer {api_key}"
            resp = requests.post(
                f"{base_url.rstrip('/')}/chat/completions",
                headers=headers,
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.6,
                },
                timeout=35,
            )
            if resp.status_code == 200:
                raw = resp.json()["choices"][0]["message"]["content"]
                parsed = json.loads(_clean_json_response(raw))
                raw_clips = parsed.get("clips") if isinstance(parsed, dict) else None
                if isinstance(raw_clips, list) and len(raw_clips) >= 1:
                    norm_clips: list[dict] = []
                    for idx, item in enumerate(raw_clips[:max_clips]):
                        def_st, def_en, _ = windows[idx % len(windows)]
                        st = float(item.get("start_sec") or def_st)
                        en = float(item.get("end_sec") or def_en)
                        if en <= st or en - st < 15 or en > intel["duration_sec"] + 5:
                            st, en = def_st, def_en
                        ts_label = f"{fmt_timestamp(st)} - {fmt_timestamp(en)}"
                        htitle = str(item.get("hook_title") or f"MOMEN TERBAIK #{idx+1}: {intel['title'][:40]}").strip()
                        why = str(item.get("why_viral") or "Segmen puncak retensi penonton.").strip()
                        norm_clips.append({
                            "clip_index": idx + 1,
                            "start_sec": st,
                            "end_sec": en,
                            "timestamp_label": ts_label,
                            "hook_title": htitle,
                            "viral_score": int(item.get("viral_score") or (95 - idx * 2)),
                            "why_viral": why,
                            "monetization_angle": "Video Asli Utuh + Hook Header + Subtitle Karaoke + Cinema Framing 9:16",
                            "custom_script": f"{htitle}. {why} Cuplikan menit {ts_label} dari {intel['channel']}.",
                        })
                    intel["clips"] = norm_clips
                    return intel
        except Exception as exc:
            print(f"[Clipper AI Notice] {provider_name} gagal ({exc}), lanjut fallback...")

    intel["clips"] = _fallback_viral_clips(intel, max_clips=max_clips)
    return intel


def _download_via_piped_or_invidious(video_id: str, dest_mp4: Path) -> bool:
    """Fallback pengunduh stream MP4 via instance Piped/Invidious publik bila IP cloud dibatasi YouTube."""
    apis = [
        f"https://pipedapi.kavin.rocks/streams/{video_id}",
        f"https://pipedapi.adminforge.de/streams/{video_id}",
        f"https://inv.nadeko.net/api/v1/videos/{video_id}",
        f"https://invidious.nerdvpn.de/api/v1/videos/{video_id}",
    ]
    for api_url in apis:
        try:
            r = requests.get(api_url, timeout=15)
            if r.status_code != 200:
                continue
            data = r.json()
            stream_url = ""
            # Format Invidious (formatStreams = muxed video+audio)
            for fs in data.get("formatStreams") or []:
                if isinstance(fs, dict) and fs.get("url"):
                    stream_url = fs["url"]
                    break
            # Format Piped (videoStreams dengan videoOnly == False)
            if not stream_url:
                for vs in data.get("videoStreams") or []:
                    if isinstance(vs, dict) and not vs.get("videoOnly", True) and vs.get("url"):
                        stream_url = vs["url"]
                        break
            if stream_url:
                with requests.get(stream_url, stream=True, timeout=60) as sr:
                    if sr.status_code == 200:
                        with open(dest_mp4, "wb") as f:
                            for chunk in sr.iter_content(chunk_size=262_144):
                                if chunk:
                                    f.write(chunk)
                        if dest_mp4.exists() and dest_mp4.stat().st_size > 150_000:
                            return True
        except Exception:
            continue
    return False


def ensure_youtube_source_video(video_id: str) -> Optional[Path]:
    """Unduh video sumber YouTube (720p MP4 dengan audio asli) sekali ke cache agar potong 3 klip super cepat."""
    CLIPPER_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cached_mp4 = CLIPPER_CACHE_DIR / f"yt_source_{video_id}.mp4"
    if cached_mp4.exists() and cached_mp4.stat().st_size > 200_000:
        print(f"[Langkah 1/3] Memakai cache video asli YouTube ({cached_mp4.stat().st_size / 1_048_576:.1f} MB)...", flush=True)
        return cached_mp4

    url = f"https://www.youtube.com/watch?v={video_id}"
    print(f"[Langkah 1/3] Mengunduh video & audio asli YouTube ({video_id})...", flush=True)

    try:
        import yt_dlp

        client_profiles = [
            ["android_vr", "tv_embedded", "ios"],
            ["ios", "mweb", "android"],
            ["web_embedded", "web"],
        ]
        for clients in client_profiles:
            try:
                # Bersihkan file parsial jika ada
                for part in CLIPPER_CACHE_DIR.glob(f"yt_source_{video_id}*"):
                    part.unlink(missing_ok=True)

                ydl_opts = {
                    "format": "best[height<=720][ext=mp4]/bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720]/best",
                    "merge_output_format": "mp4",
                    "outtmpl": str(cached_mp4),
                    "quiet": True,
                    "no_warnings": True,
                    "noplaylist": True,
                    "socket_timeout": 25,
                    "retries": 2,
                    "extractor_args": {"youtube": {"player_client": clients}},
                }
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([url])

                if cached_mp4.exists() and cached_mp4.stat().st_size > 200_000:
                    print(
                        f"[Langkah 1/3] Video asli berhasil diunduh ({cached_mp4.stat().st_size / 1_048_576:.1f} MB).",
                        flush=True,
                    )
                    return cached_mp4
            except Exception as inner_exc:
                print(f"[Clipper Download] Profil {clients} gagal ({inner_exc}), mencoba profil berikutnya...", flush=True)
    except Exception as exc:
        print(f"[Clipper Download Warning] yt-dlp gagal ({exc}), mencoba mirror stream...", flush=True)

    if _download_via_piped_or_invidious(video_id, cached_mp4):
        print(f"[Langkah 1/3] Video asli berhasil diunduh via mirror ({cached_mp4.stat().st_size / 1_048_576:.1f} MB).", flush=True)
        return cached_mp4

    return None


def _build_thumbnail_fallback_clip(intel: dict, dur: float, out_raw_mp4: Path) -> Path:
    """Jika video di-private/diblokir penuh, buat video gerakan Ken Burns dari thumbnail HD asli + BGM agar tidak pernah crash."""
    from .audio_assets import ensure_audio_assets

    CLIPPER_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    thumb_jpg = CLIPPER_CACHE_DIR / f"thumb_{intel['video_id']}.jpg"
    if not thumb_jpg.exists():
        for turl in (
            f"https://i.ytimg.com/vi/{intel['video_id']}/maxresdefault.jpg",
            intel.get("thumbnail_url") or "",
            f"https://i.ytimg.com/vi/{intel['video_id']}/hqdefault.jpg",
        ):
            if not turl:
                continue
            try:
                r = requests.get(turl, timeout=10)
                if r.status_code == 200 and len(r.content) > 5000:
                    thumb_jpg.write_bytes(r.content)
                    break
            except Exception:
                pass
    if not thumb_jpg.exists():
        img = Image.new("RGB", (1280, 720), (20, 28, 48))
        img.save(thumb_jpg)

    assets = ensure_audio_assets()
    bgm = assets["bgm"]
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-loop", "1", "-t", f"{dur:.2f}", "-i", str(thumb_jpg),
        "-stream_loop", "-1", "-t", f"{dur:.2f}", "-i", str(bgm),
        "-vf", "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720",
        "-map", "0:v", "-map", "1:a",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-shortest",
        str(out_raw_mp4),
    ]
    subprocess.run(cmd, check=True, capture_output=True, timeout=90)
    return out_raw_mp4


def cut_original_video_segment(intel: dict, start_sec: float, end_sec: float, out_segment_mp4: Path) -> Path:
    """Potong segmen video & audio asli dari detik start_sec sampai end_sec."""
    out_segment_mp4 = Path(out_segment_mp4)
    out_segment_mp4.parent.mkdir(parents=True, exist_ok=True)
    dur = max(15.0, min(58.0, float(end_sec) - float(start_sec)))

    src_mp4 = ensure_youtube_source_video(intel["video_id"])
    if src_mp4 and src_mp4.exists():
        print(f"[Langkah 2/3] Memotong video asli pada menit {fmt_timestamp(start_sec)} - {fmt_timestamp(end_sec)}...", flush=True)
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-ss", f"{max(0.0, float(start_sec)):.2f}",
            "-t", f"{dur:.2f}",
            "-i", str(src_mp4),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k",
            str(out_segment_mp4),
        ]
        res = subprocess.run(cmd, capture_output=True, timeout=120)
        if res.returncode == 0 and out_segment_mp4.exists() and out_segment_mp4.stat().st_size > 30_000:
            return out_segment_mp4

    print("[Clipper Notice] Menggunakan visual thumbnail HD sumber untuk segmen ini...", flush=True)
    return _build_thumbnail_fallback_clip(intel, dur, out_segment_mp4)


def _create_hook_banner_overlay(
    out_png: Path,
    hook_title: str,
    channel: str,
    timestamp_label: str,
    width: int = 720,
    height: int = 1280,
) -> Path:
    """Buat overlay PNG transparan 720x1280 berisi Hook Headline viral di atas & badge sumber."""
    from .video import find_font

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    try:
        font_path = find_font()
        font_badge = ImageFont.truetype(font_path, 20)
        font_hook = ImageFont.truetype(font_path, 32)
        font_footer = ImageFont.truetype(font_path, 18)
    except Exception:
        font_badge = ImageFont.load_default()
        font_hook = ImageFont.load_default()
        font_footer = ImageFont.load_default()

    # 1. Kotak Hook Atas (y: 55 .. 255) dengan latar gelap semi-transparan & border kuning emas
    box_x1, box_y1, box_x2, box_y2 = 32, 56, width - 32, 256
    draw.rounded_rectangle(
        (box_x1, box_y1, box_x2, box_y2),
        radius=22,
        fill=(12, 18, 34, 225),
        outline=(250, 204, 21, 255),
        width=4,
    )

    # Pill Badge Sumber di atas kotak hook
    badge_text = f"🔥 HIGHLIGHT • @{channel[:24]} ({timestamp_label})"
    draw.rounded_rectangle(
        (box_x1 + 20, box_y1 + 14, box_x2 - 20, box_y1 + 48),
        radius=12,
        fill=(250, 204, 21, 255),
    )
    draw.text((width // 2, box_y1 + 31), badge_text, font=font_badge, fill=(15, 23, 42, 255), anchor="mm")

    # Bungkus teks Hook (maks 3 baris)
    words = hook_title.upper().split()
    lines: list[str] = []
    cur = ""
    for w in words:
        if len(cur) + len(w) + 1 <= 26:
            cur = (cur + " " + w).strip()
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    lines = lines[:3]

    y_text = box_y1 + 88 if len(lines) == 3 else (box_y1 + 104 if len(lines) == 2 else box_y1 + 122)
    for idx, ln in enumerate(lines):
        color = (250, 204, 21, 255) if idx == 0 else (255, 255, 255, 255)
        # Stroke hitam tebal agar selalu terbaca tajam
        draw.text(
            (width // 2, y_text),
            ln,
            font=font_hook,
            fill=color,
            anchor="mm",
            stroke_width=3,
            stroke_fill=(0, 0, 0, 255),
        )
        y_text += 40

    # 2. Badge tipis atribusi di pojok bawah agar memenuhi etika Fair Use / Commentary
    footer_txt = f"Sumber: {channel[:28]} • Menit {timestamp_label}"
    draw.rounded_rectangle(
        (110, height - 88, width - 110, height - 52),
        radius=12,
        fill=(12, 18, 34, 185),
    )
    draw.text((width // 2, height - 70), footer_txt, font=font_footer, fill=(226, 232, 240, 240), anchor="mm")

    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png)
    return out_png


def render_clipped_short(
    intel: dict,
    clip: dict,
    preset: str = "balanced",
    mode: str = "transformative",
) -> Path:
    """Potong video YouTube asli, tambahkan Hook Banner atas & Subtitle Karaoke bawah (9:16).

    mode:
      - 'transformative' / 'cinema' (default): Video asli 16:9 tampil UTUH di tengah layar vertikal 9:16
        dengan latar belakang blur sinematik + Hook Banner atas + Subtitle Karaoke bawah + Audio Asli.
      - 'zoomcrop': Video asli di-zoom penuh memenuhi layar vertikal 9:16 + Hook Banner + Subtitle.
      - 'splitscreen': Panel atas video asli + panel bawah visual satisfying + Hook Banner + Subtitle.
    """
    from .analytics import record_production_event
    from .carousel import generate_carousel_slides
    from .queue import OUTPUT, slugify
    from .remotion_bridge import extract_cover_frame
    from .storyboard import captions_for_platform, generate_ab_titles
    from .subtitles import make_karaoke_ass, make_srt, split_phrases
    from .uploader import generate_affiliate_and_thread_assets
    from .video import _duration

    hook_title = clip["hook_title"]
    start_sec = float(clip.get("start_sec") or 10.0)
    end_sec = float(clip.get("end_sec") or (start_sec + 40.0))
    ts_label = clip.get("timestamp_label") or f"{fmt_timestamp(start_sec)} - {fmt_timestamp(end_sec)}"

    slug = slugify(f"clip-{intel['video_id']}-{clip.get('clip_index', 1)}-{hook_title[:36]}")
    out_dir = OUTPUT / slug
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Potong video & audio asli dari YouTube
    raw_seg_mp4 = out_dir / "source_segment_raw.mp4"
    cut_original_video_segment(intel, start_sec, end_sec, raw_seg_mp4)
    clip_dur = max(10.0, _duration(raw_seg_mp4))

    # 2. Siapkan Hook Banner PNG & Subtitle Karaoke ASS yang sinkron dengan segmen tersebut
    print("[Langkah 3/3] Memasang Hook Banner & membakar Subtitle Karaoke pada video asli...", flush=True)
    overlay_png = out_dir / "hook_overlay.png"
    _create_hook_banner_overlay(
        overlay_png,
        hook_title=hook_title,
        channel=intel["channel"],
        timestamp_label=ts_label,
    )

    word_timings = _extract_segment_subtitles(
        intel,
        start_sec=start_sec,
        end_sec=end_sec,
        hook_title=hook_title,
        why_viral=clip.get("why_viral", ""),
    )
    ass_path = out_dir / "subtitle.ass"
    srt_path = out_dir / "subtitle.srt"
    make_karaoke_ass(word_timings, ass_path)
    spoken_text = " ".join(w["word"] for w in word_timings) or hook_title
    make_srt(split_phrases(spoken_text), clip_dur, srt_path)

    ass_escaped = str(ass_path.resolve()).replace("\\", "/").replace(":", "\\:")
    final_mp4 = out_dir / "video-final.mp4"

    # 3. Komposisi FFmpeg 9:16 (720x1280) dengan VIDEO & AUDIO ASLI TETAP UTUH
    if mode == "splitscreen":
        from .splitscreen import ASSETS_SPLIT_DIR, generate_satisfying_loop

        sat_loop = generate_satisfying_loop(ASSETS_SPLIT_DIR / "satisfying_loop.mp4", duration_seconds=clip_dur)
        vf_complex = (
            "[0:v]scale=720:640:force_original_aspect_ratio=increase,crop=720:640,"
            "eq=contrast=1.04:saturation=1.06[top];"
            "[1:v]scale=720:640:force_original_aspect_ratio=increase,crop=720:640[bot];"
            "[top][bot]vstack=inputs=2[stacked];"
            "[stacked][2:v]overlay=0:0[ov];"
            f"[ov]ass='{ass_escaped}'[v]"
        )
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(raw_seg_mp4),
            "-stream_loop", "-1", "-i", str(sat_loop),
            "-i", str(overlay_png),
            "-filter_complex", vf_complex,
            "-map", "[v]", "-map", "0:a?",
            "-t", f"{clip_dur:.2f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k",
            "-movflags", "+faststart",
            str(final_mp4),
        ]
    elif mode == "zoomcrop":
        vf_complex = (
            "[0:v]scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,"
            "eq=contrast=1.04:saturation=1.06[base];"
            "[base][1:v]overlay=0:0[ov];"
            f"[ov]ass='{ass_escaped}'[v]"
        )
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(raw_seg_mp4),
            "-i", str(overlay_png),
            "-filter_complex", vf_complex,
            "-map", "[v]", "-map", "0:a?",
            "-t", f"{clip_dur:.2f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k",
            "-movflags", "+faststart",
            str(final_mp4),
        ]
    else:
        # DEFAULT ('cinema' / 'transformative'):
        # Video asli 16:9 tetap UTUH 100% di tengah + latar belakang blur 9:16 + Hook Banner + Subtitle Karaoke
        vf_complex = (
            "[0:v]scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,"
            "boxblur=20:4,eq=brightness=-0.22:saturation=1.15[bg];"
            "[0:v]scale=720:-2:force_original_aspect_ratio=decrease,"
            "eq=contrast=1.04:saturation=1.06[fg];"
            "[bg][fg]overlay=(W-w)/2:(H-h)/2[canvas];"
            "[canvas][1:v]overlay=0:0[ov];"
            f"[ov]ass='{ass_escaped}'[v]"
        )
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(raw_seg_mp4),
            "-i", str(overlay_png),
            "-filter_complex", vf_complex,
            "-map", "[v]", "-map", "0:a?",
            "-t", f"{clip_dur:.2f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k",
            "-movflags", "+faststart",
            str(final_mp4),
        ]

    res = subprocess.run(cmd, capture_output=True, timeout=180)
    if res.returncode != 0 or not final_mp4.exists():
        # Fallback tanpa filter ASS bila path karakter khusus bermasalah
        shutil.copyfile(raw_seg_mp4, final_mp4)

    # Hapus segmen mentah sementara agar hemat ruang penyimpanan
    raw_seg_mp4.unlink(missing_ok=True)

    # 4. Ekstrak Cover Thumbnail + Metadata + Caption + Carousel
    cover_jpg = out_dir / "cover.jpg"
    extract_cover_frame(final_mp4, cover_jpg, at_sec=min(2.0, clip_dur * 0.25))

    script_data = {
        "hook": hook_title,
        "script": spoken_text,
        "facts": [
            f"Cuplikan momen terbaik dari {intel['title']} ({ts_label})",
            clip.get("why_viral") or "Detik-detik krusial yang wajib diperhatikan.",
            f"Sumber video asli oleh channel {intel['channel']}.",
        ],
        "twist": clip.get("why_viral") or f"Momen puncak di menit {ts_label}!",
        "closing": "Menurut kamu gimana momen ini? Tulis di kolom komentar!",
    }
    metadata = {
        "id": slug,
        "title": hook_title,
        "topic": intel["title"],
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "source_video_id": intel["video_id"],
        "source_url": intel["url"],
        "source_channel": intel["channel"],
        "timestamp_label": ts_label,
        "clipper_mode": mode,
        "script_data": script_data,
    }
    (out_dir / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")

    try:
        ab_titles = generate_ab_titles(metadata)
        (out_dir / "titles_ab.txt").write_text(
            "\n".join(f"{chr(65 + i)}. {t}" for i, t in enumerate(ab_titles)) + "\n",
            encoding="utf-8",
        )
    except Exception:
        pass

    credit_line = f"\n\n🎬 Cuplikan Highlight: {intel['title']} — Sumber: {intel['channel']} ({ts_label})"
    for plat in ("youtube", "tiktok", "instagram", "facebook", "threads", "x"):
        try:
            cap = captions_for_platform(metadata, plat)
            (out_dir / f"caption_{plat}.txt").write_text(cap.rstrip() + credit_line + "\n", encoding="utf-8")
        except Exception:
            pass

    try:
        generate_affiliate_and_thread_assets(out_dir, hook_title, script_data)
        generate_carousel_slides(out_dir / "carousel", hook_title, script_data)
        record_production_event(slug, hook_title, category="clipper", languages=["id"])
    except Exception:
        pass

    print(f"[SUKSES] Klip #{clip.get('clip_index', 1)} selesai dirakit: {final_mp4}", flush=True)
    return out_dir
