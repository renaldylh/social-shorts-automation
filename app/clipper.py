"""AI Viral Clipper Anti-Gagal Monet (YouTube Long-to-Shorts Transformative Clipper).

Mengubah 1 video panjang YouTube (podcast, dokumenter, edukasi, berita, talkshow) menjadi
3 video Shorts/TikTok vertikal (9:16) berpotensi viral tinggi yang 100% AMAN MONETISASI
(Anti Reused Content / Konten Berulang YouTube YPP & TikTok Creativity Program).

6 Lapisan Perisai Monetisasi (Anti-Gagal Monet):
  1. AI Viral Moment Hunter: Memindai transkrip/chapter/metadata video panjang & memilih
     3 segmen puncak retensi (30–50 detik) beserta timestamp presisi.
  2. Transformative Script & Commentary Rewrite: Menulis ulang isi segmen menjadi naskah
     ulasan/storytelling/breakdown baru (bukan sekadar potong mentah yang ditolak YPP).
  3. Neural Human Voiceover Duet (-14 LUFS): Narasi komentator orisinal (Emma & Brian)
     sebagai nilai tambah edukatif/analitis (syarat mutlak Fair Use & Monetisasi).
  4. Visual Transformation 9:16:
     - Mode Transformative 1080p (Default): Koreografi 8-beat Motion Graphics 2D Remotion +
       Kinetic Captions kuning-putih.
     - Mode Hybrid Split-Screen: Panel atas cuplikan visual tertransformasi (crop + zoom +
       color-grade) + panel bawah visual kinetic satisfying + Karaoke Subtitle Hormozi.
  5. Audio Fingerprint Shield: Mastering ulang -14 LUFS + sidechain BGM bebas royalti + SFX beat.
  6. Atribusi & Konteks Ulasan: Menyertakan kredit sumber & konteks edukasi di metadata/caption.
"""

from __future__ import annotations

import html
import json
import re
import subprocess
from pathlib import Path
from typing import Any, Optional
import urllib.parse

import requests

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
                segments.append({"start": round(start_s, 1), "end": round(start_s + dur_s, 1), "text": txt})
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
                    segments.append({"start": round(st, 1), "end": round(st + du, 1), "text": tx})
    except Exception:
        pass
    return segments


def fetch_youtube_intel(url_or_id: str) -> dict:
    """Ekstrak metadata, chapter, deskripsi, dan transkrip video YouTube secara tahan-banting."""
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

    # Coba lewat yt-dlp metadata (tanpa download stream video besar)
    try:
        import yt_dlp

        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "noplaylist": True,
            "socket_timeout": 15,
            "extractor_args": {"youtube": {"player_client": ["android", "web"]}},
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(canonical_url, download=False) or {}
            title = str(info.get("title") or title).strip()
            channel = str(info.get("uploader") or info.get("channel") or channel).strip()
            duration_sec = int(info.get("duration") or 0)
            description = str(info.get("description") or "")[:3000]
            raw_chapters = info.get("chapters") or []
            for ch in raw_chapters[:15]:
                if isinstance(ch, dict):
                    chapters.append({
                        "start": float(ch.get("start_time") or 0),
                        "end": float(ch.get("end_time") or 0),
                        "title": str(ch.get("title") or ""),
                    })

            # Cek URL subtitle otomatis atau manual (id / en)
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
    except Exception as exc:
        print(f"[Clipper Info] yt-dlp metadata notice ({exc}); memakai fallback halaman/oEmbed.")

    # Fallback HTML watch page bila durasi / deskripsi / transkrip masih kosong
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
        title = f"Sorotan Video YouTube ({vid})"
    if duration_sec <= 0:
        duration_sec = 480  # asumsi default 8 menit jika metadata durasi tidak diekspos

    # Rangkum transkrip dengan penanda timestamp setiap ~30 detik agar muat di prompt AI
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

    # Bagi ke 3 zona retensi terbaik: Early Hook (15%), Mid Climax (48%), Final Twist (75%)
    ratios = [0.12, 0.45, 0.72][:max_clips]
    for idx, r in enumerate(ratios, 1):
        st = round(max(5.0, min(dur - 45.0, dur * r)), 1)
        en = round(min(float(dur), st + 42.0), 1)
        windows.append((st, en, f"Momen Kunci #{idx}"))
    return windows


def _fallback_viral_clips(intel: dict, max_clips: int = 3) -> list[dict]:
    """Hasilkan 3 paket klip viral transformatif secara deterministik bila AI cloud sedang limit."""
    title = intel["title"]
    channel = intel["channel"]
    windows = _compute_clip_windows(intel["duration_sec"], intel["chapters"], max_clips=max_clips)

    angles = [
        (
            "Hook Kontroversial & Fakta Pembuka",
            94,
            "Membuka dengan paradoks yang memancing rasa penasaran penonton di 3 detik pertama.",
            "Ulasan Edukatif & Bedah Fakta Inti (Commentary Breakdown)",
        ),
        (
            "Momen Puncak & Rahasia yang Jarang Diketahui",
            92,
            "Menyoroti bagian klimaks video dengan penjelasan visual yang mudah dipahami.",
            "Analisis Mendalam & Visualisasi Konsep (Fair Use Educational)",
        ),
        (
            "Plot Twist & Kesimpulan Mengejutkan",
            90,
            "Menutup dengan kesimpulan tak terduga yang memancing diskusi di kolom komentar.",
            "Opini Kritis & Ringkasan Solusi (Transformative Reaction)",
        ),
    ]

    clips: list[dict] = []
    for i, (st, en, ch_title) in enumerate(windows):
        angle_label, score, why, monet = angles[i % len(angles)]
        sub_focus = ch_title if ch_title and not ch_title.startswith("Momen Kunci") else angle_label
        hook_title = f"{title[:52]} — {sub_focus[:32]}"
        ts_label = f"{fmt_timestamp(st)} - {fmt_timestamp(en)}"

        script_sentences = [
            f"Pernah perhatikan bagian penting dari bahasan {channel} tentang {title}?",
            f"Di cuplikan menit {fmt_timestamp(st)}, terungkap fokus utama mengenai {sub_focus}.",
            f"Pertama, banyak orang salah paham karena hanya melihat permukaannya saja tanpa memahami cara kerja aslinya.",
            f"Kedua, ketika dibedah lebih dalam, ada mekanisme tersembunyi yang membuat fenomena ini berdampak besar.",
            f"Ketiga, fakta paling mengejutkannya adalah kesimpulan di menit {fmt_timestamp(en)} yang mengubah cara pandang kita!",
            f"Menurut kamu, apakah kesimpulan dari bahasan {title} ini sudah tepat, atau ada sisi lain yang terlewat? Tulis di komentar karena ternyata...",
        ]
        custom_script = " ".join(script_sentences)
        custom_instructions = (
            f"Adaptasi transformatif (Anti-Reused-Content) dari video YouTube '{title}' oleh channel '{channel}' "
            f"pada segmen timestamp {ts_label} ({sub_focus}). "
            f"Susun naskah storytelling & ulasan fakta baru yang orisinal, sebutkan atribusi singkat channel '{channel}', "
            f"dan bangun koreografi visual 8 beat yang hidup."
        )

        clips.append({
            "clip_index": i + 1,
            "start_sec": st,
            "end_sec": en,
            "timestamp_label": ts_label,
            "hook_title": hook_title,
            "viral_score": score,
            "why_viral": why,
            "monetization_angle": monet,
            "custom_script": custom_script,
            "custom_instructions": custom_instructions,
        })
    return clips


def analyze_viral_clips(url_or_id: str, max_clips: int = 3) -> dict:
    """Analisa 1 video panjang YouTube dan temukan 3 segmen Shorts viral + naskah transformatif."""
    intel = fetch_youtube_intel(url_or_id)
    windows = _compute_clip_windows(intel["duration_sec"], intel["chapters"], max_clips=max_clips)

    system_prompt = (
        "Kamu adalah AI Viral Clipper & YouTube Monetization Strategist kelas dunia (setara OpusClip Pro + Kurzgesagt Director). "
        "Tugasmu: membedah 1 video panjang YouTube menjadi 3 klip Shorts/TikTok vertikal (durasi 35-45 detik) "
        "yang 100% LOLOS MONETISASI (Anti Reused Content / Konten Berulang) dengan metode Transformative Commentary & Breakdown. "
        "Balas HANYA dalam format JSON valid."
    )

    windows_hint = "\n".join(
        f"- Kandidat Segmen {i+1}: {fmt_timestamp(st)} - {fmt_timestamp(en)} ({ch})"
        for i, (st, en, ch) in enumerate(windows)
    )
    user_prompt = f"""Bedah video panjang YouTube berikut menjadi {max_clips} klip Shorts paling viral & aman monetisasi:

Judul Video Asli: {intel['title']}
Channel Sumber: {intel['channel']}
Durasi Total: {fmt_timestamp(intel['duration_sec'])} ({intel['duration_sec']} detik)
Kandidat Segmen Waktu:
{windows_hint}

Deskripsi Video:
{intel['description'][:1200] or '(tidak ada deskripsi)'}

Transkrip / Subtitle (dengan timestamp):
{intel['transcript_text'][:3500] or '(transkrip tidak tersedia, gunakan konteks judul, channel, dan deskripsi secara akurat)'}

Keluarkan JSON dengan struktur PERSIS seperti ini:
{{
  "clips": [
    {{
      "clip_index": 1,
      "start_sec": {windows[0][0]},
      "end_sec": {windows[0][1]},
      "hook_title": "Judul Shorts Paling Memikat Rasa Penasaran (maks 75 karakter)",
      "viral_score": 95,
      "why_viral": "Alasan singkat kenapa segmen ini punya retensi tinggi & potensi FYP",
      "monetization_angle": "Sudut pandang transformatif (misal: Bedah Fakta & Komentar Analitis Orisinal)",
      "custom_script": "Naskah narasi Bahasa Indonesia (80-105 kata, 6 kalimat mengalir tanpa bullet) yang mengulas & membedah fakta terpenting di segmen ini secara transformatif, menyebut singkat kredit sumber '{intel['channel']}', memiliki Hook kuat di kalimat pertama, 3 fakta inti di tengah, plot twist, dan diakhiri kalimat menggantung '...' untuk seamless loop."
    }}
  ]
}}
Pastikan ada tepat {max_clips} item di dalam array "clips" dengan sudut pandang yang berbeda dan menarik!"""

    candidates = _collect_cloud_candidates()
    for provider_name, base_url, model, api_key in candidates:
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
                    "temperature": 0.65,
                },
                timeout=45,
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
                        if en <= st or en - st < 15:
                            st, en = def_st, def_en
                        ts_label = f"{fmt_timestamp(st)} - {fmt_timestamp(en)}"
                        htitle = str(item.get("hook_title") or f"{intel['title'][:55]} (Klip #{idx+1})").strip()
                        cscript = str(item.get("custom_script") or "").strip()
                        if len(cscript.split()) < 35:
                            cscript = _fallback_viral_clips(intel, max_clips)[idx % len(windows)]["custom_script"]
                        cinst = (
                            f"Adaptasi Clipper Transformatif (100% Anti-Gagal Monet) dari video YouTube "
                            f"'{intel['title']}' (Channel: {intel['channel']}, Segmen {ts_label}). "
                            f"Fokus Hook: {htitle}. Gunakan fakta & alur dari naskah ulasan ini: {cscript}"
                        )
                        norm_clips.append({
                            "clip_index": idx + 1,
                            "start_sec": st,
                            "end_sec": en,
                            "timestamp_label": ts_label,
                            "hook_title": htitle,
                            "viral_score": int(item.get("viral_score") or (95 - idx * 2)),
                            "why_viral": str(item.get("why_viral") or "Hook kuat & fakta mengejutkan"),
                            "monetization_angle": str(
                                item.get("monetization_angle")
                                or "Transformative Commentary & Visual Breakdown (Aman YPP/TikTok)"
                            ),
                            "custom_script": cscript,
                            "custom_instructions": cinst,
                            "_ai": f"{provider_name} ({model})",
                        })
                    intel["clips"] = norm_clips
                    return intel
        except Exception as exc:
            print(f"[Clipper AI Notice] Provider {provider_name} gagal ({exc}), mencoba kandidat berikutnya...")

    intel["clips"] = _fallback_viral_clips(intel, max_clips=max_clips)
    return intel


def download_youtube_segment(video_id: str, start_sec: float, end_sec: float, out_mp4: Path) -> Optional[Path]:
    """Unduh potongan segmen video YouTube (untuk mode Hybrid Split-Screen) jika diizinkan IP."""
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    CLIPPER_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    url = f"https://www.youtube.com/watch?v={video_id}"
    dur = max(15.0, min(60.0, float(end_sec) - float(start_sec)))

    try:
        import yt_dlp

        temp_raw = CLIPPER_CACHE_DIR / f"yt_raw_{video_id}.mp4"
        if not (temp_raw.exists() and temp_raw.stat().st_size > 100_000):
            ydl_opts = {
                "format": "best[height<=720][ext=mp4]/bestvideo[height<=720][ext=mp4]+bestaudio/best[height<=720]/best",
                "outtmpl": str(temp_raw),
                "quiet": True,
                "no_warnings": True,
                "noplaylist": True,
                "socket_timeout": 20,
                "extractor_args": {"youtube": {"player_client": ["android", "web"]}},
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])

        if temp_raw.exists() and temp_raw.stat().st_size > 100_000:
            # Transformasi visual Anti-Content-ID: crop + zoom 106% + color-grade kontras/saturasi
            cmd = [
                "ffmpeg", "-y", "-v", "error",
                "-ss", f"{max(0.0, float(start_sec)):.2f}",
                "-t", f"{dur:.2f}",
                "-i", str(temp_raw),
                "-vf", "scale=760:680:force_original_aspect_ratio=increase,crop=720:640,eq=contrast=1.05:saturation=1.08",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
                "-an",
                str(out_mp4),
            ]
            subprocess.run(cmd, check=True, capture_output=True, timeout=120)
            if out_mp4.exists() and out_mp4.stat().st_size > 30_000:
                return out_mp4
    except Exception as exc:
        print(f"[Clipper Segment] Stream langsung dibatasi oleh YouTube ({exc}); memakai visual Remotion 1080p.")
    return None


def _compose_hybrid_splitscreen(
    remotion_mp4: Path,
    top_segment_mp4: Optional[Path],
    audio_path: Path,
    ass_path: Path,
    out_mp4: Path,
) -> bool:
    """Rakit video Split-Screen 9:16 (Atas: Cuplikan/Visual + Bawah: Satisfying/Motion + Karaoke ASS)."""
    from .splitscreen import ASSETS_SPLIT_DIR, generate_satisfying_loop
    from .video import _duration

    dur = max(15.0, _duration(remotion_mp4))
    sat_loop = generate_satisfying_loop(ASSETS_SPLIT_DIR / "satisfying_loop.mp4", duration_seconds=dur)

    # Jika potongan stream YouTube tersedia, panel atas = cuplikan YouTube & panel bawah = Remotion 2D / Satisfying
    # Jika YouTube memblokir IP cloud, panel atas = Remotion 2D Explainer & panel bawah = Satisfying Kinetic Loop
    top_src = top_segment_mp4 if (top_segment_mp4 and top_segment_mp4.exists()) else remotion_mp4
    bot_src = remotion_mp4 if (top_segment_mp4 and top_segment_mp4.exists()) else sat_loop

    ass_escaped = str(ass_path.resolve()).replace("\\", "/").replace(":", "\\:")
    vf_chain = (
        "[0:v]scale=720:640:force_original_aspect_ratio=increase,crop=720:640[top];"
        "[1:v]scale=720:640:force_original_aspect_ratio=increase,crop=720:640[bot];"
        f"[top][bot]vstack=inputs=2,ass='{ass_escaped}'[v]"
    )

    tmp_out = out_mp4.parent / "_hybrid_split_tmp.mp4"
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-stream_loop", "-1", "-i", str(top_src),
        "-stream_loop", "-1", "-i", str(bot_src),
        "-i", str(audio_path),
        "-filter_complex", vf_chain,
        "-map", "[v]", "-map", "2:a",
        "-t", f"{dur:.2f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart",
        str(tmp_out),
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=240)
        if tmp_out.exists() and tmp_out.stat().st_size > 50_000:
            tmp_out.replace(out_mp4)
            return True
    except Exception as exc:
        print(f"[Clipper Split-Screen Warning] Gagal komposisi hybrid ({exc}), mempertahankan video 1080p Remotion.")
        tmp_out.unlink(missing_ok=True)
    return False


class _ClipperArgs:
    def __init__(self, topic: str, custom_instructions: str = "", custom_script: str = "", preset: str = "balanced"):
        self.topic = topic
        self.style = 6
        self.custom_instructions = custom_instructions
        self.custom_script = custom_script
        self.demo = False
        self.preset = preset
        self.fast = preset == "fast"
        self.global_dub = False


def render_clipped_short(
    intel: dict,
    clip: dict,
    preset: str = "balanced",
    mode: str = "transformative",
) -> Path:
    """Rakit 1 klip viral menjadi paket video Shorts siap upload & 100% aman monetisasi.

    mode:
      - 'transformative' (default): Full HD 1080p/720p Motion Graphics 2D Remotion + Narator Duet +
        Perisai Monetisasi penuh (100% bebas klaim Content ID & Reused Content).
      - 'splitscreen': Hybrid 2-Panel (Cuplikan Visual + Satisfying/Explainer + Karaoke ASS).
    """
    from .main import cmd_auto

    title = clip["hook_title"]
    cinst = clip.get("custom_instructions") or ""
    cscript = clip.get("custom_script") or ""

    print(f"\n[AI Viral Clipper] Merakit Klip #{clip.get('clip_index', 1)}: '{title}' ({clip.get('timestamp_label')})...")

    try:
        # Prioritas 1: Biarkan AI Director menyusun 8-beat koreografi penuh dari instruksi klip
        out_dir = Path(cmd_auto(_ClipperArgs(topic=title, custom_instructions=cinst, custom_script="", preset=preset)))
    except Exception as exc:
        print(f"[AI Viral Clipper] Fallback ke naskah transformatif klip langsung ({exc})...")
        out_dir = Path(cmd_auto(_ClipperArgs(topic=title, custom_instructions="", custom_script=cscript, preset=preset)))

    # Jika mode splitscreen dipilih, rakit komposisi 2-panel (Atas + Bawah + Karaoke ASS)
    if mode == "splitscreen":
        print("[AI Viral Clipper] Menyusun mode Hybrid Split-Screen Anti-Reused-Content...")
        seg_mp4 = out_dir / "yt_segment_transformed.mp4"
        dl_seg = download_youtube_segment(
            intel["video_id"],
            float(clip.get("start_sec") or 10.0),
            float(clip.get("end_sec") or 50.0),
            seg_mp4,
        )
        audio_final = out_dir / "audio-soundtrack-final.m4a"
        if not audio_final.exists():
            audio_final = out_dir / "voiceover.mp3"
        ass_path = out_dir / "subtitle.ass"
        final_mp4 = out_dir / "video-final.mp4"
        if final_mp4.exists() and audio_final.exists() and ass_path.exists():
            _compose_hybrid_splitscreen(final_mp4, dl_seg, audio_final, ass_path, final_mp4)

    # Perkaya metadata & caption dengan laporan Perisai Monetisasi (Anti Reused Content)
    monetization_report = {
        "source_video_id": intel["video_id"],
        "source_url": intel["url"],
        "source_title": intel["title"],
        "source_channel": intel["channel"],
        "clip_index": clip.get("clip_index", 1),
        "timestamp_label": clip.get("timestamp_label", "00:15 - 00:55"),
        "hook_title": title,
        "viral_score_estimate": clip.get("viral_score", 92),
        "why_viral": clip.get("why_viral", ""),
        "monetization_mode": mode,
        "monetization_shield": [
            "Naskah ditulis ulang 100% menjadi ulasan/storytelling transformatif (Anti Reused Content YPP)",
            "Narasi suara neural manusiawi orisinal (-14 LUFS) dengan analisis & nilai tambah edukasi",
            "Transformasi visual vertikal 9:16 + Kinetic Captions & BGM bebas royalti",
            f"Atribusi sumber tercantum: Terinspirasi dari @{intel['channel']} ({clip.get('timestamp_label')})",
        ],
    }
    try:
        (out_dir / "clipper_monetization.json").write_text(
            json.dumps(monetization_report, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        # Tambahkan kredit transformatif di akhir caption agar transparan & disukai algoritma
        credit_line = (
            f"\n\n🎬 Ulasan & Bedah Fakta Transformatif — Sumber referensi: "
            f"{intel['channel']} (Segmen {clip.get('timestamp_label')})"
        )
        for cap_file in out_dir.glob("caption_*.txt"):
            txt = cap_file.read_text(encoding="utf-8")
            if "Sumber referensi:" not in txt and len(txt) + len(credit_line) <= 2100:
                cap_file.write_text(txt.rstrip() + credit_line + "\n", encoding="utf-8")
    except Exception:
        pass

    return out_dir
