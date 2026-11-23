"""Modul Ekspor Multi-Bahasa Global (1 Video -> 3 Bahasa Dunia: ID, EN, ES).
Menerjemahkan naskah dan menghasilkan voiceover native (English & Spanish)
untuk melipatgandakan peluang monetisasi AdSense hingga 10x lipat ke pasar US/Eropa.
"""

import json
import requests
from pathlib import Path
from typing import Optional

from .ai import get_ai_config, find_active_local_llm
from .config import ROOT

GLOBAL_VOICES = {
    "id": {"name": "Bahasa Indonesia", "voice": "id-ID-ArdiNeural", "code": "id-ID"},
    "en": {"name": "English (US)", "voice": "en-US-ChristopherNeural", "code": "en-US"},
    "es": {"name": "Español", "voice": "es-ES-AlvaroNeural", "code": "es-ES"},
    "ja": {"name": "Japanese (日本語)", "voice": "ja-JP-KeitaNeural", "code": "ja-JP"},
}

FALLBACK_TRANSLATIONS = {
    "en": {
        "Kenapa kucing takut air?": "Why are cats terrified of water?",
        "Trik rahasia bikin baju kusut langsung rapi!": "Secret trick to instantly de-wrinkle clothes without an iron!",
        "Kuis 3 detik!": "3-second quiz! Test your knowledge!",
    },
    "es": {
        "Kenapa kucing takut air?": "¿Por qué los gatos tienen tanto miedo al agua?",
        "Trik rahasia bikin baju kusut langsung rapi!": "¡Truco secreto para quitar las arrugas de la ropa al instante!",
        "Kuis 3 detik!": "¡Quiz de 3 segundos! ¿Cuánto sabes?",
    }
}


def translate_script_content(text_id: str, target_lang: str = "en") -> str:
    """Terjemahkan dan adaptasikan naskah Indonesia menjadi naskah punchy bahasa asing."""
    if target_lang == "id":
        return text_id

    lang_name = GLOBAL_VOICES.get(target_lang, {}).get("name", "English")

    prompt = (
        f"Translate and adapt this short-form video script into natural, energetic, punchy {lang_name} "
        f"suitable for YouTube Shorts and TikTok voiceovers. Keep sentences short and clear. "
        f"Return ONLY the plain translated text without notes or markdown formatting.\n\n"
        f"Text to translate:\n{text_id}"
    )

    # 1. Coba terjemahkan via LLM Cloud jika API key terkonfigurasi
    base_url, model, api_key = get_ai_config()
    if api_key or "localhost" in base_url or "127.0.0.1" in base_url:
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
                        {"role": "system", "content": "You are a professional multilingual translator for viral short videos."},
                        {"role": "user", "content": prompt}
                    ],
                    "temperature": 0.4,
                },
                timeout=15,
            )
            if resp.status_code == 200:
                translated = resp.json()["choices"][0]["message"]["content"].strip()
                if translated and len(translated) > 5:
                    return translated
        except Exception:
            pass

    # 2. Coba terjemahkan via Model Lokal jika aktif
    local_target = find_active_local_llm()
    if local_target:
        local_url, local_model = local_target
        try:
            resp = requests.post(
                f"{local_url}/chat/completions",
                headers={"Content-Type": "application/json"},
                json={
                    "model": local_model,
                    "messages": [
                        {"role": "system", "content": "You are a professional multilingual translator for viral short videos."},
                        {"role": "user", "content": prompt}
                    ],
                    "temperature": 0.3,
                },
                timeout=20,
            )
            if resp.status_code == 200:
                translated = resp.json()["choices"][0]["message"]["content"].strip()
                if translated and len(translated) > 5:
                    return translated
        except Exception:
            pass

    # Fallback cepat
    for k, v in FALLBACK_TRANSLATIONS.get(target_lang, {}).items():
        if k.lower() in text_id.lower():
            return v

    return f"[{lang_name} Version]: {text_id}"


def get_voice_for_language(lang_code: str) -> str:
    """Kembalikan model suara Edge TTS yang tepat berdasarkan bahasa."""
    return GLOBAL_VOICES.get(lang_code, GLOBAL_VOICES["id"])["voice"]


def export_global_variants(out_dir: Path, draft: dict, languages: list[str] = ["en", "es"]) -> dict:
    """Ekspor varian video lengkap multi-bahasa (English US & Spanish) dari video yang sudah ada."""
    out_dir = Path(out_dir)
    clips_dir = out_dir / "clips"
    clips = sorted(list(clips_dir.glob("*.mp4")))
    if not clips:
        raw_v = out_dir / "video-mentah-gabungan.mp4"
        if raw_v.exists():
            clips = [raw_v]

    script_id = draft.get("script_data", {}).get("script", "")
    title_id = draft.get("title", "")
    results = {}

    for lang in languages:
        if lang == "id":
            continue
        try:
            lang_info = GLOBAL_VOICES.get(lang, {"name": lang})
            print(f"\n[Multi-Language] Menerjemahkan ke {lang_info['name']}...")
            trans_script = translate_script_content(script_id, target_lang=lang)
            trans_title = translate_script_content(title_id, target_lang=lang)

            # 1. Simpan naskah terjemahan
            script_file = out_dir / f"voice_script_{lang}.txt"
            script_file.write_text(trans_script, encoding="utf-8")

            # 2. Buat caption per bahasa
            cap_yt = out_dir / f"caption_youtube_{lang}.txt"
            cap_yt.write_text(f"{trans_title}\n\n#shorts #viral #facts #educational", encoding="utf-8")

            cap_tt = out_dir / f"caption_tiktok_{lang}.txt"
            cap_tt.write_text(f"{trans_title} #shorts #foryou #fyp #trend", encoding="utf-8")

            # 3. Generate Audio Edge-TTS
            voice_file = out_dir / f"voiceover_{lang}.mp3"
            voice_name = get_voice_for_language(lang)

            try:
                import edge_tts
                import asyncio
                communicate = edge_tts.Communicate(trans_script, voice_name)
                asyncio.run(communicate.save(str(voice_file)))
            except Exception as e:
                print(f"[Multi-Language Voice Error {lang}]: {e}")
                continue

            # 4. Jika clips tersedia, rakit video final varian bahasa
            if clips and voice_file.exists():
                from .video import assemble_video
                final_lang_video = out_dir / f"video-final-{lang}.mp4"
                assemble_video(
                    clips=clips,
                    narration=voice_file,
                    script_text=trans_script,
                    output=final_lang_video,
                    include_bgm=True,
                    include_sfx=True,
                    enable_progress_bar=True
                )
                results[lang] = str(final_lang_video)
                print(f"[Multi-Language Sukses] Video {lang.upper()} selesai: {final_lang_video.name}")
            else:
                results[lang] = str(voice_file)

        except Exception as exc:
            print(f"[Multi-Language Error {lang}]: {exc}")

    return results
