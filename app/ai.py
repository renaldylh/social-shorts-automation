"""Klien AI terpadu untuk berbagai provider gratis dan berbayar dengan validasi ketat.
Mendukung:
- Groq (https://api.groq.com/openai/v1) - 100% gratis & sangat cepat (Llama 3.3 70B)
- Google Gemini via OpenAI endpoint (https://generativelanguage.googleapis.com/v1beta/openai/) - free tier besar
- OpenRouter (https://openrouter.ai/api/v1) - model gratis & berbayar
- DeepSeek (https://api.deepseek.com/v1)
- Hugging Face Router (https://router.huggingface.co/v1)
- Ollama lokal (http://localhost:11434/v1) - 100% gratis offline
"""
import json
import re

import requests

from .config import env
from .prompts import SYSTEM_PROMPT, USER_PROMPT, fallback_script


class AIProviderError(RuntimeError):
    """Dilempar saat seluruh provider AI cloud & lokal gagal atau belum terkonfigurasi."""


DEFAULT_PROVIDERS = {
    "deepseek": {
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
        "env_keys": ["DEEPSEEK_API_KEY"],
    },
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "model": "llama-3.3-70b-versatile",
        "env_keys": ["GROQ_API_KEY"],
    },
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "model": "deepseek/deepseek-chat",
        "env_keys": ["OPENROUTER_API_KEY"],
    },
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "model": "gemini-3-flash-preview",
        "env_keys": ["GEMINI_API_KEY"],
    },
    "gemini-flash-lite": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "model": "gemini-3.1-flash-lite",
        "env_keys": ["GEMINI_API_KEY"],
    },
    "gemini-lite-latest": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "model": "gemini-flash-lite-latest",
        "env_keys": ["GEMINI_API_KEY"],
    },
    "gemini-pro": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "model": "gemini-pro-latest",
        "env_keys": ["GEMINI_API_KEY"],
    },
    "ollama": {
        "base_url": "http://localhost:11434/v1",
        "model": "llama3",
        "env_keys": [],
    },
    "hermes": {
        "base_url": "https://openrouter.ai/api/v1",
        "model": "nousresearch/hermes-3-llama-3.1-8b",
        "env_keys": ["OPENROUTER_API_KEY"],
    },
    "hermes-ollama": {
        "base_url": "http://localhost:11434/v1",
        "model": "hermes3",
        "env_keys": [],
    },
    "huggingface": {
        "base_url": "https://router.huggingface.co/v1",
        "model": "Qwen/Qwen2.5-72B-Instruct",
        "env_keys": ["HF_TOKEN", "HUGGINGFACE_API_KEY"],
    },
    "huggingface-r1": {
        "base_url": "https://router.huggingface.co/v1",
        "model": "deepseek-ai/DeepSeek-R1-Distill-Qwen-32B",
        "env_keys": ["HF_TOKEN", "HUGGINGFACE_API_KEY"],
    },
    "huggingface-qwen": {
        "base_url": "https://router.huggingface.co/v1",
        "model": "Qwen/Qwen2.5-72B-Instruct",
        "env_keys": ["HF_TOKEN", "HUGGINGFACE_API_KEY"],
    },
    "groq-deepseek": {
        "base_url": "https://api.groq.com/openai/v1",
        "model": "deepseek-r1-distill-llama-70b",
        "env_keys": ["GROQ_API_KEY"],
    },
    "glm-4": {
        "base_url": "https://router.huggingface.co/v1",
        "model": "THUDM/glm-4-9b-chat",
        "env_keys": ["HF_TOKEN", "HUGGINGFACE_API_KEY"],
    },
    "glm-4-ollama": {
        "base_url": "http://localhost:11434/v1",
        "model": "glm4",
        "env_keys": [],
    },
    "qwen-2.5": {
        "base_url": "https://router.huggingface.co/v1",
        "model": "Qwen/Qwen2.5-72B-Instruct",
        "env_keys": ["HF_TOKEN", "HUGGINGFACE_API_KEY"],
    },
    "qwen-ollama": {
        "base_url": "http://localhost:11434/v1",
        "model": "qwen2.5:7b",
        "env_keys": [],
    },
    "deepseek-r1": {
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-reasoner",
        "env_keys": ["DEEPSEEK_API_KEY"],
    },
    "openrouter-free": {
        "base_url": "https://openrouter.ai/api/v1",
        "model": "openrouter/free",
        "env_keys": ["OPENROUTER_API_KEY"],
    },
    "magpie": {
        "base_url": "http://127.0.0.1:3425/v1",
        "model": "default",
        "env_keys": ["MAGPIE_API_KEY"],
    },
}


def _clean_json_response(raw_text: str) -> str:
    """Bersihkan blok <think>...</think> dan markdown code fences dari output LLM."""
    text = re.sub(r"<think>[\s\S]*?</think>", "", raw_text or "", flags=re.IGNORECASE).strip()
    match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
    if match:
        text = match.group(1).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        text = text[start : end + 1]
    return text.strip()


def _resolve_provider_key(provider_name: str, allow_generic_ai_key: bool = True) -> str:
    """Ambil API key spesifik provider dari environment."""
    preset = DEFAULT_PROVIDERS.get(provider_name, {})
    for key_name in preset.get("env_keys", []):
        val = env(key_name).strip()
        if val:
            return val
    if allow_generic_ai_key:
        generic = env("AI_API_KEY").strip()
        if generic:
            return generic
    if "magpie" in provider_name:
        return env("MAGPIE_API_KEY") or env("AI_API_KEY") or "magpie"
    return ""


def get_ai_config() -> tuple[str, str, str]:
    """Kembalikan (base_url, model, api_key) berdasarkan setting .env."""
    default_provider = "gemini" if env("GEMINI_API_KEY").strip() else "groq"
    provider_name = (env("AI_PROVIDER") or default_provider).lower()
    preset = DEFAULT_PROVIDERS.get(provider_name, DEFAULT_PROVIDERS["deepseek"])

    configured_base = env("AI_BASE_URL")
    if provider_name in DEFAULT_PROVIDERS and configured_base:
        other_presets = [p["base_url"] for name, p in DEFAULT_PROVIDERS.items() if name != provider_name]
        if configured_base in other_presets:
            base_url = preset["base_url"]
        else:
            base_url = configured_base
    else:
        base_url = configured_base or preset["base_url"]

    # Upgrade legacy HF path jika masih tertulis /hf-inference/v1 di .env
    if "router.huggingface.co/hf-inference/v1" in base_url:
        base_url = "https://router.huggingface.co/v1"

    configured_model = env("AI_MODEL")
    if provider_name in DEFAULT_PROVIDERS and configured_model:
        other_models = [p["model"] for name, p in DEFAULT_PROVIDERS.items() if name != provider_name]
        if configured_model in other_models:
            model = preset["model"]
        else:
            model = configured_model
    else:
        model = configured_model or preset["model"]

    api_key = _resolve_provider_key(provider_name, allow_generic_ai_key=True)
    return base_url, model, api_key


def find_active_local_llm() -> tuple[str, str] | None:
    """Cari endpoint dan model LLM lokal yang sedang berjalan (Ollama / LM Studio / LocalAI)."""
    configured_base = env("LOCAL_AI_BASE_URL")
    configured_model = env("LOCAL_AI_MODEL")

    candidate_endpoints = []
    if configured_base:
        candidate_endpoints.append(configured_base.rstrip("/"))
    candidate_endpoints.extend([
        "http://127.0.0.1:3425/v1",
        "http://localhost:3425/v1",
        "http://localhost:11434/v1",
        "http://127.0.0.1:11434/v1",
        "http://localhost:1234/v1",
        "http://localhost:8080/v1",
    ])

    seen = set()
    endpoints = []
    for ep in candidate_endpoints:
        if ep not in seen:
            seen.add(ep)
            endpoints.append(ep)

    preferences = ["deepseek", "glm", "qwen", "llama", "mistral", "hermes"]

    def _pick_best_model(available: list[str]) -> str:
        if configured_model and configured_model in available:
            return configured_model
        for pref in preferences:
            for item in available:
                if pref in item.lower():
                    return item
        return available[0] if available else (configured_model or "local-model")

    for ep in endpoints:
        if "11434" in ep:
            try:
                tag_url = ep.replace("/v1", "") + "/api/tags"
                resp = requests.get(tag_url, timeout=1.5)
                if resp.status_code == 200:
                    models = resp.json().get("models", [])
                    if models:
                        model_names = [m.get("name") for m in models if m.get("name")]
                        return ep, _pick_best_model(model_names)
            except Exception:
                pass

        try:
            resp = requests.get(f"{ep}/models", timeout=1.5)
            if resp.status_code == 200:
                data = resp.json().get("data", [])
                if data:
                    model_ids = [m.get("id") for m in data if m.get("id")]
                    return ep, _pick_best_model(model_ids)
                elif configured_model:
                    return ep, configured_model
        except Exception:
            continue

    return None


def _parse_and_validate_ai_payload(raw_content: str) -> dict:
    """Parse JSON AI dan pastikan field minimal tersedia."""
    cleaned = _clean_json_response(raw_content)
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict) or not parsed.get("script"):
        raise ValueError("Respon AI tidak memiliki field 'script' yang valid.")
    if not parsed.get("hook"):
        sentences = re.split(r"(?<=[.!?])\s+", parsed["script"].strip())
        parsed["hook"] = sentences[0] if sentences else parsed["script"][:90]
    if not parsed.get("facts") or not isinstance(parsed["facts"], list):
        parsed["facts"] = [parsed.get("twist") or parsed["hook"]]
    if not parsed.get("twist"):
        parsed["twist"] = parsed["facts"][-1]
    if not parsed.get("closing"):
        sentences = re.split(r"(?<=[.!?])\s+", parsed["script"].strip())
        parsed["closing"] = sentences[-1] if sentences else parsed["hook"]
    return parsed


def query_local_model(topic: str, title: str, style_name: str = "Motion Graphics 2D Viral",
                      custom_instructions: str = "") -> dict | None:
    """Panggil model LLM lokal (Ollama / LM Studio) jika terdeteksi aktif di komputer."""
    local_target = find_active_local_llm()
    if not local_target:
        return None

    local_url, local_model = local_target
    print(f"\n[Model Lokal Terdeteksi] Mengalihkan ke {local_model} di {local_url}...")

    user_message = USER_PROMPT.format(topic=topic, title=title, style_name=style_name)
    if custom_instructions.strip():
        user_message += f"\n\nINSTRUKSI KHUSUS PENGGUNA (Wajib dipatuhi):\n{custom_instructions.strip()}"

    try:
        resp = requests.post(
            f"{local_url}/chat/completions",
            headers={"Content-Type": "application/json"},
            json={
                "model": local_model,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_message},
                ],
                "temperature": 0.7,
            },
            timeout=120,
        )
        if resp.status_code == 200:
            raw_content = resp.json()["choices"][0]["message"]["content"]
            parsed = _parse_and_validate_ai_payload(raw_content)
            parsed["_ai"] = f"model_lokal ({local_model} @ {local_url})"
            print(f"[Sukses Model Lokal] Berhasil menghasilkan naskah via {local_model}!")
            return parsed
        print(f"[Model Lokal Gagal] HTTP {resp.status_code}: {resp.text[:160]}")
    except Exception as exc:
        print(f"[Peringatan Model Lokal] Gagal memanggil {local_model}: {exc}")

    return None


def build_custom_script_data(title: str, script_text: str, custom_hook: str = "") -> dict:
    """Bangun struktur data naskah langsung dari teks naskah kustom milik pengguna."""
    lines = [line.strip() for line in script_text.strip().splitlines() if line.strip()]
    full_script = " ".join(lines) if lines else script_text.strip()
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", full_script) if s.strip()]
    hook = custom_hook.strip() or (sentences[0] if sentences else f"{title} — mari kita bahas!")
    closing = sentences[-1] if len(sentences) > 1 else "Simak terus fakta menarik lainnya!"

    return {
        "hook": hook,
        "script": full_script,
        "facts": sentences[1:4] if len(sentences) > 2 else ["Naskah kustom pengguna"],
        "twist": sentences[-2] if len(sentences) > 2 else "Fakta utama dari naskah pengguna.",
        "closing": closing,
        "_ai": "naskah_kustom_pengguna",
    }


def _collect_cloud_candidates() -> list[tuple[str, str, str, str]]:
    """Kumpulkan daftar (provider, base_url, model, api_key) yang bisa dicoba berurutan."""
    candidates: list[tuple[str, str, str, str]] = []
    seen: set[tuple[str, str]] = set()

    primary_provider = (env("AI_PROVIDER") or "").strip().lower()
    gemini_key = env("GEMINI_API_KEY").strip()
    prefer_gemini_cascade = bool(gemini_key) and primary_provider in (
        "",
        "auto",
        "gemini",
        "gemini-pro",
        "gemini-flash-lite",
        "gemini-lite-latest",
        "huggingface",
        "huggingface-qwen",
        "huggingface-r1",
    )

    if prefer_gemini_cascade:
        if primary_provider == "gemini-pro":
            cascade_order = ["gemini-pro", "gemini", "gemini-flash-lite", "gemini-lite-latest"]
        elif primary_provider == "gemini-flash-lite":
            cascade_order = ["gemini-flash-lite", "gemini-lite-latest", "gemini"]
        else:
            if primary_provider == "gemini":
                base_url, model, api_key = get_ai_config()
                if api_key and model != DEFAULT_PROVIDERS["gemini"]["model"]:
                    candidates.append((primary_provider, base_url, model, api_key))
                    seen.add((base_url, model))
            cascade_order = ["gemini", "gemini-flash-lite", "gemini-lite-latest", "gemini-pro"]

        for pname in cascade_order:
            preset = DEFAULT_PROVIDERS[pname]
            pair = (preset["base_url"], preset["model"])
            if pair not in seen:
                candidates.append((pname, preset["base_url"], preset["model"], gemini_key))
                seen.add(pair)
    else:
        effective_primary = primary_provider or "groq"
        base_url, model, api_key = get_ai_config()
        is_localhost = "localhost" in base_url or "127.0.0.1" in base_url
        if api_key or is_localhost:
            candidates.append((effective_primary, base_url, model, api_key))
            seen.add((base_url, model))

    # Auto-fallback ke provider gratis lain yang API key-nya sudah diisi di .env
    for pname in ["gemini", "gemini-flash-lite", "gemini-lite-latest", "gemini-pro", "groq", "openrouter-free", "openrouter", "deepseek", "huggingface"]:
        preset = DEFAULT_PROVIDERS[pname]
        pkey = _resolve_provider_key(pname, allow_generic_ai_key=False)
        if pkey and (preset["base_url"], preset["model"]) not in seen:
            candidates.append((pname, preset["base_url"], preset["model"], pkey))
            seen.add((preset["base_url"], preset["model"]))

    return candidates


def check_ai_health() -> dict:
    """Ringkasan status kesiapan AI tanpa mencetak nilai key."""
    base_url, model, api_key = get_ai_config()
    provider_name = (env("AI_PROVIDER") or ("gemini" if env("GEMINI_API_KEY").strip() else "groq")).lower()
    configured = []
    for pname, key_var in [
        ("gemini", "GEMINI_API_KEY"),
        ("groq", "GROQ_API_KEY"),
        ("openrouter", "OPENROUTER_API_KEY"),
        ("deepseek", "DEEPSEEK_API_KEY"),
        ("huggingface", "HF_TOKEN"),
    ]:
        if env(key_var).strip():
            configured.append(pname)
    if env("AI_API_KEY").strip() and provider_name not in configured:
        configured.insert(0, provider_name)

    from .local_agent import get_local_agent_mode
    local_llm = find_active_local_llm()
    ready = bool(configured or local_llm or "localhost" in base_url or "127.0.0.1" in base_url)
    guidance = (
        "Siap generate naskah & storyboard AI."
        if ready
        else "Isi GEMINI_API_KEY (gratis Gemini 2.5 Pro + Flash di aistudio.google.com/apikey) atau GROQ_API_KEY (gratis di console.groq.com/keys) di file .env."
    )
    return {
        "ready": ready,
        "active_provider": provider_name,
        "base_url": base_url,
        "model": model,
        "has_primary_key": bool(api_key),
        "configured_providers": configured,
        "local_llm": f"{local_llm[1]} @ {local_llm[0]}" if local_llm else None,
        "local_agent_mode": get_local_agent_mode(),
        "local_agent_ready": True,
        "guidance": guidance,
    }


def _format_provider_error_message(errors: list[str]) -> str:
    """Bangun pesan error Bahasa Indonesia yang jelas dan actionable."""
    details = "\n".join(f"  - {err}" for err in errors) if errors else "  - Belum ada API key AI yang aktif di .env."
    return (
        "GAGAL MENGHASILKAN NASKAH AI (Mode ketat menolak membuat video sampah).\n"
        "Ringkasan pemeriksaan provider:\n"
        f"{details}\n\n"
        "Cara memperbaiki dalam 1 menit (100% GRATIS):\n"
        "  Opsi A (Disarankan — Google Gemini Free Tier: 1 key mendukung Gemini 2.5 Pro + cadangan Flash):\n"
        "    1. Buat API key gratis di https://aistudio.google.com/apikey\n"
        "    2. Isi di file .env:\n"
        "       AI_PROVIDER=gemini-pro\n"
        "       GEMINI_API_KEY=AIza...\n\n"
        "  Opsi B (Groq super cepat & gratis):\n"
        "    1. Buat API key gratis di https://console.groq.com/keys\n"
        "    2. Isi di file .env:\n"
        "       AI_PROVIDER=groq\n"
        "       GROQ_API_KEY=gsk_...\n\n"
        "Atau tambahkan flag `--demo` pada topik kurasi (mis. Doorway Effect / Kucing / Aspal / Kloset / Burung Hantu) untuk pratinjau offline."
    )


def chat_completion(
    messages: list[dict],
    *,
    json_mode: bool = False,
    temperature: float = 0.4,
    timeout_base: int = 60,
) -> tuple[str, str]:
    """Panggilan chat completion umum melewati cascade AI gratis (Gemini 2.5 Pro -> Flash -> Lite -> dll).

    Mengembalikan (raw_text, label_model). Melempar AIProviderError jika semua provider gagal.
    """
    candidates = _collect_cloud_candidates()
    errors: list[str] = []

    for pname, base_url, model, api_key in candidates:
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        payload: dict = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
        }
        if json_mode and "ollama" not in base_url and "deepseek-r1" not in model.lower():
            payload["response_format"] = {"type": "json_object"}

        try:
            req_timeout = max(timeout_base, 90) if any(k in model.lower() for k in ("pro", "r1", "reasoner", "gemini-3")) else timeout_base
            print(f"[AI] Chat ke {pname} ({model})...")
            resp = requests.post(
                f"{base_url.rstrip('/')}/chat/completions",
                headers=headers,
                json=payload,
                timeout=req_timeout,
            )
            if resp.status_code == 429:
                errors.append(f"{pname} ({model}): HTTP 429 batas kuota gratis tercapai, pindah ke model cadangan...")
                continue
            if resp.status_code == 503:
                errors.append(f"{pname} ({model}): HTTP 503 server sedang sibuk (high demand), pindah ke model cadangan...")
                continue
            if resp.status_code == 404:
                errors.append(f"{pname} ({model}): HTTP 404 model tidak tersedia, pindah ke model cadangan...")
                continue
            if resp.status_code == 402:
                errors.append(f"{pname} ({model}): HTTP 402 kredit/kuota provider habis.")
                continue
            if resp.status_code == 401:
                errors.append(f"{pname} ({model}): HTTP 401 API key tidak valid.")
                continue
            if resp.status_code != 200:
                errors.append(f"{pname} ({model}): HTTP {resp.status_code} ({resp.text[:120].strip()})")
                continue

            raw_content = resp.json()["choices"][0]["message"]["content"]
            return raw_content, f"{model} via {pname}"
        except Exception as exc:
            errors.append(f"{pname} ({model}): {exc}")

    if not candidates:
        errors.append("Tidak ada API key cloud yang terisi untuk gemini/groq/openrouter/deepseek/huggingface.")

    local_target = find_active_local_llm()
    if local_target:
        local_url, local_model = local_target
        try:
            resp = requests.post(
                f"{local_url}/chat/completions",
                headers={"Content-Type": "application/json"},
                json={"model": local_model, "messages": messages, "temperature": temperature},
                timeout=max(timeout_base, 90),
            )
            if resp.status_code == 200:
                raw_content = resp.json()["choices"][0]["message"]["content"]
                return raw_content, f"{local_model} via lokal"
            errors.append(f"lokal ({local_model}): HTTP {resp.status_code}")
        except Exception as exc:
            errors.append(f"lokal ({local_model}): {exc}")
    else:
        errors.append("Model lokal (Ollama / LM Studio / Magpie) tidak sedang berjalan.")

    raise AIProviderError(_format_provider_error_message(errors))


def generate_script(topic: str, title: str, style_name: str = "Motion Graphics 2D Viral",
                    custom_instructions: str = "", strict: bool = True,
                    duration_mode: str = "auto", language: str = "id") -> dict:
    """Hasilkan naskah Shorts lengkap dan koreografi beat visual per scene.
    Jika `strict=True` (default), kegagalan seluruh API melempar `AIProviderError`
    alih-alih diam-diam menghasilkan naskah generik kosong.
    """
    candidates = _collect_cloud_candidates()
    errors: list[str] = []

    dm = str(duration_mode or "auto").strip().lower()
    dur_guides = {
        "short": "TARGET DURASI WAJIB: PENDEK 30-45 detik (90-130 kata, 8-10 beat padat & cepat).",
        "medium": "TARGET DURASI WAJIB: SEDANG 45-60 detik (135-175 kata, 10-12 beat jelas & mengalir).",
        "long": "TARGET DURASI WAJIB: PANJANG / MENDALAM 70-100 detik (lebih dari 1 menit! 200-285 kata, 14-18 beat lengkap dengan contoh, perbandingan, dan kesimpulan).",
        "auto": (
            "TARGET DURASI DINAMIS (SESUAIKAN DENGAN KEDALAMAN TOPIK): "
            "Jika topik berupa 1 fakta singkat/unik, buat 35-50 detik (95-140 kata, 8-10 beat). "
            "Jika topik kompleks (analisis properti, bisnis, sejarah, perbandingan ilmiah, atau cerita multi-tahap), "
            "buat 65-95 detik / lebih dari 1 menit (185-265 kata, 14-18 beat) agar tuntas tanpa dipotong!"
        ),
    }
    lang = str(language or "id").strip().lower()
    lang_guides = {
        "en": "BAHASA WAJIB 100% ENGLISH (Natural American/global YouTube Shorts narration): Write the ENTIRE script, hook, facts, twist, closing, title, and ALL beat headlines/narration_segments natively in fluent English! Zero Indonesian words.",
        "zh": "语言必须100%简体中文 (自然流畅的短视频解说口吻): 请将全部脚本 (script)、开头钩子 (hook)、事实 (facts)、反转 (twist)、结尾 (closing) 以及所有分镜标题 (headline/narration_segment) 完全用简体中文写作！禁止出现印尼语。",
        "ja": "言語は100%日本語（自然で聞きやすいショート動画のナレーション）: script、hook、facts、twist、closing、すべてのbeatのheadline・narration_segmentを自然な日本語のみで書いてください！インドネシア語は絶対に含めないでください。",
    }
    user_message = USER_PROMPT.format(topic=topic, title=title, style_name=style_name)
    user_message += f"\n\n{dur_guides.get(dm, dur_guides['auto'])}"
    if lang in lang_guides:
        user_message += f"\n\n{lang_guides[lang]}"
    if custom_instructions.strip():
        user_message += f"\n\nINSTRUKSI KHUSUS PENGGUNA (Wajib dipatuhi):\n{custom_instructions.strip()}"

    for pname, base_url, model, api_key in candidates:
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_message},
            ],
            "temperature": 0.7,
        }
        if "ollama" not in base_url and "deepseek-r1" not in model.lower():
            payload["response_format"] = {"type": "json_object"}

        try:
            req_timeout = 90 if any(k in model.lower() for k in ("pro", "r1", "reasoner", "gemini-3")) else 60
            print(f"[AI] Mengirim permintaan ke {pname} ({model})...")
            resp = requests.post(
                f"{base_url.rstrip('/')}/chat/completions",
                headers=headers,
                json=payload,
                timeout=req_timeout,
            )
            if resp.status_code == 429:
                errors.append(f"{pname} ({model}): HTTP 429 batas kuota gratis tercapai, pindah ke model cadangan...")
                continue
            if resp.status_code == 503:
                errors.append(f"{pname} ({model}): HTTP 503 server sedang sibuk (high demand), pindah ke model cadangan...")
                continue
            if resp.status_code == 404:
                errors.append(f"{pname} ({model}): HTTP 404 model tidak tersedia, pindah ke model cadangan...")
                continue
            if resp.status_code == 402:
                errors.append(f"{pname} ({model}): HTTP 402 kredit/kuota provider habis.")
                continue
            if resp.status_code == 401:
                errors.append(f"{pname} ({model}): HTTP 401 API key tidak valid.")
                continue
            if resp.status_code != 200:
                errors.append(f"{pname} ({model}): HTTP {resp.status_code} ({resp.text[:120].strip()})")
                continue

            raw_content = resp.json()["choices"][0]["message"]["content"]
            parsed = _parse_and_validate_ai_payload(raw_content)
            parsed["_ai"] = f"{model} via {pname}"
            return parsed
        except Exception as exc:
            errors.append(f"{pname} ({model}): {exc}")

    if not candidates:
        errors.append("Tidak ada API key cloud yang terisi untuk groq/gemini/openrouter/deepseek/huggingface.")

    # Coba model lokal jika aktif
    local_result = query_local_model(topic, title, style_name=style_name, custom_instructions=custom_instructions)
    if local_result:
        return local_result
    errors.append("Model lokal (Ollama / LM Studio / Magpie) tidak sedang berjalan.")

    if strict:
        raise AIProviderError(_format_provider_error_message(errors))

    print("[Demo Offline] Memakai naskah kurasi demo untuk pratinjau pipeline 1080p.")
    result = fallback_script(topic, title)
    result["_ai"] = "curated_demo_offline"
    return result


def _extract_code_block(raw_text: str) -> str:
    """Bersihkan blok <think>, markdown fence (termasuk yang terpotong), dan prosa pembuka."""
    text = re.sub(r"<think>[\s\S]*?</think>", "", raw_text or "", flags=re.IGNORECASE)
    text = re.sub(r"<think>[\s\S]*$", "", text, flags=re.IGNORECASE).strip()

    # Jika ada blok markdown tertutup, ambil blok terbesar
    closed = re.findall(r"```(?:javascript|js|mjs|ts)?\s*\r?\n?([\s\S]*?)```", text, flags=re.IGNORECASE)
    if closed:
        text = max(closed, key=len).strip()
    else:
        # Tangani opening fence yang tidak tertutup akibat MAX_TOKENS
        if re.search(r"```(?:javascript|js|mjs|ts)?", text, flags=re.IGNORECASE):
            text = re.sub(r"^[\s\S]*?```(?:javascript|js|mjs|ts)?\s*\r?\n?", "", text, count=1, flags=re.IGNORECASE)
        text = re.sub(r"```\s*$", "", text).strip()

    # Buang prosa pembuka sebelum statement JS pertama
    js_start_re = re.compile(
        r"^\s*(?:var\b|let\b|const\b|function\b|window\.|H2\.|H\.|//|/\*|\(function\b|['\"]use strict['\"])"
    )
    lines = text.splitlines()
    for i, ln in enumerate(lines):
        if js_start_re.match(ln):
            text = "\n".join(lines[i:]).strip()
            break
    return text.strip()


_NATIVE_MODEL_COOLDOWN: dict[str, float] = {}


def ai_code_completion(
    system_prompt: str,
    user_prompt: str,
    *,
    temperature: float = 0.35,
    max_output_tokens: int = 16384,
) -> tuple[str, str]:
    """Hasilkan kode JavaScript animasi HTML via Anthropic Claude (jika API key ada) atau
    Gemini Native API (prioritas Pro -> Flash -> Lite) dengan failover provider non-Gemini
    serta deteksi output terpotong (MAX_TOKENS / length). Mengembalikan (js_code, model_label).
    """
    import time as _time
    errors: list[str] = []

    anthropic_key = env("ANTHROPIC_API_KEY").strip()
    if anthropic_key:
        anth_model = (env("ANTHROPIC_MODEL") or "claude-sonnet-4-20250514").strip()
        try:
            print(f"[AI Code] Meminta kode animasi ke anthropic/{anth_model}...")
            resp = requests.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "Content-Type": "application/json",
                    "x-api-key": anthropic_key,
                    "anthropic-version": "2023-06-01",
                },
                json={
                    "model": anth_model,
                    "max_tokens": min(max_output_tokens, 16384),
                    "temperature": temperature,
                    "system": system_prompt,
                    "messages": [{"role": "user", "content": user_prompt}],
                },
                timeout=75,
            )
            if resp.status_code == 200:
                data = resp.json()
                stop_reason = str(data.get("stop_reason") or "").lower()
                if stop_reason == "max_tokens":
                    errors.append(f"anthropic/{anth_model}: output terpotong max_tokens")
                else:
                    blocks = data.get("content") or []
                    raw_text = "\n".join(str(b.get("text") or "") for b in blocks if isinstance(b, dict) and b.get("type") == "text").strip()
                    code = _extract_code_block(raw_text)
                    if len(code) >= 120:
                        return code, f"anthropic/{anth_model}"
                    errors.append(f"anthropic/{anth_model}: output kode terlalu pendek ({len(code)} char)")
            else:
                errors.append(f"anthropic/{anth_model}: HTTP {resp.status_code} ({resp.text[:120].strip()})")
        except Exception as exc:
            errors.append(f"anthropic/{anth_model}: {exc}")

    gemini_key = env("GEMINI_API_KEY").strip()
    if gemini_key:
        thinking_models = {"gemini-3.1-pro-preview", "gemini-3.5-flash", "gemini-3-flash-preview"}
        native_models = [
            ("gemini-pro-latest", 60),
            ("gemini-3.1-pro-preview", 60),
            ("gemini-3.5-flash", 55),
            ("gemini-3-flash-preview", 55),
            ("gemini-3.5-flash-lite", 45),
            ("gemini-3.1-flash-lite", 45),
            ("gemini-flash-lite-latest", 45),
        ]
        now_mono = _time.monotonic()
        active_models = [(m, t) for m, t in native_models if _NATIVE_MODEL_COOLDOWN.get(m, 0.0) <= now_mono]
        if not active_models:
            active_models = native_models
        for model, req_timeout in active_models:
            try:
                print(f"[AI Code] Meminta kode animasi ke gemini-native/{model}...")
                gen_cfg: dict = {
                    "temperature": temperature,
                    "maxOutputTokens": max_output_tokens,
                }
                if model in thinking_models:
                    gen_cfg["thinkingConfig"] = {"thinkingBudget": 1024}
                payload = {
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                    "generationConfig": gen_cfg,
                }
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={gemini_key}"
                resp = requests.post(
                    url,
                    headers={"Content-Type": "application/json"},
                    json=payload,
                    timeout=req_timeout,
                )
                if resp.status_code == 400 and "thinkingConfig" in gen_cfg and "thinking" in (resp.text or "").lower():
                    gen_cfg.pop("thinkingConfig", None)
                    resp = requests.post(
                        url,
                        headers={"Content-Type": "application/json"},
                        json=payload,
                        timeout=req_timeout,
                    )
                if resp.status_code in (429, 404, 500, 503):
                    if resp.status_code in (429, 404):
                        _NATIVE_MODEL_COOLDOWN[model] = _time.monotonic() + (300.0 if resp.status_code == 404 else 120.0)
                    errors.append(f"gemini-native/{model}: HTTP {resp.status_code}")
                    continue
                if resp.status_code != 200:
                    errors.append(f"gemini-native/{model}: HTTP {resp.status_code} ({resp.text[:140].strip()})")
                    continue
                data = resp.json()
                cands = data.get("candidates") or []
                finish_reason = str(cands[0].get("finishReason") or "").upper() if cands else ""
                if finish_reason == "MAX_TOKENS":
                    print(f"[AI Code] Peringatan: gemini-native/{model} terpotong MAX_TOKENS, pindah model...")
                    errors.append(f"gemini-native/{model}: output terpotong MAX_TOKENS")
                    continue
                parts = ((cands[0].get("content") or {}).get("parts") or []) if cands else []
                non_thought = [str(p.get("text") or "") for p in parts if p.get("text") and not p.get("thought")]
                raw_text = "\n".join(non_thought).strip()
                if not raw_text:
                    raw_text = "\n".join(str(p.get("text") or "") for p in parts if p.get("text")).strip()
                code = _extract_code_block(raw_text)
                if len(code) < 120:
                    errors.append(f"gemini-native/{model}: output kode terlalu pendek ({len(code)} char)")
                    continue
                return code, f"gemini-native/{model}"
            except Exception as exc:
                errors.append(f"gemini-native/{model}: {exc}")

    # Failover ke provider non-Gemini yang dikonfigurasi
    for pname, base_url, model, api_key in _collect_cloud_candidates():
        if "generativelanguage.googleapis.com" in base_url:
            continue
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        try:
            print(f"[AI Code] Failover ke {pname} ({model})...")
            resp = requests.post(
                f"{base_url.rstrip('/')}/chat/completions",
                headers=headers,
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": temperature,
                    "max_tokens": max_output_tokens,
                },
                timeout=70,
            )
            if resp.status_code != 200:
                errors.append(f"{pname} ({model}): HTTP {resp.status_code}")
                continue
            choice = (resp.json().get("choices") or [{}])[0]
            if str(choice.get("finish_reason") or "").lower() == "length":
                errors.append(f"{pname} ({model}): output terpotong length")
                continue
            raw_text = (choice.get("message") or {}).get("content") or ""
            code = _extract_code_block(raw_text)
            if len(code) < 120:
                errors.append(f"{pname} ({model}): output kode terlalu pendek ({len(code)} char)")
                continue
            return code, f"{pname}/{model}"
        except Exception as exc:
            errors.append(f"{pname} ({model}): {exc}")

    # Failover otomatis ke LLM lokal (Ollama / LM Studio / llama.cpp) bila aktif
    try:
        from .local_agent import detect_local_coder_llm
        local_target = detect_local_coder_llm()
        if local_target:
            local_url, local_model = local_target
            print(f"[AI Code] Failover ke LLM lokal ({local_model} @ {local_url})...")
            resp = requests.post(
                f"{local_url.rstrip('/')}/chat/completions",
                headers={"Content-Type": "application/json"},
                json={
                    "model": local_model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": min(temperature, 0.3),
                    "max_tokens": min(max_output_tokens, 8192),
                },
                timeout=120,
            )
            if resp.status_code == 200:
                choice = (resp.json().get("choices") or [{}])[0]
                if str(choice.get("finish_reason") or "").lower() != "length":
                    raw_text = (choice.get("message") or {}).get("content") or ""
                    code = _extract_code_block(raw_text)
                    if len(code) >= 120:
                        return code, f"local-llm/{local_model}"
                errors.append(f"local-llm/{local_model}: output terpotong/pendek")
            else:
                errors.append(f"local-llm/{local_model}: HTTP {resp.status_code}")
    except Exception as exc:
        errors.append(f"local-llm: {exc}")

    detail = "; ".join(errors[-6:]) if errors else "Tidak ada provider AI yang aktif."
    raise AIProviderError(f"Semua model AI gagal menulis kode animasi HTML: {detail}")
