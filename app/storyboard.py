"""Generator Prompt Visual & Storyboard cerdas untuk Video AI & Motion Graphics.
Mendukung sinkronisasi dari `beats` (Style 6 Motion Graphics 2D) maupun tool video AI eksternal.
"""

import re
import textwrap

from .video import ANIMATION_STYLES, visual_prompt_for_style

HASHTAGS = ["#pengetahuan", "#kenapa", "#faktaunik", "#shorts", "#belajar", "#sainspopuler"]


def _get_contextual_settings(topic: str) -> list[tuple[str, str, str]]:
    """Dapatkan latar tempat, objek, dan aksi yang relevan dengan topik."""
    t = topic.lower()

    if "kucing" in t:
        return [
            ("cozy Indonesian living room", "curious domestic cat staring cautiously at a bowl of splashing water", "Kenapa kucing takut air?"),
            ("macro close-up of cat fur fibers", "water droplets soaking deep into dense cat undercoat weighing it down", "Bulu kucing cepat menyerap air"),
            ("desert habitat illustration of ancient wildcat", "showing arid Middle Eastern desert ancestry where swimming was unnecessary", "Nenek moyang dari gurun kering"),
            ("happy dry cat wrapped in warm towel", "cat grooming comfortably inside cozy home", "Bukan benci, cuma nggak nyaman!"),
        ]
    elif any(k in t for k in ["otak", "lupa", "pintu", "doorway"]):
        return [
            ("modern Indonesian house doorway", "person stepping across a glowing doorframe and pausing in confusion", "Lupa pas lewat pintu?"),
            ("stylized brain neural network diagram", "showing Event Boundary separating room A and room B memory folders", "Efek Batas Peristiwa (Doorway Effect)"),
            ("cross-section of working memory archive", "old room context sliding into background folder as new room loads", "Otak reset konteks tiap pindah ruang"),
            ("person stepping back into previous room", "lightbulb moment recalling the forgotten item instantly", "Coba balik lagi ke ruangan awal!"),
        ]
    elif any(k in t for k in ["burung hantu", "owl", "270"]):
        return [
            ("moonlit Indonesian tropical forest branch", "owl calmly rotating its head smoothly sideways toward camera", "Kok leher burung hantu bisa mutar 270°?"),
            ("anatomical cross-section of owl tubular eyes", "showing elongated fixed eye tubes inside skull contrasted with 14 flexible neck vertebrae", "14 ruas leher & mata tabung"),
            ("detailed blood vessel diagram in owl neck", "wide bone cavities 10x larger than carotid arteries plus blood reservoir pouches", "Ada kantung cadangan darah!"),
            ("owl perched alertly in night canopy", "sharp night vision scanning forest smoothly without strain", "Bukan 360°, tapi 270° super aman!"),
        ]
    elif any(k in t for k in ["semut", "dapur"]):
        return [
            ("bright Indonesian kitchen counter", "line of tiny ants marching along a neat pheromone trail", "Kenapa semut selalu baris rapi?"),
            ("macro close-up of ant antennae and scent trail", "natural kitchen scent compounds disrupting chemical pheromone markers", "Aroma dapur memutus jejak feromon"),
            ("micro-view of citrus and vinegar molecules", "creating an invisible natural barrier without harsh toxic spray", "Penghalang alami ramah rumah"),
            ("sparkling clean Indonesian kitchen", "tidy kitchen counter completely free of ant trails", "Bersih tuntas pakai bahan dapur!"),
        ]
    elif any(k in t for k in ["kloset", "wc", "septic", "saluran pipa", "leher angsa"]):
        return [
            ("modern Indonesian home bathroom", "toilet bowl with clean water standing at the bottom, warm indoor lighting", "Kenapa air kloset sengaja disisain?"),
            ("transparent cutaway view of Indonesian bathroom plumbing", "technical 3D cutaway showing the S-trap pipe with water barrier sealing sewer gases, glowing blue arrows", "Ada segel air di leher angsa"),
            ("detailed cross-section of S-trap pipe", "showing foul sewer odor and pests being completely blocked by the water trap", "Menahan gas beracun & serangga"),
            ("clean bright Indonesian bathroom", "tidy modern bathroom interior, gleaming ceramic toilet, fresh and odor-free atmosphere", "Bukan rusak, ini segel pengaman!"),
        ]
    elif any(k in t for k in ["aspal", "jalan", "crane", "mesin", "mobil", "bensin"]):
        return [
            ("busy Indonesian city street in Jakarta", "freshly paved asphalt road showing undulating wavy surface under bright noon sun", "Kenapa aspal bisa bergelombang?"),
            ("cross-section cutaway of asphalt layers and road foundation", "heavy truck braking at traffic light, showing shear stress and aggregate deformation in the asphalt mix", "Tekanan roda & panas matahari"),
            ("macro close-up of bitumen binder and stone aggregate", "showing visco-elastic movement under intense heat and continuous axle loads", "Aspal melunak di suhu panas"),
            ("smooth Indonesian highway at sunset", "modern well-compacted road with clean markings and smooth vehicle traffic flow", "Kuncinya ada di pondasi batu!"),
        ]
    elif any(k in t for k in ["pesawat", "langit", "udara"]):
        return [
            ("passenger window view of commercial airplane", "flying smoothly above fluffy clouds in blue sky, peaceful atmosphere", "Kenapa pesawat terasa diam di udara?"),
            ("split view of airplane cockpit and horizon", "showing relative motion concept, lack of visual reference points compared to ground speed", "Tidak ada patokan visual"),
            ("physics diagram animation inside airplane cabin", "showing inertia, constant velocity motion, smooth airflow over wing aerodynamics", "Hukum inersia & kecepatan relatif"),
            ("airplane descending smoothly toward airport runway", "golden hour lighting, passenger looking out smiling in awe", "Tubuh kita cuma merasakan akselerasi!"),
        ]
    else:
        return [
            ("Indonesian everyday living room or desk", f"focusing on {topic}, curious expression, natural daylight", "Pernah kepikiran hal ini?"),
            ("detailed technical 3D cutaway", f"revealing the internal mechanism and scientific layers of {topic}, glowing diagram lines", "Lihat mekanisme rahasianya"),
            ("macro scientific close-up", f"demonstrating the core scientific reaction and hidden physics of {topic}", "Ini bagian yang membalik dugaan!"),
            ("complete object operating perfectly", "everything functioning harmoniously in everyday Indonesian setting", "Sains di balik benda sehari-hari!"),
        ]


def make_scenes(draft: dict, style: int = 6) -> list[dict]:
    """Buat 4 scene terstruktur dari AI scenes, beats, atau generator kontekstual."""
    script_data = draft.get("script_data", {})
    topic = draft.get("topic", "")
    hook = script_data.get("hook", draft.get("title", ""))
    style_info = ANIMATION_STYLES.get(int(style), ANIMATION_STYLES.get(6, ANIMATION_STYLES[1]))
    style_name = style_info["name"]

    # 1. Jika AI sudah menghasilkan scenes spesifik
    ai_scenes = script_data.get("scenes")
    if isinstance(ai_scenes, list) and len(ai_scenes) >= 4:
        formatted = []
        for s in ai_scenes[:4]:
            scene_num = s.get("scene", len(formatted) + 1)
            duration = s.get("duration_seconds", 10 if scene_num in (2, 3) else 4)
            visual_prompt = s.get("visual_prompt", "")
            enhanced_prompt = visual_prompt_for_style(style, s.get("subject", "Indonesian setting"), visual_prompt)
            formatted.append({
                "scene": scene_num,
                "duration_seconds": duration,
                "animation_style": style,
                "animation_style_name": style_name,
                "setting": s.get("subject", "Indonesian setting"),
                "visual_prompt": enhanced_prompt,
                "on_screen_text": s.get("on_screen_text", hook if scene_num == 1 else ""),
                "narration": s.get("action", ""),
            })
        return formatted

    # 2. Jika AI menghasilkan `beats` (Style 6 Motion Graphics), turunkan 4 scene ringkas
    ai_beats = script_data.get("beats")
    if isinstance(ai_beats, list) and len(ai_beats) >= 4:
        picks = [0, len(ai_beats) // 3, (2 * len(ai_beats)) // 3, len(ai_beats) - 1]
        durations = [3, 12, 12, 6]
        formatted = []
        for idx, b_idx in enumerate(picks):
            b = ai_beats[b_idx]
            illus = b.get("illustration", "brain_network")
            headline = b.get("headline", f"Scene {idx + 1}")
            nar = b.get("narration_segment", "")
            formatted.append({
                "scene": idx + 1,
                "duration_seconds": durations[idx],
                "animation_style": style,
                "animation_style_name": style_name,
                "setting": f"{illus} ({b.get('layout', 'illustrated_concept')})",
                "visual_prompt": visual_prompt_for_style(style, illus, f"{headline}: {nar}"),
                "on_screen_text": headline,
                "narration": nar,
            })
        return formatted

    # 3. Fallback kontekstual
    context_scenes = _get_contextual_settings(topic)
    durations = [3, 15, 15, 7]
    scenes = []

    for i, (setting, action_desc, default_screen_text) in enumerate(context_scenes):
        scene_num = i + 1
        screen_text = hook if scene_num == 1 else (script_data.get("closing", default_screen_text) if scene_num == 4 else default_screen_text)
        prompt = visual_prompt_for_style(style, setting, action_desc)

        scenes.append({
            "scene": scene_num,
            "duration_seconds": durations[i],
            "animation_style": style,
            "animation_style_name": style_name,
            "setting": setting,
            "visual_prompt": prompt,
            "on_screen_text": screen_text,
            "narration": screen_text,
        })

    return scenes


def generate_prompt_markdown(draft: dict) -> str:
    """Hasilkan panduan prompt siap copy-paste untuk generator AI video (Kling, Runway, Midjourney)."""
    title = draft.get("title", "")
    scenes = draft.get("scenes", [])
    style = draft.get("animation_style", 6)
    style_info = ANIMATION_STYLES.get(int(style), ANIMATION_STYLES[1])

    md = [
        f"# PANDUAN PROMPT VIDEO AI: {title}",
        f"**Gaya Visual:** Opsi {style} — {style_info['name']}",
        f"**Rekomendasi Tool AI:** Remotion 1080p Motion Graphics (Bawaan) atau Kling/Runway\n",
        "---",
        "## PROMPT PER SCENE:\n",
    ]

    for s in scenes:
        md.append(f"### SCENE {s['scene']} ({s['duration_seconds']} Detik)")
        md.append(f"- **Teks Layar:** \"{s['on_screen_text']}\"")
        md.append(f"- **Latar Tempat:** {s.get('setting', '-')}")
        md.append("- **Prompt AI (Copy-Paste ke Kling/Runway/Luma):**")
        md.append(f"```text\n{s['visual_prompt']}\n```\n")

    return "\n".join(md)


_TOPIC_TAGS: list[tuple[tuple[str, ...], list[str]]] = [
    (("jepang", "japan", "tokyo"), ["#jepang", "#budayajepang", "#japan"]),
    (("indonesia", "nusantara", "pulau", "jawa", "bali"), ["#indonesia", "#nusantara", "#wonderfulindonesia"]),
    (("mesir", "piramida", "eropa", "negara", "dunia", "korea", "china", "amerika", "arab"),
     ["#negaradunia", "#faktadunia", "#jelajahdunia"]),
    (("otak", "lupa", "psikologi", "mimpi", "pikiran", "memori"), ["#psikologi", "#faktaotak", "#neurosains"]),
    (("sejarah", "kerajaan", "perang", "kuno", "legenda", "cerita", "dongeng"),
     ["#sejarah", "#ceritasejarah", "#dongeng"]),
    (("hewan", "kucing", "anjing", "burung", "ikan", "alam", "hutan", "laut"),
     ["#hewanunik", "#faktaalam", "#duniahewan"]),
    (("air", "listrik", "fisika", "kimia", "planet", "bumi", "matahari", "luar angkasa", "bulan"),
     ["#sains", "#fisika", "#astronomi"]),
    (("uang", "bisnis", "ekonomi", "harga", "kaya"), ["#ekonomi", "#finansial", "#bisnis"]),
]
_EVERGREEN_TAGS = ["#shorts", "#faktaunik", "#pengetahuan", "#kenapa", "#belajar", "#edukasi"]


def _smart_hashtags(topic: str, title: str = "", limit: int = 10) -> list[str]:
    """Gabungkan hashtag evergreen + hashtag spesifik topik (tanpa duplikat)."""
    text = f"{topic} {title}".lower()
    tags: list[str] = []
    for keys, topic_tags in _TOPIC_TAGS:
        if any(k in text for k in keys):
            tags.extend(topic_tags)
    tags.extend(_EVERGREEN_TAGS)
    if not any(t in tags for t in ("#sains",)):
        tags.append("#sainspopuler")
    seen: set[str] = set()
    out: list[str] = []
    for t in tags:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out[:limit]


def generate_ab_titles(draft: dict) -> list[str]:
    """3 variasi judul SEO click-worthy (≤ 95 karakter) untuk A/B testing thumbnail/judul."""
    raw_title = (draft.get("title") or draft.get("topic") or "Fakta Unik").strip()
    title = raw_title.rstrip("?!.")
    end_mark = "?" if raw_title.endswith("?") else "!"
    topic = (draft.get("topic") or title).strip().rstrip("?!.")
    hook = (draft.get("script_data", {}).get("hook") or "").strip()
    core = topic[0].upper() + topic[1:] if topic else title
    variants = [
        f"{title}{end_mark} 🤯",
        f"Ternyata Ini Alasannya! {core} #shorts",
        f"99% Orang Belum Tahu: {core}",
    ]
    if hook and len(hook) <= 80:
        variants[2] = f"{hook.rstrip('?!.')}? Jawabannya Mengejutkan!"
    out: list[str] = []
    for v in variants:
        v = re.sub(r"\s+", " ", v).replace("??", "?").strip()
        out.append(textwrap.shorten(v, width=95, placeholder="…"))
    return out


def captions_for_platform(draft: dict, platform: str) -> str:
    """Hasilkan caption optimal per platform media sosial (hashtag pintar per topik)."""
    title = draft.get("title", "")
    topic = draft.get("topic", "") or title
    hook = draft.get("script_data", {}).get("hook", "")
    facts = draft.get("script_data", {}).get("facts", [])
    facts_str = "\n".join(f"• {f}" for f in facts[:3]) if facts else ""
    tags = _smart_hashtags(topic, title)
    tag_str = " ".join(tags)

    base = f"{title}\n\n{hook}"
    if facts_str:
        base += f"\n\nFakta menarik:\n{facts_str}"

    if platform == "threads":
        return textwrap.shorten(f"{title}\n\n{hook}\n\n{' '.join(tags[:3])}", width=500, placeholder="…")
    if platform == "x":
        return textwrap.shorten(f"{title}\n\n{hook} {' '.join(tags[:2])}", width=280, placeholder="…")
    if platform == "tiktok":
        return f"{title} 🤯 {hook}\n\nTulis jawabanmu di komentar! 👇\n\n{' '.join(tags[:8])}"[:2200]
    if platform == "youtube":
        return (
            f"{title}\n\n{base}\n\nSimak penjelasannya sampai selesai! "
            f"Subscribe untuk fakta unik setiap hari 🔔\n\n{tag_str}"
        )
    if platform == "instagram":
        return f"{base}\n\n💾 Simpan & bagikan ke temanmu yang suka fakta unik!\n.\n.\n{tag_str}"
    if platform == "facebook":
        return f"{base}\n\nBagikan kalau kamu baru tahu! 👍\n\n{' '.join(tags[:6])}"
    return f"{base}\n\n{tag_str}"
