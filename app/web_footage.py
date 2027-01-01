"""Mesin Video Data Internet (Style 34 — Bukan Animasi).

Menggabungkan:
  1. Riset data & fakta real-time dari internet (Wikipedia ID/EN + DuckDuckGo Instant Answer).
  2. Klip video asli dari internet (Pexels/Pixabay opsional -> Wikimedia Commons WebM -> Internet Archive MP4)
     dengan fallback otomatis ke foto realistis Wikimedia Commons / Openverse + efek Ken Burns 30fps.
  3. Voiceover natural (Edge TTS / ElevenLabs / Gemini TTS) tetap penuh + subtitle karaoke ASS
     + badge sumber web dokumenter + cover thumbnail `cover.jpg`.

Jika `WEB_FOOTAGE_OFFLINE=1` (khusus unit test), seluruh panggilan jaringan dilewati dan
engine membuat slate dokumenter gelap lokal agar perakitan MP4 tetap terverifikasi cepat.
"""

from __future__ import annotations

import json
import math
import os
import random
import re
import shutil
import subprocess
import tempfile
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import requests
from PIL import Image, ImageDraw, ImageFont, ImageOps

from .ai_scene_coder import plan_storyboard_from_voice
from .config import env
from .html_studio import _split_script_into_scenes
from .image_gen import _clean_stock_queries, _title_matches_keywords, fetch_real_stock_photo
from .subtitles import phrase_timings, split_phrases
from .video import _duration, find_font

_USER_AGENT = "SocialShortsBot/1.0 (https://github.com/renaldylh/social-shorts-automation)"
_SKIP_VIDEO_TOKENS = (
    "logo", "icon", "animation", "cartoon", "svg", "diagram", "presentation",
    "lecture", "slides", "webinar", "screencast", "tutorial", "interview",
    "conference", "podcast", "speech", "map", "chart", "timelapse_error",
    "sign language", "asl", "dgs", "lsf", "pronunciation", "wiktionary", "periscope", "intro",
)

_RES_BY_PRESET_AND_AR = {
    "9:16": {"turbo": (480, 854), "fast": (540, 960), "balanced": (720, 1280), "ultra": (1080, 1920)},
    "16:9": {"turbo": (854, 480), "fast": (960, 540), "balanced": (1280, 720), "ultra": (1920, 1080)},
    "1:1": {"turbo": (640, 640), "fast": (720, 720), "balanced": (960, 960), "ultra": (1080, 1080)},
    "4:5": {"turbo": (576, 720), "fast": (640, 800), "balanced": (768, 960), "ultra": (1080, 1350)},
}


def _is_offline() -> bool:
    return os.environ.get("WEB_FOOTAGE_OFFLINE") == "1"


def _resolve_dims(aspect_ratio: str, preset: str) -> tuple[int, int]:
    ar = aspect_ratio if aspect_ratio in _RES_BY_PRESET_AND_AR else "9:16"
    p = str(preset or "balanced").lower()
    if p not in ("turbo", "fast", "balanced", "ultra"):
        p = "balanced"
    return _RES_BY_PRESET_AND_AR[ar][p]


def fetch_web_research_data(topic: str, language: str = "id") -> dict[str, Any]:
    """Ambil ringkasan fakta nyata & sitasi sumber dari Wikipedia + DuckDuckGo Instant Answer."""
    topic_clean = str(topic or "").strip()
    if not topic_clean or _is_offline():
        return {"facts_text": "", "sources": [], "badge": "DATA INTERNET"}

    headers = {"User-Agent": _USER_AGENT}
    lang = str(language or "id").strip().lower()
    if lang not in ("id", "en", "zh", "ja"):
        lang = "id"

    sources: list[dict[str, str]] = []
    snippets: list[str] = []

    wiki_langs = [lang] if lang == "en" else [lang, "en"]
    for wl in wiki_langs:
        try:
            r = requests.get(
                f"https://{wl}.wikipedia.org/w/api.php",
                params={
                    "action": "query",
                    "list": "search",
                    "srsearch": topic_clean[:120],
                    "srlimit": 3,
                    "format": "json",
                },
                headers=headers,
                timeout=10,
            )
            if r.status_code != 200:
                continue
            hits = (r.json().get("query") or {}).get("search") or []
            for h in hits[:2]:
                title = str(h.get("title") or "").strip()
                if not title:
                    continue
                sum_url = f"https://{wl}.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(title.replace(' ', '_'))}"
                rs = requests.get(sum_url, headers=headers, timeout=10)
                if rs.status_code != 200:
                    continue
                sd = rs.json()
                extract = str(sd.get("extract") or "").strip()
                page_url = str(((sd.get("content_urls") or {}).get("desktop") or {}).get("page") or "")
                if extract and len(extract) >= 40:
                    snippets.append(f"[{wl.upper()} Wikipedia — {title}]: {extract[:480]}")
                    sources.append({"title": title, "source": f"Wikipedia ({wl.upper()})", "url": page_url})
            if snippets:
                break
        except Exception:
            continue

    try:
        rd = requests.get(
            "https://api.duckduckgo.com/",
            params={"q": topic_clean[:120], "format": "json", "no_html": "1", "skip_disambig": "1"},
            headers=headers,
            timeout=10,
        )
        if rd.status_code == 200:
            dd = rd.json()
            abstract = str(dd.get("AbstractText") or "").strip()
            abs_url = str(dd.get("AbstractURL") or "").strip()
            abs_src = str(dd.get("AbstractSource") or "DuckDuckGo").strip()
            if abstract and len(abstract) >= 40:
                snippets.append(f"[{abs_src}]: {abstract[:420]}")
                sources.append({"title": str(dd.get("Heading") or topic_clean)[:60], "source": abs_src, "url": abs_url})
    except Exception:
        pass

    facts_text = "\n".join(snippets[:3]).strip()
    if sources:
        first_src = sources[0]["source"].split()[0].upper()
        badge = f"CERITA INTERNET • {first_src}"
    else:
        badge = "CERITA INTERNET"
    return {"facts_text": facts_text, "sources": sources[:4], "badge": badge}


def _trim_remote_video(
    url: str,
    out_clip: Path,
    duration: float,
    width: int,
    height: int,
    *,
    seek_sec: float = 2.0,
    timeout: int = 32,
) -> bool:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg or not url:
        return False
    out_clip.parent.mkdir(parents=True, exist_ok=True)
    dur = max(1.0, float(duration))
    cmd = [
        ffmpeg, "-y", "-v", "error",
        "-user_agent", _USER_AGENT,
        "-ss", f"{max(0.0, seek_sec):.2f}",
        "-t", f"{dur:.2f}",
        "-i", url,
        "-an",
        "-vf", f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},fps=30,setsar=1",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
        str(out_clip),
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if res.returncode == 0 and out_clip.exists() and out_clip.stat().st_size > 20_000:
            return True
    except Exception:
        pass
    try:
        if out_clip.exists():
            out_clip.unlink()
    except Exception:
        pass
    return False


def _try_pexels_video(query: str, out_clip: Path, duration: float, width: int, height: int, used_urls: set[str]) -> bool:
    key = env("PEXELS_API_KEY").strip()
    if not key:
        return False
    try:
        orient = "portrait" if height > width else ("landscape" if width > height else "square")
        r = requests.get(
            "https://api.pexels.com/videos/search",
            params={"query": query, "per_page": 8, "orientation": orient},
            headers={"Authorization": key, "User-Agent": _USER_AGENT},
            timeout=14,
        )
        if r.status_code != 200:
            return False
        for vid in (r.json().get("videos") or []):
            files = [f for f in (vid.get("video_files") or []) if f.get("file_type") == "video/mp4" and f.get("link")]
            files.sort(key=lambda f: int(f.get("width") or 9999))
            pick = next((f for f in files if int(f.get("width") or 0) >= 480), files[0] if files else None)
            if not pick:
                continue
            link = str(pick["link"])
            if link in used_urls:
                continue
            used_urls.add(link)
            if _trim_remote_video(link, out_clip, duration, width, height, seek_sec=0.5, timeout=28):
                return True
            used_urls.discard(link)
    except Exception:
        pass
    return False


def _try_pixabay_video(query: str, out_clip: Path, duration: float, width: int, height: int, used_urls: set[str]) -> bool:
    key = env("PIXABAY_API_KEY").strip()
    if not key:
        return False
    try:
        r = requests.get(
            "https://pixabay.com/api/videos/",
            params={"key": key, "q": query, "per_page": 8, "safesearch": "true"},
            headers={"User-Agent": _USER_AGENT},
            timeout=14,
        )
        if r.status_code != 200:
            return False
        for hit in (r.json().get("hits") or []):
            vids = hit.get("videos") or {}
            cand = vids.get("medium") or vids.get("small") or vids.get("large") or {}
            link = str(cand.get("url") or "")
            if not link or link in used_urls:
                continue
            used_urls.add(link)
            if _trim_remote_video(link, out_clip, duration, width, height, seek_sec=0.5, timeout=28):
                return True
            used_urls.discard(link)
    except Exception:
        pass
    return False


def _try_wikimedia_video(query: str, out_clip: Path, duration: float, width: int, height: int, used_urls: set[str]) -> bool:
    headers = {"User-Agent": _USER_AGENT}
    keywords = [w for w in query.lower().split() if len(w) >= 4]
    data = None
    for attempt in range(2):
        try:
            r = requests.get(
                "https://commons.wikimedia.org/w/api.php",
                params={
                    "action": "query",
                    "generator": "search",
                    "gsrsearch": f"{query} webm",
                    "gsrnamespace": 6,
                    "gsrlimit": 8,
                    "prop": "videoinfo",
                    "viprop": "url|mime|size",
                    "format": "json",
                },
                headers=headers,
                timeout=15,
            )
            if r.status_code != 200:
                continue
            payload = r.json()
            err = payload.get("error") or {}
            if err.get("code") == "cirrussearch-too-busy-error" and attempt == 0:
                import time
                time.sleep(1.0)
                continue
            data = payload
            break
        except Exception:
            continue
    if not data:
        return False

    pages = list((data.get("query") or {}).get("pages", {}).values())
    cands: list[tuple[int, str]] = []
    for p in pages:
        title_low = str(p.get("title") or "").lower()
        if any(tok in title_low for tok in _SKIP_VIDEO_TOKENS):
            continue
        if keywords and not _title_matches_keywords(title_low, keywords):
            continue
        vi = (p.get("videoinfo") or [{}])[0]
        mime = str(vi.get("mime") or "").lower()
        if not mime.startswith("video/"):
            continue
        size = int(vi.get("size") or 0)
        if not (300_000 <= size <= 180_000_000):
            continue
        u = str(vi.get("url") or "")
        if not u or u in used_urls:
            continue
        cands.append((size, u))

    cands.sort(key=lambda x: x[0])
    for _sz, u in cands[:3]:
        used_urls.add(u)
        seek = random.uniform(1.0, 5.0)
        if _trim_remote_video(u, out_clip, duration, width, height, seek_sec=seek, timeout=32):
            return True
        used_urls.discard(u)
    return False


def _try_archive_org_video(query: str, out_clip: Path, duration: float, width: int, height: int, used_urls: set[str]) -> bool:
    headers = {"User-Agent": _USER_AGENT}
    try:
        r = requests.get(
            "https://archive.org/advancedsearch.php",
            params={
                "q": f"title:({query}) AND mediatype:movies",
                "fl[]": ["identifier", "title"],
                "rows": 5,
                "output": "json",
            },
            headers=headers,
            timeout=14,
        )
        if r.status_code != 200:
            return False
        docs = ((r.json().get("response") or {}).get("docs")) or []
        for doc in docs:
            ident = str(doc.get("identifier") or "").strip()
            title_low = str(doc.get("title") or "").lower()
            ident_low = ident.lower()
            if not ident or any(tok in title_low or tok in ident_low for tok in _SKIP_VIDEO_TOKENS):
                continue
            rm = requests.get(f"https://archive.org/metadata/{ident}", headers=headers, timeout=12)
            if rm.status_code != 200:
                continue
            files = rm.json().get("files") or []
            mp4s = []
            for f in files:
                name = str(f.get("name") or "")
                if not name.lower().endswith(".mp4"):
                    continue
                try:
                    sz = int(f.get("size") or 0)
                except Exception:
                    sz = 0
                if 300_000 <= sz <= 150_000_000:
                    mp4s.append((sz, f"https://archive.org/download/{ident}/{urllib.parse.quote(name)}"))
            mp4s.sort(key=lambda x: x[0])
            for _sz, u in mp4s[:2]:
                if u in used_urls:
                    continue
                used_urls.add(u)
                if _trim_remote_video(u, out_clip, duration, width, height, seek_sec=14.0, timeout=30):
                    return True
                used_urls.discard(u)
    except Exception:
        pass
    return False


def fetch_real_video_clip(
    query: str,
    out_clip: Path,
    duration: float,
    width: int,
    height: int,
    used_urls: set[str],
    fallback_query: str = "",
) -> bool:
    """Ambil klip video asli dari internet (Pexels/Pixabay -> Wikimedia Commons -> Archive.org)."""
    if _is_offline():
        return False
    batches = _clean_stock_queries(query)
    if fallback_query:
        for fq in _clean_stock_queries(fallback_query):
            if fq not in batches:
                batches.append(fq)
    if not batches:
        return False

    for q in batches[:3]:
        if _try_pexels_video(q, out_clip, duration, width, height, used_urls):
            return True
        if _try_pixabay_video(q, out_clip, duration, width, height, used_urls):
            return True
        if _try_wikimedia_video(q, out_clip, duration, width, height, used_urls):
            return True
        if _try_archive_org_video(q, out_clip, duration, width, height, used_urls):
            return True
    return False


def _render_offline_slate(photo_path: Path, title: str, shot_idx: int, width: int, height: int) -> None:
    """Slate dokumenter gelap bersih khusus mode offline/unit-test."""
    palettes = [
        ((15, 23, 42), (30, 64, 175), (56, 189, 248)),
        ((17, 24, 39), (6, 95, 70), (52, 211, 153)),
        ((24, 24, 27), (124, 45, 18), (251, 191, 36)),
        ((15, 23, 42), (88, 28, 135), (192, 132, 252)),
    ]
    c0, c1, acc = palettes[shot_idx % len(palettes)]
    img = Image.new("RGB", (width, height), c0)
    draw = ImageDraw.Draw(img)
    for y in range(height):
        t = y / max(1, height - 1)
        col = tuple(int(c0[i] * (1 - t) + c1[i] * t) for i in range(3))
        draw.line([(0, y), (width, y)], fill=col)
    # Subtle grid lines for documentary aesthetic
    step = max(32, width // 12)
    for x in range(0, width, step):
        draw.line([(x, 0), (x, height)], fill=(255, 255, 255), width=1)
    # Re-darken subtly by blending
    overlay = Image.new("RGB", (width, height), c0)
    img = Image.blend(img, overlay, 0.35)
    draw = ImageDraw.Draw(img)
    try:
        fp = find_font()
        f_sm = ImageFont.truetype(fp, max(16, width // 26))
        f_lg = ImageFont.truetype(fp, max(24, width // 16))
    except Exception:
        f_sm = f_lg = ImageFont.load_default()
    cx, cy = width // 2, height // 2
    draw.rounded_rectangle([int(width * 0.12), cy - 90, int(width * 0.88), cy + 90], radius=20, fill=(15, 23, 42), outline=acc, width=4)
    draw.text((cx, cy - 30), f"DOKUMENTER • SHOT {shot_idx + 1:02d}", fill=acc, font=f_sm, anchor="mm")
    draw.text((cx, cy + 20), (title or "DATA INTERNET")[:24].upper(), fill=(255, 255, 255), font=f_lg, anchor="mm")
    photo_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(photo_path, format="JPEG", quality=92)


def render_photo_kenburns_clip(
    photo_path: Path,
    out_clip: Path,
    duration: float,
    width: int,
    height: int,
    motion_idx: int = 0,
) -> None:
    """Render klip 30fps halus dari foto internet menggunakan FFmpeg zoompan."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg tidak ditemukan untuk render Ken Burns.")
    out_clip.parent.mkdir(parents=True, exist_ok=True)
    fps = 30
    frames = max(15, int(round(max(0.8, duration) * fps)))
    # Render slightly oversized canvas so zoompan stays crisp with no jitter
    zw, zh = width + 80, height + 140
    m = motion_idx % 4
    if m == 0:
        z_expr = f"1.0+0.12*(on/{frames})"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif m == 1:
        z_expr = f"1.12-0.12*(on/{frames})"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif m == 2:
        z_expr = "1.10"
        x_expr = f"(iw-iw/zoom)*(on/{frames})"
        y_expr = "ih/2-(ih/zoom/2)"
    else:
        z_expr = "1.10"
        x_expr = f"(iw-iw/zoom)*(1-on/{frames})"
        y_expr = "ih/2-(ih/zoom/2)"

    vf = (
        f"scale={zw}:{zh}:force_original_aspect_ratio=increase,crop={zw}:{zh},"
        f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d={frames}:s={width}x{height}:fps={fps},"
        "setsar=1,format=yuv420p"
    )
    cmd = [
        ffmpeg, "-y", "-v", "error",
        "-loop", "1", "-i", str(photo_path),
        "-vf", vf,
        "-frames:v", str(frames),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-pix_fmt", "yuv420p", "-an",
        str(out_clip),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if res.returncode != 0 or not out_clip.exists():
        raise RuntimeError(f"FFmpeg zoompan gagal: {res.stderr[-600:]}")


def _build_word_synced_phrases(word_timings: list[dict], script_text: str, total_dur: float, max_words: int = 4) -> list[dict]:
    """Bangun burst subtitle 3-4 kata presisi dari WordBoundary `word_timings`."""
    if word_timings:
        out: list[dict] = []
        buf: list[dict] = []
        for wt in word_timings:
            w = str(wt.get("word") or "").strip()
            if not w:
                continue
            buf.append({"word": w, "start": float(wt.get("start", 0.0)), "end": float(wt.get("end", wt.get("start", 0.0) + 0.25))})
            if len(buf) >= max_words or w.endswith((".", "!", "?", ",")):
                out.append({
                    "start": buf[0]["start"],
                    "end": max(buf[0]["start"] + 0.3, buf[-1]["end"]),
                    "text": " ".join(x["word"] for x in buf),
                })
                buf = []
        if buf:
            out.append({
                "start": buf[0]["start"],
                "end": max(buf[0]["start"] + 0.3, buf[-1]["end"]),
                "text": " ".join(x["word"] for x in buf),
            })
        if out:
            return out
    raw_phrases = split_phrases(script_text)
    if not raw_phrases:
        return []
    return [{"start": st, "end": en, "text": txt} for st, en, txt in phrase_timings(raw_phrases, total_dur)]
def _ass_time(sec: float) -> str:
    sec = max(0.0, float(sec))
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - math.floor(sec)) * 100))
    if cs >= 100:
        cs = 99
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _esc_ass(txt: str) -> str:
    return str(txt or "").replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ").strip()


def _write_documentary_ass(
    ass_path: Path,
    phrases: list[dict],
    badge_text: str,
    total_dur: float,
    width: int,
    height: int,
) -> None:
    """Bangun subtitle ASS modern (pill sumber dokumenter di atas + subtitle jelas di bawah)."""
    fs_sub = max(24, int(round(width * 0.056)))
    fs_badge = max(16, int(round(width * 0.032)))
    margin_v_sub = max(48, int(round(height * 0.095)))
    margin_v_top = max(28, int(round(height * 0.045)))

    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {width}",
        f"PlayResY: {height}",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Sub,DejaVu Sans,{fs_sub},&H00FFFFFF,&H0000D7FF,&H00141414,&HC0000000,-1,0,0,0,100,100,0,0,3,6,0,2,28,28,{margin_v_sub},1",
        f"Style: Badge,DejaVu Sans,{fs_badge},&H0000E5FF,&H0000E5FF,&H000F172A,&HC80F172A,-1,0,0,0,100,100,1,0,3,5,0,8,20,20,{margin_v_top},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        f"Dialogue: 1,{_ass_time(0)},{_ass_time(max(1.0, total_dur))},Badge,,0,0,0,,  {_esc_ass(badge_text)}  ",
    ]
    for ph in phrases:
        st = float(ph.get("start", 0.0))
        en = max(st + 0.25, float(ph.get("end", st + 1.0)))
        txt = _esc_ass(ph.get("text", ""))
        if not txt:
            continue
        # Highlight key word subtly in gold
        words = txt.split()
        if len(words) >= 3:
            hi = len(words) // 2
            words[hi] = f"{{\\c&H003BD6FF&}}{words[hi]}{{\\c&H00FFFFFF&}}"
            txt = " ".join(words)
        lines.append(f"Dialogue: 2,{_ass_time(st)},{_ass_time(en)},Sub,,0,0,0,,{txt}")

    ass_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _build_documentary_cover(
    out_cover: Path,
    title: str,
    badge_text: str,
    hero_image: Path | None,
    width: int,
    height: int,
) -> Path:
    tw, th = max(720, width), max(720, height)
    if width < height:
        tw, th = 720, int(round(720 * height / max(1, width)))
    if hero_image and hero_image.exists():
        base = ImageOps.fit(Image.open(hero_image).convert("RGB"), (tw, th), method=Image.Resampling.LANCZOS)
    else:
        base = Image.new("RGB", (tw, th), (15, 23, 42))

    # Dark cinematic gradient overlay for legible documentary headline
    grad = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for y in range(th):
        t = y / max(1, th - 1)
        alpha = int(165 if t < 0.22 else (55 if t < 0.56 else 185 * ((t - 0.56) / 0.44) + 55))
        gd.line([(0, y), (tw, y)], fill=(8, 12, 22, min(230, alpha)))
    img = Image.alpha_composite(base.convert("RGBA"), grad).convert("RGB")
    draw = ImageDraw.Draw(img)

    try:
        fp = find_font()
        f_badge = ImageFont.truetype(fp, 24)
        f_title = ImageFont.truetype(fp, 48)
    except Exception:
        f_badge = f_title = ImageFont.load_default()

    b_label = f"  {badge_text.upper()[:24]}  "
    draw.rounded_rectangle([tw // 2 - 190, 64, tw // 2 + 190, 114], radius=24, fill=(14, 165, 233))
    draw.text((tw // 2, 89), b_label, fill=(255, 255, 255), font=f_badge, anchor="mm")

    words = str(title or "DATA INTERNET").upper().split()
    t_lines: list[str] = []
    cur = ""
    for w in words:
        if len(cur) + len(w) + 1 <= 16:
            cur = f"{cur} {w}".strip()
        else:
            if cur:
                t_lines.append(cur)
            cur = w
    if cur:
        t_lines.append(cur)

    sy = int(th * 0.72) - len(t_lines[:4]) * 26
    for idx, ln in enumerate(t_lines[:4]):
        y = sy + idx * 58
        for dx, dy in [(-2, -2), (2, -2), (-2, 2), (2, 2), (0, 3)]:
            draw.text((tw // 2 + dx, y + dy), ln, fill=(0, 0, 0), font=f_title, anchor="mm")
        draw.text((tw // 2, y), ln, fill=(250, 204, 21) if idx == 0 else (255, 255, 255), font=f_title, anchor="mm")

    out_cover.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_cover, format="JPEG", quality=92)
    return out_cover


def assemble_web_footage_short(
    draft: dict,
    out_dir: Path,
    narration_path: Path,
    word_timings: list[dict],
    final_video_path: Path,
    *,
    preset: str = "balanced",
    aspect_ratio: str = "9:16",
    language: str = "id",
) -> dict[str, Any]:
    """Rakit video dokumenter 100% dari klip/foto asli internet + riset web + suara natural."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    final_video_path = Path(final_video_path)
    narration_path = Path(narration_path)
    width, height = _resolve_dims(aspect_ratio, preset)
    total_dur = max(2.0, _duration(narration_path))

    topic = str(draft.get("topic") or draft.get("title") or "Edukasi")
    title = str(draft.get("title") or topic)
    script_text = str((draft.get("script_data") or {}).get("script") or topic)
    web_data = draft.get("web_research") or fetch_web_research_data(topic, language=language)
    badge_text = str(web_data.get("badge") or "CERITA INTERNET")

    scenes = _split_script_into_scenes(script_text, total_dur=total_dur, word_timings=word_timings)
    plan = {
        "title": title,
        "topic": topic,
        "language": language,
        "aspect_ratio": aspect_ratio,
        "duration": round(total_dur, 3),
        "scenes": scenes,
    }
    storyboard = plan_storyboard_from_voice(plan, "web_footage")
    if not storyboard:
        storyboard = [{
            "shot_id": 0, "start_sec": 0.0, "end_sec": total_dur,
            "scene_title": title[:26], "hero_object": topic[:28], "search_query_en": topic,
        }]
    # Pastikan shot mencakup penuh [0 .. total_dur] tanpa celah
    storyboard[0]["start_sec"] = 0.0
    storyboard[-1]["end_sec"] = max(float(storyboard[-1].get("end_sec", total_dur)), total_dur)

    topic_fallback = str(storyboard[0].get("search_query_en") or topic).strip()
    used_video_urls: set[str] = set()
    used_photo_urls: set[str] = set()
    import threading
    photo_lock = threading.Lock()
    video_lock = threading.Lock()

    work = Path(tempfile.mkdtemp(prefix="web_footage_"))
    try:
        clips_map: dict[int, tuple[Path, str]] = {}
        first_hero_photo: Path | None = None

        def _build_shot(idx: int, sh: dict) -> tuple[int, Path, str, Path | None]:
            st = float(sh.get("start_sec", 0.0))
            en = float(sh.get("end_sec", st + 3.0))
            dur = max(1.2, en - st)
            if idx == len(storyboard) - 1:
                # Pad slight tail so concat always covers audio cleanly
                dur = max(dur, total_dur - st + 0.15)
            q = str(sh.get("search_query_en") or sh.get("visual_prompt_en") or sh.get("hero_object") or topic).strip()
            clip_path = work / f"shot_{idx:02d}.mp4"
            photo_path = work / f"shot_{idx:02d}.jpg"

            if not _is_offline():
                # 1. Coba klip video asli dari internet
                with video_lock:
                    local_used = set(used_video_urls)
                vid_ok = fetch_real_video_clip(
                    q, clip_path, dur, width, height, local_used, fallback_query=topic_fallback,
                )
                if vid_ok:
                    with video_lock:
                        used_video_urls.update(local_used)
                    print(f"[Web Footage] Shot {idx + 1} KLIP VIDEO ASLI OK ({q[:36]})", flush=True)
                    return idx, clip_path, "video", None

                # 2. Fallback foto realistis Wikimedia / Openverse + Ken Burns 30fps
                p_ok = fetch_real_stock_photo(
                    q, photo_path, aspect_ratio=aspect_ratio,
                    used_urls=used_photo_urls, used_lock=photo_lock, fallback_query=topic_fallback,
                )
                if p_ok and photo_path.exists():
                    render_photo_kenburns_clip(photo_path, clip_path, dur, width, height, motion_idx=idx)
                    print(f"[Web Footage] Shot {idx + 1} FOTO REALISTIS OK ({q[:36]})", flush=True)
                    return idx, clip_path, "photo", photo_path

            # 3. Slate dokumenter offline (hanya saat offline / unit test)
            _render_offline_slate(photo_path, str(sh.get("scene_title") or title), idx, width, height)
            render_photo_kenburns_clip(photo_path, clip_path, dur, width, height, motion_idx=idx)
            return idx, clip_path, "offline", photo_path

        max_w = 1 if _is_offline() else 3
        if max_w > 1 and len(storyboard) > 1:
            with ThreadPoolExecutor(max_workers=max_w) as pool:
                futs = [pool.submit(_build_shot, idx, sh) for idx, sh in enumerate(storyboard)]
                for fut in as_completed(futs):
                    idx, cp, kind, hp = fut.result()
                    clips_map[idx] = (cp, kind)
                    if first_hero_photo is None and hp is not None:
                        first_hero_photo = hp
        else:
            for idx, sh in enumerate(storyboard):
                idx, cp, kind, hp = _build_shot(idx, sh)
                clips_map[idx] = (cp, kind)
                if first_hero_photo is None and hp is not None:
                    first_hero_photo = hp

        ordered_clips = [clips_map[i][0] for i in sorted(clips_map)]
        n_vid = sum(1 for _, k in clips_map.values() if k == "video")
        n_pho = sum(1 for _, k in clips_map.values() if k == "photo")
        n_off = sum(1 for _, k in clips_map.values() if k == "offline")

        # Concat klip tanpa re-encode dulu (cepat)
        concat_txt = work / "concat.txt"
        concat_txt.write_text(
            "\n".join(f"file '{p.resolve().as_posix()}'" for p in ordered_clips) + "\n",
            encoding="utf-8",
        )
        raw_mp4 = work / "raw_concat.mp4"
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise RuntimeError("FFmpeg tidak ditemukan.")
        rc = subprocess.run(
            [ffmpeg, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-an", str(raw_mp4)],
            capture_output=True, text=True, timeout=120,
        )
        if rc.returncode != 0 or not raw_mp4.exists():
            raise RuntimeError(f"FFmpeg concat gagal: {rc.stderr[-600:]}")

        # Buat subtitle ASS + badge sumber web (pakai nama file relatif di cwd=work agar aman di Windows!)
        phrases = _build_word_synced_phrases(word_timings, script_text, total_dur, max_words=4)
        ass_path = work / "subs.ass"
        _write_documentary_ass(ass_path, phrases, badge_text, total_dur, width, height)

        pbar = f"drawbox=x=0:y=0:w=iw*(t/{total_dur:.2f}):h=6:color=0x0EA5E9@0.95:t=fill"
        vf = f"[0:v]{pbar},subtitles=subs.ass,format=yuv420p[v]"

        final_local = work / "final_out.mp4"
        res_fin = subprocess.run(
            [
                ffmpeg, "-y", "-v", "error",
                "-i", "raw_concat.mp4",
                "-i", str(narration_path.resolve()),
                "-filter_complex", vf,
                "-map", "[v]", "-map", "1:a",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k",
                "-movflags", "+faststart",
                "-shortest",
                final_local.name,
            ],
            cwd=str(work),
            capture_output=True,
            text=True,
            timeout=120,
        )
        if res_fin.returncode != 0 or not final_local.exists():
            raise RuntimeError(f"FFmpeg mux final gagal: {res_fin.stderr[-800:]}")

        final_video_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(final_local, final_video_path)

        # Ekstrak cover hero dari foto pertama atau frame detik ke-1 dari klip pertama
        cover_src = first_hero_photo
        if cover_src is None and ordered_clips:
            tmp_frame = work / "cover_frame.jpg"
            subprocess.run(
                [ffmpeg, "-y", "-v", "error", "-ss", "0.6", "-i", str(ordered_clips[0]),
                 "-frames:v", "1", "-q:v", "2", str(tmp_frame)],
                capture_output=True, timeout=20,
            )
            if tmp_frame.exists():
                cover_src = tmp_frame
        _build_documentary_cover(out_dir / "cover.jpg", title, badge_text, cover_src, width, height)

        print(
            f"[Web Footage] Siap {len(ordered_clips)} shot ({n_vid} klip video asli, {n_pho} foto realistis, {n_off} offline) -> {final_video_path.name}",
            flush=True,
        )
        return {
            "output": str(final_video_path),
            "duration_seconds": _duration(final_video_path),
            "width": width,
            "height": height,
            "fps": 30,
            "shot_count": len(ordered_clips),
            "video_clips": n_vid,
            "photo_clips": n_pho,
            "offline_clips": n_off,
            "sources": web_data.get("sources") or [],
            "badge": badge_text,
        }
    finally:
        shutil.rmtree(work, ignore_errors=True)
