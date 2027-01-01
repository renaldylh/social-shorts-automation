"""Generator Visual AI 3D Blender Cycles & Anime SFW (100% Gratis via ZeroGPU H200).

Urutan prioritas provider:
  1. Hugging Face ZeroGPU H200 Spaces (`HF_TOKEN` — Z-Image-Turbo & FLUX.1-schnell/dev, 0 watermark!).
  2. APIMart (`APIMART_API_KEY` — opsional).
  3. fal.ai (`FAL_KEY` — opsional).
  4. Gemini Image API (`GEMINI_API_KEY` — cepat skip bila limit 429).
  5. Pollinations FLUX (fallback darurat dengan auto-crop watermark tepi bawah).
  6. Fallback Built-in Canvas hanya jika `allow_fallback=True` eksplisit.
"""

import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
import io
import json
import math
import os
import random
import urllib.parse
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont, ImageOps

from .config import env
from .video import find_font

# Style Lock Prefixes (100% SFW, kualitas Blender Cycles / Unreal Engine 5, tanpa syntax `--no`!)
SFW_DIORAMA_LOCK_PREFIX = (
    "Photorealistic 3D Blender Cycles isometric miniature architectural diorama render, "
    "bright sunlit daylight sky, tilt-shift miniature depth of field, lush green tropical trees "
    "and warm glowing furnished interiors, ultra detailed PBR materials, soft raytraced shadows, "
    "vertical 9:16 composition, family-friendly SFW, "
)
SFW_STREET_3D_LOCK_PREFIX = (
    "Photorealistic 3D Blender Cycles Unreal Engine 5 cinematic render, dusk urban Indonesian street "
    "with wet reflective asphalt, glossy vehicles, glowing warm lights, dramatic rim lighting "
    "and subtle golden wireframe holographic detail, vertical 9:16 composition, family-friendly SFW, "
)
SFW_BLENDER_CUTAWAY_LOCK_PREFIX = (
    "Photorealistic 3D Blender Cycles studio cutaway cross-section render, ultra detailed PBR materials, "
    "soft global illumination, glowing warm internal mechanism details, shallow depth of field, "
    "vertical 9:16 composition, family-friendly SFW, "
)
SFW_CINEMA_REALISTIC_LOCK_PREFIX = (
    "Photorealistic cinematic 3D film still, Unreal Engine 5 and Blender Cycles ultra-detailed PBR rendering, "
    "dramatic natural lighting, shallow depth of field, rich realistic textures, "
    "vertical 9:16 composition, family-friendly SFW, "
)
SFW_ANIME_LOCK_PREFIX = (
    "Clean modern 2D Japanese anime cel-shaded art, Studio Ghibli and Makoto Shinkai inspired warm lighting, "
    "consistent friendly Indonesian young narrator wearing a bright blue jacket over a white shirt, "
    "vertical 9:16 composition, crisp linework, family-friendly SFW, "
)
SFW_CLEAN_SUFFIX = ", crisp sharp focus, no text, no letters, no watermark, no logo"


def _build_locked_prompt(prompt: str, style: int = 1) -> str:
    clean = (prompt or "").strip().rstrip(".")
    s = int(style)
    if s == 1:
        return f"{SFW_DIORAMA_LOCK_PREFIX}{clean}{SFW_CLEAN_SUFFIX}"
    if s == 10:
        return f"{SFW_STREET_3D_LOCK_PREFIX}{clean}{SFW_CLEAN_SUFFIX}"
    if s == 9:
        return f"{SFW_BLENDER_CUTAWAY_LOCK_PREFIX}{clean}{SFW_CLEAN_SUFFIX}"
    if s == 2:
        return f"{SFW_ANIME_LOCK_PREFIX}{clean}{SFW_CLEAN_SUFFIX}"
    if s == 33:
        return f"{SFW_CINEMA_REALISTIC_LOCK_PREFIX}{clean}{SFW_CLEAN_SUFFIX}"
    return f"Photorealistic 3D Blender Cycles studio render, soft daylight, vertical 9:16, family-friendly SFW, {clean}{SFW_CLEAN_SUFFIX}"


def _save_validated_image(raw_bytes: bytes, out_path: Path, crop_bottom_ratio: float = 0.0) -> bool:
    """Validasi bytes gambar >= 400x600 dan simpan RGB bersih ke out_path."""
    if not raw_bytes or len(raw_bytes) < 5000:
        return False
    try:
        img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
        w, h = img.size
        if w < 400 or h < 600:
            return False
        # Tolak gambar noise statis / corrupt (mis. dari ZeroGPU Space yang salah parameter)
        thumb = img.resize((48, 48), Image.Resampling.BILINEAR)
        px = thumb.load()
        diffs = 0
        samples = 0
        for ty in range(47):
            for tx in range(47):
                r0, g0, b0 = px[tx, ty]
                r1, g1, b1 = px[tx + 1, ty]
                r2, g2, b2 = px[tx, ty + 1]
                diffs += abs(r0 - r1) + abs(g0 - g1) + abs(b0 - b1) + abs(r0 - r2) + abs(g0 - g2) + abs(b0 - b2)
                samples += 6
        if samples and (diffs / samples) > 52.0:
            print("[Image Validator] Gambar ditolak (terdeteksi noise statis / corrupt)")
            return False
        if crop_bottom_ratio > 0.0:
            cut_h = int(h * (1.0 - crop_bottom_ratio))
            if cut_h >= 600:
                img = img.crop((0, 0, w, cut_h))
        out_path.parent.mkdir(parents=True, exist_ok=True)
        fmt = "PNG" if out_path.suffix.lower() == ".png" else "JPEG"
        save_kw = {"quality": 95} if fmt == "JPEG" else {}
        img.save(out_path, format=fmt, **save_kw)
        return True
    except Exception:
        return False


def _generate_gemini_image(prompt: str, out_path: Path, gemini_key: str) -> bool:
    """Generate gambar SFW via Google Gemini Image API (`GEMINI_API_KEY`) dengan fallback multi-model."""
    raw_models = [env("GEMINI_IMAGE_MODEL").strip(), "gemini-3.1-flash-image", "gemini-3.1-flash-lite-image"]
    models: list[str] = []
    for m in raw_models:
        if m and m not in models:
            models.append(m)

    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        try:
            resp = requests.post(
                url,
                headers={"Content-Type": "application/json", "x-goog-api-key": gemini_key},
                json={
                    "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                    "generationConfig": {"responseModalities": ["IMAGE"]},
                },
                timeout=60,
            )
            if resp.status_code == 429:
                print(f"[Gemini Image] Model {model} kena limit gratis (429), coba cadangan...")
                continue
            if resp.status_code != 200:
                continue
            data = resp.json()
            for cand in data.get("candidates") or []:
                for part in (cand.get("content") or {}).get("parts") or []:
                    inline = part.get("inlineData") or part.get("inline_data")
                    if inline and inline.get("data"):
                        raw = base64.b64decode(inline["data"])
                        if len(raw) > 5000:
                            out_path.write_bytes(raw)
                            return True
        except Exception:
            continue
    return False


def _generate_apimart_image(prompt: str, out_path: Path, apimart_key: str) -> bool:
    """Generate gambar via APIMart (`APIMART_API_KEY` — gpt-image-2 / nano-banana-2)."""
    model = env("APIMART_IMAGE_MODEL") or "gpt-image-2"
    url = (env("APIMART_BASE_URL") or "https://api.apimart.ai/v1").rstrip("/") + "/images/generations"
    try:
        resp = requests.post(
            url,
            headers={"Authorization": f"Bearer {apimart_key}", "Content-Type": "application/json"},
            json={"model": model, "prompt": prompt, "size": "1024x1792", "n": 1},
            timeout=60,
        )
        if resp.status_code != 200:
            return False
        items = resp.json().get("data") or []
        if not items:
            return False
        item = items[0]
        if item.get("b64_json"):
            raw = base64.b64decode(item["b64_json"])
            if len(raw) > 5000:
                out_path.write_bytes(raw)
                return True
        if item.get("url"):
            img_r = requests.get(item["url"], timeout=30)
            if img_r.status_code == 200 and len(img_r.content) > 5000:
                out_path.write_bytes(img_r.content)
                return True
    except Exception:
        pass
    return False


def _generate_fal_image(prompt: str, out_path: Path, fal_key: str) -> bool:
    """Generate gambar cepat via fal.ai FLUX.1-schnell (`FAL_KEY`)."""
    try:
        resp = requests.post(
            "https://fal.run/fal-ai/flux/schnell",
            headers={"Authorization": f"Key {fal_key}", "Content-Type": "application/json"},
            json={"prompt": prompt, "image_size": "portrait_16_9", "num_inference_steps": 4},
            timeout=60,
        )
        if resp.status_code != 200:
            return False
        images = resp.json().get("images") or []
        if images and images[0].get("url"):
            img_r = requests.get(images[0]["url"], timeout=30)
            if img_r.status_code == 200 and len(img_r.content) > 5000:
                out_path.write_bytes(img_r.content)
                return True
    except Exception:
        pass
    return False


def _extract_gradio_image_url(sse_text: str) -> str | None:
    """Ambil URL gambar dari respons SSE `/gradio_api/call/.../{event_id}`."""
    for line in (sse_text or "").splitlines():
        if not line.startswith("data:"):
            continue
        raw = line[5:].strip()
        if not raw or raw == "null":
            continue
        try:
            arr = json.loads(raw)
        except Exception:
            continue
        if not isinstance(arr, list) or not arr:
            continue
        first = arr[0]
        if isinstance(first, list) and first and isinstance(first[0], dict):
            nested = first[0].get("image") or first[0]
            if isinstance(nested, dict) and nested.get("url"):
                return str(nested["url"])
        if isinstance(first, dict) and first.get("url"):
            return str(first["url"])
    return None


def _generate_hf_zerogpu_image(
    prompt: str,
    out_path: Path,
    hf_token: str = "",
    space_offset: int = 0,
) -> bool:
    """Generate gambar 3D Blender Cycles / FLUX / Z-Image gratis via 5 HF ZeroGPU H200 Spaces."""
    seed = random.randint(1, 999999)
    spaces = [
        ("zimage_tongyi", "https://tongyi-mai-z-image-turbo.hf.space", "/gradio_api/call/generate",
         {"data": [prompt, "720x1280 ( 9:16 )", seed, 8, 3.0, True, []]}),
        ("flux_bfl", "https://black-forest-labs-flux-1-schnell.hf.space", "/gradio_api/call/infer",
         {"data": [prompt, seed, True, 768, 1344, 4]}),
        ("zimage_mr", "https://mrfakename-z-image-turbo.hf.space", "/gradio_api/call/generate_image",
         {"data": [prompt, 1280, 720, 9, seed, True]}),
        ("flux_eval", "https://evalstate-flux1-schnell.hf.space", "/gradio_api/call/infer",
         {"data": [prompt, seed, True, 768, 1344, 4]}),
    ]
    n = len(spaces)
    ordered = [spaces[(space_offset + i) % n] for i in range(n)]
    headers = {"Content-Type": "application/json"}
    if hf_token:
        headers["Authorization"] = f"Bearer {hf_token}"
    get_headers = {"Authorization": f"Bearer {hf_token}"} if hf_token else {}

    for label, base_url, endpoint, payload in ordered:
        try:
            r_call = requests.post(f"{base_url}{endpoint}", headers=headers, json=payload, timeout=25)
            if r_call.status_code != 200:
                print(f"[ZeroGPU] {label} HTTP {r_call.status_code}, coba Space cadangan...")
                continue
            event_id = r_call.json().get("event_id")
            if not event_id:
                continue
            r_sse = requests.get(f"{base_url}{endpoint}/{event_id}", headers=get_headers, timeout=75)
            if r_sse.status_code != 200:
                continue
            img_url = _extract_gradio_image_url(r_sse.text)
            if not img_url:
                continue
            r_img = requests.get(img_url, headers=get_headers, timeout=35)
            if r_img.status_code == 200 and _save_validated_image(r_img.content, out_path):
                print(f"[ZeroGPU OK] {label} -> {out_path.name}")
                return True
        except Exception as exc:
            print(f"[ZeroGPU] {label} gagal ({exc}), coba Space cadangan...")
            continue
    return False


def _generate_pollinations_image(prompt: str, out_path: Path, style: int = 1) -> bool:
    """Fallback darurat Pollinations FLUX (auto-crop 7% bawah agar tanpa watermark)."""
    encoded = urllib.parse.quote(prompt[:900])
    api_key = env("POLLINATIONS_API_KEY")
    key_param = f"&key={api_key}" if api_key else ""
    url = (
        f"https://image.pollinations.ai/prompt/{encoded}"
        f"?width=768&height=1344&model=flux&nologo=true&safe=true{key_param}"
    )

    try:
        resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=35)
        if resp.status_code == 200 and _save_validated_image(resp.content, out_path, crop_bottom_ratio=0.07):
            return True
    except Exception:
        pass
    return False


_STOCK_FILLER_WORDS = {
    "pure", "visual", "photography", "photo", "image", "without", "any", "typography",
    "text", "words", "watermark", "showing", "show", "scene", "close", "closeup",
    "dramatic", "natural", "lighting", "ultra", "detailed", "realistic", "materials",
    "shallow", "depth", "field", "clean", "vertical", "cinematic", "framing",
    "wholesome", "family", "friendly", "documentary", "shot", "with", "from", "into",
    "over", "under", "very", "high", "quality", "resolution", "render", "blender",
    "cycles", "background", "modern", "style", "bright", "warm", "soft", "rich",
    "kunci", "rahasia", "fakta", "unik", "kenapa", "mengapa", "bisa", "padahal",
    "dan", "yang", "dari", "pada", "untuk", "buat", "dengan", "dalam", "saat",
    "ini", "itu", "bukan", "cuma", "lebih", "besar", "kecil", "adalah", "akan",
    "ikut", "sambil", "atau", "kalau", "pas", "nih", "yah", "gak", "nggak",
}

_STOCK_SKIP_TITLE_TOKENS = (
    "logo", "icon", "diagram", "chart", "graph", "map", "signature", "coat of arms",
    "stamp", "flag of", "blank", "vector", "drawing", "sketch", "cartoon", "comic",
    "screenshot", "plaque", "poster", "cover", "banner", "emblem", "seal", "herbarium",
    "manuscript", "page ", "pdf", "svg", "formula", "equation", "schema", "plan of",
    "schematic", "illustration", "clipart", "plot", "elevation", "topograph",
    "figure ", "fig.", "table ", "airfoil", "lift", "drag", "thrust", "stop sign",
    "textbook", "worksheet", "infographic", "blueprint", "cross section", "cross-section",
    "animated", "puppet", "plush", "toy ",
    "patch", "badge", "insignia", "archive", "scan", "album", "postcard", "decal", "sticker", "pin ",
)

_STOCK_ASPECT_TARGETS = {
    "9:16": (720, 1280),
    "16:9": (1280, 720),
    "1:1": (960, 960),
    "4:5": (768, 960),
}


def _clean_stock_queries(raw_query: str) -> list[str]:
    """Bangun 2-3 query pencarian foto bahasa Inggris pendek dari deskripsi shot."""
    cleaned = "".join(ch if ch.isalnum() or ch.isspace() else " " for ch in str(raw_query or "").lower())
    words: list[str] = []
    for w in cleaned.split():
        if len(w) < 3 or w in _STOCK_FILLER_WORDS or w.isdigit():
            continue
        if w not in words:
            words.append(w)
    if not words:
        return []
    queries: list[str] = []
    if len(words) >= 4:
        queries.append(" ".join(words[:4]))
    if len(words) >= 3:
        q3 = " ".join(words[:3])
        if q3 not in queries:
            queries.append(q3)
    q2 = " ".join(words[:2])
    if q2 not in queries:
        queries.append(q2)
    if words[0] not in queries and len(words) > 1:
        queries.append(words[0])
    return queries[:3]


def _save_stock_photo_bytes(raw_bytes: bytes, out_path: Path, aspect_ratio: str = "9:16") -> bool:
    try:
        img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
        w, h = img.size
        if w < 400 or h < 300:
            return False
        tw, th = _STOCK_ASPECT_TARGETS.get(aspect_ratio, (720, 1280))
        fitted = ImageOps.fit(img, (tw, th), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
        # Tolak diagram/grafik/foto produk latar putih polos, langit kosong datar, & scan bermargin polos
        chk = fitted.resize((24, 24), Image.Resampling.BILINEAR)
        px = chk.load()
        white_cnt = 0
        lumas: list[float] = []
        rim_pixels: list[tuple[int, int, int]] = []
        for cy in range(24):
            for cx in range(24):
                r, g, b = px[cx, cy]
                if r > 240 and g > 240 and b > 240:
                    white_cnt += 1
                lumas.append(0.299 * r + 0.587 * g + 0.114 * b)
                if cy in (0, 23) or cx in (0, 23):
                    rim_pixels.append((r, g, b))
        if (white_cnt / 576.0) > 0.36:
            return False
        mean_l = sum(lumas) / len(lumas)
        luma_std = math.sqrt(sum((v - mean_l) ** 2 for v in lumas) / len(lumas))
        if luma_std < 18.0:
            return False
        if rim_pixels:
            mr = sorted(p[0] for p in rim_pixels)[len(rim_pixels) // 2]
            mg = sorted(p[1] for p in rim_pixels)[len(rim_pixels) // 2]
            mb = sorted(p[2] for p in rim_pixels)[len(rim_pixels) // 2]
            same_rim = sum(1 for (r, g, b) in rim_pixels if (abs(r - mr) + abs(g - mg) + abs(b - mb)) <= 36)
            if (same_rim / len(rim_pixels)) >= 0.78:
                return False
        out_path.parent.mkdir(parents=True, exist_ok=True)
        fitted.save(out_path, format="JPEG", quality=92)
        return True
    except Exception:
        return False


def _title_matches_keywords(text: str, keywords: list[str]) -> bool:
    low = str(text or "").lower()
    if not low or not keywords:
        return False
    for kw in keywords:
        if len(kw) < 4:
            continue
        stem = kw[:5] if len(kw) >= 5 else kw
        if kw in low or stem in low:
            return True
    return False


def fetch_real_stock_photo(
    query: str,
    out_path: Path,
    aspect_ratio: str = "9:16",
    used_urls: set[str] | None = None,
    used_lock=None,
    fallback_query: str = "",
) -> bool:
    """Ambil foto realistis GRATIS, relevan & tanpa diagram dari Wikimedia Commons lalu Openverse."""
    out_path = Path(out_path)
    headers = {"User-Agent": "SocialShortsBot/1.0 (https://github.com/renaldylh/social-shorts-automation)"}
    query_batches: list[list[str]] = []
    q_primary = _clean_stock_queries(query)
    if q_primary:
        query_batches.append(q_primary)
    if fallback_query:
        q_fb = [x for x in _clean_stock_queries(fallback_query) if x not in q_primary]
        if q_fb:
            query_batches.append(q_fb)
    if not query_batches:
        return False

    def _claim_url(u: str) -> bool:
        if not u:
            return False
        if used_urls is None:
            return True
        if used_lock is not None:
            with used_lock:
                if u in used_urls:
                    return False
                used_urls.add(u)
                return True
        if u in used_urls:
            return False
        used_urls.add(u)
        return True

    def _release_url(u: str) -> None:
        if used_urls is None or not u:
            return
        if used_lock is not None:
            with used_lock:
                used_urls.discard(u)
        else:
            used_urls.discard(u)

    def _is_used(u: str) -> bool:
        if used_urls is None:
            return False
        if used_lock is not None:
            with used_lock:
                return u in used_urls
        return u in used_urls

    for queries in query_batches:
        # Source A: Wikimedia Commons API (JPEG dulu, wajib judul relevan!)
        for q in queries:
            keywords = [w for w in q.split() if len(w) >= 4]
            try:
                r = requests.get(
                    "https://commons.wikimedia.org/w/api.php",
                    params={
                        "action": "query",
                        "generator": "search",
                        "gsrsearch": f"filetype:bitmap {q}",
                        "gsrnamespace": 6,
                        "gsrlimit": 16,
                        "prop": "imageinfo",
                        "iiprop": "url|mime|size",
                        "iiurlwidth": 1000,
                        "format": "json",
                    },
                    headers=headers,
                    timeout=15,
                )
                if r.status_code != 200:
                    continue
                pages = list((r.json().get("query") or {}).get("pages", {}).values())
                # Urutkan JPEG lebih dulu karena foto kamera asli umumnya JPEG
                pages.sort(
                    key=lambda pg: (
                        0 if str(((pg.get("imageinfo") or [{}])[0]).get("mime") or "").lower() == "image/jpeg" else 1
                    )
                )
                for page in pages:
                    title_low = str(page.get("title") or "").lower()
                    if any(tok in title_low for tok in _STOCK_SKIP_TITLE_TOKENS):
                        continue
                    if not _title_matches_keywords(title_low, keywords):
                        continue
                    ii = (page.get("imageinfo") or [{}])[0]
                    mime = str(ii.get("mime") or "").lower()
                    if mime not in ("image/jpeg", "image/png", "image/webp"):
                        continue
                    w = int(ii.get("width") or 0)
                    h = int(ii.get("height") or 0)
                    if w < 500 or h < 400:
                        continue
                    dl_url = str(ii.get("thumburl") or ii.get("url") or "")
                    if not dl_url or _is_used(dl_url):
                        continue
                    if not _claim_url(dl_url):
                        continue
                    try:
                        img_r = requests.get(dl_url, headers=headers, timeout=18)
                        if img_r.status_code == 200 and _save_stock_photo_bytes(img_r.content, out_path, aspect_ratio):
                            return True
                    except Exception:
                        pass
                    _release_url(dl_url)
            except Exception:
                continue

        # Source B: Openverse API (CC photography, wajib judul/tags relevan & utamakan JPEG)
        for q in queries:
            keywords = [w for w in q.split() if len(w) >= 4]
            try:
                r = requests.get(
                    "https://api.openverse.org/v1/images/",
                    params={"q": q, "page_size": 15},
                    headers=headers,
                    timeout=15,
                )
                if r.status_code != 200:
                    continue
                results = list(r.json().get("results") or [])
                results.sort(
                    key=lambda it: (
                        0 if str(it.get("url") or "").lower().split("?")[0].endswith((".jpg", ".jpeg")) else 1
                    )
                )
                for item in results:
                    title_low = str(item.get("title") or "").lower()
                    tags_text = " ".join(str(t.get("name") or "") for t in (item.get("tags") or []) if isinstance(t, dict)).lower()
                    combined = f"{title_low} {tags_text}"
                    if any(tok in combined for tok in _STOCK_SKIP_TITLE_TOKENS):
                        continue
                    if not _title_matches_keywords(combined, keywords):
                        continue
                    w = int(item.get("width") or 0)
                    h = int(item.get("height") or 0)
                    if (w and w < 500) or (h and h < 400):
                        continue
                    dl_url = str(item.get("url") or "")
                    if not dl_url or not dl_url.startswith("http") or _is_used(dl_url):
                        continue
                    if not _claim_url(dl_url):
                        continue
                    try:
                        img_r = requests.get(dl_url, headers=headers, timeout=18)
                        ct = str(img_r.headers.get("content-type") or "").lower()
                        if img_r.status_code == 200 and ("image" in ct or len(img_r.content) > 12000):
                            if _save_stock_photo_bytes(img_r.content, out_path, aspect_ratio):
                                return True
                    except Exception:
                        pass
                    _release_url(dl_url)
            except Exception:
                continue

    return False


def _create_fallback_canvas_slide(scene_info: dict, out_path: Path, scene_num: int) -> None:
    """Buat slide infografis edukasi vertikal 9:16 (720x1280) menggunakan Pillow.
    Ini menjamin sistem 100% mandiri dan tidak akan pernah gagal walau offline."""
    width, height = 720, 1280
    img = Image.new("RGB", (width, height), color=(15, 23, 42))  # Slate dark base
    draw = ImageDraw.Draw(img)

    # 1. Background Gradient Sinematik
    palettes = [
        ((30, 27, 75), (15, 23, 42)),   # Deep Indigo to Slate (Scene 1)
        ((12, 74, 96), (15, 23, 42)),   # Deep Cyan to Slate (Scene 2)
        ((88, 28, 135), (15, 23, 42)),  # Deep Purple to Slate (Scene 3)
        ((20, 83, 45), (15, 23, 42)),   # Deep Forest to Slate (Scene 4)
    ]
    top_color, bot_color = palettes[(scene_num - 1) % len(palettes)]

    for y in range(height):
        ratio = y / height
        r = int(top_color[0] * (1 - ratio) + bot_color[0] * ratio)
        g = int(top_color[1] * (1 - ratio) + bot_color[1] * ratio)
        b = int(top_color[2] * (1 - ratio) + bot_color[2] * ratio)
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    # 2. Ornamen Visual Kartun / Sains
    # Lingkaran aksen bercahaya di belakang
    draw.ellipse([width // 2 - 220, 320, width // 2 + 220, 760], outline=(255, 255, 255, 40), width=3)
    draw.ellipse([width // 2 - 180, 360, width // 2 + 180, 720], outline=(250, 204, 21, 60), width=2)

    # 3. Tipografi & Badge
    try:
        font_path = find_font()
        font_badge = ImageFont.truetype(font_path, 22)
        font_title = ImageFont.truetype(font_path, 34)
        font_body = ImageFont.truetype(font_path, 26)
    except Exception:
        font_badge = font_title = font_body = ImageFont.load_default()

    # Badge Kategori Scene
    badge_titles = {
        1: "FAKTA PENASARAN",
        2: "MEKANISME RAHASIA",
        3: "FAKTA PEMBALIK (TWIST)",
        4: "KESIMPULAN ILMIAH",
    }
    badge_text = f"• {badge_titles.get(scene_num, 'EDUKASI')} •"
    draw.rounded_rectangle([width // 2 - 160, 240, width // 2 + 160, 290], radius=15, fill=(234, 179, 8))
    draw.text((width // 2, 265), badge_text, fill=(0, 0, 0), font=font_badge, anchor="mm")

    # Kartu Konten Utama di Tengah (Warna dark slate dengan border emas, teks terbaca jelas)
    card_box = [60, 400, width - 60, 800]
    draw.rounded_rectangle(card_box, radius=20, fill=(30, 41, 59), outline=(250, 204, 21), width=3)

    # Teks Layar Utama
    screen_text = scene_info.get("on_screen_text", f"Scene {scene_num}")
    
    # Bungkus teks agar rapi
    words = screen_text.split()
    lines = []
    curr = ""
    for w in words:
        if len(curr) + len(w) + 1 <= 24:
            curr = (curr + " " + w).strip()
        else:
            if curr:
                lines.append(curr)
            curr = w
    if curr:
        lines.append(curr)

    start_y = 500 - (len(lines) * 25)
    for idx, line in enumerate(lines):
        draw.text((width // 2, start_y + idx * 50), line, fill=(255, 255, 255), font=font_title, anchor="mm")

    # Garis aksen bawah kartu
    draw.line([width // 2 - 80, 720, width // 2 + 80, 720], fill=(250, 204, 21), width=4)

    # Label Scene Bawah
    draw.text((width // 2, 850), f"Shorts Edukasi Sains — Scene {scene_num} / 4", fill=(148, 163, 184), font=font_body, anchor="mm")

    img.save(out_path, quality=95)


def generate_scene_image(scene_info: dict, out_path: Path, scene_num: int, style: int = 1,
                         allow_fallback: bool = False) -> Path:
    """Generate gambar visual 3D Blender Cycles / Anime SFW (ZeroGPU H200 prioritas #1)."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    raw_prompt = scene_info.get("visual_prompt", f"scene {scene_num}")
    prompt = _build_locked_prompt(raw_prompt, style=style)

    # 1. Hugging Face ZeroGPU H200 Spaces (100% GRATIS, kualitas Blender Cycles, 0 watermark!)
    hf_token = env("HF_TOKEN").strip()
    print(f"-> [ZeroGPU 3D] Men-generate Scene {scene_num}...")
    if _generate_hf_zerogpu_image(prompt, out_path, hf_token=hf_token, space_offset=max(0, scene_num - 1)):
        return out_path

    # 2. APIMart (opsional berbayar murah)
    apimart_key = env("APIMART_API_KEY")
    if apimart_key:
        print(f"-> [APIMart] Men-generate Scene {scene_num}...")
        if _generate_apimart_image(prompt, out_path, apimart_key):
            return out_path

    # 3. fal.ai FLUX.1-schnell (opsional)
    fal_key = env("FAL_KEY")
    if fal_key:
        print(f"-> [fal.ai FLUX] Men-generate Scene {scene_num}...")
        if _generate_fal_image(prompt, out_path, fal_key):
            return out_path

    # 4. Gemini Image API (cepat skip bila free tier 429)
    gemini_key = env("GEMINI_API_KEY")
    if gemini_key:
        style_tag = "Diorama 3D SFW" if int(style) == 1 else "Blender 3D SFW"
        print(f"-> [Gemini Image] Men-generate Scene {scene_num} ({style_tag})...")
        if _generate_gemini_image(prompt, out_path, gemini_key):
            return out_path

    # 5. Pollinations FLUX fallback darurat (auto-crop watermark bawah)
    print(f"-> [Pollinations FLUX] Mengunduh visual ilustrasi Scene {scene_num}...")
    if _generate_pollinations_image(prompt, out_path, style=style):
        return out_path

    if not allow_fallback:
        raise RuntimeError(
            f"Gagal men-generate visual 3D AI untuk Scene {scene_num} (seluruh Space ZeroGPU & fallback gagal). "
            "Coba ulangi beberapa detik lagi atau gunakan `--style 7` (Whiteboard B9) / `--style 8` (Stickman B1)."
        )

    # 6. Fallback Built-in Infografis Motion Slide (hanya jika diminta eksplisit)
    print(f"-> [Motion Canvas] Menyiapkan infografis visual Scene {scene_num}...")
    _create_fallback_canvas_slide(scene_info, out_path, scene_num)
    return out_path


def generate_all_scenes_images(scenes: list[dict], out_dir: Path, style: int = 1,
                               allow_fallback: bool = False, parallel: bool = True,
                               max_workers: int = 3) -> list[Path]:
    """Generate visual 3D untuk semua scene (paralel agar 6 adegan selesai cepat ~15-20 detik)."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ext = ".jpg"
    targets = [(i, s, out_dir / f"scene_{i:02d}{ext}") for i, s in enumerate(scenes, 1)]

    if not parallel or len(targets) <= 1:
        images = []
        for i, s, img_path in targets:
            generate_scene_image(s, img_path, scene_num=i, style=style, allow_fallback=allow_fallback)
            images.append(img_path)
        return images

    results: dict[int, Path] = {}
    first_exc: Exception | None = None
    with ThreadPoolExecutor(max_workers=max(1, min(max_workers, len(targets)))) as pool:
        futs = {
            pool.submit(generate_scene_image, s, img_path, i, style, allow_fallback): i
            for i, s, img_path in targets
        }
        for fut in as_completed(futs):
            idx = futs[fut]
            try:
                results[idx] = fut.result()
            except Exception as exc:
                if first_exc is None:
                    first_exc = exc
    if first_exc is not None:
        raise first_exc
    return [results[i] for i in sorted(results)]


def generate_cover_image(title: str, hook: str, out_path: Path) -> Path:
    """Generate gambar cover/thumbnail vertikal 9:16 yang eye-catching untuk YouTube Shorts & TikTok."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    width, height = 720, 1280

    img = Image.new("RGB", (width, height), color=(10, 15, 30))
    draw = ImageDraw.Draw(img)

    # Gradient Latar Belakang (Deep Royal Blue ke Dark Obsidian)
    for y in range(height):
        ratio = y / height
        r = int(24 * (1 - ratio) + 8 * ratio)
        g = int(32 * (1 - ratio) + 12 * ratio)
        b = int(72 * (1 - ratio) + 20 * ratio)
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    # Lingkaran aksen cahaya di belakang
    draw.ellipse([80, 260, 640, 820], outline=(234, 179, 8, 80), width=6)
    draw.ellipse([120, 300, 600, 780], outline=(56, 189, 248, 60), width=3)

    try:
        font_path = find_font()
        font_badge = ImageFont.truetype(font_path, 26)
        font_hook = ImageFont.truetype(font_path, 42)
        font_cta = ImageFont.truetype(font_path, 28)
    except Exception:
        font_badge = font_hook = font_cta = ImageFont.load_default()

    # Top Pill Badge
    draw.rounded_rectangle([width // 2 - 180, 200, width // 2 + 180, 260], radius=18, fill=(234, 179, 8))
    draw.text((width // 2, 230), "• TAHUKAH KAMU? •", fill=(0, 0, 0), font=font_badge, anchor="mm")

    # Kartu Box Pertanyaan Tengah
    draw.rounded_rectangle([40, 360, width - 40, 840], radius=24, fill=(15, 23, 42, 230), outline=(234, 179, 8), width=4)

    # Bungkus teks hook agar besar dan terbaca jelas
    raw_text = hook or title
    words = raw_text.split()
    lines = []
    curr = ""
    for w in words:
        if len(curr) + len(w) + 1 <= 20:
            curr = (curr + " " + w).strip()
        else:
            if curr:
                lines.append(curr)
            curr = w
    if curr:
        lines.append(curr)

    start_y = 560 - (len(lines) * 30)
    for idx, line in enumerate(lines[:5]):
        # Teks dengan efek outline hitam tebal
        for dx, dy in [(-2, -2), (2, -2), (-2, 2), (2, 2), (0, 2), (0, -2)]:
            draw.text((width // 2 + dx, start_y + idx * 60 + dy), line, fill=(0, 0, 0), font=font_hook, anchor="mm")
        # Warna teks utama: kuning menyala
        draw.text((width // 2, start_y + idx * 60), line, fill=(254, 240, 138), font=font_hook, anchor="mm")

    # Bottom Call to Action Bar
    draw.rounded_rectangle([width // 2 - 200, 920, width // 2 + 200, 980], radius=16, fill=(239, 68, 68))
    draw.text((width // 2, 950), "🔥 TONTON SAMPAI SELESAI 🔥", fill=(255, 255, 255), font=font_cta, anchor="mm")

    img.save(out_path, quality=95)
    return out_path
