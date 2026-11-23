"""Koreografer & Validator Storyboard Motion Graphics 2D (Remotion 1080p).
Menyelaraskan beat visual dari AI atau naskah kustom dengan timestamp kata milidetik
Edge TTS, memastikan durasi kontinu, bebas tabrakan teks, dan variasi layout tinggi.
"""

import re
from typing import Any

from .prompts import (
    VALID_ILLUSTRATIONS,
    VALID_LAYOUTS,
    VALID_SCENE_SETTINGS,
    VALID_SFX,
    VALID_THEMES,
    VALID_TRANSITIONS,
)
from .subtitles import group_words_into_captions


def _norm_token(tok: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (tok or "").lower())


def _tokenize(text: str) -> list[str]:
    return [t for t in (_norm_token(w) for w in (text or "").split()) if t]


def _classify_theme(topic: str, preferred: str | None = None) -> str:
    if preferred and preferred in VALID_THEMES:
        return preferred
    t = (topic or "").lower()
    if any(k in t for k in ["jepang", "indonesia", "negara", "dunia", "benua", "mesir", "eropa", "paris", "tokyo", "pulau", "keliling", "geografi"]):
        return "world_atlas"
    if any(k in t for k in ["cerita", "kisah", "sejarah", "legenda", "budaya", "dongeng", "kerajaan", "zaman"]):
        return "storybook_warm"
    if any(k in t for k in ["bintang", "planet", "galaksi", "luar angkasa", "bulan", "malam"]):
        return "cosmos"
    if any(k in t for k in ["otak", "lupa", "mimpi", "tidur", "dapur", "rumah", "tips", "trik", "cara", "kopi", "uang"]):
        return "doraemon_day"
    if any(k in t for k in ["kucing", "hewan", "kuman", "bakteri", "sel", "dna", "jantung", "mata", "kulit", "darah", "tubuh"]):
        return "bio_lab"
    if any(k in t for k in ["kloset", "pipa", "aspal", "jalan", "pesawat", "ac", "mesin", "mobil", "baterai", "hp", "chip"]):
        return "engineering"
    if any(k in t for k in ["burung", "semut", "hujan", "es", "air", "laut", "gunung", "pohon"]):
        return "nature_earth"
    return "doraemon_day"


def _classify_illustration(text: str, topic: str = "", preferred: str | None = None) -> str:
    if preferred and preferred in VALID_ILLUSTRATIONS:
        return preferred
    combined = f"{topic} {text}".lower()
    rules = [
        (["jepang", "japan", "tokyo", "shinkansen", "sakura", "fuji"], "japan_landmark"),
        (["indonesia", "nusantara", "kepulauan", "pulau", "sabang", "merauke", "candi"], "indonesia_archipelago"),
        (["eropa", "paris", "eiffel", "london", "italia"], "europe_landmark"),
        (["mesir", "egypt", "piramida", "firaun", "gurun"], "egypt_pyramid"),
        (["pintu", "doorway", "ruangan"], "doorway_portal"),
        (["otak", "memori", "lupa", "pikiran", "fokus"], "brain_network"),
        (["arsip", "folder", "simpan", "bab"], "memory_folders"),
        (["sejarah", "kuno", "gulungan", "zaman", "kronologi", "tahun 1"], "ancient_history_scroll"),
        (["cerita", "dongeng", "istana", "kastil", "kerajaan", "legenda"], "storybook_castle"),
        (["kapal", "pelayaran", "samudra", "pelaut", "menjelajah"], "ocean_ship_voyage"),
        (["kota", "jalan", "sampah", "trotoar", "bersih", "penduduk", "kebersihan"], "city_street_life"),
        (["gunung", "berapi", "vulkanik", "lembah"], "mountain_volcano"),
        (["paspor", "bendera", "visa", "wisata"], "country_flag_card"),
        (["dunia", "globe", "peta", "benua", "negara", "keliling"], "world_globe_travel"),
        (["kantong", "ajaib", "momo"], "magic_pocket_gadget"),
        (["kloset", "wc", "septic", "leher angsa", "pipa"], "water_pipe_trap"),
        (["aspal", "truk"], "asphalt_road"),
        (["pesawat", "terbang", "sayap"], "airplane_sky"),
        (["ac ", "pendingin", "freon"], "ac_airflow"),
        (["es ", "freezer", "sublimasi", "beku"], "ice_sublimation"),
        (["kucing", "bulu"], "cat_water"),
        (["burung hantu", "owl", "270"], "owl_rotate"),
        (["semut", "feromon"], "ant_colony"),
        (["jam", "waktu", "detik", "1775"], "clock_time"),
        (["panas", "api", "suhu", "terbakar"], "fire_heat"),
        (["sel ", "bakteri", "mikroskop", "kuman"], "microscope_cells"),
        (["dna", "gen", "evolusi"], "dna_helix"),
        (["jantung", "darah", "nadi"], "heart_pulse"),
        (["mata", "melihat", "pupil"], "eye_lens"),
        (["molekul", "air", "h2o", "sabun"], "water_molecule"),
        (["atom", "elektron", "kimia"], "atom_energy"),
        (["ide", "eureka", "lampu", "trik"], "lightbulb_idea"),
        (["planet", "bumi", "luar angkasa"], "planet_cosmos"),
        (["petir", "kilat", "badai"], "lightning_storm"),
        (["baterai", "daya", "charger", "listrik"], "battery_energy"),
        (["uang", "harga", "cuan", "ekonomi", "persen"], "money_chart"),
        (["riset", "penelitian", "bukti", "cek"], "magnifier_clue"),
        (["bahaya", "racun", "pelindung", "segel", "mitos"], "warning_shield"),
        (["mesin", "gigi", "mekanik", "roda"], "gear_mechanism"),
        (["hp", "sinyal", "wifi", "smartphone"], "smartphone_signal"),
        (["suara", "bunyi", "gelombang"], "sound_wave"),
        (["roket", "meluncur", "cepat"], "rocket_launch"),
    ]
    for keywords, ill_id in rules:
        if any(k in combined for k in keywords):
            return ill_id
    return "lightbulb_idea"


def _detect_country_tag(text: str, topic: str = "") -> str:
    """Ambil label negara/wilayah singkat jika beat membahas dunia atau negara tertentu."""
    combined = f"{topic} {text}".lower()
    mapping = [
        (["jepang", "japan", "tokyo", "shinkansen", "fuji"], "JEPANG"),
        (["indonesia", "nusantara", "jakarta", "bali", "sabang"], "INDONESIA"),
        (["mesir", "egypt", "piramida", "kairo"], "MESIR"),
        (["eropa", "paris", "prancis", "london", "italia"], "EROPA"),
        (["negara", "dunia", "benua", "keliling", "bumi"], "KELILING DUNIA"),
    ]
    for kws, tag in mapping:
        if any(re.search(rf"\b{re.escape(k)}\b", combined) for k in kws):
            return tag
    return ""


def _classify_scene_setting(
    text: str,
    topic: str,
    illustration: str,
    layout: str,
    idx: int,
    total_beats: int,
    preferred: str | None = None,
) -> str:
    """Pilih latar dunia anime 2D penuh yang hidup dan terus berganti antar beat."""
    if preferred and preferred in VALID_SCENE_SETTINGS:
        return preferred

    if layout == "loop_outro" or (total_beats >= 3 and idx == total_beats - 1):
        return "sunset_hill"

    combined = f"{topic} {text}".lower()
    if any(k in combined for k in ["jepang", "japan", "tokyo", "sakura", "fuji", "soji", "gomi"]):
        return "country_city" if (idx % 3 == 1 and any(w in combined for w in ["kota", "jalan", "tas", "sampah"])) else "country_japan"
    if any(k in combined for k in ["indonesia", "nusantara", "pulau", "sabang"]):
        return "country_indonesia"
    if any(k in combined for k in ["mesir", "egypt", "piramida", "gurun"]):
        return "country_egypt"
    if any(k in combined for k in ["eropa", "paris", "eiffel", "london"]):
        return "country_europe"
    if illustration in ("world_globe_travel", "ocean_ship_voyage", "country_flag_card") or any(k in combined for k in ["dunia", "globe", "peta", "benua", "keliling"]):
        return "world_sky_map"
    if illustration in ("ancient_history_scroll", "storybook_castle", "memory_folders") or any(k in combined for k in ["sejarah", "dongeng", "bab", "folder", "zaman", "1995"]):
        return "story_parchment"
    if illustration in ("city_street_life", "asphalt_road"):
        return "country_city"
    if any(k in combined for k in ["dapur", "kopi", "teh", "masak", "kulkas"]):
        return "kitchen_day"
    if any(k in combined for k in ["kamar", "ruang tamu", "rumah", "pintu", "doorway"]):
        return "cozy_home_room"
    if any(k in combined for k in ["bintang", "planet", "galaksi", "luar angkasa", "malam"]):
        return "starry_night"
    if illustration in ("owl_rotate", "cat_water", "ant_colony", "mountain_volcano", "water_molecule") or any(k in combined for k in ["alam", "gunung", "sungai", "laut", "hutan", "hewan"]):
        return "nature_meadow"
    if illustration in ("brain_network", "microscope_cells", "dna_helix", "magnifier_clue", "atom_energy", "battery_energy"):
        return "science_atelier"

    cycle = ["sunny_neighborhood", "cozy_home_room", "science_atelier", "nature_meadow"]
    return cycle[idx % len(cycle)]


VALID_ACTION_SCENES = {
    # 16 ID kompatibilitas lama
    "egypt_pyramid_build",
    "egypt_nile_boat",
    "egypt_wet_sand",
    "egypt_workers_compare",
    "cat_splash_panic",
    "cat_heavy_fur",
    "cat_desert_origin",
    "cat_swim_happy",
    "owl_night_rotate",
    "owl_tube_eyes",
    "owl_vertebrae_xray",
    "owl_blood_reservoir",
    "japan_shinkansen_street",
    "indonesia_nusantara_voyage",
    "world_flight_hero",
    "brain_doorway_portal",
    # 24 Adegan Anime Doraemon UNIK (8 shot per video)
    "cat_bath_panic_hook",
    "cat_myth_comic_split",
    "cat_fur_microscope_gadget",
    "cat_weight_scale_gag",
    "cat_time_portal_desert",
    "cat_sensory_overload_closeup",
    "cat_lagoon_swim_twist",
    "cat_cozy_outro_chat",
    "egypt_giza_hero_hook",
    "egypt_time_scale_4500",
    "egypt_giant_block_scale",
    "egypt_papyrus_nile_voyage",
    "egypt_ramp_pulley_diagram",
    "egypt_alien_vs_engineer_split",
    "egypt_wet_sand_physics_twist",
    "egypt_sunset_outro",
    "owl_moonlit_rotate_hook",
    "owl_angle_270_gauge",
    "owl_binocular_eyes_gadget",
    "owl_neck_bones_split",
    "owl_artery_tunnel_zoom",
    "owl_blood_reservoir_flow",
    "owl_hydraulic_twist_hero",
    "owl_dawn_outro",
}


def _classify_action_scene(
    text: str,
    topic: str,
    illustration: str,
    layout: str,
    idx: int,
    preferred: str | None = None,
) -> str:
    """Petakan beat ke adegan animasi kartun layar penuh bila tersedia (kosong -> fallback ke ilustrasi diperbesar)."""
    if preferred and preferred in VALID_ACTION_SCENES:
        return preferred

    t = f"{topic} {text}".lower()
    if any(k in t for k in ["mesir", "piramida", "giza", "firaun", "papirus", "sungai nil"]):
        if any(k in t for k in ["air ke pasir", "pasir", "siram", "gesek", "kereta"]):
            return "egypt_wet_sand"
        if any(k in t for k in ["kanal", "nil", "perahu", "papirus"]):
            return "egypt_nile_boat"
        if any(k in t for k in ["alien", "budak", "mitos", "pekerja", "gaji"]):
            return "egypt_workers_compare"
        return "egypt_pyramid_build"

    if any(k in t for k in ["kucing", "turkish van", "felis"]):
        if any(k in t for k in ["renang", "berenang", "harimau", "bengal"]):
            return "cat_swim_happy"
        if any(k in t for k in ["gurun", "nenek moyang", "timur tengah", "evolusi"]):
            return "cat_desert_origin"
        if any(k in t for k in ["bulu", "berat", "minyak", "berang-berang"]):
            return "cat_heavy_fur"
        return "cat_splash_panic"

    if any(k in t for k in ["burung hantu", "owl", "270"]):
        if any(k in t for k in ["darah", "kantung", "oksigen", "rongga"]):
            return "owl_blood_reservoir"
        if any(k in t for k in ["ruas", "tulang leher", "14 ruas", "empat belas"]):
            return "owl_vertebrae_xray"
        if any(k in t for k in ["mata", "tabung", "melirik"]):
            return "owl_tube_eyes"
        return "owl_night_rotate"

    if any(k in t for k in ["jepang", "tokyo", "shinkansen", "fuji"]):
        return "japan_shinkansen_street"
    if any(k in t for k in ["indonesia", "nusantara", "17.000", "pulau", "maritim"]):
        return "indonesia_nusantara_voyage"
    if any(k in t for k in ["pintu", "doorway", "ruangan", "lupa saat lewat"]):
        return "brain_doorway_portal"
    if illustration in ("world_globe_travel", "country_flag_card") or any(k in t for k in ["dunia", "keliling dunia", "negara"]):
        return "world_flight_hero"
    return ""


def _align_beats_to_word_timings(
    beats: list[dict],
    word_timings: list[dict],
    total_duration: float,
) -> list[tuple[float, float]]:
    """Petakan batas waktu awal/akhir setiap beat secara akurat ke word_timings."""
    n_beats = len(beats)
    if n_beats == 0:
        return []
    if n_beats == 1:
        return [(0.0, total_duration)]

    n_words = len(word_timings)
    if n_words < n_beats:
        step = total_duration / n_beats
        return [(round(i * step, 3), round((i + 1) * step if i < n_beats - 1 else total_duration, 3)) for i in range(n_beats)]

    seg_texts = [str(b.get("narration_segment", "")).strip() for b in beats]
    char_weights = [max(8, len(s)) for s in seg_texts]
    total_chars = sum(char_weights) or 1

    boundaries: list[float] = [0.0]
    cursor = 0
    chars_acc = 0

    for idx in range(n_beats - 1):
        chars_acc += char_weights[idx]
        remaining_beats = n_beats - 1 - idx
        expected_end_idx = int(round((chars_acc / total_chars) * n_words))
        min_idx = cursor + 1
        max_idx = n_words - remaining_beats
        if min_idx > max_idx:
            min_idx = max_idx

        seg_tokens = _tokenize(seg_texts[idx])
        chosen_idx = max(min_idx, min(max_idx, expected_end_idx))

        if seg_tokens:
            last_tok = seg_tokens[-1]
            prev_tok = seg_tokens[-2] if len(seg_tokens) >= 2 else None
            # Cari kemunculan token akhir segmen di sekitar posisi proporsional
            search_lo = max(min_idx, expected_end_idx - 7)
            search_hi = min(max_idx, expected_end_idx + 8)
            best_score = -1
            best_pos = chosen_idx
            for cand in range(search_lo, search_hi + 1):
                wtok = _norm_token(word_timings[cand - 1].get("word", ""))
                if not wtok:
                    continue
                score = 0
                if wtok == last_tok:
                    score += 4
                elif len(wtok) >= 4 and len(last_tok) >= 4 and (wtok in last_tok or last_tok in wtok):
                    score += 2
                if prev_tok and cand >= 2:
                    ptok = _norm_token(word_timings[cand - 2].get("word", ""))
                    if ptok == prev_tok:
                        score += 3
                if score > best_score:
                    best_score = score
                    best_pos = cand
            if best_score >= 3:
                chosen_idx = best_pos

        cursor = chosen_idx
        prev_word_end = float(word_timings[cursor - 1]["end"])
        next_word_start = float(word_timings[cursor]["start"])
        split_t = (prev_word_end + next_word_start) / 2.0
        # Pastikan beat minimal 1.6 detik dan tidak melewati total_duration
        min_split = boundaries[-1] + 1.6
        max_split = total_duration - (remaining_beats * 1.6)
        if min_split <= max_split:
            split_t = max(min_split, min(max_split, split_t))
        else:
            split_t = max(boundaries[-1] + 0.8, min(total_duration - remaining_beats * 0.8, split_t))
        boundaries.append(round(split_t, 3))

    boundaries.append(round(total_duration, 3))
    return [(boundaries[i], boundaries[i + 1]) for i in range(n_beats)]


def _auto_choreograph_from_script(script_text: str, topic: str, title: str) -> list[dict]:
    """Pecah naskah kustom/tanpa beat menjadi 7-9 beat visual terstruktur otomatis."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", script_text.strip()) if s.strip()]
    if len(sentences) < 5:
        # Pecah lebih halus pada koma jika kalimatnya panjang
        expanded: list[str] = []
        for s in sentences:
            parts = [p.strip() for p in re.split(r"(?<=,)\s+", s) if p.strip()]
            expanded.extend(parts if len(parts) > 1 else [s])
        sentences = expanded

    while len(sentences) > 9:
        # Gabung dua kalimat terpendek yang berdekatan
        min_idx = min(range(len(sentences) - 1), key=lambda i: len(sentences[i]) + len(sentences[i + 1]))
        sentences[min_idx : min_idx + 2] = [f"{sentences[min_idx]} {sentences[min_idx + 1]}"]

    if not sentences:
        sentences = [title or topic]

    is_world_topic = any(
        k in (topic or "").lower()
        for k in ["jepang", "indonesia", "negara", "dunia", "kota", "pulau", "sejarah", "cerita", "eropa", "mesir", "benua"]
    )
    mid_cycle = (
        ["world_spotlight", "story_panel", "illustrated_concept", "cutaway_diagram", "process_steps", "split_comparison"]
        if is_world_topic
        else ["character_reaction", "illustrated_concept", "cutaway_diagram", "split_comparison", "process_steps"]
    )
    beats: list[dict] = []
    n = len(sentences)
    for i, seg in enumerate(sentences):
        stat_match = re.search(r"\b(\d+(?:[.,]\d+)?\s*(?:%|x|kali|derajat|°|ribu|juta|detik|tahun))\b", seg, re.I)
        if i == 0:
            layout = "hook_burst"
            sfx = "impact"
            trans = "zoom_in"
        elif i == n - 1:
            layout = "loop_outro"
            sfx = "pop"
            trans = "zoom_in"
        elif i == n - 2 and n >= 4:
            layout = "twist_reveal"
            sfx = "reveal"
            trans = "flash_cut"
        elif stat_match:
            layout = "big_stat"
            sfx = "tick"
            trans = "scale_pop"
        else:
            layout = mid_cycle[(i - 1) % len(mid_cycle)]
            sfx = "whoosh" if i % 2 == 0 else "pop"
            trans = VALID_TRANSITIONS[i % len(VALID_TRANSITIONS)]

        words = [w.strip(".,!?\"'") for w in seg.split() if len(w.strip(".,!?\"'")) > 1]
        headline = " ".join(words[:4]).upper()[:36] or "FAKTA MENARIK"
        illus = _classify_illustration(seg, topic=topic)
        if layout == "character_reaction" and not illus.startswith("character_"):
            illus = "character_curious" if i <= 2 else "character_eureka"

        beat: dict[str, Any] = {
            "beat_id": i + 1,
            "narration_segment": seg,
            "layout": layout,
            "illustration": illus,
            "headline": headline,
            "subtext": seg[:48] + ("…" if len(seg) > 48 else ""),
            "transition": trans,
            "sfx": sfx,
        }
        if layout == "big_stat" and stat_match:
            beat["stat_value"] = stat_match.group(1).replace("derajat", "°").replace(" ", "")
            beat["stat_unit"] = "fakta penting yang jarang disadari"
        elif layout == "cutaway_diagram":
            beat["flow_nodes"] = ["Pemicu Awal", "Proses Inti", "Efek Nyata"]
        elif layout == "process_steps":
            beat["steps"] = [
                words[0].capitalize() + " memicu reaksi awal" if words else "Tahap awal",
                "Mekanisme internal bekerja otomatis",
                "Menghasilkan efek yang terlihat",
            ]
        elif layout == "split_comparison":
            beat["compare_left"] = {"label": "MITOS", "text": "Cuma kebetulan biasa"}
            beat["compare_right"] = {"label": "FAKTA", "text": seg[:40]}
        elif layout == "illustrated_concept":
            beat["callouts"] = [w.capitalize() for w in words[:3] if len(w) >= 4][:3] or ["Prinsip Sains", "Mekanisme Inti"]
        elif layout == "character_reaction":
            beat["character_mood"] = "curious" if i <= 2 else "eureka"

        beats.append(beat)

    return beats


def _sanitize_beat(raw: dict, idx: int, start_sec: float, end_sec: float, topic: str, total_beats: int = 9) -> dict:
    """Validasi dan rapikan seluruh field beat agar aman dirender 1080x1920 tanpa teks meluap."""
    layout = raw.get("layout", "illustrated_concept")
    if layout not in VALID_LAYOUTS:
        layout = "illustrated_concept"

    nar = str(raw.get("narration_segment", "")).strip()
    illus = _classify_illustration(
        f"{raw.get('headline', '')} {nar}",
        topic=topic,
        preferred=raw.get("illustration"),
    )
    scene_setting = _classify_scene_setting(
        f"{raw.get('headline', '')} {nar}",
        topic=topic,
        illustration=illus,
        layout=layout,
        idx=idx,
        total_beats=total_beats,
        preferred=raw.get("scene_setting"),
    )
    country_tag = str(raw.get("country_tag") or _detect_country_tag(nar, topic=topic)).strip().upper()[:22]
    transition = raw.get("transition", "slide_left")
    if transition not in VALID_TRANSITIONS:
        transition = "slide_left"
    sfx = raw.get("sfx", "pop")
    if sfx not in VALID_SFX:
        sfx = "pop"

    headline = str(raw.get("headline") or f"BAGIAN {idx + 1}").strip().upper()[:42]
    subtext = str(raw.get("subtext") or "").strip()[:60]

    callouts = raw.get("callouts")
    if not isinstance(callouts, list):
        callouts = []
    callouts = [str(c).strip()[:24] for c in callouts if str(c).strip()][:3]

    flow_nodes = raw.get("flow_nodes")
    if not isinstance(flow_nodes, list) or len(flow_nodes) < 2:
        flow_nodes = ["Input Awal", "Proses Inti", "Hasil Akhir"]
    flow_nodes = [str(n).strip()[:22] for n in flow_nodes[:3]]

    steps = raw.get("steps")
    if not isinstance(steps, list) or len(steps) < 2:
        steps = ["Langkah 1: Pemicu awal", "Langkah 2: Proses utama", "Langkah 3: Hasil akhir"]
    steps = [str(s).strip()[:44] for s in steps[:3]]

    c_left = raw.get("compare_left") if isinstance(raw.get("compare_left"), dict) else {}
    c_right = raw.get("compare_right") if isinstance(raw.get("compare_right"), dict) else {}
    compare_left = {
        "label": str(c_left.get("label") or "MITOS").strip().upper()[:14],
        "text": str(c_left.get("text") or "Anggapan umum keliru").strip()[:48],
    }
    compare_right = {
        "label": str(c_right.get("label") or "FAKTA").strip().upper()[:14],
        "text": str(c_right.get("text") or "Penjelasan ilmiah nyata").strip()[:48],
    }

    stat_value = str(raw.get("stat_value") or "100%").strip()[:12]
    stat_unit = str(raw.get("stat_unit") or "fakta kunci").strip()[:48]
    mood = raw.get("character_mood", "curious")
    if mood not in ("curious", "shocked", "eureka", "thinking", "happy", "explaining", "travel"):
        mood = "curious"
    action_scene = _classify_action_scene(
        f"{headline} {nar}",
        topic=topic,
        illustration=illus,
        layout=layout,
        idx=idx,
        preferred=raw.get("action_scene"),
    )
    speaker = raw.get("speaker")
    if speaker not in ("narrator", "momo"):
        speaker = "momo" if (idx == 0 or nar.endswith(("?", "!"))) else "narrator"

    beat_out: dict[str, Any] = {
        "beatId": int(raw.get("beat_id", idx + 1)),
        "startSec": round(start_sec, 3),
        "endSec": round(end_sec, 3),
        "narrationSegment": nar,
        "layout": layout,
        "illustration": illus,
        "sceneSetting": scene_setting,
        "countryTag": country_tag,
        "headline": headline,
        "subtext": subtext,
        "callouts": callouts,
        "flowNodes": flow_nodes,
        "steps": steps,
        "compareLeft": compare_left,
        "compareRight": compare_right,
        "statValue": stat_value,
        "statUnit": stat_unit,
        "characterMood": mood,
        "transition": transition,
        "sfx": sfx,
        "speaker": speaker,
    }
    if action_scene:
        beat_out["actionScene"] = action_scene
    return beat_out


def build_explainer_props(draft: dict, word_timings: list[dict], audio_duration_sec: float) -> dict:
    """Bangun JSON props lengkap dan tervalidasi untuk komposisi Remotion `ExplainerShort`."""
    script_data = draft.get("script_data", {})
    topic = draft.get("topic") or draft.get("title") or "Sains Sehari-hari"
    title = draft.get("title") or topic
    script_text = script_data.get("script") or ""

    theme = _classify_theme(topic, preferred=script_data.get("theme"))
    raw_beats = script_data.get("beats")
    if not isinstance(raw_beats, list) or len(raw_beats) < 3:
        raw_beats = _auto_choreograph_from_script(script_text, topic=topic, title=title)

    total_duration = round(max(3.0, float(audio_duration_sec) + 0.45), 3)
    ranges = _align_beats_to_word_timings(raw_beats, word_timings, total_duration)

    beats: list[dict] = []
    sfx_events: list[dict] = []
    total_beats = len(raw_beats)
    for idx, (raw_b, (s_t, e_t)) in enumerate(zip(raw_beats, ranges)):
        clean_b = _sanitize_beat(raw_b, idx, s_t, e_t, topic=topic, total_beats=total_beats)
        beats.append(clean_b)
        if clean_b["sfx"] != "none":
            sfx_events.append({
                "timeSec": round(s_t + (0.02 if idx == 0 else 0.0), 3),
                "type": clean_b["sfx"],
            })

    captions = group_words_into_captions(word_timings, max_chars=19, max_words=3)

    return {
        "title": title,
        "topic": topic,
        "theme": theme,
        "fps": 30,
        "width": 1080,
        "height": 1920,
        "durationSec": total_duration,
        "beats": beats,
        "captions": captions,
        "sfxEvents": sfx_events,
    }
