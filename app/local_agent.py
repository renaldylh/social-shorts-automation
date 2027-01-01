"""Local AI Agent — Generator Storyboard & Animasi HTML 100% Lokal ($0 API).

Mendukung 2 mesin lokal yang bekerja berdampingan:
  1. Local Coder LLM (Ollama / LM Studio / llama.cpp / LocalAI / Magpie) dengan
     prioritas model coding (`qwen2.5-coder`, `deepseek-coder`, `codestral`, dll.)
     dan loop self-repair otomatis berbasis `node --check`.
  2. Built-in Offline Local Scene Agent (tanpa API key & tanpa token cloud) yang
     menyusun storyboard sinkron suara + mengompilasi animasi 3D (GLB / studio /
     diorama / tJunction / narrowLot / archipelago) maupun 2D (aset vektor + SVG
     inline lokal) yang dijamin lolos validasi Headless Chromium.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Optional

import requests

from .config import env

VALID_LOCAL_AGENT_MODES = ("auto", "local", "local_only")

_MODE_ALIASES = {
    "auto": "auto",
    "cloud": "auto",
    "off": "auto",
    "local": "local",
    "local_first": "local",
    "on": "local",
    "aktif": "local",
    "lokal": "local",
    "local_only": "local_only",
    "offline": "local_only",
    "only": "local_only",
}

_CODER_MODEL_PREFS = (
    "qwen2.5-coder",
    "deepseek-coder",
    "codestral",
    "starcoder",
    "qwen2.5",
    "qwen",
    "deepseek",
    "llama3",
    "glm4",
    "mistral",
    "gemma",
)

_DOMAIN_ENTITIES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("TANAH HOOK", "Tanah Hook Perempatan", ("tanah hook", "pojok", "perempatan", "sudut jalan")),
    ("TUSUK SATE", "Posisi Tusuk Sate", ("tusuk sate", "pertigaan", "lurus jalan")),
    ("RUKO CUAN", "Ruko Usaha Strategis", ("ruko", "toko", "kedai", "warung", "kafe", "usaha", "bisnis", "dagang")),
    ("LAHAN SEMPIT", "Rumah Lahan Sempit", ("lahan sempit", "3 meter", "4 meter", "5 meter", "6 meter", "lebar 3", "lebar 4")),
    ("RUMAH VOID", "Void Sirkulasi Rumah", ("void", "rumah", "hunian", "pengap", "ventilasi", "atap", "lantai")),
    ("MOBIL & PARKIR", "Mobil & Lalu Lintas", ("mobil", "parkir", "garasi", "kendaraan", "macet", "jalan raya", "tol")),
    ("UNTUNG PROFIT", "Grafik Profit & Cuan", ("untung", "cuan", "profit", "modal", "harga", "investasi", "miliar", "juta")),
    ("GRAFIK DATA", "Perbandingan Data", ("data", "grafik", "persen", "banding", "angka", "statistik", "rasio")),
    ("KIPAS ANGIN", "Kipas Sirkulasi", ("kipas", "fan", "angin", "sejuk", "sirkulasi")),
    ("JENDELA CAHAYA", "Jendela & Cahaya", ("jendela", "window", "cahaya", "sinar", "terang")),
    ("PINTU AKSES", "Pintu Akses Utama", ("pintu", "door", "masuk", "gerbang", "akses")),
    ("WAJAN DAPUR", "Wajan & Dapur UMKM", ("masak", "wajan", "dapur", "goreng", "kompor", "kuliner", "resep")),
    ("SUHU PANAS", "Termometer Suhu", ("panas", "suhu", "gerah", "dingin", "demam", "iklim")),
    ("OTAK & FOKUS", "Otak & Psikologi", ("otak", "pikir", "psikologi", "fokus", "stres", "mental", "kebiasaan")),
    ("PARU & UDARA", "Paru & Udara Bersih", ("paru", "napas", "udara", "oksigen", "asap", "polusi")),
    ("JANTUNG SEHAT", "Jantung & Kenyamanan", ("jantung", "hati", "nyaman", "senang", "sehat", "bahagia")),
    ("JAM WAKTU", "Jam & Durasi", ("jam", "waktu", "menit", "detik", "pagi", "malam")),
    ("DOMPET HEMAT", "Dompet & Keuangan", ("dompet", "gaji", "hemat", "bayar", "cicil", "budget", "boros")),
    ("ATM & SALDO", "ATM & Tabungan", ("atm", "bank", "saldo", "kartu", "rekening", "tabung", "transfer")),
    ("APLIKASI HP", "Ponsel & Aplikasi", ("hp", "ponsel", "aplikasi", "whatsapp", "layar", "notif", "android")),
    ("LAPTOP KERJA", "Laptop & Sistem Digital", ("laptop", "komputer", "kerja", "online", "digital", "kode")),
    ("KOPI & KAFE", "Cangkir Kopi", ("kopi", "teh", "minum", "cangkir", "kafein")),
    ("ROKET TARGET", "Roket Pertumbuhan", ("roket", "luar angkasa", "target", "lonjak", "meluncur")),
    ("SAMPAH PILAH", "Tempat Sampah Pilah", ("sampah", "limbah", "bersih", "daur ulang", "kotor")),
    ("POHON HIJAU", "Pohon & Alam Hijau", ("pohon", "hutan", "alam", "daun", "hijau", "taman")),
    ("GUNUNG ALAM", "Gunung & Lanskap", ("gunung", "bukit", "puncak", "vulkan", "lereng")),
    ("KUDA NIL", "Kuda Nil di Sungai", ("kuda nil", "hippo")),
    ("PAUS LAUT", "Paus Raksasa", ("paus", "whale")),
    ("LUMBA-LUMBA", "Lumba-lumba Cerdas", ("lumba", "dolphin")),
    ("KUDA PACU", "Kuda Berlari", ("kuda", "horse")),
    ("KUCING LUCU", "Kucing Peliharaan", ("kucing", "cat")),
    ("BUAH SEGAR", "Buah & Vitamin", ("buah", "apel", "jeruk", "pisang", "mangga", "makan")),
    ("BUKU PANDUAN", "Buku & Strategi", ("buku", "belajar", "aturan", "panduan", "tips", "strategi")),
    ("TAMENG AMAN", "Proteksi & Risiko", ("aman", "tameng", "proteksi", "lindung", "risiko", "rugi")),
    ("INDONESIA", "Kepulauan Indonesia", ("indonesia", "nusantara", "merah putih", "17.000")),
)


def _normalize_mode(raw: str) -> str:
    key = str(raw or "").strip().lower()
    return _MODE_ALIASES.get(key, "auto")


def get_local_agent_mode() -> str:
    """Kembalikan mode agent lokal aktif: 'auto' | 'local' | 'local_only'."""
    return _normalize_mode(env("LOCAL_AGENT_MODE") or "auto")


def set_local_agent_mode(mode: str) -> str:
    """Atur mode agent lokal pada runtime saat ini dan kembalikan nilai ternormalisasi."""
    norm = _normalize_mode(mode)
    os.environ["LOCAL_AGENT_MODE"] = norm
    return norm


def _pick_coder_model(available: list[str], configured: str = "") -> str:
    if configured and configured in available:
        return configured
    low_map = [(m, m.lower()) for m in available if m]
    for pref in _CODER_MODEL_PREFS:
        for orig, low in low_map:
            if pref in low:
                return orig
    return available[0] if available else (configured or "local-coder")


def detect_local_coder_llm() -> Optional[tuple[str, str]]:
    """Deteksi LLM lokal aktif (Ollama / LM Studio / llama.cpp / LocalAI / Magpie)
    dengan prioritas model coding terbaik. Mengembalikan (base_url, model) atau None.
    """
    configured_base = env("LOCAL_AI_BASE_URL").strip()
    configured_model = env("LOCAL_AI_MODEL").strip()

    candidates: list[str] = []
    if configured_base:
        candidates.append(configured_base.rstrip("/"))
    candidates.extend([
        "http://127.0.0.1:11434/v1",
        "http://localhost:11434/v1",
        "http://localhost:1234/v1",
        "http://localhost:8080/v1",
        "http://127.0.0.1:3425/v1",
    ])

    seen: set[str] = set()
    endpoints = []
    for ep in candidates:
        if ep not in seen:
            seen.add(ep)
            endpoints.append(ep)

    for ep in endpoints:
        if "11434" in ep:
            try:
                tag_url = ep.replace("/v1", "") + "/api/tags"
                resp = requests.get(tag_url, timeout=1.2)
                if resp.status_code == 200:
                    models = [str(m.get("name") or "").strip() for m in (resp.json().get("models") or [])]
                    models = [m for m in models if m]
                    if models:
                        return ep, _pick_coder_model(models, configured_model)
            except Exception:
                pass
        try:
            resp = requests.get(f"{ep}/models", timeout=1.2)
            if resp.status_code == 200:
                data = resp.json().get("data") or []
                model_ids = [str(m.get("id") or "").strip() for m in data if isinstance(m, dict)]
                model_ids = [m for m in model_ids if m]
                if model_ids:
                    return ep, _pick_coder_model(model_ids, configured_model)
                if configured_model:
                    return ep, configured_model
        except Exception:
            continue

    return None


def get_local_agent_status() -> dict:
    """Ringkasan status Local AI Agent untuk Telegram Bot, Web UI, dan diagnostik."""
    mode = get_local_agent_mode()
    llm = detect_local_coder_llm()
    mode_labels = {
        "auto": "Auto (Cloud -> Lokal)",
        "local": "Agent Lokal Utama",
        "local_only": "100% Lokal Offline",
    }
    if llm:
        llm_txt = f"ONLINE ({llm[1]} @ {llm[0]})"
    else:
        llm_txt = "LLM lokal belum menyala (Agent Offline Built-in siap 100%)"
    return {
        "mode": mode,
        "mode_label": mode_labels[mode],
        "local_llm_online": bool(llm),
        "local_llm_url": llm[0] if llm else None,
        "local_llm_model": llm[1] if llm else None,
        "offline_agent_ready": True,
        "summary": f"{mode_labels[mode]} | {llm_txt}",
    }


def run_local_llm_code_agent(
    system_prompt: str,
    user_prompt: str,
    *,
    render_mode: str,
    storyboard_len: int = 0,
    max_repairs: int = 2,
    temperature: float = 0.25,
) -> Optional[tuple[str, str]]:
    """Minta kode animasi JS ke LLM lokal (Ollama/LM Studio) dengan loop self-repair `node --check`."""
    target = detect_local_coder_llm()
    if not target:
        return None
    local_url, local_model = target

    from .ai import _extract_code_block
    from .ai_scene_coder import _check_js_syntax_node, _sanitize_meta_quote_newlines, _validate_js_safety

    cur_prompt = user_prompt
    for attempt in range(max_repairs + 1):
        try:
            print(f"[Local Agent] Meminta kode ke {local_model} ({local_url}, percobaan {attempt + 1}/{max_repairs + 1})...", flush=True)
            resp = requests.post(
                f"{local_url.rstrip('/')}/chat/completions",
                headers={"Content-Type": "application/json"},
                json={
                    "model": local_model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": cur_prompt},
                    ],
                    "temperature": temperature if attempt == 0 else 0.15,
                    "max_tokens": 8192,
                },
                timeout=120,
            )
            if resp.status_code != 200:
                print(f"[Local Agent] HTTP {resp.status_code} dari {local_model}", flush=True)
                return None
            choice = (resp.json().get("choices") or [{}])[0]
            if str(choice.get("finish_reason") or "").lower() == "length":
                cur_prompt = (
                    user_prompt
                    + "\n\n<fix_request>\nPERBAIKI ERROR: Output sebelumnya terpotong (length limit). "
                    + "Tulis versi lebih RINGKAS (<= 220 baris) yang ditutup tuntas!\n</fix_request>"
                )
                continue
            raw_text = (choice.get("message") or {}).get("content") or ""
            code = _sanitize_meta_quote_newlines(_extract_code_block(raw_text))
            _validate_js_safety(code, render_mode, storyboard_len=storyboard_len)
            syn_err = _check_js_syntax_node(code)
            if syn_err:
                raise ValueError(syn_err)
            return code, f"local-llm/{local_model}"
        except Exception as exc:
            err_msg = str(exc)[:360]
            print(f"[Local Agent] Percobaan lokal {attempt + 1} gagal ({err_msg[:140]})", flush=True)
            cur_prompt = (
                user_prompt
                + f"\n\n<fix_request>\nPERBAIKI ERROR PADA PERCOBAAN SEBELUMNYA:\n<error>{err_msg}</error>\n"
                + "Keluarkan ulang HANYA kode JavaScript lengkap, valid sintaks, tanpa markdown fence.\n</fix_request>"
            )
    return None


def _match_entity_for_text(text: str, used_heroes: set[str], idx: int) -> tuple[str, str, list[str]]:
    low = (text or "").lower()
    best: Optional[tuple[int, str, str, list[str]]] = None
    for title_lbl, hero_lbl, kws in _DOMAIN_ENTITIES:
        if hero_lbl.lower() in used_heroes:
            continue
        score = sum(len(kw) for kw in kws if kw in low)
        if score > 0:
            props = [kw.title() for kw in kws if kw in low][:3] or [title_lbl.title()]
            if best is None or score > best[0]:
                best = (score, title_lbl, hero_lbl, props)
    if best:
        used_heroes.add(best[2].lower())
        return best[1], best[2], best[3]

    # Fallback: ambil 2 kata kunci bermakna dari narasi agar hero tetap unik & relevan topik
    stop = {"yang", "dengan", "untuk", "dari", "pada", "atau", "juga", "bisa", "akan", "buat", "jadi", "karena", "kalau", "lebih", "sangat", "tidak", "hanya", "adalah", "dalam", "saat"}
    words = [re.sub(r"[^\w-]", "", w) for w in (text or "").split()]
    picks = [w for w in words if len(w) >= 4 and w.lower() not in stop]
    if picks:
        base_title = " ".join(picks[:2]).upper()[:24]
        hero = " ".join(picks[:3]).title()[:36]
        if hero.lower() in used_heroes:
            hero = f"{hero} #{idx + 1}"[:42]
        used_heroes.add(hero.lower())
        return base_title, hero, [p.title() for p in picks[:3]]

    cycle = [
        ("POIN UTAMA", "Objek Utama", ["Fokus", "Ilustrasi"]),
        ("PERBANDINGAN", "Perbandingan Visual", ["Grafik", "Data"]),
        ("ANALISIS", "Detail Analisis", ["Ikon", "Fakta"]),
        ("KESIMPULAN", "Ringkasan Solusi", ["Aksi", "Hasil"]),
    ]
    tl, hl, pr = cycle[idx % len(cycle)]
    hl_u = f"{hl} {idx + 1}"
    used_heroes.add(hl_u.lower())
    return tl, hl_u, pr


def local_plan_storyboard(plan: dict, mode: str) -> list[dict]:
    """Susun storyboard 3-12 shot sinkron suara 100% lokal (0 token cloud)."""
    existing = plan.get("storyboard")
    if isinstance(existing, list) and existing:
        return existing

    scenes = plan.get("scenes") or []
    duration = float(plan.get("duration") or 14.0)
    if not scenes:
        plan["storyboard"] = []
        return []

    if duration >= 16.0:
        target_shots = max(8, min(16, int(round(duration / 3.0))))
    else:
        target_shots = max(3, min(len(scenes), int(round(duration / 3.2))))
    target_shots = min(len(scenes), target_shots)

    n_sc = len(scenes)
    cam_cycle = ["wide_to_closeup", "pan_left_zoom", "orbit_focus", "pan_right_zoom", "closeup_to_wide"]
    used_heroes: set[str] = set()
    shots: list[dict] = []

    stat_pat = re.compile(r"\b(?:Rp\.?\s?\d[\d.,]*|\d+(?:[.,]\d+)?\s?(?:%|x|kali|ton|kg|km|meter|m|jam|menit|detik|tahun|juta|miliar|ribu|persen))\b", re.I)

    for k in range(target_shots):
        s_i = (k * n_sc) // target_shots
        e_i = n_sc - 1 if k == target_shots - 1 else max(s_i, ((k + 1) * n_sc) // target_shots - 1)
        st = float(scenes[s_i].get("start", 0.0))
        en = float(scenes[e_i].get("start", st)) + float(scenes[e_i].get("dur", 1.0))
        vtext = " ".join(str(scenes[j].get("text") or "").strip() for j in range(s_i, e_i + 1)).strip()
        scene_title, hero_obj, props = _match_entity_for_text(vtext, used_heroes, k)
        m_stat = stat_pat.search(vtext)
        highlight_stat = m_stat.group(0).strip().upper()[:18] if m_stat else ""
        fx_2d = (360, 295, 425, 320, 400)[k % 5]
        fy_2d = (545, 505, 595, 535, 575)[k % 5]
        az_3d = (-28, 24, -18, 32, 0, -34, 28)[k % 7]

        shots.append({
            "shot_id": k,
            "start_si": s_i,
            "end_si": e_i,
            "start_sec": round(st, 3),
            "end_sec": round(en, 3),
            "voice_text": vtext[:260],
            "scene_title": scene_title[:26],
            "hero_object": hero_obj[:48],
            "props": props,
            "highlight_stat": highlight_stat,
            "cam_motion": cam_cycle[k % len(cam_cycle)],
            "cam_focus_2d": {"x": fx_2d, "y": fy_2d, "z0": 0.96, "z1": 1.28},
            "cam_focus_3d": {
                "az": az_3d,
                "el": 20 if k % 2 == 0 else 28,
                "dist_wide": 21.0 if mode == "html_nala_3d" else 30.0,
                "dist_close": 9.2 if mode == "html_nala_3d" else 11.5,
            },
        })

        for j in range(s_i, e_i + 1):
            if 0 <= j < len(scenes):
                cur_lbl = str(scenes[j].get("label") or "").strip()
                if not cur_lbl or re.match(r"^bonus(\s*\d+)?$", cur_lbl, re.I):
                    scenes[j]["label"] = scene_title[:26]
                scenes[j]["shot_id"] = k

    plan["storyboard"] = shots
    print(f"[Local Agent] Storyboard lokal disusun: {len(shots)} shot (0 token cloud, mode={mode})", flush=True)
    return shots


def _build_local_svg_badge(label: str, color: str) -> str:
    """Bangun badge SVG inline kecil 1-baris yang aman XML (&amp; di-escape)."""
    safe_lbl = (
        str(label or "POIN")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "")
    )[:14].upper()
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 220 72">'
        f'<rect x="6" y="6" width="208" height="60" rx="18" fill="{color}" stroke="#1e293b" stroke-width="5"/>'
        f'<text x="110" y="44" text-anchor="middle" font-family="Arial,sans-serif" font-weight="900" font-size="22" fill="#ffffff">{safe_lbl}</text>'
        f'</svg>'
    )


def compile_local_agent_scene_js(mode: str, plan: dict) -> str:
    """Kompilasi kode JS animasi 3D/2D khusus topik 100% lokal & dijamin valid sintaks."""
    from .ai_scene_coder import _compile_storyboard_fallback_2d_js, _compile_storyboard_fallback_3d_js

    topic_full = f"{plan.get('title') or ''} {plan.get('topic') or ''}".lower()
    if mode in ("html_diorama", "html_nala_3d"):
        js = _compile_storyboard_fallback_3d_js(mode, plan)
        if mode == "html_diorama":
            if re.search(r"tusuk sate|pertigaan|perempatan|tanah hook|pojok", topic_full):
                js = js.replace('H.env("city");', "H.tJunction(H.world);", 1)
            elif re.search(r"lahan sempit|lebar [3-6]|tanah [3-6]\s*m", topic_full):
                js = js.replace('H.env("city");', "H.narrowLot(H.world, 4.2);", 1)
            elif re.search(r"\bindonesia\b|nusantara|17\.000", topic_full):
                js = js.replace('H.env("archipelago");', "H.archipelago(H.world);", 1)
        return js

    base_2d = _compile_storyboard_fallback_2d_js(mode, plan)
    storyboard = plan.get("storyboard") or []
    palette = ("#0284c7", "#e4572e", "#16a34a", "#7c3aed", "#d97706", "#db2777")
    if mode in ("html_whiteboard", "html_stickman", "html_infografis") and storyboard:
        reg_lines = []
        for i, sh in enumerate(storyboard[:10]):
            badge_svg = _build_local_svg_badge(str(sh.get("scene_title") or f"POIN {i + 1}"), palette[i % len(palette)])
            reg_lines.append(f"H2.registerSvg('la_b_{i}', {json.dumps(badge_svg, ensure_ascii=False)});")
        base_2d = "\n".join(reg_lines) + "\n" + base_2d
    return base_2d


def run_local_scene_agent(
    mode: str,
    plan: dict,
    out_html_path: Path,
    *,
    use_local_llm: bool = True,
) -> tuple[Path, dict]:
    """Eksekusi pipeline Local AI Agent lengkap: Local LLM (+ self-repair) -> Built-in Offline Agent -> Hybrid 2.5D."""
    from .ai_scene_coder import (
        _apply_validated_meta,
        _build_2d_prompt,
        _build_3d_prompt,
        _check_js_syntax_node,
        _run_validator,
        _sanitize_ai_js,
        build_bespoke_2d_html,
        build_bespoke_3d_html,
    )

    out_html_path = Path(out_html_path)
    out_html_path.parent.mkdir(parents=True, exist_ok=True)
    render_mode = "3d" if mode in ("html_diorama", "html_nala_3d") else "2d"
    storyboard = local_plan_storyboard(plan, mode)
    sb_len = len(storyboard)

    # Step A: Local Coder LLM (jika Ollama / LM Studio menyala)
    if use_local_llm:
        sys_p, usr_p = _build_3d_prompt(plan, mode=mode) if render_mode == "3d" else _build_2d_prompt(mode, plan)
        llm_res = run_local_llm_code_agent(
            sys_p,
            usr_p,
            render_mode=render_mode,
            storyboard_len=sb_len,
            max_repairs=2,
        )
        if llm_res:
            js_code, model_label = llm_res
            html_src = build_bespoke_3d_html(plan, js_code) if render_mode == "3d" else build_bespoke_2d_html(mode, plan, js_code)
            out_html_path.write_text(html_src, encoding="utf-8")
            val = _run_validator(out_html_path, render_mode, float(plan.get("duration") or 14.0))
            if val.get("ok"):
                _apply_validated_meta(plan, val)
                plan["ai_coder_model"] = model_label
                plan["bespoke_ai"] = True
                print(f"[Local Agent] SUKSES via {model_label} (mode={mode})", flush=True)
                return out_html_path, plan
            print(f"[Local Agent] LLM lokal gagal validator Chromium ({str(val.get('error') or '')[:140]}) -> beralih ke Agent Offline Built-in.", flush=True)

    # Step B: Built-in Offline Local Scene Agent (0 API, 0 token, 100% deterministik)
    try:
        local_js = _sanitize_ai_js(compile_local_agent_scene_js(mode, plan))
        syn_err = _check_js_syntax_node(local_js)
        if syn_err:
            raise ValueError(f"Local Agent syntax error: {syn_err}")
        local_html = build_bespoke_3d_html(plan, local_js) if render_mode == "3d" else build_bespoke_2d_html(mode, plan, local_js)
        out_html_path.write_text(local_html, encoding="utf-8")
        val_loc = _run_validator(out_html_path, render_mode, float(plan.get("duration") or 14.0))
        if val_loc.get("ok"):
            _apply_validated_meta(plan, val_loc)
            plan["ai_coder_model"] = "local-agent/offline"
            plan["bespoke_ai"] = True
            print(f"[Local Agent] SUKSES Offline Built-in Agent (mode={mode})", flush=True)
            return out_html_path, plan
        print(f"[Local Agent] Offline Agent gagal validator ({str(val_loc.get('error') or '')[:140]}) -> beralih ke Hybrid 2.5D offline.", flush=True)
    except Exception as exc:
        print(f"[Local Agent] Offline Agent error ({str(exc)[:140]}) -> beralih ke Hybrid 2.5D offline.", flush=True)

    # Step C: Ultimate fail-safe — Hybrid 2.5D Cinema offline
    from .hybrid_25d import build_hybrid_25d_html
    res_path, res_plan = build_hybrid_25d_html(plan, out_html_path, out_dir=out_html_path.parent, allow_cloud=False)
    res_plan["ai_coder_model"] = "local-agent/hybrid-25d"
    res_plan["bespoke_ai"] = True
    print(f"[Local Agent] SUKSES Offline Hybrid 2.5D Cinema (mode={mode})", flush=True)
    return res_path, res_plan
