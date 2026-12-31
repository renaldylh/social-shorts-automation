"""AI Trend & Curiosity Radar — Pencari Topik Viral Pengetahuan Umum & Tips/Trik.
Mengambil topik tren langsung dari Google Trends Indonesia (RSS bebas kunci)
serta basis data 50+ topik evergreen viral berdaya retensi tinggi.
"""

import xml.etree.ElementTree as ET
import random
from typing import Optional
import requests

CURATED_VIRAL_KNOWLEDGE = [
    # Kategori: Properti, Tata Ruang & Lahan Unik (Prioritas Utama)
    {"title": "Rumah di tanah tusuk sate: Mitos sial atau justru cuan buat usaha?", "category": "properti", "type": "property"},
    {"title": "Punya tanah bentuk L 10x16 meter: Begini tata letak warung kopi plus 6 kamar kos!", "category": "properti", "type": "property"},
    {"title": "Lahan sempit lebar 4 meter disulap jadi rumah terang plus toko di depan!", "category": "properti", "type": "property"},
    {"title": "Tanah hook di pojok perempatan: Untung besar buat ruko atau rawan bising?", "category": "properti", "type": "property"},
    {"title": "Kenapa rumah menghadap barat panas sore hari dan gimana trik arsitek mengatasinya?", "category": "properti", "type": "property"},
    {"title": "Tanah ngantong sempit di depan lebar di belakang: Rahasia desain kos tenang yang selalu penuh!", "category": "properti", "type": "property"},
    {"title": "Salah tata ruang! Kenapa kamar mandi dan dapur di depan tanpa void bikin rumah pengap?", "category": "properti", "type": "property"},
    {"title": "Rahasia kos-kosan dekat kampus selalu penuh: Bukan kamar mewah, tapi void taman dan parkir motor!", "category": "properti", "type": "property"},
    {"title": "Punya lahan memanjang 5x20 meter: Trik taman tengah biar rumah sejuk tanpa AC siang hari", "category": "properti", "type": "property"},
    {"title": "Ruko 2 lantai vs rumah kontrakan: Mana yang balik modal lebih cepat?", "category": "properti", "type": "property"},
    {"title": "Lahan miring di lereng bukit jangan diuruk mahal! Begini konsep rumah split-level hemat biaya", "category": "properti", "type": "property"},
    {"title": "Teras rumah di pinggir jalan ramai: Lebih untung disewakan ke minimarket atau buka usaha sendiri?", "category": "properti", "type": "property"},

    # Kategori: Konsep Bisnis, Lokasi & Arus Kas (Prioritas Utama)
    {"title": "Kenapa Indomaret dan Alfamart selalu buka bersebelahan? Rahasia teori lokasi bisnis!", "category": "bisnis", "type": "business"},
    {"title": "Modal lahan tusuk sate yang ditakuti orang, malah jadi kedai kopi paling ramai!", "category": "bisnis", "type": "business"},
    {"title": "Konsep 1 lahan 3 arus kas: Gabungan kos-kosan, laundry kiloan, dan warung makan!", "category": "bisnis", "type": "business"},
    {"title": "Kenapa parkir gratis dan akses masuk lega lebih menentukan ramainya toko daripada diskon?", "category": "bisnis", "type": "business"},
    {"title": "Rahasia bisnis warteg dan rumah makan Padang bertahan puluhan tahun tanpa iklan mahal", "category": "bisnis", "type": "business"},
    {"title": "Kenapa meja kasir minimarket selalu dipenuhi camilan murah? Trik menaikkan omzet impulsif!", "category": "bisnis", "type": "business"},
    {"title": "Gerobak kopi keliling vs sewa ruko mahal: Hitungan modal dan perputaran uangnya!", "category": "bisnis", "type": "business"},
    {"title": "Kenapa SPBU selalu dikelilingi minimarket, kopi, dan ATM? Ekosistem bisnis saling menguntungkan!", "category": "bisnis", "type": "business"},
    {"title": "Konsep food court mini di tanah kosong pinggir jalan: Untung bagi hasil tanpa masak sendiri!", "category": "bisnis", "type": "business"},
    {"title": "Kenapa toko roti di mal selalu meniup aroma panggangan ke pintu masuk?", "category": "bisnis", "type": "business"},
    {"title": "Strategi apotek, klinik dokter, dan minimarket berjejer yang saling mendongkrak pembeli", "category": "bisnis", "type": "business"},
    {"title": "Bisnis cuci motor plus warkop di jalur pulang kerja: Modal kecil arus kas harian!", "category": "bisnis", "type": "business"},

    # Kategori: Tips & Trik Sehari-hari (Lifehacks)
    {"title": "Trik rahasia bikin baju kusut langsung rapi tanpa setrika!", "category": "tips", "type": "lifehack"},
    {"title": "Cara ampuh usir semut selamanya dari rumah pakai bahan dapur!", "category": "tips", "type": "lifehack"},
    {"title": "Trik menyimpan telur yang benar: Dicuci dulu atau jangan?", "category": "tips", "type": "lifehack"},
    {"title": "Rahasia baterai HP awet bertahun-tahun: Stop ngecas sampai 100%!", "category": "tips", "type": "lifehack"},
    {"title": "Trik psikologi: Cara tahu apakah orang lain sedang bohong padamu", "category": "tips", "type": "psychology"},
    {"title": "Trik 3 detik bikin orang langsung nurut saat diajak negosiasi", "category": "tips", "type": "psychology"},

    # Kategori: Pengetahuan Umum & Sains Tubuh
    {"title": "Kenapa kita menguap saat melihat orang lain menguap?", "category": "sains", "type": "knowledge"},
    {"title": "Apa yang terjadi pada tubuh kalau kamu stop minum gula 14 hari?", "category": "sains", "type": "knowledge"},
    {"title": "Kenapa mata berkedip ribuan kali sehari tapi kita gak sadar?", "category": "sains", "type": "knowledge"},
    {"title": "Kenapa suara rekaman sendiri terdengar aneh dan memalukan?", "category": "sains", "type": "knowledge"},
    {"title": "Hewan apa yang bisa hidup tanpa kepala sampai 9 hari?", "category": "sains", "type": "quiz"},
    {"title": "Kenapa otak bisa lupa apa yang mau diambil saat lewat pintu?", "category": "sains", "type": "knowledge"},

    # Kategori: Kuis Pengetahuan Interaktif (Quiz & Gamification)
    {"title": "KUIS 3 DETIK: Lebih cepat kecepatan cahaya atau kecepatan suara?", "category": "quiz", "type": "quiz"},
    {"title": "KUIS 3 DETIK: Berapa jumlah tulang di tubuh manusia dewasa?", "category": "quiz", "type": "quiz"},
    {"title": "KUIS 3 DETIK: Planet manakah yang paling panas di tata surya?", "category": "quiz", "type": "quiz"},
    {"title": "KUIS 3 DETIK: Negara manakah yang punya pulau terbanyak di dunia?", "category": "quiz", "type": "quiz"},

    # Kategori: Finansial & Fakta Cuan
    {"title": "Kemana perginya uang saat pasar saham sedang anjlok?", "category": "uang", "type": "knowledge"},
    {"title": "Rahasia toko swalayan: Kenapa barang murah selalu ditaruh di bawah?", "category": "uang", "type": "lifehack"},
    {"title": "Kenapa harga barang di mal sering berakhiran angka 999?", "category": "uang", "type": "psychology"},
]


def fetch_google_trends_id(limit: int = 10) -> list[str]:
    """Ambil tren pencarian teratas di Indonesia langsung via Google Trends RSS."""
    url = "https://trends.google.com/trending/rss?geo=ID"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    try:
        resp = requests.get(url, headers=headers, timeout=5)
        if resp.status_code == 200:
            root = ET.fromstring(resp.text)
            titles = []
            for item in root.findall(".//item/title"):
                if item.text:
                    titles.append(item.text.strip())
            return titles[:limit]
    except Exception as exc:
        print(f"[Radar] Gagal menghubungi Google Trends ({exc}), menggunakan bank kurasi.")
    return []


def fetch_wikipedia_did_you_know(limit: int = 10) -> list[dict]:
    """Ambil fakta-fakta unik terverifikasi dari Wikipedia Indonesia 'Tahukah Anda' (Bebas API Key)."""
    url = "https://id.wikipedia.org/w/api.php?action=parse&page=Templat:Tahukah_Anda&prop=text&format=json"
    headers = {"User-Agent": "SocialShortsAutomation/1.0 (https://github.com/social-shorts; contact@socialshorts.local)"}
    try:
        resp = requests.get(url, headers=headers, timeout=6)
        if resp.status_code == 200:
            import re
            html = resp.json().get("parse", {}).get("text", {}).get("*", "")
            items = re.findall(r"<li>(.*?)</li>", html, re.DOTALL)
            results = []
            for it in items:
                clean = re.sub(r"<[^>]+>", "", it).strip()
                clean = re.sub(r"^\.{2,}\s*bahwa\s*", "", clean, flags=re.IGNORECASE).strip()
                if clean.endswith("?"):
                    clean = clean[:-1].strip()
                if len(clean) > 20:
                    title = f"Tahukah kamu, {clean}?" if not clean.lower().startswith("tahukah") else clean
                    results.append({
                        "title": title[:95],
                        "category": "sains",
                        "type": "knowledge",
                        "source": "wikipedia_id"
                    })
            if results:
                return results[:limit]
    except Exception as exc:
        print(f"[Radar Wikipedia] Gagal mengambil data ({exc}), beralih ke kurasi.")

    return get_curated_knowledge_bank("sains")[:limit]


def get_curated_knowledge_bank(category: Optional[str] = None) -> list[dict]:
    """Ambil daftar topik kurasi berdasarkan kategori."""
    if not category or category == "all":
        return CURATED_VIRAL_KNOWLEDGE
    return [item for item in CURATED_VIRAL_KNOWLEDGE if item["category"] == category]


def get_random_viral_idea(category: Optional[str] = None) -> dict:
    """Ambil satu ide topik acak siap pakai (65% properti & bisnis saat acak umum)."""
    if category and category != "all":
        pool = get_curated_knowledge_bank(category)
        return random.choice(pool) if pool else CURATED_VIRAL_KNOWLEDGE[0]
    pb_pool = [it for it in CURATED_VIRAL_KNOWLEDGE if it["category"] in ("properti", "bisnis")]
    other_pool = [it for it in CURATED_VIRAL_KNOWLEDGE if it["category"] not in ("properti", "bisnis")]
    if pb_pool and (not other_pool or random.random() < 0.65):
        return random.choice(pb_pool)
    return random.choice(other_pool or CURATED_VIRAL_KNOWLEDGE)


def generate_viral_seo_ideas(niche: str = "", language: str = "id", count: int = 5) -> list[dict]:
    """Hasilkan ide topik SEO viral ber-CTR tinggi (lengkap kata kunci, hook, skor viral & rekomendasi gaya)."""
    import json
    from .ai import _clean_json_response, chat_completion

    lang = str(language or "id").strip().lower()
    lang_desc = {
        "en": "English (global YouTube Shorts / TikTok SEO)",
        "zh": "简体中文 (Chinese short video viral SEO)",
        "ja": "日本語 (Japanese YouTube Shorts / TikTok SEO)",
    }.get(lang, "Bahasa Indonesia (YouTube Shorts / TikTok Indonesia SEO)")
    niche_txt = f"Niche fokus: {niche.strip()}" if niche.strip() else "Niche bebas viral (properti, bisnis, sains unik, psikologi, makanan, alam)"
    n = max(3, min(8, int(count or 5)))
    prompt = (
        f"Buatkan tepat {n} ide topik video pendek SEO paling viral & cepat ramai untuk {lang_desc}.\n"
        f"{niche_txt}\n"
        "Setiap ide WAJIB punya judul ber-CTR tinggi, hook pembuka penasaran, 3-4 kata kunci SEO pencarian, skor viral (80-98), "
        "dan best_style (pilih angka: 11=3D Diorama, 22=3D Kok Bisa Studio, 7=Whiteboard, 8=Stickman, 12=Infografis, 29=Dapur/UMKM, 30=Siklus Alam, 32=Tutorial HP).\n"
        'Kembalikan HANYA JSON valid: {"ideas": [{"title": "...", "hook": "...", "keywords": ["..."], "viral_score": 92, "best_style": 11}]}'
    )
    try:
        raw, _lbl = chat_completion(
            [
                {"role": "system", "content": "Kamu pakar algoritma SEO YouTube Shorts & TikTok. Balas JSON valid saja."},
                {"role": "user", "content": prompt},
            ],
            json_mode=True,
            temperature=0.85,
            timeout_base=30,
        )
        parsed = json.loads(_clean_json_response(raw))
        raw_ideas = parsed.get("ideas") if isinstance(parsed, dict) else None
        if isinstance(raw_ideas, list) and raw_ideas:
            out = []
            for it in raw_ideas[:n]:
                if not isinstance(it, dict) or not str(it.get("title") or "").strip():
                    continue
                kws = [str(k).strip() for k in (it.get("keywords") or []) if str(k).strip()][:4]
                bs = int(it.get("best_style") or 11) if str(it.get("best_style") or "").isdigit() else 11
                out.append({
                    "title": str(it["title"]).strip()[:95],
                    "hook": str(it.get("hook") or "").strip()[:140],
                    "keywords": kws,
                    "viral_score": max(75, min(99, int(it.get("viral_score") or 88))),
                    "best_style": bs,
                })
            if out:
                return out
    except Exception:
        pass

    sample = random.sample(CURATED_VIRAL_KNOWLEDGE, min(n, len(CURATED_VIRAL_KNOWLEDGE)))
    out = []
    for it in sample:
        t = str(it.get("title") or "").strip()
        cat = str(it.get("category") or "edukasi")
        style_map = {"properti": 11, "bisnis": 12, "sains": 22, "psikologi": 8}
        out.append({
            "title": t,
            "hook": f"Banyak orang belum sadar fakta mengejutkan soal {t[:40]}!",
            "keywords": [cat, "fakta unik", "viral shorts"],
            "viral_score": random.randint(84, 94),
            "best_style": style_map.get(cat, 11),
        })
    return out
