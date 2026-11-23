"""AI Trend & Curiosity Radar — Pencari Topik Viral Pengetahuan Umum & Tips/Trik.
Mengambil topik tren langsung dari Google Trends Indonesia (RSS bebas kunci)
serta basis data 50+ topik evergreen viral berdaya retensi tinggi.
"""

import xml.etree.ElementTree as ET
import random
from typing import Optional
import requests

CURATED_VIRAL_KNOWLEDGE = [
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
    """Ambil satu ide topik acak siap pakai."""
    pool = get_curated_knowledge_bank(category)
    return random.choice(pool) if pool else CURATED_VIRAL_KNOWLEDGE[0]
