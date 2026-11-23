"""Template naskah, skema beat koreografi animasi 2D, dan kurasi demo Shorts edukasi."""

VALID_THEMES = [
    "doraemon_day",
    "world_atlas",
    "storybook_warm",
    "cosmos",
    "bio_lab",
    "engineering",
    "vox_editorial",
    "sunset_pop",
    "nature_earth",
]

VALID_LAYOUTS = [
    "hook_burst",
    "illustrated_concept",
    "cutaway_diagram",
    "split_comparison",
    "big_stat",
    "process_steps",
    "character_reaction",
    "twist_reveal",
    "loop_outro",
    "world_spotlight",
    "story_panel",
]

VALID_SCENE_SETTINGS = [
    "sunny_neighborhood",
    "cozy_home_room",
    "kitchen_day",
    "world_sky_map",
    "country_japan",
    "country_indonesia",
    "country_europe",
    "country_egypt",
    "country_city",
    "story_parchment",
    "nature_meadow",
    "science_atelier",
    "sunset_hill",
    "starry_night",
]

VALID_ILLUSTRATIONS = [
    "brain_network",
    "doorway_portal",
    "memory_folders",
    "character_curious",
    "character_eureka",
    "character_shocked",
    "character_thinking",
    "character_happy",
    "water_pipe_trap",
    "asphalt_road",
    "airplane_sky",
    "ac_airflow",
    "ice_sublimation",
    "cat_water",
    "owl_rotate",
    "ant_colony",
    "clock_time",
    "fire_heat",
    "microscope_cells",
    "dna_helix",
    "heart_pulse",
    "eye_lens",
    "water_molecule",
    "atom_energy",
    "lightbulb_idea",
    "planet_cosmos",
    "lightning_storm",
    "battery_energy",
    "money_chart",
    "magnifier_clue",
    "warning_shield",
    "gear_mechanism",
    "smartphone_signal",
    "sound_wave",
    "rocket_launch",
    "world_globe_travel",
    "country_flag_card",
    "japan_landmark",
    "indonesia_archipelago",
    "europe_landmark",
    "egypt_pyramid",
    "ancient_history_scroll",
    "storybook_castle",
    "ocean_ship_voyage",
    "city_street_life",
    "mountain_volcano",
    "magic_pocket_gadget",
]

VALID_TRANSITIONS = [
    "zoom_in",
    "slide_left",
    "wipe_up",
    "flash_cut",
    "scale_pop",
]

VALID_SFX = ["impact", "whoosh", "pop", "reveal", "tick", "boing", "sparkle", "none"]

SYSTEM_PROMPT = f"""Kamu adalah Showrunner & Penulis Naskah Shorts Animasi 2D Keluarga berbahasa Indonesia (hangat, akrab, cocok untuk anak dan dewasa seperti serial Doraemon & edukasi keliling dunia).
Topik bisa berupa sains sehari-hari, negara & budaya dunia, geografi, sejarah, alam, atau cerita penuh makna.
Tugasmu menulis naskah yang bikin penonton betah menonton sampai habis AND menyusun koreografi visual 8-10 beat animasi 2D cel-shaded lengkap dengan latar dunia penuh!

ATURAN NASKAH (95-130 kata, durasi 30-42 detik dengan gaya bercerita cepat, santai, lisan & akrab):
1. HOOK (0-3 detik): Langsung ajak penonton penasaran lewat pertanyaan seru atau situasi sehari-hari yang akrab untuk anak & dewasa ("Eh, kok...", "Hah, kok bisa...").
2. PENJELASAN NYATA & HIDUP: Jelaskan fakta sains, geografi negara, sejarah, atau cerita dengan perumpamaan sederhana yang mudah dibayangkan (hindari bahasa baku buku teks dan hindari kata serapan asing yang bikin pelafalan terdengar aneh).
3. TWIST / RAHASIA MENGEJUTKAN: Satu fakta spesifik (lebih bagus jika ada angka, budaya unik, atau mekanisme tak terduga) yang bikin penonton bilang "Wah, pantesan!".
4. SEAMLESS LOOP PENUTUP: Kalimat penutup yang hangat, cepat, mengundang diskusi di komentar, atau menyambung halus kembali ke hook awal.
5. BAHASA: Bahasa Indonesia lisan yang ringan, cepat, ceria, dan ekspresif ("Bayangin deh...", "Gokilnya...", "Soalnya...", "Uniknya lagi...", "Pantesan...").

ATURAN KOREOGRAFI VISUAL (`beats`):
- Bagi `script` secara BERURUTAN dan UTUH menjadi 8 sampai 10 beat (`narration_segment`). Gabungan semua `narration_segment` HARUS mencakup seluruh isi `script` tanpa melompat atau terbalik.
- Pilih `theme` yang paling cocok dari: {VALID_THEMES} (gunakan `doraemon_day` untuk sehari-hari/sains keluarga, `world_atlas` untuk negara/dunia/geografi, `storybook_warm` untuk cerita/sejarah).
- Pilih `layout` dari: {VALID_LAYOUTS}
  * Beat 1 WAJIB `hook_burst`
  * Beat terakhir WAJIB `loop_outro`
  * Beat twist WAJIB `twist_reveal`
  * Di tengah, variasikan `world_spotlight` (untuk negara/wisata/peta), `story_panel` (panel komik bercerita bersama maskot Momo), `character_reaction`, `illustrated_concept`, `cutaway_diagram`, `split_comparison`, `big_stat`, `process_steps` — JANGAN pakai layout yang sama dua kali berturut-turut!
- Pilih `scene_setting` untuk SETIAP beat agar latar dunia anime selalu berganti segar dari: {VALID_SCENE_SETTINGS} (gunakan `sunset_hill` untuk `loop_outro` agar terasa hangat & nostalgik).
- Pilih `illustration` yang paling relevan dari daftar persis ini: {VALID_ILLUSTRATIONS}
- Isi field khusus sesuai `layout`:
  * Semua beat: `headline` (2-5 kata Bahasa Indonesia padat & ramah), `subtext` (opsional maks 52 karakter), `country_tag` (opsional nama negara/wilayah mis. "JEPANG", "INDONESIA", "DUNIA").
  * `illustrated_concept`: `callouts` berisi 2-3 label singkat maks 22 karakter.
  * `cutaway_diagram`: `flow_nodes` berisi 3 label tahap singkat (mis. ["Input Visual", "Batas Pintu", "Reset Memori"]).
  * `split_comparison`: `compare_left` ({{"label": "MITOS", "text": "..."}}) dan `compare_right` ({{"label": "FAKTA", "text": "..."}}).
  * `big_stat`: `stat_value` (mis. "3x", "99%", "17.000+") dan `stat_unit` (mis. "lebih mudah lupa").
  * `process_steps`: `steps` berisi tepat 3 langkah singkat maks 38 karakter per langkah.
  * `character_mood`: pilih ekspresi maskot Momo dari `"curious" | "shocked" | "eureka" | "thinking" | "happy" | "explaining" | "travel"`.
- Pilih `transition` dari {VALID_TRANSITIONS} dan `sfx` dari {VALID_SFX}.

Kembalikan HANYA JSON valid tanpa teks pengantar dan tanpa blok pemikiran:
{{
  "theme": "doraemon_day",
  "hook": "Kalimat hook pembuka 0-3 detik",
  "script": "Naskah lengkap dari awal sampai kalimat penutup",
  "facts": ["fakta spesifik 1", "fakta spesifik 2", "fakta spesifik 3"],
  "twist": "Satu fakta pembalik dugaan",
  "closing": "Kalimat penutup loop",
  "beats": [
    {{
      "beat_id": 1,
      "narration_segment": "Potongan naskah tepat untuk beat 1",
      "layout": "hook_burst",
      "scene_setting": "cozy_home_room",
      "illustration": "doorway_portal",
      "character_mood": "curious",
      "headline": "LUPA SAAT LEWAT PINTU?",
      "subtext": "Bukan pikun, ini cara kerja otak!",
      "callouts": [],
      "transition": "zoom_in",
      "sfx": "impact"
    }}
  ]
}}
"""

USER_PROMPT = """Buatkan naskah Shorts animasi 2D keluarga (cocok untuk anak & dewasa) dan koreografi 8-10 beat dunia anime lengkap untuk:
Topik: {topic}
Judul layar: {title}
Gaya visual: {style_name}

Pastikan 100% fakta akurat, bahasa Indonesia lisan yang hangat dan ekspresif, variasi scene_setting dan layout yang kaya di tiap beat, serta seluruh `narration_segment` di `beats` menyusun `script` secara utuh berurutan."""


def _normalize_question_topic(topic: str) -> str:
    """Bersihkan topik agar tidak pernah terjadi pengulangan 'Kenapa kenapa ...'."""
    t = " ".join(topic.strip().split())
    if not t:
        return "Kenapa fenomena sehari-hari ini bisa terjadi?"
    low = t.lower()
    if low.startswith(("kenapa ", "mengapa ", "bagaimana ", "cara ", "apa ", "kapan ", "siapa ", "fakta ", "benarkah ")):
        return t if t.endswith(("?", "!")) else f"{t}?"
    return f"Kenapa {t[0].lower() + t[1:] if len(t) > 1 else t.lower()}?"


def _finalize_curated(
    theme: str,
    hook: str,
    facts: list[str],
    twist: str,
    beats: list[dict],
) -> dict:
    """Bangun dict script_data lengkap dengan script terangkai persis dari beats."""
    script = " ".join(b["narration_segment"].strip() for b in beats if b.get("narration_segment")).strip()
    closing = beats[-1]["narration_segment"].strip() if beats else ""
    scenes = []
    for idx, b in enumerate(beats[:4], 1):
        scenes.append({
            "scene": idx,
            "duration_seconds": 4 if idx in (1, 4) else 12,
            "subject": b.get("headline", "Ilustrasi Sains"),
            "action": b.get("narration_segment", ""),
            "visual_prompt": f"Flat 2D vector motion graphics ({b.get('illustration', 'brain_network')}): {b.get('headline', '')}",
            "on_screen_text": b.get("headline", ""),
        })
    return {
        "theme": theme,
        "hook": hook,
        "script": script,
        "facts": facts,
        "twist": twist,
        "closing": closing,
        "beats": beats,
        "scenes": scenes,
    }


def _curated_doorway_effect() -> dict:
    hook = "Pernah jalan ke dapur mau ambil sesuatu, pas lewat pintu malah lupa total?"
    beats = [
        {
            "beat_id": 1,
            "narration_segment": hook,
            "layout": "hook_burst",
            "scene_setting": "kitchen_day",
            "action_scene": "brain_doorway_portal",
            "illustration": "doorway_portal",
            "character_mood": "curious",
            "speaker": "momo",
            "headline": "LUPA PAS LEWAT PINTU?",
            "subtext": "Hampir semua orang pernah mengalaminya!",
            "transition": "zoom_in",
            "sfx": "boing",
        },
        {
            "beat_id": 2,
            "narration_segment": "Tenang, itu bukan tanda kamu mulai pikun!",
            "layout": "character_reaction",
            "scene_setting": "cozy_home_room",
            "action_scene": "brain_doorway_portal",
            "illustration": "character_curious",
            "character_mood": "curious",
            "speaker": "narrator",
            "headline": "BUKAN TANDA PIKUN!",
            "subtext": "Kata Momo, ini trik pintar di otak kita",
            "transition": "slide_left",
            "sfx": "pop",
        },
        {
            "beat_id": 3,
            "narration_segment": "Dalam psikologi kognitif, fenomena ini disebut Doorway Effect atau Event Boundary.",
            "layout": "illustrated_concept",
            "scene_setting": "science_atelier",
            "action_scene": "brain_doorway_portal",
            "illustration": "brain_network",
            "character_mood": "explaining",
            "speaker": "narrator",
            "headline": "THE DOORWAY EFFECT",
            "subtext": "Batas peristiwa di memori kerja",
            "callouts": ["Korteks Prefrontal", "Event Boundary", "Batas Ruangan"],
            "transition": "scale_pop",
            "sfx": "whoosh",
        },
        {
            "beat_id": 4,
            "narration_segment": "Otak kita tidak merekam hidup seperti video panjang, melainkan menyimpannya per bab berdasarkan ruangan.",
            "layout": "cutaway_diagram",
            "scene_setting": "story_parchment",
            "action_scene": "brain_doorway_portal",
            "illustration": "memory_folders",
            "character_mood": "explaining",
            "speaker": "momo",
            "headline": "OTAK SIMPAN PER BAB",
            "subtext": "Setiap ruangan dianggap satu folder baru",
            "flow_nodes": ["Ruang Tamu", "Lewat Pintu", "Folder Baru"],
            "transition": "slide_left",
            "sfx": "pop",
        },
        {
            "beat_id": 5,
            "narration_segment": "Begitu kamu melangkahi pintu, otak menganggap bab lama sudah selesai lalu langsung mengarsipkan memori ruangan sebelumnya.",
            "layout": "process_steps",
            "scene_setting": "cozy_home_room",
            "action_scene": "brain_doorway_portal",
            "illustration": "doorway_portal",
            "character_mood": "thinking",
            "speaker": "narrator",
            "headline": "PROSES RESET MEMORI",
            "steps": [
                "Niat dibuat di ruang pertama",
                "Pintu memicu sinyal ganti konteks",
                "Memori lama diarsipkan ke belakang",
            ],
            "transition": "wipe_up",
            "sfx": "whoosh",
        },
        {
            "beat_id": 6,
            "narration_segment": "Jadi bukan karena kapasitas otakmu penuh, melainkan fitur bersih-bersih otomatis biar fokusmu tidak penuh sampah informasi lama.",
            "layout": "split_comparison",
            "scene_setting": "sunny_neighborhood",
            "action_scene": "brain_doorway_portal",
            "illustration": "warning_shield",
            "speaker": "narrator",
            "headline": "MITOS VS FAKTA OTAK",
            "compare_left": {"label": "MITOS", "text": "Otak lemah atau mulai pelupa"},
            "compare_right": {"label": "FAKTA", "text": "Fitur efisiensi bersihkan fokus"},
            "transition": "slide_left",
            "sfx": "pop",
        },
        {
            "beat_id": 7,
            "narration_segment": "Riset Universitas Notre Dame bahkan membuktikan orang bisa tiga kali lebih sering lupa setelah melewati pintu dibanding berjalan di ruangan yang sama.",
            "layout": "big_stat",
            "scene_setting": "science_atelier",
            "action_scene": "brain_doorway_portal",
            "illustration": "magnifier_clue",
            "character_mood": "shocked",
            "speaker": "momo",
            "headline": "RISET NOTRE DAME",
            "stat_value": "3x",
            "stat_unit": "lebih mudah lupa saat melewati pintu",
            "transition": "scale_pop",
            "sfx": "tick",
        },
        {
            "beat_id": 8,
            "narration_segment": "Uniknya, kalau kamu balik lagi ke ruangan asal, memori yang terarsip tadi sering langsung muncul lagi seketika!",
            "layout": "twist_reveal",
            "scene_setting": "cozy_home_room",
            "action_scene": "brain_doorway_portal",
            "illustration": "character_eureka",
            "character_mood": "eureka",
            "speaker": "momo",
            "headline": "TRIK BALIK RUANGAN",
            "subtext": "Suasana ruang lama langsung panggil ingatan!",
            "transition": "flash_cut",
            "sfx": "sparkle",
        },
        {
            "beat_id": 9,
            "narration_segment": "Nah, itulah rahasia di balik pertanyaan...",
            "layout": "loop_outro",
            "scene_setting": "sunset_hill",
            "action_scene": "brain_doorway_portal",
            "illustration": "character_happy",
            "character_mood": "happy",
            "speaker": "narrator",
            "headline": "PERNAH ALAMI JUGA?",
            "subtext": "Tulis pengalaman lucumu di komentar ya!",
            "transition": "zoom_in",
            "sfx": "pop",
        },
    ]
    return _finalize_curated(
        theme="doraemon_day",
        hook=hook,
        facts=[
            "Dikenal sebagai Doorway Effect atau Event Boundary dalam psikologi kognitif.",
            "Penelitian Gabriel Radvansky (University of Notre Dame) menunjukkan pelupaan naik hingga 3x saat melewati pintu.",
            "Kembali ke ruangan awal memicu konteks visual yang memulihkan memori kerja.",
        ],
        twist="Otak sengaja mengarsipkan memori ruangan lama untuk membersihkan ruang fokus di ruangan baru.",
        beats=beats,
    )


def _curated_toilet_water_seal() -> dict:
    hook = "Kenapa air di dasar mangkuk kloset selalu disisain dan nggak pernah habis tersedot?"
    beats = [
        {
            "beat_id": 1,
            "narration_segment": hook,
            "layout": "hook_burst",
            "illustration": "water_pipe_trap",
            "headline": "KENAPA AIR KLOSET SISA?",
            "subtext": "Bukan mampet, ini desain rekayasa cerdas!",
            "transition": "zoom_in",
            "sfx": "impact",
        },
        {
            "beat_id": 2,
            "narration_segment": "Banyak yang mengira itu cuma sisa air siraman yang gagal turun.",
            "layout": "split_comparison",
            "illustration": "character_curious",
            "headline": "MITOS VS TEKNIK SIPIL",
            "compare_left": {"label": "MITOS", "text": "Sisa air karena saluran kurang lancar"},
            "compare_right": {"label": "FAKTA", "text": "Segel air kedap udara pelindung rumah"},
            "transition": "slide_left",
            "sfx": "pop",
        },
        {
            "beat_id": 3,
            "narration_segment": "Padahal di balik kloset, ada pipa melengkung berbentuk huruf S yang disebut leher angsa atau P-trap.",
            "layout": "cutaway_diagram",
            "illustration": "water_pipe_trap",
            "headline": "PIPA LEHER ANGSA",
            "subtext": "Lengkungan menahan air tetap terperangkap",
            "flow_nodes": ["Air Bersih", "Segel P-Trap", "Pipa Septic"],
            "transition": "scale_pop",
            "sfx": "whoosh",
        },
        {
            "beat_id": 4,
            "narration_segment": "Genangan air di lengkungan ini bekerja sebagai katup hidrolik kedap udara sepanjang waktu.",
            "layout": "illustrated_concept",
            "illustration": "warning_shield",
            "headline": "SEGEL HIDROLIK 24 JAM",
            "callouts": ["Blokir Gas Metana", "Tahan Bau Got", "Cegah Serangga"],
            "transition": "wipe_up",
            "sfx": "pop",
        },
        {
            "beat_id": 5,
            "narration_segment": "Tanpa segel air ini, gas beracun seperti hidrogen sulfida dan metana dari septic tank bisa bebas naik ke kamar mandi.",
            "layout": "process_steps",
            "illustration": "water_molecule",
            "headline": "CARA KERJA WATER SEAL",
            "steps": [
                "Siraman mendorong kotoran melewati puncak S",
                "Air bersih terakhir berhenti di cekungan bawah",
                "Gas bau & kecoa tertahan rapat di balik air",
            ],
            "transition": "slide_left",
            "sfx": "whoosh",
        },
        {
            "beat_id": 6,
            "narration_segment": "Desain pipa leher angsa ini sudah menyelamatkan sanitasi kota sejak dipatenkan Alexander Cumming pada tahun seribu tujuh ratus tujuh puluh lima.",
            "layout": "big_stat",
            "illustration": "clock_time",
            "headline": "SEJAK ABAD KE-18",
            "stat_value": "1775",
            "stat_unit": "tahun desain S-trap pertama dipatenkan",
            "transition": "scale_pop",
            "sfx": "tick",
        },
        {
            "beat_id": 7,
            "narration_segment": "Makanya kalau kloset lama kosong dan airnya menguap habis, bau menyengat langsung menyeruak seketika.",
            "layout": "twist_reveal",
            "illustration": "character_shocked",
            "character_mood": "shocked",
            "headline": "AWAS AIRNYA KERING!",
            "subtext": "Segel hilang = bau got langsung masuk",
            "transition": "flash_cut",
            "sfx": "reveal",
        },
        {
            "beat_id": 8,
            "narration_segment": "Jadi jangan heran lagi kalau melihat mangkuk klosetmu selalu terisi, dan itulah jawaban dari...",
            "layout": "loop_outro",
            "illustration": "character_happy",
            "headline": "SAINS DI KAMAR MANDI",
            "subtext": "Cek kloset jarang dipakai di rumahmu!",
            "transition": "zoom_in",
            "sfx": "pop",
        },
    ]
    return _finalize_curated(
        theme="engineering",
        hook=hook,
        facts=[
            "Pipa melengkung S-trap/P-trap dipatenkan oleh Alexander Cumming tahun 1775.",
            "Genangan air membentuk water seal kedap udara penahan gas metana dan H2S.",
            "Jika air menguap kering karena kloset lama tak dipakai, bau saluran pembuangan langsung naik.",
        ],
        twist="Justru air yang tertinggal itulah perisai utama yang menjaga udara rumah tetap bersih.",
        beats=beats,
    )


def _curated_cat_afraid_water() -> dict:
    hook = "Eh, kok kucing langsung loncat panik pas kena air sih?!"
    beats = [
        {
            "beat_id": 1,
            "narration_segment": hook,
            "layout": "hook_burst",
            "scene_setting": "cozy_home_room",
            "action_scene": "cat_bath_panic_hook",
            "illustration": "cat_water",
            "character_mood": "shocked",
            "speaker": "momo",
            "headline": "KOK KUCING PANIK KENA AIR?!",
            "subtext": "Bukan cuma manja, ada sains evolusinya!",
            "transition": "zoom_in",
            "sfx": "boing",
        },
        {
            "beat_id": 2,
            "narration_segment": "Banyak yang kira kucing cuma manja atau takut dingin — padahal salah besar!",
            "layout": "split_comparison",
            "scene_setting": "sunny_neighborhood",
            "action_scene": "cat_myth_comic_split",
            "illustration": "character_curious",
            "character_mood": "thinking",
            "speaker": "narrator",
            "headline": "MITOS VS BIOLOGI KUCING",
            "compare_left": {"label": "MITOS", "text": "Cuma manja atau takut dingin"},
            "compare_right": {"label": "FAKTA", "text": "Bulu nyerap air & bikin berat"},
            "transition": "slide_left",
            "sfx": "pop",
        },
        {
            "beat_id": 3,
            "narration_segment": "Soalnya bulu kucing nggak punya lapisan minyak anti air kayak bebek atau berang-berang.",
            "layout": "illustrated_concept",
            "scene_setting": "science_atelier",
            "action_scene": "cat_fur_microscope_gadget",
            "illustration": "water_molecule",
            "character_mood": "explaining",
            "speaker": "narrator",
            "headline": "BULU PENYERAP AIR",
            "callouts": ["Minim Minyak Alami", "Bulu Rapat", "Nyerap Air"],
            "transition": "scale_pop",
            "sfx": "whoosh",
        },
        {
            "beat_id": 4,
            "narration_segment": "Begitu basah kuyup, bulunya langsung nyerap air sampai dua kali lipat lebih berat, bikin mereka susah kabur!",
            "layout": "cutaway_diagram",
            "scene_setting": "kitchen_day",
            "action_scene": "cat_weight_scale_gag",
            "illustration": "cat_water",
            "character_mood": "shocked",
            "speaker": "momo",
            "headline": "BOBOT LANGSUNG NAIK 2×!",
            "flow_nodes": ["Bulu Basah", "Bobot 2× Naik", "Susah Kabur"],
            "transition": "slide_left",
            "sfx": "boing",
        },
        {
            "beat_id": 5,
            "narration_segment": "Uniknya lagi, nenek moyang kucing tuh asalnya dari gurun kering Timur Tengah sepuluh ribu tahun lalu!",
            "layout": "big_stat",
            "scene_setting": "country_egypt",
            "action_scene": "cat_time_portal_desert",
            "illustration": "planet_cosmos",
            "character_mood": "travel",
            "speaker": "narrator",
            "country_tag": "ASAL EVOLUSI",
            "headline": "EVOLUSI GURUN KERING",
            "stat_value": "10.000",
            "stat_unit": "tahun hidup jauh dari sungai & danau",
            "transition": "wipe_up",
            "sfx": "tick",
        },
        {
            "beat_id": 6,
            "narration_segment": "Ditambah lagi, suara keran sama bau sabun itu super menyengat buat hidung mereka yang tajam banget!",
            "layout": "process_steps",
            "scene_setting": "story_parchment",
            "action_scene": "cat_sensory_overload_closeup",
            "illustration": "warning_shield",
            "character_mood": "explaining",
            "speaker": "narrator",
            "headline": "3 PEMICU STRES KUCING",
            "steps": [
                "Bulu basah terasa berat & dingin lama",
                "Bau alami tubuh pelindung hilang",
                "Suara air memicu stres sensorik",
            ],
            "transition": "slide_left",
            "sfx": "pop",
        },
        {
            "beat_id": 7,
            "narration_segment": "Eh tapi tunggu dulu — kucing Turkish Van sama harimau malah jago berenang lho, karena bulunya tahan air!",
            "layout": "twist_reveal",
            "scene_setting": "nature_meadow",
            "action_scene": "cat_lagoon_swim_twist",
            "illustration": "character_eureka",
            "character_mood": "eureka",
            "speaker": "momo",
            "headline": "TAPI ADA YANG JAGO RENANG!",
            "subtext": "Turkish Van & harimau justru suka main air!",
            "transition": "flash_cut",
            "sfx": "sparkle",
        },
        {
            "beat_id": 8,
            "narration_segment": "Nah, kucingmu di rumah juga anti mandi nggak? Coba cerita di komentar ya!",
            "layout": "loop_outro",
            "scene_setting": "sunset_hill",
            "action_scene": "cat_cozy_outro_chat",
            "illustration": "cat_water",
            "character_mood": "happy",
            "speaker": "narrator",
            "headline": "KUCINGMU ANTI MANDI JUGA?",
            "subtext": "Pakai air hangat & handuk lembut saat memandikan!",
            "transition": "zoom_in",
            "sfx": "pop",
        },
    ]
    return _finalize_curated(
        theme="doraemon_day",
        hook=hook,
        facts=[
            "Nenek moyang kucing domestik (Felis lybica) berasal dari wilayah gurun kering Timur Tengah.",
            "Bulu kucing menyerap air sehingga terasa berat dan mengganggu kelincahan melarikan diri.",
            "Kucing ras tertentu seperti Turkish Van memiliki tekstur bulu lebih tahan air dan gemar berenang.",
        ],
        twist="Kucing bukan benci semua air, tapi benci rasa berat dan hilangnya kendali saat bulunya basah kuyup.",
        beats=beats,
    )


def _curated_asphalt_wavy() -> dict:
    hook = "Kenapa jalan aspal yang baru mulus bisa mendadak bergelombang cuma dalam hitungan bulan?"
    beats = [
        {
            "beat_id": 1,
            "narration_segment": hook,
            "layout": "hook_burst",
            "illustration": "asphalt_road",
            "headline": "ASPAL BARU BERGELOMBANG?",
            "subtext": "Bukan melulu karena aspalnya jelek!",
            "transition": "zoom_in",
            "sfx": "impact",
        },
        {
            "beat_id": 2,
            "narration_segment": "Banyak orang langsung mengira bahan aspalnya pasti terlalu tipis atau murahan.",
            "layout": "split_comparison",
            "illustration": "character_thinking",
            "headline": "MITOS VS FISIKA ASPAL",
            "compare_left": {"label": "MITOS", "text": "Aspal batu keras yang retak biasa"},
            "compare_right": {"label": "FAKTA", "text": "Material viskoelastis yang bisa mengalir"},
            "transition": "slide_left",
            "sfx": "pop",
        },
        {
            "beat_id": 3,
            "narration_segment": "Aspal sebenarnya bersifat viskoelastis: kaku saat dingin, tetapi perlahan melunak ketika dipanggang matahari tropis.",
            "layout": "illustrated_concept",
            "illustration": "fire_heat",
            "headline": "CAIRAN SUPER KENTAL",
            "callouts": ["Bitumen Melunak", "Suhu > 50°C", "Gaya Geser Ban"],
            "transition": "scale_pop",
            "sfx": "whoosh",
        },
        {
            "beat_id": 4,
            "narration_segment": "Saat truk bermuatan berat mengerem di lampu merah atau tanjakan, bannya mendorong lapisan aspal ke depan seperti karpet terlipat.",
            "layout": "cutaway_diagram",
            "illustration": "asphalt_road",
            "headline": "EFEK REM TRUK BERAT",
            "flow_nodes": ["Aspal Panas", "Rem Mendadak", "Alur Bergelombang"],
            "transition": "slide_left",
            "sfx": "pop",
        },
        {
            "beat_id": 5,
            "narration_segment": "Menurut hukum beban gandar jalan raya, satu truk muatan berlebih memberi kerusakan setara sepuluh ribu mobil pribadi.",
            "layout": "big_stat",
            "illustration": "gear_mechanism",
            "headline": "HUKUM PANGKAT EMPAT",
            "stat_value": "10.000x",
            "stat_unit": "dampak beban truk berat vs mobil",
            "transition": "wipe_up",
            "sfx": "tick",
        },
        {
            "beat_id": 6,
            "narration_segment": "Ditambah jika pondasi batu di bawahnya kurang padat atau terendam air hujan, tanah dasar ikut amblas bergelombang.",
            "layout": "process_steps",
            "illustration": "warning_shield",
            "headline": "3 PENYEBAB RUTTING",
            "steps": [
                "Panas terik melembekkan aspal bitumen",
                "Muatan truk berlebih menekan berulang",
                "Rembesan air melemahkan pondasi batu",
            ],
            "transition": "slide_left",
            "sfx": "whoosh",
        },
        {
            "beat_id": 7,
            "narration_segment": "Itulah sebabnya persimpangan sibuk dan jalur truk sekarang sering diganti beton kaku yang tidak ikut mengalir saat panas.",
            "layout": "twist_reveal",
            "illustration": "character_eureka",
            "character_mood": "eureka",
            "headline": "SOLUSI JALAN BETON",
            "subtext": "Simpang lampu merah lebih awet pakai beton",
            "transition": "flash_cut",
            "sfx": "reveal",
        },
        {
            "beat_id": 8,
            "narration_segment": "Nah, sekarang kamu tahu kan rahasia di balik...",
            "layout": "loop_outro",
            "illustration": "asphalt_road",
            "headline": "PERNAH LEWAT JALAN KERITING?",
            "subtext": "Share ke teman yang sering kena macet!",
            "transition": "zoom_in",
            "sfx": "pop",
        },
    ]
    return _finalize_curated(
        theme="engineering",
        hook=hook,
        facts=[
            "Aspal bitumen bersifat viskoelastis dan melunak saat suhu permukaan jalan menembus 50-60°C.",
            "Berdasarkan Fourth Power Law, beban gandar truk berat bisa merusak hingga 10.000 kali lebih parah daripada mobil.",
            "Gelombang (shoving/rutting) paling cepat muncul di area pengereman lampu merah.",
        ],
        twist="Aspal bukan benda padat mati, melainkan cairan super kental yang terdorong ban berat saat kepanasan.",
        beats=beats,
    )


def _curated_owl_neck() -> dict:
    hook = "Hah, kok burung hantu bisa muter kepalanya hampir berbalik penuh gitu sih?!"
    beats = [
        {
            "beat_id": 1,
            "narration_segment": hook,
            "layout": "hook_burst",
            "scene_setting": "starry_night",
            "action_scene": "owl_moonlit_rotate_hook",
            "illustration": "owl_rotate",
            "character_mood": "shocked",
            "speaker": "momo",
            "headline": "LEHER MUTER EKSTREM?!",
            "subtext": "Kalau manusia mencoba, bisa langsung bahaya!",
            "transition": "zoom_in",
            "sfx": "boing",
        },
        {
            "beat_id": 2,
            "narration_segment": "Seriusan, lehernya sanggup berputar sampai dua ratus tujuh puluh derajat ke kiri dan kanan!",
            "layout": "big_stat",
            "scene_setting": "starry_night",
            "action_scene": "owl_angle_270_gauge",
            "illustration": "owl_rotate",
            "character_mood": "shocked",
            "speaker": "narrator",
            "headline": "SUDUT PUTAR MAKSIMAL",
            "stat_value": "270°",
            "stat_unit": "rotasi leher tanpa putus saraf",
            "transition": "scale_pop",
            "sfx": "tick",
        },
        {
            "beat_id": 3,
            "narration_segment": "Soalnya bola mata mereka bentuknya panjang kayak tabung dan terkunci tulang, jadi mereka nggak bisa melirik!",
            "layout": "illustrated_concept",
            "scene_setting": "science_atelier",
            "action_scene": "owl_binocular_eyes_gadget",
            "illustration": "eye_lens",
            "character_mood": "explaining",
            "speaker": "narrator",
            "headline": "MATA TABUNG TAK BISA MELIRIK",
            "callouts": ["Bentuk Tabung", "Terkunci Tulang", "Fokus Malam"],
            "transition": "slide_left",
            "sfx": "whoosh",
        },
        {
            "beat_id": 4,
            "narration_segment": "Manusia cuma punya tujuh ruas leher, sedangkan burung hantu dibekali empat belas ruas tulang super lentur!",
            "layout": "split_comparison",
            "scene_setting": "cozy_home_room",
            "action_scene": "owl_neck_bones_split",
            "illustration": "character_shocked",
            "character_mood": "thinking",
            "speaker": "momo",
            "headline": "MANUSIA VS BURUNG HANTU",
            "compare_left": {"label": "MANUSIA", "text": "7 ruas leher, maks 90°"},
            "compare_right": {"label": "BURUNG HANTU", "text": "14 ruas leher, bebas 270°"},
            "transition": "wipe_up",
            "sfx": "pop",
        },
        {
            "beat_id": 5,
            "narration_segment": "Ajaibnya lagi, lubang tulang lehernya sepuluh kali lebih lebar daripada pembuluh darahnya.",
            "layout": "cutaway_diagram",
            "scene_setting": "story_parchment",
            "action_scene": "owl_artery_tunnel_zoom",
            "illustration": "heart_pulse",
            "character_mood": "explaining",
            "speaker": "narrator",
            "headline": "SALURAN DARAH 10× LONGGAR",
            "flow_nodes": ["14 Ruas Leher", "Rongga 10× Lebar", "Bebas Kejepit"],
            "transition": "slide_left",
            "sfx": "whoosh",
        },
        {
            "beat_id": 6,
            "narration_segment": "Mereka juga punya kantung cadangan darah, jadi oksigen ke otak tetap mengalir lancar tanpa kejepit!",
            "layout": "process_steps",
            "scene_setting": "science_atelier",
            "action_scene": "owl_blood_reservoir_flow",
            "illustration": "microscope_cells",
            "character_mood": "explaining",
            "speaker": "narrator",
            "headline": "MEKANISME ANTI PINGSAN",
            "steps": [
                "Arteri masuk lewat pusat sumbu putar",
                "Rongga lebar cegah pembuluh terjepit",
                "Kantung darah jaga oksigen ke otak",
            ],
            "transition": "scale_pop",
            "sfx": "pop",
        },
        {
            "beat_id": 7,
            "narration_segment": "Pantesan mereka punya sistem hidrolik alami anti pingsan biar aman muter kepala kapan aja!",
            "layout": "twist_reveal",
            "scene_setting": "starry_night",
            "action_scene": "owl_hydraulic_twist_hero",
            "illustration": "character_eureka",
            "character_mood": "eureka",
            "speaker": "momo",
            "headline": "BUKAN 360°, TAPI 270°!",
            "subtext": "Dilengkapi kantung darah cadangan alami!",
            "transition": "flash_cut",
            "sfx": "sparkle",
        },
        {
            "beat_id": 8,
            "narration_segment": "Keren banget kan rahasia hewan malam ini? Tulis hewan unik apa lagi yang bikin kamu penasaran!",
            "layout": "loop_outro",
            "scene_setting": "sunset_hill",
            "action_scene": "owl_dawn_outro",
            "illustration": "owl_rotate",
            "character_mood": "happy",
            "speaker": "narrator",
            "headline": "FAKTA ALAM LUAR BIASA!",
            "subtext": "Tulis hewan unik berikutnya di kolom komentar!",
            "transition": "zoom_in",
            "sfx": "pop",
        },
    ]
    return _finalize_curated(
        theme="storybook_warm",
        hook=hook,
        facts=[
            "Burung hantu punya 14 ruas tulang leher (manusia hanya 7) sehingga bisa berputar 270 derajat.",
            "Bola matanya berbentuk tabung memanjang (tubular), bukan bulat, sehingga tidak bisa melirik.",
            "Riset Johns Hopkins menemukan rongga tulang lehernya 10x lebih lebar dari arteri plus kantung cadangan darah.",
        ],
        twist="Rahasianya bukan cuma leher lentur, tapi kantung cadangan darah yang mencegah burung hantu pingsan saat menoleh.",
        beats=beats,
    )


def _detect_category(topic: str) -> str:
    """Deteksi kategori topik untuk membuat fallback script yang relevan."""
    t = topic.lower()
    if any(k in t for k in ["kloset", "wc", "pipa", "septic", "sabun", "minyak", "es", "kulkas", "kompor", "api"]):
        return "rumah_tangga"
    if any(k in t for k in ["pesawat", "mobil", "ban", "aspal", "jalan", "crane", "bensin", "mesin"]):
        return "teknik_otomotif"
    if any(k in t for k in ["chip", "hp", "led", "lampu", "magnet", "baterai", "listrik"]):
        return "teknologi"
    return "sains_umum"


def _curated_japan_clean_country() -> dict:
    hook = "Kok bisa jalanan Jepang tetap kinclong padahal nyaris nggak ada tempat sampah di pinggir jalan?"
    beats = [
        {
            "beat_id": 1,
            "narration_segment": hook,
            "layout": "hook_burst",
            "scene_setting": "world_sky_map",
            "action_scene": "world_flight_hero",
            "illustration": "world_globe_travel",
            "character_mood": "travel",
            "speaker": "momo",
            "country_tag": "KELILING DUNIA",
            "headline": "JEPANG NYARIS TANPA TONG SAMPAH?",
            "subtext": "Kok jalanannya tetap super bersih ya?",
            "transition": "zoom_in",
            "sfx": "boing",
        },
        {
            "beat_id": 2,
            "narration_segment": "Bayangkan kamu jajan keliling Tokyo, tapi susah banget cari tong sampah umum!",
            "layout": "world_spotlight",
            "scene_setting": "country_japan",
            "action_scene": "japan_shinkansen_street",
            "illustration": "japan_landmark",
            "character_mood": "travel",
            "speaker": "narrator",
            "country_tag": "TOKYO, JEPANG",
            "headline": "JALAN RAYA SUPER KINCLONG",
            "subtext": "Bungkus jajan dibawa pulang di dalam tas",
            "transition": "slide_left",
            "sfx": "pop",
        },
        {
            "beat_id": 3,
            "narration_segment": "Ternyata sejak tahun 1995, ribuan tong sampah publik sengaja ditarik demi keamanan stasiun.",
            "layout": "story_panel",
            "scene_setting": "story_parchment",
            "action_scene": "japan_shinkansen_street",
            "illustration": "ancient_history_scroll",
            "character_mood": "explaining",
            "speaker": "narrator",
            "country_tag": "SEJARAH 1995",
            "headline": "KEBIJAKAN SEJAK 1995",
            "subtext": "Tempat sampah publik dikurangi demi keamanan kota!",
            "transition": "scale_pop",
            "sfx": "whoosh",
        },
        {
            "beat_id": 4,
            "narration_segment": "Warga pun terbiasa membawa pulang sampahnya sendiri di kantong kecil bernama gomi-bukuro.",
            "layout": "illustrated_concept",
            "scene_setting": "country_city",
            "action_scene": "japan_shinkansen_street",
            "illustration": "city_street_life",
            "character_mood": "explaining",
            "speaker": "momo",
            "country_tag": "BUDAYA BERSIH",
            "headline": "TAS KECIL PENYIMPAN SAMPAH",
            "subtext": "Bawa sampah pulang jadi kebiasaan harian",
            "callouts": ["Kantong Gomi", "Tanggung Jawab", "Pilah Di Rumah"],
            "transition": "slide_left",
            "sfx": "pop",
        },
        {
            "beat_id": 5,
            "narration_segment": "Kebiasaan ini diajarkan sejak SD lewat piket bersama bernama soji!",
            "layout": "process_steps",
            "scene_setting": "sunny_neighborhood",
            "action_scene": "japan_shinkansen_street",
            "illustration": "city_street_life",
            "character_mood": "happy",
            "speaker": "narrator",
            "headline": "AJARKAN SEJAK SD",
            "steps": [
                "Murid ikut piket soji bersihkan kelas",
                "Sisa bungkus dibawa pulang di dalam tas",
                "Sampah dipilah rapi di rumah masing-masing",
            ],
            "transition": "wipe_up",
            "sfx": "whoosh",
        },
        {
            "beat_id": 6,
            "narration_segment": "Jadi bukan karena banyak petugas kebersihan, melainkan kesadaran warga menjaga lingkungan.",
            "layout": "split_comparison",
            "scene_setting": "science_atelier",
            "action_scene": "japan_shinkansen_street",
            "illustration": "warning_shield",
            "speaker": "narrator",
            "headline": "ANGGAPAN VS KENYATAAN",
            "compare_left": {"label": "ANGGAPAN", "text": "Banyak petugas pungut sampah tiap sudut"},
            "compare_right": {"label": "KENYATAAN", "text": "Warga jaga kebersihan sejak kecil"},
            "transition": "slide_left",
            "sfx": "pop",
        },
        {
            "beat_id": 7,
            "narration_segment": "Di beberapa kota Jepang, sampah rumah tangga dipilah hingga sepuluh kategori daur ulang!",
            "layout": "big_stat",
            "scene_setting": "country_japan",
            "action_scene": "japan_shinkansen_street",
            "illustration": "japan_landmark",
            "character_mood": "shocked",
            "speaker": "momo",
            "headline": "ATURAN PILAH KETAT",
            "stat_value": "10+",
            "stat_unit": "kategori pemilahan sampah daur ulang",
            "transition": "scale_pop",
            "sfx": "tick",
        },
        {
            "beat_id": 8,
            "narration_segment": "Wah, kantong kecil itu seperti kantong ajaib penyelamat kebersihan kota!",
            "layout": "twist_reveal",
            "scene_setting": "country_japan",
            "action_scene": "japan_shinkansen_street",
            "illustration": "magic_pocket_gadget",
            "character_mood": "eureka",
            "speaker": "momo",
            "headline": "KANTONG AJAIB KEBERSIHAN!",
            "subtext": "Satu kantong kecil bikin seisi kota nyaman!",
            "transition": "flash_cut",
            "sfx": "sparkle",
        },
        {
            "beat_id": 9,
            "narration_segment": "Keren ya kebiasaan negara ini, bikin kita penasaran juga...",
            "layout": "loop_outro",
            "scene_setting": "sunset_hill",
            "action_scene": "world_flight_hero",
            "illustration": "character_happy",
            "character_mood": "happy",
            "speaker": "narrator",
            "headline": "MAU JELAJAH NEGARA MANA LAGI?",
            "subtext": "Tulis negara impianmu di kolom komentar ya!",
            "transition": "zoom_in",
            "sfx": "pop",
        },
    ]
    return _finalize_curated(
        theme="world_atlas",
        hook=hook,
        facts=[
            "Sejak 1995 tempat sampah umum di stasiun dan jalan raya Jepang dikurangi demi keamanan publik.",
            "Siswa sekolah di Jepang rutin melakukan soji (bersih-bersih sekolah bersama).",
            "Pemilahan sampah rumah tangga bisa mencapai lebih dari 10 kategori daur ulang.",
        ],
        twist="Kebersihan kota lahir dari kebiasaan membawa pulang sampah sendiri di kantong pribadi.",
        beats=beats,
    )


def _curated_indonesia_archipelago() -> dict:
    hook = "Tahukah kamu kalau Indonesia sebenarnya adalah negara kepulauan terbesar di seluruh dunia?"
    beats = [
        {
            "beat_id": 1,
            "narration_segment": hook,
            "layout": "hook_burst",
            "scene_setting": "world_sky_map",
            "action_scene": "world_flight_hero",
            "illustration": "world_globe_travel",
            "character_mood": "travel",
            "speaker": "momo",
            "country_tag": "INDONESIA",
            "headline": "NEGARA KEPULAUAN TERBESAR!",
            "subtext": "Dari Sabang sampai Merauke penuh keajaiban!",
            "transition": "zoom_in",
            "sfx": "impact",
        },
        {
            "beat_id": 2,
            "narration_segment": "Coba kita lihat dari atas peta dunia, pulau-pulau Nusantara terbentang sepanjang ribuan kilometer lautan biru!",
            "layout": "world_spotlight",
            "scene_setting": "country_indonesia",
            "action_scene": "indonesia_nusantara_voyage",
            "illustration": "indonesia_archipelago",
            "character_mood": "travel",
            "speaker": "narrator",
            "country_tag": "NUSANTARA",
            "headline": "RIBUAN PULAU ZAMRUD KHATULISTIWA",
            "subtext": "Menghubungkan samudra luas dan ragam budaya",
            "transition": "slide_left",
            "sfx": "pop",
        },
        {
            "beat_id": 3,
            "narration_segment": "Secara keseluruhan, jumlah pulau yang terdaftar resmi mencapai lebih dari tujuh belas ribu pulau!",
            "layout": "big_stat",
            "scene_setting": "country_indonesia",
            "action_scene": "indonesia_nusantara_voyage",
            "illustration": "indonesia_archipelago",
            "character_mood": "shocked",
            "speaker": "momo",
            "headline": "JUMLAH PULAU NUSANTARA",
            "stat_value": "17.000+",
            "stat_unit": "pulau membentang di khatulistiwa",
            "transition": "scale_pop",
            "sfx": "tick",
        },
        {
            "beat_id": 4,
            "narration_segment": "Sejak zaman kerajaan maritim kuno, pelaut Nusantara sudah melintasi samudra membawa rempah dan persahabatan.",
            "layout": "story_panel",
            "scene_setting": "story_parchment",
            "action_scene": "indonesia_nusantara_voyage",
            "illustration": "ocean_ship_voyage",
            "character_mood": "explaining",
            "speaker": "narrator",
            "country_tag": "SEJARAH MARITIM",
            "headline": "NENEK MOYANG PELAUT ULUNG",
            "subtext": "Kapal Nusantara menembus angin musim dunia",
            "transition": "slide_left",
            "sfx": "whoosh",
        },
        {
            "beat_id": 5,
            "narration_segment": "Bukan cuma lautan, negeri kita juga punya rangkaian gunung api subur dan ratusan bahasa daerah yang kaya!",
            "layout": "illustrated_concept",
            "scene_setting": "nature_meadow",
            "action_scene": "indonesia_nusantara_voyage",
            "illustration": "mountain_volcano",
            "character_mood": "happy",
            "speaker": "narrator",
            "country_tag": "ALAM & BUDAYA",
            "headline": "TANAH SUBUR & PENUH WARNA",
            "subtext": "Lebih dari 700 bahasa daerah hidup berdampingan",
            "callouts": ["700+ Bahasa", "Tanah Vulkanik", "Segitiga Karang"],
            "transition": "scale_pop",
            "sfx": "pop",
        },
        {
            "beat_id": 6,
            "narration_segment": "Bayangkan betapa menyatunya negeri ini karena semboyan Bhinneka Tunggal Ika yang menjaga kebersamaan!",
            "layout": "twist_reveal",
            "scene_setting": "country_indonesia",
            "action_scene": "indonesia_nusantara_voyage",
            "illustration": "magic_pocket_gadget",
            "character_mood": "eureka",
            "speaker": "momo",
            "headline": "BERBEDA TAPI TETAP SATU!",
            "subtext": "Keragaman justru jadi kekuatan terbesar kita!",
            "transition": "flash_cut",
            "sfx": "sparkle",
        },
        {
            "beat_id": 7,
            "narration_segment": "Nah, daerah atau pulau mana di Indonesia yang paling ingin kamu kunjungi?",
            "layout": "loop_outro",
            "scene_setting": "sunset_hill",
            "action_scene": "world_flight_hero",
            "illustration": "character_happy",
            "character_mood": "happy",
            "speaker": "narrator",
            "headline": "BANGGA JELAJAH NUSANTARA!",
            "subtext": "Tulis kota atau pulau impianmu di komentar!",
            "transition": "zoom_in",
            "sfx": "pop",
        },
    ]
    return _finalize_curated(
        theme="world_atlas",
        hook=hook,
        facts=[
            "Indonesia memiliki lebih dari 17.000 pulau membentang di garis khatulistiwa.",
            "Pelaut Nusantara sejak abad lampau telah menjelajahi jalur perdagangan rempah dunia.",
            "Terdapat lebih dari 700 bahasa daerah hidup berdampingan di Indonesia.",
        ],
        twist="Lautan bukan pemisah, melainkan jembatan yang menghubungkan ribuan pulau Nusantara.",
        beats=beats,
    )


def _curated_egypt_pyramids() -> dict:
    hook = "Hah, kok orang Mesir kuno bisa bikin piramida raksasa tanpa mesin modern sih?!"
    beats = [
        {
            "beat_id": 1,
            "narration_segment": hook,
            "layout": "hook_burst",
            "scene_setting": "country_egypt",
            "action_scene": "egypt_giza_hero_hook",
            "illustration": "world_globe_travel",
            "character_mood": "travel",
            "speaker": "momo",
            "country_tag": "MESIR KUNO",
            "headline": "RAHASIA PIRAMIDA MESIR!",
            "subtext": "Dibangun ribuan tahun lalu tanpa alat berat!",
            "transition": "zoom_in",
            "sfx": "impact",
        },
        {
            "beat_id": 2,
            "narration_segment": "Gokilnya, Piramida Agung Giza udah berdiri kokoh lebih dari empat ribu lima ratus tahun lho!",
            "layout": "world_spotlight",
            "scene_setting": "country_egypt",
            "action_scene": "egypt_time_scale_4500",
            "illustration": "egypt_pyramid",
            "character_mood": "travel",
            "speaker": "narrator",
            "country_tag": "GIZA, MESIR",
            "headline": "BERDIRI 4.500+ TAHUN",
            "subtext": "Keajaiban dunia kuno paling awet di gurun Giza!",
            "transition": "slide_left",
            "sfx": "whoosh",
        },
        {
            "beat_id": 3,
            "narration_segment": "Bayangin deh, dua koma tiga juta blok batu seberat dua setengah ton disusun rapi banget!",
            "layout": "big_stat",
            "scene_setting": "country_egypt",
            "action_scene": "egypt_giant_block_scale",
            "illustration": "egypt_pyramid",
            "character_mood": "shocked",
            "speaker": "momo",
            "country_tag": "GIZA, MESIR",
            "headline": "JUTAAN BLOK RAKSASA",
            "stat_value": "2,3 Juta",
            "stat_unit": "blok batu rata-rata 2,5 ton",
            "transition": "scale_pop",
            "sfx": "boing",
        },
        {
            "beat_id": 4,
            "narration_segment": "Catatan papirus kuno akhirnya membongkar rahasianya: insinyur menggali kanal dari Sungai Nil buat perahu pengangkut batu!",
            "layout": "story_panel",
            "scene_setting": "story_parchment",
            "action_scene": "egypt_papyrus_nile_voyage",
            "illustration": "ancient_history_scroll",
            "character_mood": "explaining",
            "speaker": "narrator",
            "country_tag": "CATATAN PAPIRUS",
            "headline": "JALUR AIR SUNGAI NIL",
            "subtext": "Perahu mengantar batu langsung ke dekat lokasi!",
            "transition": "slide_left",
            "sfx": "whoosh",
        },
        {
            "beat_id": 5,
            "narration_segment": "Sampai di darat, batu raksasa itu ditarik di atas kereta luncur kayu naik ke tanjakan landai.",
            "layout": "illustrated_concept",
            "scene_setting": "country_egypt",
            "action_scene": "egypt_ramp_pulley_diagram",
            "illustration": "ocean_ship_voyage",
            "character_mood": "explaining",
            "speaker": "narrator",
            "country_tag": "TEKNIK ANGKUT",
            "headline": "KERETA LUNCUR & TANJAKAN",
            "subtext": "Mengubah tenaga manusia jadi super efisien",
            "callouts": ["Kanal Sungai Nil", "Kereta Luncur Kayu", "Pasir Basah"],
            "transition": "scale_pop",
            "sfx": "pop",
        },
        {
            "beat_id": 6,
            "narration_segment": "Jadi bukan buatan alien atau budak ya, melainkan pekerja terlatih yang beneran digaji negara!",
            "layout": "split_comparison",
            "scene_setting": "science_atelier",
            "action_scene": "egypt_alien_vs_engineer_split",
            "illustration": "warning_shield",
            "character_mood": "thinking",
            "speaker": "momo",
            "headline": "MITOS VS FAKTA SEJARAH",
            "compare_left": {"label": "MITOS", "text": "Dibangun alien atau budak"},
            "compare_right": {"label": "FAKTA", "text": "Insinyur & pekerja terlatih bergaji"},
            "transition": "slide_left",
            "sfx": "pop",
        },
        {
            "beat_id": 7,
            "narration_segment": "Trik paling jeniusnya, pasir di depan kereta disiram air biar gesekannya langsung turun separuhnya!",
            "layout": "twist_reveal",
            "scene_setting": "starry_night",
            "action_scene": "egypt_wet_sand_physics_twist",
            "illustration": "magic_pocket_gadget",
            "character_mood": "eureka",
            "speaker": "narrator",
            "headline": "TRIK SIRAM AIR DI PASIR!",
            "subtext": "Pasir lembap bikin batu berat meluncur mulus!",
            "transition": "flash_cut",
            "sfx": "sparkle",
        },
        {
            "beat_id": 8,
            "narration_segment": "Keren banget kan?! Keajaiban dunia mana lagi nih yang mau kita bongkar berikutnya?",
            "layout": "loop_outro",
            "scene_setting": "sunset_hill",
            "action_scene": "egypt_sunset_outro",
            "illustration": "character_happy",
            "character_mood": "happy",
            "speaker": "momo",
            "headline": "JELAJAH KEAJAIBAN DUNIA!",
            "subtext": "Tulis negara atau sejarah impianmu di komentar!",
            "transition": "zoom_in",
            "sfx": "pop",
        },
    ]
    return _finalize_curated(
        theme="world_atlas",
        hook=hook,
        facts=[
            "Piramida Agung Giza tersusun dari sekitar 2,3 juta blok batu berumur lebih dari 4.500 tahun.",
            "Papirus Merer mencatat kanal buatan dari Sungai Nil mengantarkan batu hingga dekat lokasi piramida.",
            "Menyiram pasir tepat di depan kereta luncur kayu mengurangi gaya gesek hingga 50 persen.",
        ],
        twist="Menyiram sedikit air di pasir mengubah gundukan pasir empuk menjadi jalur geser super mulus.",
        beats=beats,
    )


def fallback_script(topic: str, title: str, style: int = 6) -> dict:
    """Kurasi naskah & storyboard beat 1080p untuk mode demo offline / unit testing."""
    t = (topic or title or "").lower()

    if any(k in t for k in ["otak", "lupa", "pintu", "doorway"]):
        return _curated_doorway_effect()
    if any(k in t for k in ["jepang", "japan", "tokyo", "tempat sampah"]):
        return _curated_japan_clean_country()
    if any(k in t for k in ["indonesia", "nusantara", "kepulauan", "17000", "17.000"]):
        return _curated_indonesia_archipelago()
    if any(k in t for k in ["mesir", "piramida", "pyramid", "firaun"]):
        return _curated_egypt_pyramids()
    if any(k in t for k in ["negara", "dunia", "keliling", "benua", "eropa"]):
        return _curated_japan_clean_country()
    if any(k in t for k in ["kloset", "wc", "septic", "leher angsa"]):
        return _curated_toilet_water_seal()
    if "kucing" in t:
        return _curated_cat_afraid_water()
    if any(k in t for k in ["aspal", "bergelombang", "jalan"]):
        return _curated_asphalt_wavy()
    if any(k in t for k in ["burung hantu", "owl", "270"]):
        return _curated_owl_neck()

    # Fallback generik yang bersih untuk kompatibilitas tes offline (tidak dipakai di mode strict!)
    clean_hook = _normalize_question_topic(topic or title)
    beats = [
        {
            "beat_id": 1,
            "narration_segment": clean_hook,
            "layout": "hook_burst",
            "scene_setting": "sunny_neighborhood",
            "illustration": "magnifier_clue",
            "character_mood": "curious",
            "headline": "PERNAH KEPIKIRAN?",
            "subtext": clean_hook[:46],
            "transition": "zoom_in",
            "sfx": "impact",
        },
        {
            "beat_id": 2,
            "narration_segment": "Banyak orang mengira ini cuma kebetulan sehari-hari, padahal ada cerita menarik dan prinsip cerdas di baliknya!",
            "layout": "character_reaction",
            "scene_setting": "cozy_home_room",
            "illustration": "character_curious",
            "character_mood": "curious",
            "headline": "BUKAN KEBETULAN",
            "subtext": "Yuk kita intip rahasianya bareng Momo!",
            "transition": "slide_left",
            "sfx": "pop",
        },
        {
            "beat_id": 3,
            "narration_segment": "Setiap bagian saling bekerja menjaga keseimbangan sehingga semuanya tetap berjalan rapi dan aman.",
            "layout": "cutaway_diagram",
            "scene_setting": "science_atelier",
            "illustration": "gear_mechanism",
            "character_mood": "explaining",
            "headline": "MEKANISME TERSEMBUNYI",
            "flow_nodes": ["Pemicu Awal", "Proses Inti", "Hasil Stabil"],
            "transition": "scale_pop",
            "sfx": "whoosh",
        },
        {
            "beat_id": 4,
            "narration_segment": "Justru detail kecil yang paling sering kita abaikan itulah yang menentukan seluruh keajaibannya!",
            "layout": "twist_reveal",
            "scene_setting": "story_parchment",
            "illustration": "magic_pocket_gadget",
            "character_mood": "eureka",
            "headline": "DETAIL KECIL PENENTU!",
            "subtext": "Tanpa detail ini hasilnya beda jauh!",
            "transition": "flash_cut",
            "sfx": "reveal",
        },
        {
            "beat_id": 5,
            "narration_segment": "Seru banget kan ceritanya? Makanya kita suka penasaran dengan...",
            "layout": "loop_outro",
            "scene_setting": "sunset_hill",
            "illustration": "character_happy",
            "character_mood": "happy",
            "headline": "CERITA SERU SETIAP HARI",
            "subtext": "Ikuti untuk fakta unik berikutnya ya!",
            "transition": "zoom_in",
            "sfx": "pop",
        },
    ]
    return _finalize_curated(
        theme="storybook_warm",
        hook=clean_hook,
        facts=[
            f"Topik '{topic}' berkaitan dengan prinsip sains, budaya, dan pengetahuan sehari-hari.",
            "Detail tersembunyi menjaga keseimbangan dan fungsi utama sistem.",
            "Mengenal fakta menarik dunia membuat belajar seru bagi anak dan dewasa.",
        ],
        twist="Komponen kecil yang paling jarang diperhatikan justru menjadi kunci utamanya.",
        beats=beats,
    )
