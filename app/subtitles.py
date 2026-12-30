"""Subtitle baku sistem — Kinetic Word-by-Word Highlight (Remotion Native & Karaoke ASS).

Prioritas timestamping:
  1. `word_timings.json` bawaan Edge TTS WordBoundary (akurasi milidetik & ejaan 100% bebas typo).
  2. Penyelarasan proporsional terhadap `script_text` asli (menghindari halusinasi Whisper tiny).
  3. Whisper hanya dipakai jika `script_text` benar-benar kosong (audio rekaman eksternal).
"""
import json
import re
from pathlib import Path
from typing import Optional

MAX_PHRASE_CHARS = 22
MIN_PHRASE_SECONDS = 0.5


def _fmt_ass_time(seconds: float) -> str:
    """Format detik ke format waktu ASS: H:MM:SS.cs (centiseconds)."""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _fmt_srt(seconds: float) -> str:
    """Format detik ke format waktu SRT: HH:MM:SS,mmm."""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", ",")


def split_phrases(text: str, max_chars: int = MAX_PHRASE_CHARS) -> list[str]:
    """Pecah naskah jadi frasa pendek punchy (2-4 kata per burst)."""
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    raw = re.split(r"(?<=[,;.!?])\s+", text)
    phrases: list[str] = []
    for chunk in raw:
        chunk = chunk.strip()
        if not chunk:
            continue
        if len(chunk) <= max_chars:
            phrases.append(chunk)
            continue
        words = chunk.split()
        current = ""
        for word in words:
            if len(current) + len(word) + 1 <= max_chars:
                current = (current + " " + word).strip()
            else:
                if current:
                    phrases.append(current)
                current = word
        if current:
            phrases.append(current)
    return phrases


def phrase_timings(phrases: list[str], total_seconds: float) -> list[tuple[float, float, str]]:
    """Timing proporsional panjang teks, mulai dari 0,2 detik."""
    weights = [max(1, len(p)) for p in phrases]
    total_weight = sum(weights) or 1
    out = []
    t = 0.2
    for phrase, weight in zip(phrases, weights):
        dur = max(MIN_PHRASE_SECONDS, total_seconds * weight / total_weight)
        out.append((t, t + dur, phrase))
        t += dur
    return out


def extract_word_timestamps(audio_path: Optional[Path], script_text: str = "",
                            total_seconds: float = 0.0) -> list[dict]:
    """Ambil timestamp per kata bebas typo.
    1. Gunakan `word_timings.json` hasil Edge TTS WordBoundary jika tersedia.
    2. Jika `script_text` tersedia, hitung keselarasan proporsional bersih tanpa Whisper typo.
    3. Hanya panggil faster-whisper jika `script_text` kosong.
    """
    if audio_path:
        ap = Path(audio_path)
        timings_file = ap.parent / "word_timings.json"
        if timings_file.exists():
            try:
                loaded = json.loads(timings_file.read_text(encoding="utf-8"))
                if isinstance(loaded, list) and loaded and all("word" in w and "start" in w for w in loaded):
                    return loaded
            except Exception:
                pass

    raw_words = re.sub(r"\s+", " ", script_text or "").strip().split()
    if raw_words:
        if total_seconds <= 0.0:
            total_seconds = max(1.0, len(raw_words) * 0.34)
        usable = max(0.8, total_seconds - 0.25)
        weights = [max(2, len(re.sub(r"[^A-Za-z0-9]", "", w)) + (2 if re.search(r"[,.!?]$", w) else 0)) for w in raw_words]
        total_weight = sum(weights) or 1
        words_data: list[dict] = []
        t = 0.12
        for word, weight in zip(raw_words, weights):
            dur = max(0.14, usable * weight / total_weight)
            words_data.append({
                "word": word,
                "start": round(t, 3),
                "end": round(t + dur, 3),
            })
            t += dur
        return words_data

    if audio_path and Path(audio_path).exists():
        try:
            from .whisper_transcriber import transcribe_audio_with_whisper
            words_data = transcribe_audio_with_whisper(Path(audio_path), model_size="tiny")
            if words_data:
                return words_data
        except Exception as exc:
            print(f"[Subtitles] faster-whisper notice ({exc})")

    return []


def group_words_into_captions(
    words: list[dict],
    max_chars: int = 20,
    max_words: int = 3,
) -> list[dict]:
    """Kelompokkan word timings menjadi burst kinetic caption (2-3 kata per tampilan)."""
    if not words:
        return []

    chunks: list[list[dict]] = []
    current: list[dict] = []
    curr_len = 0

    for raw_w in words:
        w_text = str(raw_w.get("word", "")).strip()
        if not w_text:
            continue
        item = {
            "word": w_text,
            "start": float(raw_w.get("start", 0.0)),
            "end": float(raw_w.get("end", 0.0)),
        }
        add_len = len(w_text) + (1 if current else 0)
        has_break_punct = bool(current and re.search(r"[,.!?]$", current[-1]["word"]))
        if current and (
            len(current) >= max_words
            or (curr_len + add_len > max_chars and len(current) >= 1)
            or has_break_punct
        ):
            chunks.append(current)
            current = [item]
            curr_len = len(w_text)
        else:
            current.append(item)
            curr_len += add_len

    if current:
        chunks.append(current)

    bursts: list[dict] = []
    for idx, chunk in enumerate(chunks):
        # Haluskan antar kata dalam satu burst agar highlight menyala mulus
        norm_words: list[dict] = []
        for j, w in enumerate(chunk):
            w_start = w["start"]
            if j < len(chunk) - 1:
                w_end = max(w_start + 0.06, chunk[j + 1]["start"])
            else:
                w_end = max(w_start + 0.08, w["end"])
            norm_words.append({
                "word": w["word"],
                "start": round(w_start, 3),
                "end": round(w_end, 3),
            })

        b_start = norm_words[0]["start"]
        b_end = norm_words[-1]["end"]
        # Pertahankan burst hingga tepat sebelum burst berikutnya jika jedanya singkat (<0.28s)
        if idx < len(chunks) - 1:
            next_start = float(chunks[idx + 1][0]["start"])
            if 0 < next_start - b_end < 0.28:
                b_end = next_start
                norm_words[-1]["end"] = round(b_end, 3)

        bursts.append({
            "start": round(b_start, 3),
            "end": round(b_end, 3),
            "words": norm_words,
        })

    return bursts


def make_karaoke_ass(words: list[dict], out_path: Path,
                     highlight_color: str = "&H0000FFFF&",
                     font_size: int = 48,
                     margin_v: int = 340) -> Path:
    """Hasilkan file subtitle .ass bergaya Alex Hormozi / MrBeast."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if not words:
        empty_ass = """[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Hormozi,Arial,48,&H00FFFFFF,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,5,0,2,20,20,340,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        out_path.write_text(empty_ass, encoding="utf-8")
        return out_path

    bursts = group_words_into_captions(words, max_chars=MAX_PHRASE_CHARS, max_words=3)
    dialogue_lines: list[str] = []

    for burst in bursts:
        chunk = burst["words"]
        for i, target_word in enumerate(chunk):
            w_start = target_word["start"]
            w_end = target_word["end"]
            phrase_parts: list[str] = []
            for j, w in enumerate(chunk):
                txt = w["word"].upper()
                if j == i:
                    phrase_parts.append(f"{{\\c{highlight_color}\\fscx115\\fscy115}}{txt}{{\\r}}")
                else:
                    phrase_parts.append(txt)
            phrase_str = " ".join(phrase_parts)
            dialogue_lines.append(
                f"Dialogue: 0,{_fmt_ass_time(w_start)},{_fmt_ass_time(w_end)},Hormozi,,0,0,0,,{phrase_str}"
            )

    ass_content = f"""[Script Info]
Title: Social Shorts Karaoke Subtitles
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
PlayResX: 720
PlayResY: 1280

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Hormozi,Arial,{font_size},&H00FFFFFF,&H00000000,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,5,1.5,2,25,25,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
{chr(10).join(dialogue_lines)}
"""
    out_path.write_text(ass_content, encoding="utf-8")
    return out_path


def make_srt(phrases: list[str], total_seconds: float, out_path: Path) -> Path:
    """Tulis file SRT baku untuk arsip atau upload manual."""
    lines = []
    for i, (start, end, phrase) in enumerate(phrase_timings(phrases, total_seconds), 1):
        lines.append(f"{i}\n{_fmt_srt(start)} --> {_fmt_srt(end)}\n{phrase}\n")
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path
