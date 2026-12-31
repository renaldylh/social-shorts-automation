"""Voiceover Bahasa Indonesia terpadu dengan ekstraksi timestamp WordBoundary milidetik.

Tingkatan Provider (VOICE_PROVIDER=auto):
  1. ElevenLabs Free Tier (10.000 kredit/bln) — cukup isi ELEVENLABS_API_KEY (default Sarah + eleven_flash_v2_5 2x hemat).
  2. Gemini Native TTS (gratis opsional via REST) — jika VOICE_PROVIDER=gemini atau GEMINI_TTS_ENABLED=true.
  3. Microsoft Edge TTS (100% GRATIS unlimited tanpa API key, prosodi dongeng per kalimat + WordBoundary).
  4. gTTS (Google TTS) — fallback darurat jika Edge TTS gagal terhubung.
"""

import asyncio
import base64
import json
import os
import re
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import requests

from .config import env


HUMAN_VOICE_PRESETS: dict[str, tuple[str, str]] = {
    "ardi": ("id-ID-ArdiNeural", "Ardi — Cowok Indonesia Natural (Default)"),
    "gadis": ("id-ID-GadisNeural", "Gadis — Cewek Indonesia Hangat"),
    "emma": ("en-US-EmmaMultilingualNeural", "Emma — Multilingual Ceria"),
    "ava": ("en-US-AvaMultilingualNeural", "Ava — Multilingual Hangat"),
    "thalita": ("pt-BR-ThalitaMultilingualNeural", "Thalita — Multilingual Lembut"),
}

GEMINI_TTS_VOICE_PRESETS: dict[str, tuple[str, str]] = {
    "puck": ("Puck", "Puck — Cowok Indonesia Santai & Seru (Default)"),
    "fenrir": ("Fenrir", "Fenrir — Cowok Tegas & Berwibawa"),
    "aoede": ("Aoede", "Aoede — Cewek Hangat & Storytelling"),
    "kore": ("Kore", "Kore — Cewek Jernih & Ceria"),
}

DEFAULT_ELEVENLABS_VOICE_ID = "EXAVITQu4vr4xnSDxMaL"  # Sarah (premade multilingual, tersedia di akun Free)
DEFAULT_ELEVENLABS_MODEL = "eleven_flash_v2_5"        # 0.5 kredit/huruf (2x lebih hemat kuota Free 10k/bulan)

ELEVENLABS_VOICE_PRESETS: dict[str, tuple[str, str]] = {
    "sarah": ("EXAVITQu4vr4xnSDxMaL", "Sarah — Hangat & Natural (Default Free)"),
    "rachel": ("21m00Tcm4TlvDq8ikWAM", "Rachel — Jernih & Edukatif"),
    "adam": ("pNInz6obpgDQGcFmaJgB", "Adam — Cowok Tegas & Deep"),
    "charlotte": ("XB0fDUnXU5powFXDhCwa", "Charlotte — Ekspresif & Cerita"),
}


def get_voice_status() -> dict:
    """Ringkasan status mesin suara aktif tanpa pernah mengembalikan nilai API key."""
    el_key = bool(env("ELEVENLABS_API_KEY").strip())
    gemini_key = bool(env("GEMINI_API_KEY").strip())
    gemini_flag = env("GEMINI_TTS_ENABLED").strip().lower()
    gemini_enabled = gemini_key and gemini_flag not in ("0", "false", "off", "no", "tidak")
    return {
        "provider": (env("VOICE_PROVIDER") or "auto").strip().lower(),
        "elevenlabs_ready": el_key,
        "elevenlabs_model": env("ELEVENLABS_MODEL").strip() or DEFAULT_ELEVENLABS_MODEL,
        "elevenlabs_voice_id": env("ELEVENLABS_VOICE_ID").strip() or DEFAULT_ELEVENLABS_VOICE_ID,
        "gemini_tts_ready": gemini_key,
        "gemini_tts_enabled": gemini_enabled,
        "gemini_tts_voice": env("GEMINI_TTS_VOICE").strip() or "Puck",
        "edge_voice": env("EDGE_TTS_VOICE").strip() or "id-ID-ArdiNeural",
    }


def _parse_rate_pct(rate_str: str | None, default: int = 3) -> int:
    """Ambil nilai persen rate TTS sebagai integer (mis. '+3%' -> 3)."""
    if not rate_str:
        return default
    m = re.search(r"([+-]?\d+)", str(rate_str))
    return int(m.group(1)) if m else default


def _classify_sentence_prosody(
    sentence: str, idx: int, total: int, base_rate_pct: int = 15
) -> tuple[str, str, float]:
    """Tentukan rate cepat luwes, pitch, dan jeda napas pendek agar narasi hidup & tidak kaku."""
    s = (sentence or "").strip()
    low = s.lower()

    if s.endswith("?"):
        rate = base_rate_pct + 2
        pitch = "+2Hz"
        pause_sec = 0.065
    elif s.endswith("!") or low.startswith(
        ("ternyata", "uniknya", "bayangkan", "wah", "hebatnya", "ajaib", "nah", "hah", "tunggu", "wow", "eh,", "eh ", "seriusan", "gokilnya", "pantesan")
    ):
        rate = base_rate_pct + 4
        pitch = "+3Hz"
        pause_sec = 0.050
    elif low.startswith(("padahal", "rahasia", "sejak", "konon", "anehnya", "tapi")):
        rate = base_rate_pct - 1
        pitch = "-1Hz"
        pause_sec = 0.075
    elif idx == max(0, total - 1) or s.endswith("..."):
        rate = base_rate_pct
        pitch = "+1Hz"
        pause_sec = 0.040
    else:
        pitch = "+0Hz" if idx % 2 == 0 else "+1Hz"
        rate = base_rate_pct + (0 if idx % 2 == 0 else 2)
        pause_sec = 0.050

    rate = max(-5, min(24, rate))
    return f"{rate:+d}%", pitch, pause_sec


def _resolve_sentence_speakers(
    sentences: list[str],
    beat_speakers: list[str] | None,
    dialogue_enabled: bool,
) -> list[str]:
    """Tentukan pembicara ('narrator' | 'momo') untuk tiap kalimat secara variatif."""
    if not dialogue_enabled:
        return ["narrator"] * len(sentences)

    if beat_speakers and len(beat_speakers) == len(sentences):
        out = [s if s in ("narrator", "momo") else "" for s in beat_speakers]
        if all(out):
            return out

    speakers: list[str] = []
    momo_triggers = ("hah", "wah", "ajaib", "uniknya", "rahasia", "wow", "kenapa", "kok ", "kok,", "tunggu")
    for i, sent in enumerate(sentences):
        explicit = ""
        if beat_speakers and i < len(beat_speakers) and beat_speakers[i] in ("narrator", "momo"):
            explicit = beat_speakers[i]
        if explicit:
            choice = explicit
        else:
            s = (sent or "").strip()
            low = s.lower()
            is_momo_line = i == 0 or s.endswith(("?", "!")) or any(k in low[:24] for k in momo_triggers)
            choice = "momo" if is_momo_line else "narrator"

        # Cegah suara yang sama lebih dari 2 kalimat berturut-turut agar tetap dinamis
        if len(speakers) >= 2 and speakers[-1] == choice and speakers[-2] == choice:
            choice = "momo" if choice == "narrator" else "narrator"
        speakers.append(choice)
    return speakers


def _split_sentences_for_tts(text: str, max_chars: int = 900) -> list[str]:
    """Pecah naskah menjadi kalimat-kalimat utuh untuk prosodi alami per kalimat."""
    clean = re.sub(r"\s+", " ", text or "").strip()
    if not clean:
        return [""]
    raw_sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean) if s.strip()]
    merged: list[str] = []
    for sent in raw_sentences:
        if merged and len(sent) < 4:
            merged[-1] = f"{merged[-1]} {sent}"
        elif len(sent) > max_chars:
            merged.extend(split_text(sent, max_chars=max_chars))
        else:
            merged.append(sent)
    return merged or [clean]


def split_text(text: str, max_chars: int = 900) -> list[str]:
    """Potong teks per kalimat agar API voice tidak menolak teks panjang."""
    text = re.sub(r"\s+", " ", text).strip()
    sentences = re.split(r"(?<=[.!?])\s+", text)
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        if len(current) + len(sentence) + 1 <= max_chars:
            current = (current + " " + sentence).strip()
        else:
            if current:
                chunks.append(current)
            while len(sentence) > max_chars:
                chunks.append(sentence[:max_chars])
                sentence = sentence[max_chars:]
            current = sentence
    if current:
        chunks.append(current)
    return chunks or [text]


def _probe_audio_duration(path: Path) -> float:
    """Ukur durasi audio mp3 dalam detik via ffprobe."""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return 0.0
    try:
        res = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1", str(path)],
            capture_output=True, text=True, check=True,
        )
        return float(res.stdout.strip().split("=", 1)[1])
    except Exception:
        return 0.0


def _concat_mp3(parts: list[Path], out_path: Path) -> None:
    """Gabungkan beberapa segmen mp3 menjadi satu file utuh."""
    if not parts:
        return
    if len(parts) == 1:
        out_path.write_bytes(parts[0].read_bytes())
        return

    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        list_file = None
        try:
            with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
                for part in parts:
                    f.write(f"file '{part.resolve().as_posix()}'\n")
                list_file = Path(f.name)
            subprocess.run(
                [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(list_file), "-c", "copy", str(out_path)],
                check=True, capture_output=True,
            )
            return
        except Exception as exc:
            print(f"[FFmpeg concat fallback ke biner]: {exc}")
        finally:
            if list_file and list_file.exists():
                try:
                    list_file.unlink()
                except Exception:
                    pass

    with out_path.open("wb") as out:
        for part in parts:
            out.write(part.read_bytes())


def _elevenlabs(text: str, out_path: Path) -> str:
    """TTS via ElevenLabs Free/Paid Tier (hemat 2x dengan eleven_flash_v2_5 + default voice Sarah)."""
    api_key = env("ELEVENLABS_API_KEY").strip()
    if not api_key:
        raise ValueError("elevenlabs_not_configured")
    voice_id = env("ELEVENLABS_VOICE_ID").strip() or DEFAULT_ELEVENLABS_VOICE_ID
    primary_model = env("ELEVENLABS_MODEL").strip() or DEFAULT_ELEVENLABS_MODEL
    models_to_try = [primary_model]
    if primary_model != "eleven_multilingual_v2":
        models_to_try.append("eleven_multilingual_v2")

    chunks = split_text(text, max_chars=1000)
    used_model = primary_model
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=mp3_44100_128"
    with tempfile.TemporaryDirectory() as tmp:
        parts = []
        for i, chunk in enumerate(chunks):
            audio_data = b""
            last_err = ""
            for model_id in models_to_try:
                resp = requests.post(
                    url,
                    headers={"xi-api-key": api_key, "Content-Type": "application/json"},
                    json={
                        "text": chunk,
                        "model_id": model_id,
                        "voice_settings": {
                            "stability": 0.42,
                            "similarity_boost": 0.78,
                            "style": 0.45,
                            "use_speaker_boost": True,
                        },
                    },
                    timeout=120,
                )
                body_low = (resp.text or "").lower()
                if resp.status_code in (401, 402, 403, 429) or "quota_exceeded" in body_low:
                    raise ValueError(f"quota: ElevenLabs Free Tier menolak/kuota habis (HTTP {resp.status_code})")
                if resp.status_code in (400, 404, 422) and model_id != models_to_try[-1]:
                    last_err = f"HTTP {resp.status_code} ({model_id})"
                    continue
                resp.raise_for_status()
                if len(resp.content) > 500:
                    audio_data = resp.content
                    used_model = model_id
                    break
                last_err = f"empty audio ({model_id})"
            if not audio_data:
                raise ValueError(f"elevenlabs_failed: {last_err or 'empty audio'}")
            part = Path(tmp) / f"part_{i}.mp3"
            part.write_bytes(audio_data)
            parts.append(part)
        _concat_mp3(parts, out_path)
    return f"saved via ElevenLabs ({used_model}, {len(chunks)} bagian): {out_path.name}"


def _gemini_tts(text: str, out_path: Path) -> str:
    """TTS ekspresif manusiawi 100% Bahasa Indonesia via Gemini Native Audio REST API."""
    api_key = env("GEMINI_API_KEY").strip()
    if not api_key:
        raise ValueError("gemini_tts_not_configured")

    voice_name = env("GEMINI_TTS_VOICE").strip() or "Puck"
    raw_models = [
        env("GEMINI_TTS_MODEL").strip(),
        "gemini-3.8-flash-lite-tts",
        "gemini-2.5-flash-preview-tts",
        "gemini-3.8-flash-tts",
    ]
    models: list[str] = []
    for m in raw_models:
        if m and m not in models:
            models.append(m)

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg diperlukan untuk konversi audio Gemini TTS.")

    chunks = split_text(text, max_chars=650)
    used_model = models[0]
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        mp3_parts: list[Path] = []
        for ci, chunk in enumerate(chunks):
            clean_text = re.sub(r"\s+", " ", chunk or "").strip()
            data = None
            last_err = ""
            for model in models:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
                try:
                    resp = requests.post(
                        url,
                        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
                        json={
                            "contents": [{"role": "user", "parts": [{"text": clean_text}]}],
                            "generationConfig": {
                                "responseModalities": ["AUDIO"],
                                "speechConfig": {
                                    "voiceConfig": {
                                        "prebuiltVoiceConfig": {"voiceName": voice_name}
                                    }
                                },
                            },
                        },
                        timeout=90,
                    )
                    if resp.status_code in (401, 403):
                        raise ValueError(f"quota: Gemini TTS HTTP {resp.status_code}")
                    if resp.status_code in (404, 429, 503):
                        last_err = f"{model} HTTP {resp.status_code}"
                        continue
                    resp.raise_for_status()
                    data = resp.json()
                    used_model = model
                    break
                except ValueError:
                    raise
                except Exception as exc:
                    last_err = f"{model}: {exc}"
                    continue

            if data is None:
                raise ValueError(f"quota: Gemini TTS semua model gagal ({last_err})")

            audio_bytes = b""
            mime = ""
            for cand in data.get("candidates") or []:
                for part in (cand.get("content") or {}).get("parts") or []:
                    inline = part.get("inlineData") or part.get("inline_data")
                    if inline and inline.get("data"):
                        raw_data = inline["data"]
                        audio_bytes = base64.b64decode(raw_data) if isinstance(raw_data, str) else raw_data
                        mime = inline.get("mimeType") or inline.get("mime_type") or ""
                        break
                if audio_bytes:
                    break
            if not audio_bytes:
                raise ValueError("gemini_tts_empty_audio")

            raw_wav = Path(tmp) / f"gemini_raw_{ci}.wav"
            # Deteksi header RIFF WAV asli agar tidak double-wrap!
            if audio_bytes[:4] == b"RIFF":
                raw_wav.write_bytes(audio_bytes)
            elif "pcm" in mime.lower() or "l16" in mime.lower() or not mime:
                with wave.open(str(raw_wav), "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(24000)
                    wf.writeframes(audio_bytes)
            else:
                raw_wav.write_bytes(audio_bytes)

            part_mp3 = Path(tmp) / f"gemini_part_{ci}.mp3"
            af_chain = (
                "silenceremove=start_periods=1:start_threshold=-42dB:"
                "stop_periods=-1:stop_duration=0.42:stop_threshold=-42dB,"
                "highpass=f=80,"
                "acompressor=threshold=-18dB:ratio=2.5:attack=15:release=120,"
                "loudnorm=I=-15:TP=-1.5:LRA=9"
            )
            subprocess.run(
                [ffmpeg, "-y", "-v", "error", "-i", str(raw_wav), "-af", af_chain,
                 "-ar", "44100", "-ac", "2", "-c:a", "libmp3lame", "-b:a", "192k", str(part_mp3)],
                check=True,
                capture_output=True,
            )
            mp3_parts.append(part_mp3)

        _concat_mp3(mp3_parts, out_path)

    # Sanity check durasi agar audio yang menyimpang/berbicara di luar naskah otomatis fallback ke Edge TTS
    actual_dur = _probe_audio_duration(out_path)
    expected_dur = max(2.0, len((text or "").split()) / 2.6)
    if actual_dur > 0 and (actual_dur < 0.45 * expected_dur or actual_dur > 1.9 * expected_dur):
        out_path.unlink(missing_ok=True)
        raise ValueError(
            f"gemini_tts_duration_mismatch (actual={actual_dur:.1f}s vs expected={expected_dur:.1f}s)"
        )

    return f"saved via Gemini Native TTS ({used_model}, {voice_name}, {len(chunks)} bagian): {out_path.name}"


LANGUAGE_PRESETS: dict[str, tuple[str, str]] = {
    "id": ("Indonesia", "Bahasa Indonesia"),
    "en": ("English", "Bahasa Inggris"),
    "zh": ("中文 (China)", "Bahasa Mandarin"),
    "ja": ("日本語 (Jepang)", "Bahasa Jepang"),
}

LANGUAGE_EDGE_VOICES: dict[str, tuple[str, str]] = {
    "id": ("id-ID-ArdiNeural", "id-ID-GadisNeural"),
    "en": ("en-US-AndrewNeural", "en-US-AriaNeural"),
    "zh": ("zh-CN-YunxiNeural", "zh-CN-XiaoxiaoNeural"),
    "ja": ("ja-JP-KeitaNeural", "ja-JP-NanamiNeural"),
}


def _edge_tts(text: str, out_path: Path, timings_path: Path | None = None,
              rate_override: str | None = None,
              beat_speakers: list[str] | None = None,
              language: str = "id") -> tuple[str, list[dict]]:
    """TTS gratis natural multi-bahasa (id/en/zh/ja) + WordBoundary milidetik."""
    try:
        import edge_tts
    except ImportError as exc:
        raise ValueError("edge_tts_not_installed: jalankan pip install edge-tts") from exc

    lang = str(language or "id").strip().lower()
    if lang not in LANGUAGE_EDGE_VOICES:
        lang = "id"
    if lang == "id":
        voice_narrator = env("EDGE_TTS_VOICE").strip() or LANGUAGE_EDGE_VOICES["id"][0]
        voice_momo = env("EDGE_TTS_MOMO_VOICE").strip() or LANGUAGE_EDGE_VOICES["id"][1]
    else:
        voice_narrator, voice_momo = LANGUAGE_EDGE_VOICES[lang]
    dialogue_flag = (env("VOICE_DIALOGUE") or "false").strip().lower()
    dialogue_enabled = dialogue_flag in ("1", "true", "on", "yes", "ya")

    rate = rate_override or env("EDGE_TTS_RATE").strip() or "+6%"
    base_rate_pct = _parse_rate_pct(rate, default=6)
    if dialogue_enabled:
        sentences = _split_sentences_for_tts(text, max_chars=900)
        speakers = _resolve_sentence_speakers(sentences, beat_speakers, True)
    else:
        # Mode solo: kirim paragraf mengalir utuh agar intonasi natural tidak patah-patah!
        sentences = split_text(text, max_chars=1200)
        speakers = ["narrator"] * len(sentences)
    target_timings = timings_path or (out_path.parent / "word_timings.json")
    ffmpeg = shutil.which("ffmpeg")

    async def _synth_one(i: int, sent: str, speaker: str, tmp: str, sem: asyncio.Semaphore,
                         total_sents: int) -> tuple[int, Path, list[dict], float, str]:
        """Sintesis 1 chunk/kalimat (paralel, dibatasi semaphore). Timing relatif terhadap awal chunk."""
        if dialogue_enabled:
            s_rate, s_pitch, pause_sec = _classify_sentence_prosody(sent, i, total_sents, base_rate_pct)
            sent_voice = voice_momo if speaker == "momo" else voice_narrator
        else:
            s_rate = f"{max(-5, min(14, base_rate_pct)):+d}%"
            s_pitch = "+0Hz"
            pause_sec = 0.08
            sent_voice = voice_narrator
        is_v2 = "multilingualneural" in sent_voice.lower()
        if is_v2:
            # Paksa +0Hz agar model MultilingualNeural membentuk intonasi alami tanpa distorsi PSOLA
            adj_rate = max(0, min(16, _parse_rate_pct(s_rate, base_rate_pct) + (2 if speaker == "momo" else 0)))
            s_rate = f"{adj_rate:+d}%"
            s_pitch = "+0Hz"
        elif dialogue_enabled and speaker == "momo":
            momo_rate = max(-5, min(12, _parse_rate_pct(s_rate, base_rate_pct) + 2))
            s_rate = f"{momo_rate:+d}%"
            s_pitch = "+0Hz"

        raw_part = Path(tmp) / f"part_raw_{i}.mp3"
        proxy = os.environ.get("https_proxy") or os.environ.get("http_proxy")
        async with sem:
            last_exc: Exception | None = None
            for attempt in range(3):
                try:
                    communicate = edge_tts.Communicate(
                        sent, sent_voice, rate=s_rate, pitch=s_pitch, boundary="WordBoundary", proxy=proxy
                    )
                    audio_buf = bytearray()
                    rel_words: list[dict] = []
                    async for item in communicate.stream():
                        if item["type"] == "audio":
                            audio_buf.extend(item["data"])
                        elif item["type"] == "WordBoundary":
                            word_txt = (item.get("text") or "").strip()
                            if not word_txt:
                                continue
                            start_sec = item.get("offset", 0) / 10_000_000.0
                            dur_sec = max(0.06, item.get("duration", 0) / 10_000_000.0)
                            rel_words.append({"word": word_txt, "start": start_sec, "end": start_sec + dur_sec})
                    if not audio_buf:
                        raise RuntimeError("edge_tts_empty_audio")
                    raw_part.write_bytes(bytes(audio_buf))
                    return i, raw_part, rel_words, pause_sec, speaker
                except Exception as exc:  # retry jaringan ringan
                    last_exc = exc
                    await asyncio.sleep(0.6 * (attempt + 1))
            raise RuntimeError(f"Edge TTS gagal pada kalimat {i}: {last_exc}")

    async def _generate_all() -> list[dict]:
        all_timings: list[dict] = []
        cumulative_offset = 0.0
        total_sents = len(sentences)
        with tempfile.TemporaryDirectory() as tmp:
            wav_parts: list[Path] = []
            raw_mp3_parts: list[Path] = []
            # 1) Sintesis seluruh kalimat secara paralel (maks 4 koneksi sekaligus)
            sem = asyncio.Semaphore(int(env("EDGE_TTS_PARALLEL") or 4))
            results = await asyncio.gather(
                *[
                    _synth_one(i, s, speakers[i], tmp, sem, total_sents)
                    for i, s in enumerate(sentences)
                ]
            )
            results.sort(key=lambda r: r[0])

            # 2) Pangkas jeda diam awal/akhir berbasis WordBoundary + jeda napas pendek + sinkronkan offset kata
            for i, raw_part, rel_words, pause_sec, speaker in results:
                raw_mp3_parts.append(raw_part)
                raw_dur = _probe_audio_duration(raw_part)
                trim_start = 0.0

                if ffmpeg:
                    wav_part = Path(tmp) / f"part_{i}.wav"
                    trim_prefix = ""
                    if rel_words:
                        t_start = max(0.0, float(rel_words[0]["start"]) - 0.020)
                        t_end = float(rel_words[-1]["end"]) + 0.045
                        if raw_dur > 0:
                            t_end = min(raw_dur, max(t_start + 0.12, t_end))
                        if t_end > t_start + 0.08:
                            trim_start = t_start
                            trim_prefix = f"atrim=start={t_start:.3f}:end={t_end:.3f},asetpts=PTS-STARTPTS,"

                    chain = f"{trim_prefix}aresample=44100,highpass=f=75"
                    if i < total_sents - 1 and pause_sec > 0:
                        chain += f",apad=pad_dur={pause_sec:.3f}"
                    subprocess.run(
                        [
                            ffmpeg, "-y", "-i", str(raw_part),
                            "-ar", "44100", "-ac", "1", "-af", chain,
                            str(wav_part),
                        ],
                        check=True,
                        capture_output=True,
                    )
                    wav_parts.append(wav_part)
                    part_dur = _probe_audio_duration(wav_part)
                else:
                    part_dur = raw_dur

                chunk_words = []
                for w in rel_words:
                    w_start = max(0.0, float(w["start"]) - trim_start)
                    w_end = max(w_start + 0.05, float(w["end"]) - trim_start)
                    chunk_words.append(
                        {
                            "word": w["word"],
                            "start": round(w_start + cumulative_offset, 3),
                            "end": round(w_end + cumulative_offset, 3),
                            "speaker": speaker,
                        }
                    )
                all_timings.extend(chunk_words)

                if part_dur <= 0 and chunk_words:
                    part_dur = (chunk_words[-1]["end"] - cumulative_offset) + (pause_sec if i < total_sents - 1 else 0.08)
                cumulative_offset += part_dur

            out_path.parent.mkdir(parents=True, exist_ok=True)
            if ffmpeg and wav_parts:
                inputs: list[str] = []
                for wp in wav_parts:
                    inputs.extend(["-i", str(wp)])
                concat_filter = "".join(f"[{idx}:a]" for idx in range(len(wav_parts)))
                concat_filter += f"concat=n={len(wav_parts)}:v=0:a=1[aout]"
                subprocess.run(
                    [
                        ffmpeg, "-y", *inputs,
                        "-filter_complex", concat_filter,
                        "-map", "[aout]", "-ar", "44100", "-ac", "2",
                        "-c:a", "libmp3lame", "-b:a", "192k", str(out_path),
                    ],
                    check=True,
                    capture_output=True,
                )
            else:
                merged_tmp = Path(tmp) / "merged.mp3"
                _concat_mp3(raw_mp3_parts, merged_tmp)
                out_path.write_bytes(merged_tmp.read_bytes())
        return all_timings

    word_timings = asyncio.run(_generate_all())
    if word_timings:
        target_timings.parent.mkdir(parents=True, exist_ok=True)
        target_timings.write_text(json.dumps(word_timings, ensure_ascii=False, indent=2), encoding="utf-8")

    mode_desc = f"{voice_narrator}+{voice_momo}" if dialogue_enabled else voice_narrator
    return (
        f"saved via Microsoft Edge TTS ({mode_desc}, base_rate={rate}, {len(sentences)} kalimat, {len(word_timings)} kata): {out_path.name}",
        word_timings,
    )


def _gtts(text: str, out_path: Path, language: str = "id") -> str:
    """Fallback darurat gratis via Google Translate TTS."""
    try:
        from gtts import gTTS
    except ImportError as exc:
        raise ValueError("gtts_not_installed: jalankan pip install gTTS") from exc

    g_lang = {"id": "id", "en": "en", "zh": "zh-CN", "ja": "ja"}.get(str(language or "id").strip().lower(), "id")
    chunks = split_text(text, max_chars=900)
    with tempfile.TemporaryDirectory() as tmp:
        parts = []
        for i, chunk in enumerate(chunks):
            part = Path(tmp) / f"part_{i}.mp3"
            gTTS(text=chunk, lang=g_lang, slow=False).save(str(part))
            parts.append(part)
        _concat_mp3(parts, out_path)
    return f"saved via Google TTS ({g_lang}, {len(chunks)} bagian, gratis): {out_path.name}"


def make_voiceover_with_timings(
    text: str,
    out_path: Path,
    timings_path: Path | None = None,
    rate_override: str | None = None,
    beat_speakers: list[str] | None = None,
    language: str = "id",
) -> tuple[str, list[dict]]:
    """Hasilkan voiceover MP4/MP3 sekaligus word-level timestamps milidetik."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    target_timings = timings_path or (out_path.parent / "word_timings.json")
    lang = str(language or "id").strip().lower()
    if lang not in LANGUAGE_PRESETS:
        lang = "id"
    provider = (env("VOICE_PROVIDER") or "auto").lower()

    if provider in ("elevenlabs", "auto") and lang == "id":
        try:
            status = _elevenlabs(text, out_path)
            from .subtitles import extract_word_timestamps
            dur = _probe_audio_duration(out_path)
            words = extract_word_timestamps(None, script_text=text, total_seconds=dur)
            target_timings.write_text(json.dumps(words, ensure_ascii=False, indent=2), encoding="utf-8")
            return status, words
        except Exception as exc:
            reason = str(exc)
            if provider == "elevenlabs":
                return f"failed ElevenLabs: {reason}. Set VOICE_PROVIDER=edge atau auto untuk fallback gratis.", []
            if reason != "elevenlabs_not_configured":
                print(f"[Voice] ElevenLabs tidak dapat digunakan ({reason}), beralih ke Edge TTS...")

    gemini_flag = env("GEMINI_TTS_ENABLED").strip().lower()
    use_gemini_auto = bool(env("GEMINI_API_KEY").strip()) and gemini_flag in ("1", "true", "on", "yes", "ya")
    if (provider == "gemini" or (provider == "auto" and use_gemini_auto)) and lang == "id":
        try:
            status = _gemini_tts(text, out_path)
            from .subtitles import extract_word_timestamps
            dur = _probe_audio_duration(out_path)
            words = extract_word_timestamps(None, script_text=text, total_seconds=dur)
            target_timings.write_text(json.dumps(words, ensure_ascii=False, indent=2), encoding="utf-8")
            return status, words
        except Exception as exc:
            print(f"[Voice] Gemini TTS tidak tersedia ({exc}), beralih ke Edge TTS Indonesia...")

    if provider in ("edge", "auto", "gemini") or lang != "id":
        try:
            return _edge_tts(
                text,
                out_path,
                timings_path=target_timings,
                rate_override=rate_override,
                beat_speakers=beat_speakers,
                language=lang,
            )
        except Exception as exc:
            print(f"[Voice] Edge TTS gagal ({exc}), mencoba gTTS...")

    if provider in ("gtts", "auto") or (env("ALLOW_GTTS_FALLBACK") or "").lower() == "true" or lang != "id":
        try:
            status = _gtts(text, out_path, language=lang)
            from .subtitles import extract_word_timestamps
            dur = _probe_audio_duration(out_path)
            words = extract_word_timestamps(None, script_text=text, total_seconds=dur)
            target_timings.write_text(json.dumps(words, ensure_ascii=False, indent=2), encoding="utf-8")
            return status, words
        except Exception as exc:
            return f"failed gTTS: {exc}", []

    return "skipped: Edge TTS dan ElevenLabs tidak tersedia. Pastikan paket edge-tts terpasang.", []


def make_voiceover(text: str, out_path: Path, rate_override: str | None = None) -> str:
    """Wrapper kompatibel-lama: menghasilkan voiceover sekaligus menyimpan word_timings.json."""
    status, _timings = make_voiceover_with_timings(text, out_path, rate_override=rate_override)
    return status
