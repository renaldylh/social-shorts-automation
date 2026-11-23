"""Modul Transkripsi Cepat dengan faster-whisper (CTranslate2).
Mengekstrak teks dan stempel waktu kata per kata (word-level timestamps)
secara lokal di CPU hanya dalam hitungan detik tanpa membebani GPU/VRAM.
Sangat berguna untuk transkripsi rekaman suara mikrofon, voice note Telegram, atau file audio eksternal.
"""

from pathlib import Path
from typing import List, Dict, Optional

_WHISPER_MODEL = None


def get_whisper_model(model_size: str = "tiny"):
    """Muat model faster-whisper dengan singleton caching dan int8 quantization."""
    global _WHISPER_MODEL
    if _WHISPER_MODEL is None:
        try:
            from faster_whisper import WhisperModel
            # device='cpu' dengan compute_type='int8' sangat ringan, cepat dan hemat memori
            _WHISPER_MODEL = WhisperModel(model_size, device="cpu", compute_type="int8")
        except Exception as exc:
            print(f"[Whisper Info] Model load notice: {exc}")
            _WHISPER_MODEL = None
    return _WHISPER_MODEL


def transcribe_audio_with_whisper(audio_path: Path, model_size: str = "tiny") -> List[Dict[str, float]]:
    """Transkripsikan audio ke daftar kata dengan timestamp presisi tinggi (start/end)."""
    audio_path = Path(audio_path)
    if not audio_path.exists():
        return []

    model = get_whisper_model(model_size)
    if not model:
        return []

    words_result = []
    try:
        segments, _info = model.transcribe(
            str(audio_path),
            word_timestamps=True,
            vad_filter=True,
            beam_size=1
        )
        for segment in segments:
            if hasattr(segment, "words") and segment.words:
                for w in segment.words:
                    word_clean = w.word.strip()
                    if word_clean:
                        words_result.append({
                            "word": word_clean,
                            "start": round(w.start, 2),
                            "end": round(w.end, 2)
                        })
    except Exception as exc:
        print(f"[Whisper Transcribe Error]: {exc}")
        return []

    return words_result
