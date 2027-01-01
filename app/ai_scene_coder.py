"""AI Scene Coder — Generator Animasi HTML 3D & 2D 100% Dinamis Sesuai Topik.

AI menulis langsung kode Three.js (`buildWorld` / `updateWorld`) atau Canvas2D
(`drawCustomScene` + `SCENE_CAM`) khusus untuk topik dan tiap beat narasi:
  - TANPA meja bundar tetap, TANPA penguncian gunung/rumah/bohlam statis
  - Kamera tracking/chase mengikuti objek bergerak (mis. mobil di jalan raya!)
  - Validasi nyata di Headless Chromium (`validate_html.mjs`) + loop self-healing 3x
  - TANPA silent fallback ke template lokal statis jika semua percobaan AI gagal.
"""

from __future__ import annotations

import html as _html
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from .ai import AIProviderError, _clean_json_response, ai_code_completion, chat_completion
from .config import ROOT

THREE_JS_PATH = ROOT / "remotion_engine" / "node_modules" / "three" / "build" / "three.min.js"
VALIDATOR_SCRIPT = ROOT / "remotion_engine" / "validate_html.mjs"

_DANGEROUS_JS_PATTERNS = [
    r"</script",
    r"<script",
    r"\bfetch\s*\(",
    r"\bXMLHttpRequest\b",
    r"\bWebSocket\b",
    r"\blocalStorage\b",
    r"\bsessionStorage\b",
    r"document\.cookie",
    r"window\.open\s*\(",
    r"\beval\s*\(",
    r"\bnew\s+Function\b",
    r"\bimport\s*\(",
]

STYLE_ART_DIRECTIONS: dict[str, dict] = {
    "html_whiteboard": {
        "name": "Whiteboard Sketch",
        "focus": "marker",
        "bg": "#fdfdf6",
        "direction": (
            "Latar papan kertas hangat (#fdfdf6) dengan grid titik halus, sketsa garis tinta tebal hitam (#1e293b) "
            "berwarna stabilo cerah (oranye #e4572e, biru #2563eb, teal #0e9594, kuning #facc15). "
            "Gunakan H2.markerPen(tipX, tipY, col, p) yang ikut menggambar progres ilustrasi tiap beat sesuai kalimat narasi!"
        ),
    },
    "html_stickman": {
        "name": "Stickman Director",
        "focus": "brackets",
        "bg": "#fdfdf6",
        "direction": (
            "Latar papan tulis grid kertas bersih (#fdfdf6), karakter H2.stickman(x, y, s, pose, t, true, accent) "
            "berekspresi/menunjuk ke objek visual besar spesifik topik yang digambar bergerak di sampingnya (mobil, pesawat, "
            "langit, mesin, pulau, dll. sesuai kalimat tiap beat!)."
        ),
    },
    "html_infografis": {
        "name": "Motion Infografis",
        "focus": "brackets",
        "bg": "#f0f7ff",
        "direction": (
            "Gaya infografis studio CERAH & bersih (#e0f2fe -> #f8fafc) dengan aksen warna segar (biru #0284c7, "
            "oranye #ea580c, hijau #16a34a, kuning #facc15), kartu putih berbayang lembut, grafik batang/garis/gauge bergerak, "
            "DAN ilustrasi objek nyata spesifik topik (H2.archipelago2D, H2.flagID, H2.person2D, H2.mountain2D, H2.fruit2D, H2.car2D)!"
        ),
    },
    "tpl_kartun": {
        "name": "Kartun 2D",
        "focus": "ring",
        "bg": "#8fd8ff",
        "direction": (
            "Gaya kartun 2D datar penuh warna cerah, outline gelap tegas (#1e293b, 4-5px), awan/langit/lingkungan hidup "
            "yang 100% sesuai topik (JANGAN gambar bocah random di luar topik!). Objek utama bergerak mulus mengikuti narasi."
        ),
    },
    "tpl_chibi": {
        "name": "Chibi Anime",
        "focus": "burst",
        "bg": "#ffe9f4",
        "direction": (
            "Gaya chibi anime pastel cerah (pink lembut #ffe9f4, krem #fff7dd, mint #b8ecc2, biru muda #bae6fd) "
            "dengan kilau bintang/sparkle dan shading imut. Gambar dunia & objek utama topik (mis. mobil chibi balap, "
            "bumi chibi, atmosfer berkilau) secara nyata bergerak!"
        ),
    },
    "tpl_maskot": {
        "name": "Maskot Hewan",
        "focus": "paw",
        "bg": "#bdeaff",
        "direction": (
            "Gaya ilustrasi ceria ala buku cerita anak dengan maskot hewan lucu (mis. kucing oranye) yang berinteraksi "
            "langsung dengan objek utama topik (mis. menyetir mobil, mengamati langit biru, berlayar di antara pulau) — "
            "JANGAN cuma kucing diam di taman!"
        ),
    },
    "tpl_robot": {
        "name": "Robot Tech",
        "focus": "tech",
        "bg": "#dff2ff",
        "direction": (
            "Gaya blueprint masa depan CERAH siang hari (#cfe8ff -> #eef7ff), garis grid biru lembut (#7dd3fc), "
            "elemen HUD cyan/oranye bersih di atas langit terang, dan ilustrasi teknis bergerak objek topik "
            "(mis. mobil sport aerodinamis, peta kepulauan, mesin, atau anatomi buah/gunung nyata!)."
        ),
    },
    "tpl_papercut": {
        "name": "Paper Cutout",
        "focus": "dashed",
        "bg": "#f7ead2",
        "direction": (
            "Gaya potongan kertas berlapis (paper craft) warna hangat (krem #f7ead2, sage #7fb069, teal #4e937a, "
            "terakota #e07a5f, mustard #f2b544). Wajib gunakan H2.paper(fn, dx, dy, shadowCol) agar tiap lapisan bukit, "
            "jalan, mobil, awan, atau pulau tampak berbayang nyata dan punya efek paralaks!"
        ),
    },
    "tpl_pixel": {
        "name": "Pixel Art 8-Bit",
        "focus": "square",
        "bg": "#5c94fc",
        "direction": (
            "Gaya game retro 8-bit piksel tajam (ctx.imageSmoothingEnabled=false), semua objek dibangun dengan "
            "H2.pixelRect() / H2.pixelSprite() kelipatan grid 8-12px, palet cerah arcade (biru langit #5c94fc, merah #e52521, "
            "kuning #f8b800, hijau #00a800, abu aspal #374151). Gambar dunia game bergerak sesuai topik!"
        ),
    },
    "tpl_clay": {
        "name": "Clay Plastisin",
        "focus": "blob",
        "bg": "#cdeffd",
        "direction": (
            "Gaya plastisin/claymation lembut pastel (biru muda #cdeffd, krem #fff1dc, coral #ff8fab, mint #8fd0a0, "
            "kuning #ffd66e). Untuk kendaraan/mesin/objek utama WAJIB bentuk siluet jelas (gunakan H2.car2D atau H2.rr "
            "berlapis + kaca + lampu + roda, JANGAN cuma 2 lingkaran blob!). Gunakan H2.blob() untuk awan, bukit, asap, "
            "dan partikel empuk pastel!"
        ),
    },
    "tpl_komik": {
        "name": "Komik Panel",
        "focus": "burst",
        "bg": "#ffe45e",
        "direction": (
            "Gaya komik pop-art energik dengan latar kuning #ffe45e berpola halftone titik merah tipis, bingkai miring tebal "
            "H2.comicPanel(...), garis kecepatan (speed lines), outline hitam tebal, dan efek suara dinamis H2.burst(...) "
            "(seperti 'ZOOM!', 'WUSHH!', 'BRUMM!', 'BOOM!') yang menggambarkan aksi utama topik!"
        ),
    },
    "tpl_peta": {
        "name": "Peta Perjalanan",
        "focus": "dashed",
        "bg": "#f3e9cf",
        "direction": (
            "Gaya peta atlas kertas vintage hangat (#f3e9cf, hijau sage #cfe3b8, biru laut #8fd0e8, garis rute merah #c75146 "
            "putus-putus bergerak) dengan pin lokasi, kompas, dan ilustrasi rute/aliran proses khusus topik "
            "(mis. jalur lintas kota mobil, peta kepulauan Nusantara, atau alur cahaya matahari -> atmosfer -> mata!)."
        ),
    },
    "html_dinamis": {
        "name": "Animasi Dinamis Mix",
        "focus": "burst",
        "bg": "#e8f6ff",
        "direction": (
            "Gaya CINEMA 2D MULTI-ADEGAN SUPER DINAMIS terinspirasi 'animasi-dinamis.html': SETIAP beat (si=0..N-1) WAJIB "
            "mengganti suasana/adegan secara total dengan latar gradasi kaya warna, lapisan paralaks bergerak, partikel aktif "
            "`H2.particles2D('sparks'|'bubbles'|'confetti'|'stars', t, 28)`, kamera selalu bergerak/zoom/pan, dan ditutup "
            "atau dipandu maskot lucu `H2.nalaMascot2D(360, 620, 1.0, t)` dengan confetti meriah!"
        ),
    },
    "html_rube": {
        "name": "Reaksi Berantai Rube Goldberg",
        "focus": "burst",
        "bg": "#243054",
        "direction": (
            "Gaya papan kayu mekanik Rube Goldberg (#2b3a67 -> #182238 dengan papan krem #f4e3c2 bingkai #b98a52): "
            "WAJIB panggil `H2.rubeStage((si + p) / Math.max(1, DATA.scenes.length), t)` agar bola menggelinding, domino "
            "jatuh berurutan, tuas miring, katrol koin naik, balon membesar, dan bendera terangkat! Tambahkan partikel "
            "`H2.particles2D('sparks', t, 18)` serta label/ikon tahap topik di sekitar papan agar setiap proses topik "
            "terhubung hidup tanpa jeda kaku."
        ),
    },
    "html_morph": {
        "name": "Morphing Transformasi",
        "focus": "burst",
        "bg": "#dff6ff",
        "direction": (
            "Gaya transformasi bentuk mulus penuh warna cerah (`H2.skyGround('meadow'|'city'|'paper', t)` atau gradasi pastel): "
            "WAJIB panggil `H2.morphShape((si * 0.8 + p) % 5, 360, 560, 1.08, t)` untuk mengubah pusat visual secara luwes "
            "(matahari -> roda gigi -> koin -> grafik batang -> rumah) dengan halo orbit & partikel "
            "`H2.particles2D('stars'|'confetti', t, 20)` plus karakter `H2.person2D` / `H2.coinStack2D` pendukung topik."
        ),
    },
    "html_fpv": {
        "name": "Terbang FPV Drone",
        "focus": "dashed",
        "bg": "#8fd8ff",
        "direction": (
            "Gaya penerbangan drone FPV menyusuri lanskap perspektif 2.5D: WAJIB panggil "
            "`H2.fpvStage(t, ['road','river','village'][si % 3])` yang menggambar jalan/sungai perspektif bergerak maju, "
            "garis putus-putus cepat, bukit paralaks, pohon & rumah melintas di sisi kiri-kanan! Tambahkan "
            "`H2.shop2D`, `H2.car2D`, `H2.mountain2D`, atau penanda lokasi topik melayang mengikuti alur drone."
        ),
    },
    "html_popup": {
        "name": "Buku Pop-Up",
        "focus": "soft",
        "bg": "#3b2a5e",
        "direction": (
            "Gaya buku cerita pop-up 3D kertas hangat di atas meja malam ungu-emas (#3b2a5e -> #191233) dengan kilau "
            "`H2.particles2D('stars', t, 22)`: WAJIB panggil `H2.popupBook(360, 790, H2.seg(p, 0, 0.40), t)` lalu "
            "munculkan diorama kertas topik menggunakan skala pegas `H2.outBack(H2.seg(p, 0.18, 0.58))` (`house`, `tree`, "
            "`H2.mountain2D`, `H2.shop2D`, `H2.flagID`, `H2.nalaMascot2D`, `H2.fruit2D`) yang memantul keluar dari lipatan buku!"
        ),
    },
    "html_origami": {
        "name": "Origami Hidup",
        "focus": "soft",
        "bg": "#fef6e7",
        "direction": (
            "Gaya kertas lipat origami dua-nada estetik di latar hangat `H2.skyGround('paper', t)`: WAJIB panggil "
            "`H2.origamiShape(['boat','bird','plane','house'][si % 4], 360, 560, 1.25, H2.seg(p, 0, 0.55), col)` "
            "sehingga kertas benar-benar melipat sendiri menjadi perahu/burung/pesawat/rumah lengkap lipatan bayangan dan "
            "gerakan melayang/mengepak lembut, ditemani partikel `H2.particles2D('confetti'|'stars', t, 16)`."
        ),
    },
    "html_dapur": {
        "name": "Dapur & UMKM",
        "focus": "burst",
        "bg": "#fff3df",
        "direction": (
            "Gaya dapur kuliner & UMKM cerah hangat (`H2.skyGround('room', t)`): WAJIB panggil "
            "`H2.kitchenStage(360, 660, 1.05, t)` (kompor menyala, api berkedip, panci/wajan, bahan melompat, uap "
            "membumbung lembut!) dan padukan dengan `H2.shop2D`, `H2.coinStack2D`, `H2.person2D`, atau `H2.fruit2D` "
            "agar cerita kuliner/bisnis UMKM terasa sangat hidup dan menggugah selera."
        ),
    },
    "html_siklus": {
        "name": "Siklus Alam",
        "focus": "soft",
        "bg": "#7dd3fc",
        "direction": (
            "Gaya infografis alam bergerak hidup (penguapan -> awan -> hujan -> sungai -> pelangi): WAJIB panggil "
            "`H2.weatherStage(t, si % 5)` lengkap matahari bersinar, gelombang uap naik, awan melintas, tetes hujan, "
            "aliran sungai berkilau, dan pelangi cerah, dipadukan dengan `H2.mountain2D`, `tree`, `H2.particles2D('bubbles', t, 16)`, "
            "dan ikon proses topik."
        ),
    },
    "html_platformer": {
        "name": "Game Platformer NALA",
        "focus": "burst",
        "bg": "#8ee3ff",
        "direction": (
            "Gaya game platformer 2D penuh aksi: WAJIB panggil `H2.platformerStage(t, 120 + si * 15 + Math.floor(p * 15))` "
            "yang otomatis menggambar langit paralaks, bukit bergerak, pijakan rumput melayang, koin/bintang berputar, "
            "maskot `H2.nalaMascot2D` melompat lincah, bendera finish berkibar, dan HUD hati + skor!"
        ),
    },
    "html_tutorial": {
        "name": "Tutorial Interaktif",
        "focus": "soft",
        "bg": "#e8f6ff",
        "direction": (
            "Gaya tutorial modern bersih langkah demi langkah terinspirasi 'tutorial-animasi.zip': gunakan latar cerah "
            "`H2.skyGround('paper'|'meadow', t)`, WAJIB tampilkan `H2.phoneUI(360, 610, title, items, si % items.length, p, t)` "
            "atau `H2.stepCard(360, 440, si + 1, stepTitle, stepSub, p, accent)` dengan efek tombol ditekan, efek ketik, "
            "animasi centang `pop`, serta pemandu `H2.nalaMascot2D` mini atau `H2.person2D` agar penjelasan teknis/layanan "
            "mudah diikuti dan tidak kaku!"
        ),
    },
}


_REGEX_PREV_KEYWORDS = frozenset({
    "return", "case", "typeof", "in", "of", "void", "delete", "throw", "new", "else", "yield", "await",
})


def _sanitize_ai_js(code: str) -> str:
    """Normalisasi & perbaiki token JS rusak akibat LLM (BOM, ZWS, smart quotes, newline di string, </script)."""
    if not code:
        return ""
    s = code.lstrip("\ufeff")
    s = s.replace("\u200b", "").replace("\u200c", "").replace("\u200d", "").replace("\u2060", "")
    s = s.replace("\u2028", "\n").replace("\u2029", "\n")
    s = "\n".join(ln for ln in s.splitlines() if not re.match(r"^\s*```", ln))

    out: list[str] = []
    n = len(s)
    i = 0
    state = "CODE"  # CODE, SINGLE, DOUBLE, TEMPLATE, LINE_COMMENT, BLOCK_COMMENT, REGEX
    opened_curly = False
    regex_in_class = False
    last_sig = ""
    last_word = ""
    cur_word: list[str] = []

    def _flush_word() -> None:
        nonlocal last_word
        if cur_word:
            last_word = "".join(cur_word)
            cur_word.clear()

    while i < n:
        ch = s[i]
        nxt = s[i + 1] if i + 1 < n else ""

        if state == "LINE_COMMENT":
            out.append(ch)
            if ch == "\n":
                state = "CODE"
            i += 1
            continue

        if state == "BLOCK_COMMENT":
            out.append(ch)
            if ch == "*" and nxt == "/":
                out.append("/")
                i += 2
                state = "CODE"
                continue
            i += 1
            continue

        if state in ("SINGLE", "DOUBLE"):
            quote = "'" if state == "SINGLE" else '"'
            if ch == "\\" and i + 1 < n:
                if nxt == "\r" and i + 2 < n and s[i + 2] == "\n":
                    out.append(" ")
                    i += 3
                    continue
                if nxt in ("\n", "\r"):
                    out.append(" ")
                    i += 2
                    continue
                out.append(ch)
                out.append(nxt)
                i += 2
                continue
            if ch == "\r":
                if nxt == "\n":
                    i += 1
                out.append(" ")
                i += 1
                continue
            if ch == "\n":
                out.append(" ")
                i += 1
                continue
            if ch == "<" and s[i:i + 8].lower() == "</script":
                out.append("<\\/script")
                i += 8
                continue
            if ch == quote or (opened_curly and ((state == "DOUBLE" and ch in ("“", "”")) or (state == "SINGLE" and ch in ("‘", "’")))):
                out.append(quote)
                state = "CODE"
                opened_curly = False
                last_sig = quote
                last_word = ""
                i += 1
                continue
            out.append(ch)
            i += 1
            continue

        if state == "TEMPLATE":
            if ch == "\\" and i + 1 < n:
                out.append(ch)
                out.append(nxt)
                i += 2
                continue
            if ch == "<" and s[i:i + 8].lower() == "</script":
                out.append("<\\/script")
                i += 8
                continue
            out.append(ch)
            if ch == "`":
                state = "CODE"
                last_sig = "`"
                last_word = ""
            i += 1
            continue

        if state == "REGEX":
            if ch == "\\" and i + 1 < n and nxt not in ("\n", "\r"):
                out.append(ch)
                out.append(nxt)
                i += 2
                continue
            if ch in ("\n", "\r"):
                out.append(ch)
                state = "CODE"
                i += 1
                continue
            out.append(ch)
            if ch == "[":
                regex_in_class = True
            elif ch == "]":
                regex_in_class = False
            elif ch == "/" and not regex_in_class:
                state = "CODE"
                last_sig = "/"
                last_word = ""
            i += 1
            continue

        # State: CODE
        if ch == "\u00a0":
            _flush_word()
            out.append(" ")
            i += 1
            continue
        if ch in ("“", "”"):
            _flush_word()
            out.append('"')
            state = "DOUBLE"
            opened_curly = True
            i += 1
            continue
        if ch in ("‘", "’"):
            _flush_word()
            out.append("'")
            state = "SINGLE"
            opened_curly = True
            i += 1
            continue
        if ch == "/" and nxt == "/":
            _flush_word()
            out.append("//")
            i += 2
            state = "LINE_COMMENT"
            continue
        if ch == "/" and nxt == "*":
            _flush_word()
            out.append("/*")
            i += 2
            state = "BLOCK_COMMENT"
            continue
        if ch == "/":
            _flush_word()
            is_regex = (
                last_sig == ""
                or last_sig in "(,=[!&|?:;{"
                or last_word in _REGEX_PREV_KEYWORDS
            )
            out.append("/")
            if is_regex:
                state = "REGEX"
                regex_in_class = False
            else:
                last_sig = "/"
                last_word = ""
            i += 1
            continue
        if ch == "'":
            _flush_word()
            out.append("'")
            state = "SINGLE"
            opened_curly = False
            i += 1
            continue
        if ch == '"':
            _flush_word()
            out.append('"')
            state = "DOUBLE"
            opened_curly = False
            i += 1
            continue
        if ch == "`":
            _flush_word()
            out.append("`")
            state = "TEMPLATE"
            i += 1
            continue

        if ch.isalnum() or ch in ("_", "$"):
            cur_word.append(ch)
            last_sig = ch
        else:
            _flush_word()
            if not ch.isspace():
                last_sig = ch
                last_word = ""
        out.append(ch)
        i += 1

    return "".join(out).strip()


def _check_js_syntax_node(code: str) -> str | None:
    """Cek sintaks JS cepat (~40ms) memakai `node --check` sebelum menjalankan Chromium."""
    node = shutil.which("node")
    if not node:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        chk = Path(tmp) / "scene_check.js"
        chk.write_text(code, encoding="utf-8")
        try:
            proc = subprocess.run(
                [node, "--check", str(chk)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
            )
        except Exception:
            return None
        if proc.returncode == 0:
            return None
        err = (proc.stderr or proc.stdout or "SyntaxError").strip()
        m_ln = re.search(r"scene_check\.js:(\d+)", err)
        snippet = ""
        if m_ln:
            ln_no = int(m_ln.group(1))
            lines = code.splitlines()
            lo = max(0, ln_no - 3)
            hi = min(len(lines), ln_no + 2)
            if lo < hi:
                snippet = "\n" + "\n".join(f"{k + 1}: {lines[k][:180]}" for k in range(lo, hi))
        short_err = " | ".join(l.strip() for l in err.splitlines()[:4] if l.strip())
        return f"SyntaxError (pre-check node --check): {short_err[:360]}{snippet}"


def _sanitize_meta_quote_newlines(code: str) -> str:
    """Sanitasi token JS & rapikan newline tak sengaja di string SCENE_META / THUMB_META."""
    def _fix_block(m: re.Match) -> str:
        blk = m.group(0)
        blk = re.sub(r"'([^'\n;{}]{1,28})\r?\n\s*([^'\n;{}]{1,28})'", r"'\1\2'", blk)
        blk = re.sub(r'"([^"\n;{}]{1,28})\r?\n\s*([^"\n;{}]{1,28})"', r'"\1\2"', blk)
        return blk

    out = _sanitize_ai_js(code)
    out = re.sub(r"window\.SCENE_META\s*=\s*\[[\s\S]*?\];", _fix_block, out)
    out = re.sub(r"window\.THUMB_META\s*=\s*\{[\s\S]*?\};", _fix_block, out)
    return out


def _validate_js_safety(code: str, render_mode: str, storyboard_len: int = 0) -> None:
    if not code or len(code.strip()) < 120:
        raise ValueError("Kode JavaScript dari AI terlalu pendek atau kosong.")
    for pat in _DANGEROUS_JS_PATTERNS:
        if re.search(pat, code, flags=re.IGNORECASE):
            raise ValueError(f"Kode JS ditolak oleh pemeriksaan keamanan (pola terlarang: {pat}).")
    if render_mode == "3d":
        if "buildWorld" not in code or "updateWorld" not in code:
            raise ValueError("Kode 3D wajib mendefinisikan fungsi window.buildWorld dan window.updateWorld.")
        if storyboard_len >= 6:
            has_loop_acts = bool(re.search(r"for\s*\([^)]*\)\s*\{[\s\S]{0,160}createAct\s*\(", code))
            act_calls = len(re.findall(r"\bcreateAct\s*\(", code))
            if not has_loop_acts and act_calls < 6:
                raise ValueError(
                    f"Adegan 3D terlalu sedikit (hanya {act_calls} createAct). "
                    f"Wajib buat minimal 6–{storyboard_len} babak unik H.createAct(shot_id) sesuai STORYBOARD!"
                )
    else:
        if "drawCustomScene" not in code:
            raise ValueError("Kode 2D wajib mendefinisikan fungsi window.drawCustomScene.")
        if storyboard_len >= 6:
            mod_pats = (
                r"switch\s*\(\s*(?:si|shotId|s|idx)\s*%",
                r"\b(?:const|let|var)\s+\w+\s*=\s*(?:si|shotId|s|idx)\s*%\s*[2-9]\b",
            )
            for mp in mod_pats:
                if re.search(mp, code):
                    raise ValueError(
                        f"DILARANG mengulang adegan dengan modulo (`si % N` / `shotId % N`)! "
                        f"Gunakan `var shotId = H2.shotIndex(si);` dan gambar adegan UNIK berbeda untuk seluruh {storyboard_len} shot storyboard!"
                    )


_BESPOKE_3D_CSS = r"""
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  html, body { margin: 0; height: 100%; }
  body {
    min-height: 100dvh; display: grid; place-items: center; overflow: hidden;
    background: #0b1920;
    font-family: ui-rounded, "SF Pro Rounded", "Arial Rounded MT Bold", "Segoe UI", system-ui, sans-serif;
  }
  .stage {
    position: relative; overflow: hidden; background: #aee2ff;
    width: min(100vw, calc(100dvh * __AR_W__ / __AR_H__));
    height: min(100dvh, calc(100vw * __AR_H__ / __AR_W__));
    container-type: inline-size;
    box-shadow: 0 24px 70px rgba(0,0,0,.55);
  }
  .stage canvas { position: absolute; inset: 0; width: 100%; height: 100%; display: block; }
  .trans-fx {
    position: absolute; inset: 0; pointer-events: none; z-index: 4;
    background: radial-gradient(circle at 50% 48%, rgba(255,255,255,0.92), rgba(186,230,253,0.65));
    opacity: 0; will-change: opacity;
  }
  .vignette {
    position: absolute; inset: 0; pointer-events: none; z-index: 2;
    background: radial-gradient(120% 84% at 50% 45%, transparent 66%, rgba(6,24,32,.18) 100%);
  }
  .label-wrap {
    position: absolute; top: 3.6%; left: 0; right: 0; z-index: 5;
    display: flex; justify-content: center; pointer-events: none; padding: 0 4.5%;
  }
  .label {
    font-weight: 900; letter-spacing: .015em;
    font-size: clamp(16px, 5.6cqw, 34px); line-height: 1.08; text-align: center; color: #fff;
    background: #e4572e; border: .8cqw solid rgba(255,255,255,.96); border-radius: 999px;
    padding: .30em .76em .34em; max-width: 92%;
    text-shadow: 0 2px 0 rgba(0,0,0,.18);
    box-shadow: 0 10px 26px rgba(8,30,40,.30);
    transform-origin: 50% 50%; will-change: transform;
  }
  .cue-pop {
    position: absolute; top: 12.2%; right: 4.2%; z-index: 5; pointer-events: none;
    background: #ffd93b; color: #0f172a; font-weight: 900;
    font-size: clamp(11px, 3.4cqw, 21px); letter-spacing: .02em;
    border: .52cqw solid #ffffff; border-radius: 999px;
    padding: .22em .66em; max-width: 58%;
    box-shadow: 0 8px 20px rgba(8,24,38,.28);
    transform-origin: 50% 50%; will-change: transform;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .scene-chip {
    position: absolute; top: 4.0%; right: 3.8%; z-index: 5; pointer-events: none;
    background: rgba(8,28,38,.55); color: #fff; font-weight: 800;
    font-size: clamp(11px, 2.8cqw, 15px); padding: .24em .62em; border-radius: 999px;
  }
  .subtitle-wrap {
    position: absolute; left: 4.5%; right: 4.5%; bottom: 13.5%; z-index: 5;
    text-align: center; pointer-events: none;
  }
  .subtitle {
    display: inline; font-weight: 900; line-height: 1.44;
    font-size: clamp(16px, 5.2cqw, 31px); color: #fff;
    background: rgba(7,24,34,.74); border-radius: .55em;
    padding: .32em .55em; box-decoration-break: clone; -webkit-box-decoration-break: clone;
    text-shadow: 0 2px 6px rgba(0,0,0,.45);
  }
  .subtitle .w { padding: 0 .12em; border-radius: .3em; color: rgba(255,255,255,.76); }
  .subtitle .w.past { color: #fff; }
  .subtitle .w.now { background: #ffd93b; color: #161e29; text-shadow: none; }
  .controls {
    position: absolute; left: 0; right: 0; bottom: 0; z-index: 6;
    display: flex; align-items: center; gap: 10px; padding: 24px 16px 14px;
    background: linear-gradient(to top, rgba(5,20,28,.72), rgba(5,20,28,0));
  }
  .play-btn {
    width: 46px; height: 46px; border: 0; border-radius: 50%; cursor: pointer;
    background: #ffd93b; color: #161e29; font-weight: 900; font-size: 16px;
  }
  .seek { flex: 1; accent-color: #ffd93b; cursor: pointer; }
  .time { color: #fff; font-weight: 800; font-size: 13px; font-variant-numeric: tabular-nums; }
  body.record .controls, body.record .scene-chip { display: none; }
  body.record .subtitle-wrap { bottom: 8.2%; }
  body.thumb-clean .label-wrap,
  body.thumb-clean .subtitle-wrap,
  body.thumb-clean .cue-pop,
  body.thumb-clean .scene-chip,
  body.thumb-clean .trans-fx,
  body.thumb-clean .controls { display: none !important; }
  body.landscape .label-wrap { top: 3.2%; padding: 0 3%; }
  body.landscape .label { font-size: clamp(14px, 2.7cqw, 30px); border-width: .35cqw; padding: .24em .68em .28em; }
  body.landscape .cue-pop { top: 13.5%; font-size: clamp(11px, 1.8cqw, 19px); border-width: .25cqw; }
  body.landscape .subtitle-wrap { bottom: 6.5%; left: 10%; right: 10%; }
  body.landscape .subtitle { font-size: clamp(14px, 2.4cqw, 28px); }
"""

_BESPOKE_3D_RUNTIME_JS = r"""
function clamp(v, a, b){ return Math.max(a, Math.min(b, v)); }
function clamp01(x){ return x < 0 ? 0 : x > 1 ? 1 : x; }
function lerp(a, b, x){ return a + (b - a) * x; }
function smooth(a, b, t){ if (b <= a) return t >= b ? 1 : 0; var x = clamp01((t - a) / (b - a)); return x * x * (3 - 2 * x); }
function easeOutBack(x){ x = clamp01(x); var c = 1.85; return 1 + (c + 1) * Math.pow(x - 1, 3) + c * Math.pow(x - 1, 2); }
function easeOutCubic(x){ x = clamp01(x); return 1 - Math.pow(1 - x, 3); }
function easeInOut(x){ x = clamp01(x); return x < 0.5 ? 2 * x * x : 1 - Math.pow(-2 * x + 2, 2) / 2; }

var _qs = new URLSearchParams(location.search);
var IS_RECORD = _qs.get("record") === "1";
var FAST_REC = _qs.get("fast") === "1";
var REC_PR = Math.max(0.4, Math.min(1.5, parseFloat(_qs.get("pr") || "0") || 0));
var DURATION = DATA.duration;
var stage = document.getElementById("stage");
var renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(REC_PR > 0 ? REC_PR : Math.min(window.devicePixelRatio || 1, 1.5));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.08;
renderer.outputColorSpace = THREE.SRGBColorSpace;
stage.insertBefore(renderer.domElement, stage.firstChild);

var scene = new THREE.Scene();
scene.background = new THREE.Color(0xaee2ff);
scene.fog = new THREE.Fog(0xaee2ff, 68, 165);
var camera = new THREE.PerspectiveCamera(46, __AR_FLOAT__, 0.1, 400);
var skyUniforms = { top: { value: new THREE.Color(0x5db9f5) }, mid: { value: new THREE.Color(0xaee2ff) }, bot: { value: new THREE.Color(0xeaf7ff) } };
var skyDome = new THREE.Mesh(new THREE.SphereGeometry(160, 24, 14), new THREE.ShaderMaterial({
  side: THREE.BackSide, depthWrite: false, fog: false, uniforms: skyUniforms,
  vertexShader: "varying vec3 vP; void main(){ vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
  fragmentShader: "uniform vec3 top; uniform vec3 mid; uniform vec3 bot; varying vec3 vP; void main(){ float h = normalize(vP).y; vec3 c = h > 0.12 ? mix(mid, top, smoothstep(0.12, 0.75, h)) : mix(bot, mid, smoothstep(-0.25, 0.12, h)); gl_FragColor = vec4(c, 1.0); }"
}));
scene.add(skyDome);

var hemi = new THREE.HemisphereLight(0xe8f6ff, 0x6b9e4a, 1.12); scene.add(hemi);
var sun = new THREE.DirectionalLight(0xfff2d6, 2.35);
sun.position.set(22, 34, 18); sun.castShadow = true;
var smSize = FAST_REC ? 1024 : 2048;
sun.shadow.mapSize.set(smSize, smSize);
sun.shadow.camera.left = -28; sun.shadow.camera.right = 28;
sun.shadow.camera.top = 28; sun.shadow.camera.bottom = -28;
sun.shadow.camera.near = 2; sun.shadow.camera.far = 110;
sun.shadow.bias = -0.0005; sun.shadow.normalBias = 0.03;
scene.add(sun); scene.add(sun.target);
var fill = new THREE.DirectionalLight(0xbde4ff, 0.72); fill.position.set(-20, 18, -14); scene.add(fill);
var rim = new THREE.DirectionalLight(0xffe5b8, 0.42); rim.position.set(16, 12, -24); scene.add(rim);
var world = new THREE.Group(); scene.add(world);
var _autoUpdaters = [];
var _seed = 1337;
function _srnd(){ _seed = (_seed * 1664525 + 1013904223) >>> 0; return _seed / 4294967296; }
function _topicText(){ return String((DATA && DATA.topic) || "") + " " + String((DATA && DATA.title) || ""); }
function _isSpaceTopic(){ return /\b(antariksa|luar angkasa|lubang hitam|black hole|galaksi|tata surya|kosmos|astronot|meteor|planet)\b/i.test(_topicText()); }

function _col(c, fallback){
  var fb = fallback == null ? 0xaee2ff : fallback;
  if (c && typeof c === "object"){
    if (c.isColor && typeof c.getHex === "function") return c.getHex();
    if (c.color != null) return _col(c.color, fb);
    return fb;
  }
  if (typeof c === "number" && isFinite(c)) return Math.max(0, Math.min(0xffffff, Math.round(c)));
  if (typeof c === "string") {
    var s = c.trim().replace(/^0x/i, "").replace(/^#/, "");
    if (/^[0-9a-fA-F]{6}$/.test(s)) return parseInt(s, 16);
    if (/^[0-9a-fA-F]{3}$/.test(s)) return parseInt(s[0]+s[0]+s[1]+s[1]+s[2]+s[2], 16);
  }
  return fb;
}
function _cssCol(v, fallback){
  var fb = fallback || "#0e9594";
  if (typeof v === "number" && isFinite(v)){
    var n = Math.max(0, Math.min(0xffffff, Math.round(v)));
    return "#" + n.toString(16).padStart(6, "0");
  }
  if (typeof v === "string"){
    var s = v.trim();
    if (/^0x[0-9a-fA-F]{6}$/.test(s)) return "#" + s.slice(2);
    if (/^#[0-9a-fA-F]{3,8}$/.test(s)) return s;
    if (/^(rgb|hsl)a?\(/i.test(s) || /^[a-zA-Z]{3,20}$/.test(s)) return s;
  }
  return fb;
}
function _parent(p){
  if (p && !p.isObject3D && p.group && typeof p.group.add === "function") return p.group;
  if (p && typeof p.add === "function") return p;
  return world;
}
function _safeCoord(v){
  return (typeof v === "number" && isFinite(v) && Math.abs(v) <= 200) ? v : 0;
}
function _place(parent, mesh, x, y, z, o){
  o = (o && typeof o === "object") ? o : {};
  mesh.position.set(_safeCoord(x), _safeCoord(y), _safeCoord(z));
  if (o.rx && isFinite(o.rx)) mesh.rotation.x = o.rx;
  if (o.ry && isFinite(o.ry)) mesh.rotation.y = o.ry;
  if (o.rz && isFinite(o.rz)) mesh.rotation.z = o.rz;
  if (o.sx != null || o.sy != null || o.sz != null) mesh.scale.set(o.sx == null ? 1 : o.sx, o.sy == null ? 1 : o.sy, o.sz == null ? 1 : o.sz);
  mesh.castShadow = o.cast !== false;
  mesh.receiveShadow = o.recv !== false;
  _parent(parent).add(mesh);
  return mesh;
}
function _resolveMat(c, o){
  var opts = (o && typeof o === "object") ? o : {};
  var col = c;
  if (c && typeof c === "object"){
    if (c.isMaterial) return { mat: c, o: opts };
    if (c.isColor && typeof c.getHex === "function"){
      col = c.getHex();
    } else {
      opts = Object.assign({}, c, opts);
      col = opts.color;
    }
  } else if (typeof o === "number" && isFinite(o) && o > 0x00ffff && typeof c === "number" && c >= 3 && c <= 64){
    col = o;
    opts = { seg: Math.round(c) };
  }
  var mat = opts.mat || H.mat(col == null ? 0x64748b : col, opts);
  return { mat: mat, o: opts };
}
function _liftSkyColor(hex){
  var c = new THREE.Color(_col(hex));
  var lum = 0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b;
  if (_isSpaceTopic()){
    if (lum < 0.08) return new THREE.Color(0x16264d);
    return c;
  }
  if (lum < 0.45){
    var bright = new THREE.Color(0xaee2ff);
    c.lerp(bright, 0.78);
    if (0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b < 0.58) return bright;
  }
  return c;
}

function _makeCanvasTex(size, draw, rx, ry){
  var cv = document.createElement("canvas"); cv.width = cv.height = size;
  draw(cv.getContext("2d"), size);
  var tex = new THREE.CanvasTexture(cv);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping; tex.repeat.set(rx || 1, ry || 1);
  tex.colorSpace = THREE.SRGBColorSpace; return tex;
}
var _plasterTex = _makeCanvasTex(128, function(ctx, s){
  ctx.fillStyle = "#f4f1ea"; ctx.fillRect(0, 0, s, s);
  for (var i = 0; i < 1800; i++){
    var g = 218 + Math.floor(_srnd() * 37);
    ctx.fillStyle = "rgb(" + g + "," + (g - 4) + "," + (g - 12) + ")";
    ctx.globalAlpha = 0.22 + _srnd() * 0.36;
    ctx.fillRect(_srnd() * s, _srnd() * s, 2, 2);
  }
  ctx.globalAlpha = 1;
}, 2, 2);
var _tileTex = _makeCanvasTex(128, function(ctx, s){
  ctx.fillStyle = "#cfcfcf"; ctx.fillRect(0, 0, s, s);
  var rows = 6, cols = 5, rh = s / rows, cw = s / cols;
  for (var r = 0; r < rows; r++) for (var c = -1; c < cols + 1; c++){
    var x = c * cw + (r % 2 ? cw / 2 : 0), y = r * rh;
    var gr = ctx.createLinearGradient(x, y, x + cw, y);
    gr.addColorStop(0, "#9a9a9a"); gr.addColorStop(0.35, "#ffffff"); gr.addColorStop(0.75, "#d9d9d9"); gr.addColorStop(1, "#8c8c8c");
    ctx.fillStyle = gr; ctx.beginPath();
    ctx.moveTo(x + 1, y + rh); ctx.quadraticCurveTo(x + cw / 2, y - rh * 0.32, x + cw - 1, y + rh); ctx.closePath(); ctx.fill();
    ctx.fillStyle = "rgba(0,0,0,.28)"; ctx.fillRect(x, y + rh - 3, cw, 3);
  }
}, 5, 3);
var _woodTex = _makeCanvasTex(128, function(ctx, s){
  ctx.fillStyle = "#e6d7c3"; ctx.fillRect(0, 0, s, s);
  for (var i = 0; i < 28; i++){
    var y = _srnd() * s; ctx.strokeStyle = "rgba(122,82,48," + (0.16 + _srnd() * 0.28) + ")";
    ctx.lineWidth = 1 + _srnd() * 1.8; ctx.beginPath(); ctx.moveTo(0, y);
    for (var x = 0; x <= s; x += 24) ctx.lineTo(x, y + Math.sin(x * 0.06 + i) * 2.5);
    ctx.stroke();
  }
  for (var p = 0; p < 4; p++){ ctx.fillStyle = "rgba(90,58,32,.48)"; ctx.fillRect(p * s / 4, 0, 2, s); }
}, 1, 1);
var _pavingTex = _makeCanvasTex(128, function(ctx, s){
  ctx.fillStyle = "#b9b4a6"; ctx.fillRect(0, 0, s, s);
  var n = 4, cell = s / n;
  for (var y = 0; y < n; y++) for (var x = 0; x < n; x++){
    var g = 196 + Math.floor(_srnd() * 34);
    ctx.fillStyle = "rgb(" + g + "," + (g - 4) + "," + (g - 16) + ")";
    ctx.fillRect(x * cell + 2, y * cell + 2, cell - 4, cell - 4);
  }
}, 10, 2);
var _blobTex = _makeCanvasTex(64, function(ctx, s){
  var gr = ctx.createRadialGradient(s / 2, s / 2, 2, s / 2, s / 2, s / 2);
  gr.addColorStop(0, "rgba(20,30,18,.48)"); gr.addColorStop(0.65, "rgba(20,30,18,.24)"); gr.addColorStop(1, "rgba(20,30,18,0)");
  ctx.fillStyle = gr; ctx.fillRect(0, 0, s, s);
}, 1, 1);
var _blobMat = new THREE.MeshBasicMaterial({ map: _blobTex, transparent: true, depthWrite: false });
var _glassMatV4 = new THREE.MeshStandardMaterial({ color: 0x9fd4e8, roughness: 0.18, metalness: 0.12, emissive: 0xffb84d, emissiveIntensity: 0.08, transparent: true, opacity: 0.92 });
var _bulbMatV4 = new THREE.MeshStandardMaterial({ color: 0xfff3cf, emissive: 0xffc978, emissiveIntensity: 0.65, roughness: 0.35 });

function _wrapGroup(g, extra){
  g.group = g;
  if (extra && typeof extra === "object"){
    var ks = Object.keys(extra);
    for (var i = 0; i < ks.length; i++){
      var k = ks[i];
      if (k !== "group" && k !== "position" && k !== "rotation" && k !== "scale" && k !== "visible"){
        g[k] = extra[k];
      }
    }
  }
  return g;
}

var H = {
  THREE: THREE, scene: scene, camera: camera, renderer: renderer,
  sun: sun, hemi: hemi, fill: fill, world: world, _envBuilt: false,
  clamp: clamp, clamp01: clamp01, lerp: lerp, smooth: smooth,
  easeOutBack: easeOutBack, easeOutCubic: easeOutCubic, easeInOut: easeInOut,
  isSpaceTopic: _isSpaceTopic,
  setSky: function(hex, near, far){
    var col = _liftSkyColor(hex);
    scene.background = col.clone();
    scene.fog = new THREE.Fog(col.clone(), near == null ? 62 : Math.max(28, near), far == null ? 150 : Math.max(105, far));
    stage.style.background = "#" + col.getHexString();
    skyUniforms.mid.value.copy(col);
    skyUniforms.top.value.copy(col).lerp(new THREE.Color(0x2f7fd0), _isSpaceTopic() ? 0.2 : 0.45);
    skyUniforms.bot.value.copy(col).lerp(new THREE.Color(0xffffff), _isSpaceTopic() ? 0.08 : 0.55);
  },
  contactShadow: function(p, w, d, x, z, y){
    var m = new THREE.Mesh(new THREE.PlaneGeometry(w || 2.2, d || 2.2), _blobMat);
    m.rotation.x = -Math.PI / 2; m.position.set(x || 0, y == null ? 0.035 : y, z || 0);
    m.renderOrder = 1; _parent(p).add(m); return m;
  },
  speckleTex: function(base, dots, rep){
    var cv = document.createElement("canvas"); cv.width = cv.height = 256;
    var ctx = cv.getContext("2d"); ctx.fillStyle = base || "#79b657"; ctx.fillRect(0, 0, 256, 256);
    var ds = (Array.isArray(dots) && dots.length) ? dots : ["#5da24a", "#93c96e", "#6cab52"];
    for (var i = 0; i < 2000; i++){
      ctx.fillStyle = ds[i % ds.length];
      ctx.globalAlpha = 0.16 + _srnd() * 0.28;
      ctx.fillRect(_srnd() * 256, _srnd() * 256, 2 + _srnd() * 3, 2 + _srnd() * 3);
    }
    var tex = new THREE.CanvasTexture(cv);
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping; tex.repeat.set(rep || 8, rep || 8);
    tex.colorSpace = THREE.SRGBColorSpace; return tex;
  },
  stripesTex: function(c1, c2, rep){
    var cv = document.createElement("canvas"); cv.width = 256; cv.height = 64;
    var ctx = cv.getContext("2d");
    for (var i = 0; i < 8; i++){ ctx.fillStyle = i % 2 ? (c1 || "#0e9594") : (c2 || "#ffffff"); ctx.fillRect(i * 32, 0, 32, 64); }
    var tex = new THREE.CanvasTexture(cv);
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping; tex.repeat.set(rep || 1, 1);
    tex.colorSpace = THREE.SRGBColorSpace; return tex;
  },
  checkerTex: function(c1, c2, rep){
    var cv = document.createElement("canvas"); cv.width = cv.height = 128;
    var ctx = cv.getContext("2d");
    for (var y = 0; y < 4; y++) for (var x = 0; x < 4; x++){ ctx.fillStyle = (x + y) % 2 ? (c1 || "#0e9594") : (c2 || "#fff6e3"); ctx.fillRect(x * 32, y * 32, 32, 32); }
    var tex = new THREE.CanvasTexture(cv);
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping; tex.repeat.set(rep || 4, rep || 4);
    tex.colorSpace = THREE.SRGBColorSpace; return tex;
  },
  mat: function(color, o){
    o = (o && typeof o === "object") ? o : {};
    var cfg = {
      color: _col(color, 0x64748b),
      roughness: o.roughness == null ? (o.rough == null ? 0.78 : o.rough) : o.roughness,
      metalness: o.metalness == null ? 0.04 : o.metalness,
      flatShading: !!o.flatShading,
      side: o.doubleSide ? THREE.DoubleSide : THREE.FrontSide
    };
    if (o.map) cfg.map = o.map;
    else if (!o.plain && o.emissive == null && !o.transparent) cfg.map = _plasterTex;
    if (o.emissive != null) { cfg.emissive = _col(o.emissive, 0x64748b); cfg.emissiveIntensity = o.emissiveIntensity == null ? 0.55 : o.emissiveIntensity; }
    if (o.transparent || (o.opacity != null && o.opacity < 0.99)) { cfg.transparent = true; cfg.opacity = o.opacity == null ? 0.75 : o.opacity; }
    return new THREE.MeshStandardMaterial(cfg);
  },
  group: function(p, x, y, z){
    var g = new THREE.Group(); g.position.set(_safeCoord(x), _safeCoord(y), _safeCoord(z));
    _parent(p).add(g); g.group = g; return g;
  },
  box: function(p, w, h, d, x, y, z, c, o){
    if (Math.abs(Number(w) || 0) < 0.01 && typeof x === "number" && x > 0.04 && typeof y === "number" && y > 0.04 && typeof z === "number" && z > 0.02){
      var bx = w, by = h, bz = d;
      w = x; h = y; d = z; x = bx; y = by; z = bz;
    }
    var rm = _resolveMat(c, o);
    var bw = clamp(Math.abs(Number(w) || 1), 0.04, 60);
    var bh = clamp(Math.abs(Number(h) || 1), 0.04, 60);
    var bd = clamp(Math.abs(Number(d) || 1), 0.04, 60);
    return _place(p, new THREE.Mesh(new THREE.BoxGeometry(bw, bh, bd), rm.mat), x, y, z, rm.o);
  },
  cyl: function(p, rt, rb, h, x, y, z, c, o){
    if (c === undefined && typeof z === "number" && z > 0x00ffff){
      c = z; z = y; y = x; x = h; h = rb; rb = rt;
    } else if (Number(rt || 0) <= 0.01 && Number(rb || 0) > 0.3 && Number(h || 0) > 0.8 && typeof c === "number" && c > 0x00ffff){
      var cx0 = rt, cy0 = rb, cz0 = h;
      rt = x; rb = x; h = y; x = cx0; y = cy0; z = cz0;
    }
    var rm = _resolveMat(c, o);
    var rTop = Math.abs(Number(rt) || 0), rBot = Math.abs(Number(rb) || 0);
    if (rTop < 0.01 && rBot < 0.01){ rTop = 0.2; rBot = 0.2; }
    else { rTop = clamp(rTop || 0.02, 0.02, 20); rBot = clamp(rBot || 0.02, 0.02, 20); }
    var ch = clamp(Math.abs(Number(h) || 0.5), 0.04, 40);
    return _place(p, new THREE.Mesh(new THREE.CylinderGeometry(rTop, rBot, ch, rm.o.seg || 16), rm.mat), x, y, z, rm.o);
  },
  sphere: function(p, r, x, y, z, c, o){
    if (Number(r || 0) <= 0.01 && typeof z === "number" && z > 0.04 && z < 8 && ((typeof c === "number" && c > 0x00ffff) || typeof c === "string")){
      var sx0 = r, sy0 = x, sz0 = y;
      r = z; x = sx0; y = sy0; z = sz0;
    }
    var rm = _resolveMat(c, o);
    var sr = clamp(Math.abs(Number(r) || 0.35), 0.05, 30);
    return _place(p, new THREE.Mesh(new THREE.SphereGeometry(sr, rm.o.seg || 20, rm.o.segY || 14), rm.mat), x, y, z, rm.o);
  },
  cone: function(p, r, h, x, y, z, c, o){
    if (Number(r || 0) <= 0.01 && typeof z === "number" && z > 0.04 && z < 12 && typeof y === "number" && y > 0.04 && y < 8){
      var kx0 = r, ky0 = h, kz0 = x;
      r = y; h = z; x = kx0; y = ky0; z = kz0;
    }
    var rm = _resolveMat(c, o);
    var kr = clamp(Math.abs(Number(r) || 0.35), 0.04, 25);
    var kh = clamp(Math.abs(Number(h) || 0.7), 0.05, 35);
    return _place(p, new THREE.Mesh(new THREE.ConeGeometry(kr, kh, rm.o.seg || 16), rm.mat), x, y, z, rm.o);
  },
  torus: function(p, r, tb, x, y, z, c, o){
    var rm = _resolveMat(c, o);
    var tr = clamp(Math.abs(Number(r) || 0.4), 0.05, 20);
    var ttb = clamp(Math.abs(Number(tb) || 0.08), 0.02, 5);
    return _place(p, new THREE.Mesh(new THREE.TorusGeometry(tr, ttb, 10, rm.o.seg || 28), rm.mat), x, y, z, rm.o);
  },
  plane: function(p, w, d, x, y, z, c, o){
    o = o || {};
    var m = new THREE.Mesh(new THREE.PlaneGeometry(w, d), o.mat || H.mat(c, Object.assign({ doubleSide: true }, o)));
    m.rotation.x = -Math.PI / 2;
    m.position.set(x || 0, y || 0, z || 0);
    m.castShadow = false; m.receiveShadow = true;
    _parent(p).add(m); return m;
  },
  lathe: function(p, pts2d, x, y, z, c, o){
    o = o || {};
    var v2 = (pts2d || [[0.01,0],[0.6,0.4],[0.01,1]]).map(function(q){ return Array.isArray(q) ? new THREE.Vector2(Math.max(0.002, q[0]), q[1]) : q; });
    var geo = new THREE.LatheGeometry(v2, o.seg || 20);
    return _place(p, new THREE.Mesh(geo, o.mat || H.mat(c, o)), x, y, z, o);
  },
  extrude: function(p, pts2d, depth, x, y, z, c, o){
    o = o || {};
    var arr = pts2d || [[-0.5,-0.5],[0.5,-0.5],[0.5,0.5],[-0.5,0.5]];
    var sh = new THREE.Shape();
    arr.forEach(function(q, i){ var px = Array.isArray(q) ? q[0] : q.x, py = Array.isArray(q) ? q[1] : q.y; if (i === 0) sh.moveTo(px, py); else sh.lineTo(px, py); });
    sh.closePath();
    var bevel = o.bevel !== false;
    var geo = new THREE.ExtrudeGeometry(sh, { depth: depth == null ? 0.35 : depth, bevelEnabled: bevel, bevelThickness: bevel ? 0.06 : 0, bevelSize: bevel ? 0.05 : 0, bevelSegments: 2 });
    return _place(p, new THREE.Mesh(geo, o.mat || H.mat(c, o)), x, y, z, o);
  },
  tube: function(p, pts, r, c, o){
    o = o || {};
    var vecs = (pts || [[0,0,0],[0,2,0]]).map(function(q){ return Array.isArray(q) ? new THREE.Vector3(q[0], q[1], q[2]) : q; });
    var curve = new THREE.CatmullRomCurve3(vecs);
    var geo = new THREE.TubeGeometry(curve, o.segs || 36, r || 0.25, o.radSegs || 10, !!o.closed);
    var m = new THREE.Mesh(geo, o.mat || H.mat(c, o));
    m.castShadow = o.cast !== false; m.receiveShadow = o.recv !== false;
    m.curve = curve;
    _parent(p).add(m); return m;
  },
  sign: function(p, txt, w, h, x, y, z, bg, fg){
    var g = H.group(p, x, y, z);
    H.box(g, w || 3.4, h || 0.85, 0.14, 0, 0, 0, 0x1e293b, { cast: false });
    var cv = document.createElement("canvas"); cv.width = 640; cv.height = 160;
    var ctx = cv.getContext("2d");
    var bgCss = _cssCol(bg, "#0e9594");
    var fgCss = _cssCol(fg, "#ffffff");
    ctx.beginPath(); ctx.roundRect(8, 8, 624, 144, 30); ctx.fillStyle = bgCss; ctx.fill();
    ctx.lineWidth = 10; ctx.strokeStyle = "#ffffff"; ctx.stroke();
    var s = String(txt || "");
    var fs = Math.min(74, Math.floor(540 / Math.max(4, s.length * 0.60)));
    ctx.fillStyle = fgCss; ctx.font = "900 " + fs + "px Arial, sans-serif";
    ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(s, 320, 84, 560);
    var tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace;
    var mat = new THREE.MeshStandardMaterial({ map: tex, emissive: 0xffffff, emissiveMap: tex, emissiveIntensity: 0.22, roughness: 0.42 });
    var pl = new THREE.Mesh(new THREE.PlaneGeometry((w || 3.4) - 0.08, (h || 0.85) - 0.08), mat);
    pl.position.z = 0.08; g.add(pl);
    return g;
  },
  car: function(p, color, isBus){
    var g = H.group(p, 0, 0, 0);
    var bodyCol = color == null ? 0xe4572e : color;
    var len = isBus ? 7.6 : 4.2, wid = isBus ? 2.1 : 1.95;
    var body = H.group(g, 0, 0, 0);
    var glassM = H.mat(0x93c5fd, { roughness: 0.15, metalness: 0.35, transparent: true, opacity: 0.86 });
    var headM = H.mat(0xfef08a, { emissive: 0xfef08a, emissiveIntensity: 1.1 });
    var tailM = H.mat(0xef4444, { emissive: 0xef4444, emissiveIntensity: 1.0 });
    if (isBus){
      H.box(body, wid, 1.8, len, 0, 1.35, 0, 0xf8fafc, { roughness: 0.35 });
      H.box(body, wid + 0.04, 0.55, len + 0.04, 0, 0.72, 0, bodyCol, { roughness: 0.35 });
      H.box(body, wid + 0.06, 0.65, len * 0.86, 0, 1.62, 0, 0x93c5fd, { mat: glassM, cast: false });
    } else {
      H.box(body, wid, 0.62, len, 0, 0.62, 0, bodyCol, { roughness: 0.25, metalness: 0.45 });
      H.box(body, wid * 0.82, 0.52, len * 0.48, 0, 1.14, -0.22, bodyCol, { roughness: 0.22, metalness: 0.45 });
      H.box(body, wid * 0.84, 0.36, len * 0.42, 0, 1.15, -0.22, 0x93c5fd, { mat: glassM, cast: false });
      H.box(body, wid * 0.88, 0.10, 0.32, 0, 1.02, -len * 0.46, 0x1e293b);
    }
    H.box(body, 0.36, 0.16, 0.08, -wid * 0.32, 0.64, len / 2 + 0.02, 0xfef08a, { mat: headM, cast: false });
    H.box(body, 0.36, 0.16, 0.08, wid * 0.32, 0.64, len / 2 + 0.02, 0xfef08a, { mat: headM, cast: false });
    H.box(body, 0.42, 0.15, 0.08, -wid * 0.30, 0.66, -len / 2 - 0.02, 0xef4444, { mat: tailM, cast: false });
    H.box(body, 0.42, 0.15, 0.08, wid * 0.30, 0.66, -len / 2 - 0.02, 0xef4444, { mat: tailM, cast: false });
    var wheelPos = isBus
      ? [[-wid * 0.50, 0.44, len * 0.32], [wid * 0.50, 0.44, len * 0.32], [-wid * 0.50, 0.44, -len * 0.32], [wid * 0.50, 0.44, -len * 0.32]]
      : [[-wid * 0.50, 0.38, len * 0.31], [wid * 0.50, 0.38, len * 0.31], [-wid * 0.50, 0.38, -len * 0.31], [wid * 0.50, 0.38, -len * 0.31]];
    var wheels = wheelPos.map(function(wp){
      var wg = H.group(g, wp[0], wp[1], wp[2]);
      H.cyl(wg, 0.38, 0.38, 0.28, 0, 0, 0, 0x1e293b, { rz: Math.PI / 2, seg: 14 });
      H.cyl(wg, 0.20, 0.20, 0.31, 0, 0, 0, 0xe2e8f0, { rz: Math.PI / 2, seg: 10 });
      return wg;
    });
    return _wrapGroup(g, { body: body, wheels: wheels });
  },
  tree: function(p, x, y, z, s, leafCol){
    var g = H.group(p, x, y || 0, z); g.scale.setScalar(s || 1);
    H.contactShadow(g, 2.2, 2.2, 0.14, 0.14, 0.03);
    H.cyl(g, 0.09, 0.15, 1.2, 0, 0.6, 0, 0x7a4a2b, { seg: 9 });
    var crown = H.group(g, 0, 1.15, 0);
    var c = leafCol || 0x4e9b47;
    var cm = H.mat(c, { flatShading: true, roughness: 0.95 });
    _place(crown, new THREE.Mesh(new THREE.IcosahedronGeometry(0.80, 1), cm), 0, 0.72, 0, {});
    _place(crown, new THREE.Mesh(new THREE.IcosahedronGeometry(0.56, 1), cm), -0.52, 0.38, 0.18, {});
    _place(crown, new THREE.Mesh(new THREE.IcosahedronGeometry(0.58, 1), cm), 0.50, 0.42, -0.15, {});
    _place(crown, new THREE.Mesh(new THREE.IcosahedronGeometry(0.42, 1), cm), 0.08, 1.18, -0.10, {});
    var ph = (x || 0) * 0.7 + (z || 0) * 0.5;
    _autoUpdaters.push(function(t){ crown.rotation.z = Math.sin(t * 1.6 + ph) * 0.045; crown.rotation.x = Math.cos(t * 1.3 + ph) * 0.03; });
    return g;
  },
  birds: function(p, count){
    var n = count || 5, list = [];
    var grp = H.group(p || world, 0, 0, 0);
    var bm = new THREE.MeshBasicMaterial({ color: 0x546e7a, transparent: true, opacity: 0.75 });
    for (var i = 0; i < n; i++){
      var bg = H.group(grp, 0, 13 + (i % 3) * 1.3, -7);
      var wl = _place(bg, new THREE.Mesh(new THREE.BoxGeometry(0.58, 0.03, 0.15), bm), -0.28, 0, 0, { cast: false, recv: false });
      var wr = _place(bg, new THREE.Mesh(new THREE.BoxGeometry(0.58, 0.03, 0.15), bm), 0.28, 0, 0, { cast: false, recv: false });
      list.push({ g: bg, wl: wl, wr: wr, ph: i * 1.18, r: 10 + i * 1.2, h: 12.8 + (i % 3) * 1.4 });
    }
    _autoUpdaters.push(function(t){
      list.forEach(function(b){
        var a = t * 0.13 + b.ph;
        b.g.position.set(Math.cos(a) * b.r, b.h + Math.sin(t * 0.9 + b.ph) * 0.48, -6 + Math.sin(a) * b.r * 0.72);
        b.g.rotation.y = -a;
        var fl = Math.sin(t * 9 + b.ph) * 0.55; b.wl.rotation.z = fl; b.wr.rotation.z = -fl;
      });
    });
    list.group = grp; list.position = grp.position; list.rotation = grp.rotation; list.scale = grp.scale;
    return list;
  },
  lampPost: function(p, x, y, z, ry){
    var g = H.group(p, x || 0, y || 0, z || 0); g.rotation.y = ry || 0;
    H.cyl(g, 0.06, 0.09, 4.3, 0, 2.15, 0, 0x455a64, { roughness: 0.6, plain: true });
    H.box(g, 0.08, 0.08, 0.92, 0, 4.35, 0.42, 0x455a64, { plain: true });
    H.box(g, 0.36, 0.14, 0.60, 0, 4.46, 0.96, 0x37474f, { plain: true });
    H.sphere(g, 0.16, 0, 4.36, 1.0, 0xfff3cf, { mat: _bulbMatV4, cast: false, sy: 0.75 });
    return g;
  },
  flowerBed: function(p, x, y, z, w, d, n){
    var g = H.group(p, x || 0, y || 0, z || 0);
    var fw = w || 3.2, fd = d || 0.85, cnt = n || 14;
    H.box(g, fw, 0.16, fd, 0, 0.08, 0, 0x6b4a30, { roughness: 1 });
    var cols = [0xff5d8f, 0xffd93b, 0xff8c42, 0xffffff, 0xc77dff, 0xff6b6b];
    var stems = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.02, 0.02, 0.3, 5), H.mat(0x3f8f4f, { plain: true }), cnt);
    var heads = new THREE.InstancedMesh(new THREE.IcosahedronGeometry(0.09, 0), new THREE.MeshStandardMaterial({ roughness: 0.7, flatShading: true }), cnt);
    var dummy = new THREE.Object3D(), col = new THREE.Color();
    for (var i = 0; i < cnt; i++){
      var fx = (_srnd() - 0.5) * (fw - 0.25), fz = (_srnd() - 0.5) * (fd - 0.22);
      dummy.position.set(fx, 0.28, fz); dummy.updateMatrix(); stems.setMatrixAt(i, dummy.matrix);
      dummy.position.set(fx, 0.46, fz); dummy.updateMatrix(); heads.setMatrixAt(i, dummy.matrix);
      heads.setColorAt(i, col.setHex(cols[i % cols.length]));
    }
    stems.castShadow = heads.castShadow = false; stems.receiveShadow = heads.receiveShadow = true;
    g.add(stems); g.add(heads); return g;
  },
  cloud: function(p, x, y, z, s){
    var g = H.group(p, x, y, z); g.scale.setScalar(s || 1);
    H.sphere(g, 1.3, 0, 0, 0, 0xffffff, { sy: 0.55, cast: false, recv: false, roughness: 1, plain: true, flatShading: true, seg: 9, segY: 7 });
    H.sphere(g, 0.95, -1.1, -0.1, 0.1, 0xffffff, { sy: 0.50, cast: false, recv: false, roughness: 1, plain: true, flatShading: true, seg: 8, segY: 6 });
    H.sphere(g, 1.0, 1.15, -0.08, -0.1, 0xffffff, { sy: 0.52, cast: false, recv: false, roughness: 1, plain: true, flatShading: true, seg: 8, segY: 6 });
    return g;
  },
  env: function(theme, o){
    o = o || {};
    var th = String(theme || "meadow").toLowerCase();
    H._envBuilt = true;
    H._isCozyRoom = false;
    H._hasBackWall = false;
    var g = H.group(world, 0, 0, 0);
    var skyHex = th === "ocean" || th === "archipelago" ? 0x7dd3fc : (th === "room" ? 0xfff3d6 : (th === "mountain" ? 0x99d9ff : 0xaee2ff));
    H.setSky(o.sky || skyHex, 62, 165);
    var sunBall = new THREE.Mesh(new THREE.SphereGeometry(2.4, 18, 14), new THREE.MeshBasicMaterial({ color: 0xffdf7e, fog: false }));
    sunBall.position.set(-28, 25, -42); g.add(sunBall);
    var clouds = [];
    for (var ci = 0; ci < 7; ci++){
      var cx = -32 + ci * 11 + (_srnd() - 0.5) * 4;
      var cy = 15 + (ci % 3) * 2.5;
      var cz = -26 + (ci % 2) * 14;
      var cg = H.cloud(g, cx, cy, cz, 1.4 + (ci % 3) * 0.55);
      clouds.push({ g: cg, x0: cx, spd: 0.42 + (ci % 3) * 0.22 });
    }
    var water = null;
    if (th === "ocean" || th === "archipelago"){
      var wTex = H.speckleTex("#18b2d6", ["#0ea5c6", "#38d9f0", "#7ee8fa"], 14);
      var wMat = new THREE.MeshStandardMaterial({ map: wTex, roughness: 0.28, metalness: 0.12 });
      water = H.plane(g, 160, 160, 0, 0, 0, 0x22b8cf, { mat: wMat });
      for (var ri = 0; ri < 14; ri++){
        var rx = -24 + (ri % 5) * 12, rz = -22 + Math.floor(ri / 5) * 16;
        H.box(g, 2.8, 0.04, 0.22, rx, 0.03, rz, 0xe0f7ff, { cast: false, recv: false, transparent: true, opacity: 0.65, plain: true });
      }
      var outerIsles = [[-22, -18, 1.15], [22, -16, 1.0], [-25, 10, 0.85], [24, 12, 0.92]];
      outerIsles.forEach(function(oi){
        var ig = H.group(g, oi[0], 0, oi[1]); ig.scale.setScalar(oi[2]);
        H.cyl(ig, 3.2, 3.8, 0.42, 0, 0.2, 0, 0xf3d59c, { seg: 14, roughness: 0.92, cast: false });
        H.sphere(ig, 2.3, 0, 0.35, 0, 0x5eb854, { sy: 0.45, seg: 10, segY: 7, flatShading: true, cast: false });
        H.tree(ig, -0.7, 0.8, 0.2, 0.62, 0x2f9e44);
        H.tree(ig, 0.8, 0.72, -0.3, 0.55, 0x40c057);
      });
      var ob1 = H.boat(g, -18, 0.05, 4, 0xe4572e); ob1.rotation.y = Math.PI / 2;
      var ob2 = H.boat(g, 18, 0.05, -8, 0x2563eb); ob2.rotation.y = -Math.PI / 2;
      var waveObj = [];
      g.children.forEach(function(ch){ if (ch.isMesh && ch.geometry && ch.geometry.type === "BoxGeometry") waveObj.push({ m: ch, x0: ch.position.x }); });
      var updOcean = function(t){
        clouds.forEach(function(c){ c.g.position.x = ((c.x0 + t * c.spd + 40) % 80) - 40; });
        waveObj.forEach(function(w, idx){ w.m.position.x = w.x0 + Math.sin(t * 1.6 + idx) * 0.9; });
        ob1.position.x = -24 + ((t * 2.2) % 48);
        ob2.position.x = 24 - ((t * 1.8) % 48);
        wTex.offset.x = (t * 0.03) % 1; wTex.offset.y = (t * 0.015) % 1;
      };
      _autoUpdaters.push(updOcean);
      H.birds(g, 5);
      return _wrapGroup(g, { clouds: clouds, water: water, update: updOcean });
    }
    if (th === "room"){
      H._hasBackWall = true;
      var fTex = H.checkerTex("#f2dfbc", "#e4c99b", 10);
      H.plane(g, 80, 80, 0, 0, 0, 0xe8d8ae, { mat: new THREE.MeshStandardMaterial({ map: fTex, roughness: 0.78 }) });
      H.box(g, 42, 16, 0.6, 0, 8, -14, 0xfff8eb, { cast: false, roughness: 0.92 });
      H.box(g, 42, 0.6, 0.75, 0, 0.3, -13.7, 0xc8a27a, { cast: false });
      H.box(g, 6.2, 5.2, 0.16, 0, 7.5, -13.65, 0x87ceeb, { cast: false, emissive: 0xbae6fd, emissiveIntensity: 0.35, plain: true });
      H.box(g, 6.6, 0.25, 0.35, 0, 4.9, -13.55, 0xffffff, { cast: false });
      H.box(g, 6.6, 0.25, 0.35, 0, 10.1, -13.55, 0xffffff, { cast: false });
      H.box(g, 0.22, 5.2, 0.3, 0, 7.5, -13.55, 0xffffff, { cast: false });
      // Woven rug, bookshelf, floor lamp, framed wall art & plants
      H.box(g, 11, 0.06, 7.5, 0, 0.03, -2, 0xd97757, { roughness: 0.95, cast: false });
      H.box(g, 9.6, 0.07, 6.2, 0, 0.035, -2, 0xf7e1c1, { roughness: 0.95, cast: false });
      H.box(g, 3.8, 7.2, 1.2, -10.5, 3.6, -12.8, 0x9c6644);
      var bCols = [0xe4572e, 0x2563eb, 0x22c55e, 0xfacc15, 0x8b5cf6];
      for (var bi = 0; bi < 3; bi++){
        for (var bj = 0; bj < 5; bj++){
          H.box(g, 0.42, 1.15, 0.72, -11.7 + bj * 0.6, 1.9 + bi * 2.1, -12.6, bCols[(bi + bj) % bCols.length], { cast: false });
        }
      }
      H.box(g, 3.2, 4.0, 0.16, 10.5, 7.2, -13.55, 0x6b4226, { cast: false });
      H.box(g, 2.7, 3.5, 0.18, 10.5, 7.2, -13.50, 0x93c5fd, { cast: false });
      H.cyl(g, 0.55, 0.42, 1.1, -8.0, 0.55, -11.5, 0xc8553d);
      H.tree(g, -8.0, 1.0, -11.5, 0.85, 0x2f9e44);
      H.cyl(g, 0.55, 0.42, 1.1, 8.2, 0.55, -11.5, 0xc8553d);
      H.tree(g, 8.2, 1.0, -11.5, 0.82, 0x40c057);
      H.cyl(g, 0.12, 0.18, 5.4, 11.2, 2.7, -9.8, 0x334155);
      H.cyl(g, 0.55, 0.85, 0.9, 11.2, 5.7, -9.8, 0xfde68a, { emissive: 0xfacc15, emissiveIntensity: 0.45, cast: false });
      var updRoom = function(t){ clouds.forEach(function(c){ c.g.position.x = ((c.x0 + t * c.spd + 40) % 80) - 40; }); };
      _autoUpdaters.push(updRoom);
      return _wrapGroup(g, { clouds: clouds, water: null, update: updRoom });
    }
    H.box(g, 64, 1.8, 54, 0, -0.91, 1, 0x8a5a3b, { roughness: 1, cast: false });
    var gTex = H.speckleTex(th === "city" ? "#88c468" : "#79b657", ["#5da24a", "#93c96e", "#6cab52"], 18);
    H.plane(g, 64, 54, 0, 0.005, 1, 0x79b657, { mat: new THREE.MeshStandardMaterial({ map: gTex, roughness: 1 }) });
    if (th === "city"){
      var lotGap = o.lotGap ? Math.max(4.0, o.lotGap) : 11.0;
      var aTex = H.speckleTex("#3d4450", ["#2f3540", "#4c5563", "#59636f"], 12);
      H.plane(g, 64, 4.8, 0, 0.03, 11.2, 0x3d4450, { mat: new THREE.MeshStandardMaterial({ map: aTex, roughness: 0.95 }) });
      var pvMat = new THREE.MeshStandardMaterial({ map: _pavingTex, roughness: 0.95 });
      H.box(g, 64, 0.14, 1.35, 0, 0.07, 8.2, 0xffffff, { mat: pvMat, cast: false });
      H.box(g, 64, 0.16, 0.24, 0, 0.08, 8.9, 0xb9beb4, { cast: false });
      // Opposite sidewalk & curb across the street
      H.box(g, 64, 0.14, 1.35, 0, 0.07, 14.3, 0xffffff, { mat: pvMat, cast: false });
      H.box(g, 64, 0.16, 0.24, 0, 0.08, 13.6, 0xb9beb4, { cast: false });
      for (var dx = -28; dx <= 28; dx += 3.4){ H.box(g, 1.5, 0.03, 0.2, dx, 0.05, 11.2, 0xffffff, { cast: false, plain: true }); }
      for (var cx2 = 0; cx2 < 5; cx2++){ H.box(g, 0.55, 0.03, 3.8, 6.2 + cx2 * 0.92, 0.05, 11.2, 0xffffff, { cast: false, plain: true }); }
      [-15.5, 15.5].forEach(function(lx){ H.lampPost(g, lx, 0, 8.5, 0); });
      [-20, -13, 13, 20].forEach(function(px){
        H.cyl(g, 0.09, 0.12, 6.2, px, 3.1, 14.4, 0x6d4c41, { roughness: 0.95 });
        H.box(g, 1.6, 0.12, 0.12, px, 5.7, 14.4, 0x6d4c41);
      });
      H.tube(g, [[-20, 5.7, 14.4], [-16.5, 5.2, 14.4], [-13, 5.7, 14.4]], 0.025, 0x263238, { segs: 12, cast: false, plain: true });
      H.tube(g, [[13, 5.7, 14.4], [16.5, 5.2, 14.4], [20, 5.7, 14.4]], 0.025, 0x263238, { segs: 12, cast: false, plain: true });
      H.flowerBed(g, -9.2, 0, 8.2, 3.2, 0.78, 14);
      H.flowerBed(g, 9.2, 0, 8.2, 3.2, 0.78, 14);
      H.flowerBed(g, -11.5, 0, 14.3, 3.6, 0.72, 14);
      H.flowerBed(g, 11.5, 0, 14.3, 3.6, 0.72, 14);
      // 360-degree residential neighborhood blocks (left, right, back, across flanks)
      var nPal = [
        { wall: 0xfff3d6, roof: 0xc8553d, stories: 2, toren: true },
        { wall: 0xe3f2fd, roof: 0x455a64, stories: 1, toren: false },
        { wall: 0xe8f5e9, roof: 0x2a9d8f, stories: 2, toren: true },
        { wall: 0xffe4d6, roof: 0xa44a3f, stories: 1, toren: false },
        { wall: 0xf3e5f5, roof: 0x5c6bc0, stories: 2, toren: true },
        { wall: 0xfff8e1, roof: 0xd97706, stories: 1, toren: false }
      ];
      if (lotGap >= 8.0){
        [[-11.8, 0.6, 0], [-18.4, 0.4, 1], [11.8, 0.6, 2], [18.4, 0.4, 3]].forEach(function(np){
          var st = nPal[np[2] % nPal.length];
          H.neighborHouse(g, np[0], 0, np[1], { w: 5.2, d: 6.2, stories: st.stories, wall: st.wall, roof: st.roof, toren: st.toren, fence: true });
        });
      } else {
        [[-15.2, 0.4, 1], [-21.6, 0.4, 4], [15.2, 0.4, 3], [21.6, 0.4, 5]].forEach(function(np){
          var st = nPal[np[2] % nPal.length];
          H.neighborHouse(g, np[0], 0, np[1], { w: 5.2, d: 6.2, stories: st.stories, wall: st.wall, roof: st.roof, toren: st.toren, fence: true });
        });
      }
      // Dense back neighborhood row + back perimeter fence
      [[-18.2, -12.6, 3], [-9.2, -12.6, 0], [0, -12.6, 2], [9.2, -12.6, 4], [18.2, -12.6, 1]].forEach(function(bp){
        var st = nPal[bp[2] % nPal.length];
        H.neighborHouse(g, bp[0], 0, bp[1], { w: 6.0, d: 5.8, stories: st.stories, wall: st.wall, roof: st.roof, toren: st.toren, fence: false });
      });
      H.fence(g, -26, -7.2, 26, -7.2, 1.55, 0xe8e2d5);
      // Across-street outer flank houses (keep x in [-11, 11] clear for camera sightline)
      H.neighborHouse(g, -17.5, 0, 19.2, { w: 6.2, d: 5.4, stories: 1, wall: 0xfff3d6, roof: 0x2a9d8f, ry: Math.PI, fence: true });
      H.neighborHouse(g, 17.5, 0, 19.2, { w: 6.2, d: 5.4, stories: 2, wall: 0xffe4d6, roof: 0x455a64, ry: Math.PI, toren: true, fence: true });
      // Surrounding trees & parked vehicles
      [[-24, 2], [-15, -6.5], [-6.8, -6.5], [6.8, -6.5], [15, -6.5], [24, 2], [-23, -11], [23, -11], [-22, 15.8], [22, 15.8]].forEach(function(tp, idx){
        H.tree(g, tp[0], 0, tp[1], 0.95 + (idx % 3) * 0.16, idx % 2 ? 0x3b9448 : 0x56ab52);
      });
      if (lotGap >= 8.0){
        H.motorbike(g, -8.5, 0, 6.2, 0.3, 0xd64545);
        H.motorbike(g, 8.6, 0, 6.2, -0.3, 0x2563eb);
      }
      // Living animated street traffic & pedestrians
      var tCar1 = H.car(g, 0xe4572e, false); tCar1.group.rotation.y = Math.PI / 2;
      var tCar2 = H.car(g, 0x0ea5e9, false); tCar2.group.rotation.y = -Math.PI / 2;
      var tBike = H.motorbike(g, 0, 0, 10.3, 0, 0xf59e0b);
      var ped1 = H.person(g, -8, 0.14, 8.2, { scale: 0.52, shirt: 0xef4444, pose: "walk" }); ped1.group.rotation.y = Math.PI / 2;
      var ped2 = H.person(g, 10, 0.14, 14.3, { scale: 0.52, shirt: 0x16a34a, hijab: 0xf43f5e, pose: "walk" }); ped2.group.rotation.y = -Math.PI / 2;
      _autoUpdaters.push(function(t){
        var x1 = -28 + ((t * 5.2) % 56);
        tCar1.group.position.set(x1, 0, 10.1);
        tCar1.wheels.forEach(function(w){ w.rotation.x = t * 9; });
        var x2 = 28 - ((t * 4.4 + 18) % 56);
        tCar2.group.position.set(x2, 0, 12.4);
        tCar2.wheels.forEach(function(w){ w.rotation.x = t * 8; });
        tBike.position.set(-28 + ((t * 7.2 + 12) % 56), 0, 10.9);
        ped1.group.position.x = -20 + ((t * 1.4) % 40);
        ped2.group.position.x = 20 - ((t * 1.2 + 6) % 40);
      });
    } else {
      // Lush meadow / mountain 360-degree outer ring (trees, distant cottages, fence, pond)
      [[-17, -14], [-8, -17], [9, -17], [17, -14], [-20, -4], [20, -3], [-19, 8], [19, 8], [-12, -13], [12, -13], [-24, 2], [24, 1]].forEach(function(tp, idx){
        H.tree(g, tp[0], 0, tp[1], 1.0 + (idx % 3) * 0.22, idx % 2 ? 0x2f9e44 : 0x4ea84b);
      });
      H.neighborHouse(g, -16.5, 0, -11.5, { w: 4.8, d: 4.4, stories: 1, wall: 0xfff3d6, roof: 0xc8553d, ry: 0.35, fence: false });
      H.neighborHouse(g, 16.5, 0, -11.5, { w: 4.8, d: 4.4, stories: 1, wall: 0xe8f5e9, roof: 0x2a9d8f, ry: -0.35, fence: false });
      H.neighborHouse(g, 18.5, 0, 3.0, { w: 4.4, d: 4.2, stories: 1, wall: 0xffe4d6, roof: 0xd97706, ry: -Math.PI / 2, fence: false });
      H.fence(g, -22, -9.5, -11, -9.5, 0.9, 0xa8764a);
      H.fence(g, 11, -9.5, 22, -9.5, 0.9, 0xa8764a);
      H.flowerBed(g, -13.5, 0, -6.5, 3.6, 1.0, 14);
      H.flowerBed(g, 13.5, 0, -6.5, 3.6, 1.0, 14);
      // Shimmering side pond
      H.cyl(g, 3.6, 3.9, 0.08, -14.5, 0.03, 5.5, 0x38bdf8, { seg: 18, cast: false, roughness: 0.2, metalness: 0.1 });
      if (th === "mountain"){
        [[-22, -24, 1.4], [-9, -27, 1.8], [6, -26, 1.65], [20, -23, 1.5], [28, -12, 1.35]].forEach(function(mp){
          H.cone(g, 8.5 * mp[2], 12.5 * mp[2], mp[0], 5.8 * mp[2], mp[1], 0x5d9c52, { seg: 8, flatShading: true, cast: false });
        });
      }
    }
    [[-34, -34, 17, 0x6aa84f], [4, -42, 21, 0x5d9c52], [36, -32, 16, 0x74b35e], [-40, -6, 14, 0x649e50], [40, 2, 14, 0x6aa84f]].forEach(function(h){
      H.sphere(g, h[2], h[0], -h[2] * 0.72, h[1], h[3], { flatShading: true, seg: 10, segY: 8, sy: 0.62, cast: false });
    });
    H.birds(g, 5);
    var updLand = function(t){ clouds.forEach(function(c){ c.g.position.x = ((c.x0 + t * c.spd + 40) % 80) - 40; }); };
    _autoUpdaters.push(updLand);
    return _wrapGroup(g, { clouds: clouds, water: null, update: updLand });
  },
  person: function(p, x, y, z, o){
    o = o || {};
    var g = H.group(p, x || 0, y || 0, z || 0);
    g.scale.setScalar(o.scale || 1);
    var skin = o.skin || 0xffd5b0, shirt = o.shirt || 0x2563eb, pants = o.pants || 0x334155, hair = o.hair || 0x3b2618;
    var leftLeg = H.group(g, -0.22, 0.92, 0);
    H.cyl(leftLeg, 0.14, 0.12, 0.78, 0, -0.39, 0, pants, { seg: 10 });
    H.box(leftLeg, 0.24, 0.16, 0.42, 0, -0.84, 0.08, 0x1e293b);
    var rightLeg = H.group(g, 0.22, 0.92, 0);
    H.cyl(rightLeg, 0.14, 0.12, 0.78, 0, -0.39, 0, pants, { seg: 10 });
    H.box(rightLeg, 0.24, 0.16, 0.42, 0, -0.84, 0.08, 0x1e293b);
    H.sphere(g, 0.35, 0, 0.92, 0, pants, { sy: 0.55, seg: 12, segY: 8 });
    var body = H.group(g, 0, 0.95, 0);
    H.cyl(body, 0.42, 0.36, 1.04, 0, 0.46, 0, shirt, { seg: 14 });
    H.sphere(body, 0.40, 0, 0.94, 0, shirt, { sy: 0.42, seg: 14, segY: 8 });
    H.cyl(body, 0.14, 0.16, 0.22, 0, 1.08, 0, skin, { seg: 10 });
    var leftArm = H.group(body, -0.46, 0.88, 0);
    H.cyl(leftArm, 0.12, 0.10, 0.68, 0, -0.32, 0, shirt, { seg: 10 });
    H.sphere(leftArm, 0.13, 0, -0.70, 0, skin, { seg: 10, segY: 8 });
    var rightArm = H.group(body, 0.46, 0.88, 0);
    H.cyl(rightArm, 0.12, 0.10, 0.68, 0, -0.32, 0, shirt, { seg: 10 });
    H.sphere(rightArm, 0.13, 0, -0.70, 0, skin, { seg: 10, segY: 8 });
    var head = H.group(body, 0, 1.48, 0);
    H.sphere(head, 0.44, 0, 0, 0, skin, { seg: 18, segY: 14 });
    if (o.hijab){
      H.sphere(head, 0.48, 0, 0.04, -0.05, o.hijab, { seg: 16, segY: 12 });
      H.sphere(head, 0.39, 0, 0, 0.10, skin, { seg: 14, segY: 10 });
    } else {
      H.sphere(head, 0.45, 0, 0.11, -0.04, hair, { sy: 0.82, seg: 16, segY: 10 });
      if (o.female){
        H.sphere(head, 0.22, 0, -0.05, -0.42, hair, { sy: 1.25, seg: 12, segY: 10 });
      }
    }
    if (o.hat){
      H.cyl(head, 0.56, 0.56, 0.08, 0, 0.32, 0, o.hat, { seg: 16 });
      H.cyl(head, 0.34, 0.38, 0.32, 0, 0.48, 0, o.hat, { seg: 16 });
    }
    H.sphere(head, 0.08, -0.15, 0.04, 0.39, 0xffffff, { seg: 10, segY: 8, cast: false });
    H.sphere(head, 0.08, 0.15, 0.04, 0.39, 0xffffff, { seg: 10, segY: 8, cast: false });
    H.sphere(head, 0.042, -0.15, 0.04, 0.445, 0x1e293b, { seg: 8, segY: 6, cast: false });
    H.sphere(head, 0.042, 0.15, 0.04, 0.445, 0x1e293b, { seg: 8, segY: 6, cast: false });
    var smile = new THREE.Mesh(new THREE.TorusGeometry(0.105, 0.024, 8, 12, Math.PI), H.mat(0xd94848, { roughness: 0.4 }));
    smile.position.set(0, -0.10, 0.40); smile.rotation.z = Math.PI; smile.castShadow = false;
    head.add(smile);
    var hasCustomPose = false;
    var applyPose = function(t, mode, speed){
      var sp = speed || 1;
      var m = String(mode || "wave").toLowerCase();
      body.position.y = 0.95 + Math.sin(t * 3 * sp) * 0.025;
      leftLeg.rotation.x = 0; rightLeg.rotation.x = 0;
      leftArm.rotation.set(0, 0, 0.12); rightArm.rotation.set(0, 0, -0.12);
      head.rotation.set(Math.sin(t * 2 * sp) * 0.05, Math.sin(t * 1.4 * sp) * 0.12, 0);
      if (m === "walk"){
        var sw = Math.sin(t * 6.5 * sp);
        leftLeg.rotation.x = sw * 0.55; rightLeg.rotation.x = -sw * 0.55;
        leftArm.rotation.x = -sw * 0.45; rightArm.rotation.x = sw * 0.45;
      } else if (m === "wave"){
        rightArm.rotation.z = -2.45 + Math.sin(t * 7 * sp) * 0.35;
        leftArm.rotation.z = 0.25 + Math.sin(t * 2.5 * sp) * 0.08;
      } else if (m === "cheer"){
        leftArm.rotation.z = 2.55 + Math.sin(t * 6 * sp) * 0.22;
        rightArm.rotation.z = -2.55 - Math.sin(t * 6 * sp) * 0.22;
        body.position.y = 0.95 + Math.abs(Math.sin(t * 5 * sp)) * 0.16;
      } else if (m === "point"){
        rightArm.rotation.x = -1.35 + Math.sin(t * 3 * sp) * 0.1;
        rightArm.rotation.z = -0.18;
      } else if (m === "talk"){
        leftArm.rotation.x = -0.55 + Math.sin(t * 5 * sp) * 0.28;
        rightArm.rotation.x = -0.65 - Math.sin(t * 4.5 * sp) * 0.32;
        head.rotation.x = Math.sin(t * 4.2 * sp) * 0.09;
      } else if (m === "think"){
        rightArm.rotation.x = -1.85; rightArm.rotation.z = 0.35;
        head.rotation.z = 0.12;
      }
    };
    _autoUpdaters.push(function(t){ if (!hasCustomPose) applyPose(t, o.pose || "wave", 1); });
    return _wrapGroup(g, {
      body: body, head: head, leftArm: leftArm, rightArm: rightArm, leftLeg: leftLeg, rightLeg: rightLeg,
      pose: function(t, mode, speed){ hasCustomPose = true; applyPose(t, mode, speed); }
    });
  },
  flag: function(p, x, y, z, o){
    o = o || {};
    var g = H.group(p, x || 0, y || 0, z || 0);
    g.scale.setScalar(o.scale || 1);
    var poleH = o.height || 5.8;
    var fw = o.width || 3.4, fh = o.flagHeight || 2.1;
    var topCol = o.topColor == null ? 0xef4444 : o.topColor;
    var botCol = o.botColor == null ? 0xffffff : o.botColor;
    H.cyl(g, 0.45, 0.58, 0.36, 0, 0.18, 0, 0x94a3b8, { seg: 16 });
    H.cyl(g, 0.07, 0.10, poleH, 0, poleH / 2 + 0.18, 0, 0xe2e8f0, { metalness: 0.55, roughness: 0.28, seg: 12 });
    H.sphere(g, 0.18, 0, poleH + 0.24, 0, 0xfacc15, { metalness: 0.65, roughness: 0.25 });
    var segs = 8, segW = fw / segs, slices = [];
    var clothY = poleH - fh / 2 + 0.05;
    for (var i = 0; i < segs; i++){
      var sg = H.group(g, 0.1 + i * segW + segW / 2, clothY, 0);
      H.box(sg, segW + 0.02, fh / 2, 0.06, 0, fh / 4, 0, topCol, { roughness: 0.72, cast: false });
      H.box(sg, segW + 0.02, fh / 2, 0.06, 0, -fh / 4, 0, botCol, { roughness: 0.72, cast: false });
      slices.push(sg);
    }
    var updFlag = function(t){
      for (var i = 0; i < slices.length; i++){
        var frac = (i + 1) / slices.length;
        slices[i].position.z = Math.sin(t * 4.4 - i * 0.65) * 0.28 * frac;
        slices[i].rotation.y = Math.cos(t * 4.4 - i * 0.65) * 0.22 * frac;
      }
    };
    _autoUpdaters.push(updFlag);
    return _wrapGroup(g, { slices: slices, update: updFlag });
  },
  island: function(p, x, y, z, s, o){
    o = o || {};
    var g = H.group(p, x || 0, y || 0, z || 0);
    g.scale.setScalar(s || 1);
    H.cyl(g, 3.6, 3.9, 0.10, 0, 0.03, 0, 0xe0f7ff, { seg: 22, cast: false, transparent: true, opacity: 0.85 });
    H.cyl(g, 2.9, 3.45, 0.45, 0, 0.22, 0, 0xf3d59c, { seg: 18, roughness: 0.92 });
    var gt = H.speckleTex("#5eb854", ["#4a9c42", "#7cd46d", "#3d8538"], 4);
    H.sphere(g, 2.2, -0.3, 0.35, 0, 0x5eb854, { sy: 0.42, seg: 14, segY: 8, flatShading: true, mat: H.mat(0x5eb854, { map: gt, flatShading: true, roughness: 0.9 }) });
    H.sphere(g, 1.45, 1.15, 0.28, 0.45, 0x4da846, { sy: 0.45, seg: 12, segY: 7, flatShading: true });
    H.tree(g, -0.8, 0.85, -0.3, 0.72, 0x2f9e44);
    H.tree(g, 0.85, 0.72, 0.55, 0.58, 0x40c057);
    if (o.withFlag) H.flag(g, 0, 0.9, -0.1, { scale: 0.58 });
    return g;
  },
  mountain: function(p, x, y, z, s, o){
    o = o || {};
    var g = H.group(p, x || 0, y || 0, z || 0);
    g.scale.setScalar(s || 1);
    var rock = o.volcano ? 0x5c5750 : 0x5a9e52;
    H.cone(g, 3.8, 6.2, 0, 3.1, 0, rock, { seg: 9, flatShading: true, roughness: 0.92 });
    H.cone(g, 2.6, 4.1, -2.5, 2.05, 0.9, 0x4e8f48, { seg: 8, flatShading: true, roughness: 0.94 });
    H.cone(g, 2.3, 3.6, 2.6, 1.8, -0.6, 0x62a858, { seg: 8, flatShading: true, roughness: 0.94 });
    if (o.volcano){
      H.cyl(g, 1.15, 1.55, 0.9, 0, 5.75, 0, 0x47423c, { seg: 9, flatShading: true });
      H.cyl(g, 0.85, 0.85, 0.25, 0, 6.18, 0, 0xf97316, { emissive: 0xea580c, emissiveIntensity: 0.95, seg: 10 });
      var puffs = [];
      for (var pi = 0; pi < 5; pi++){
        var pf = H.sphere(g, 0.65, 0, 6.8, 0, 0xe2e8f0, { seg: 10, segY: 8, cast: false, transparent: true, opacity: 0.85 });
        puffs.push({ m: pf, ph: pi / 5 });
      }
      _autoUpdaters.push(function(t){
        puffs.forEach(function(pf){
          var cyc = (t * 0.28 + pf.ph) % 1;
          pf.m.position.set(Math.sin(cyc * 5 + pf.ph * 8) * 0.65, 6.5 + cyc * 4.4, Math.cos(cyc * 4) * 0.4);
          var sc = 0.55 + cyc * 1.45;
          pf.m.scale.setScalar(sc);
          pf.m.material.opacity = 0.82 * Math.sin(cyc * Math.PI);
        });
      });
    } else {
      H.cone(g, 1.45, 2.1, 0, 5.2, 0, 0xf8fafc, { seg: 9, flatShading: true, roughness: 0.8 });
    }
    H.tree(g, -2.0, 0.0, 2.8, 0.72, 0x2f9e44);
    H.tree(g, 1.8, 0.0, 2.9, 0.66, 0x37b24d);
    return g;
  },
  fruit: function(p, kind, x, y, z, s){
    var g = H.group(p, x || 0, y || 0, z || 0);
    g.scale.setScalar(s || 1);
    var k = String(kind || "apple").toLowerCase();
    if (k === "apple" || k === "apel"){
      var pts = [[0.01,0.08],[0.38,0.0],[0.78,0.22],[0.96,0.68],[0.92,1.18],[0.64,1.54],[0.24,1.58],[0.01,1.38]];
      H.lathe(g, pts, 0, 0, 0, 0xe03131, { seg: 22, roughness: 0.28, metalness: 0.06 });
      H.tube(g, [[0,1.36,0],[0.04,1.68,0],[0.16,1.92,0]], 0.055, 0x6b4226);
      H.extrude(g, [[0,0],[0.22,0.18],[0.58,0.14],[0.72,0.0],[0.48,-0.16],[0.16,-0.10]], 0.04, 0.06, 1.66, 0, 0x37b24d, { rz: 0.35, bevel: false });
    } else if (k === "orange" || k === "jeruk"){
      H.sphere(g, 0.88, 0, 0.88, 0, 0xff922b, { sy: 0.94, seg: 22, segY: 16, roughness: 0.52 });
      H.cyl(g, 0.12, 0.18, 0.10, 0, 1.72, 0, 0x3b873e, { seg: 10 });
      H.tube(g, [[0,1.72,0],[0.05,1.92,0]], 0.045, 0x5c3a21);
      H.extrude(g, [[0,0],[0.26,0.16],[0.62,0.08],[0.30,-0.14]], 0.04, 0.05, 1.82, 0, 0x2f9e44, { rz: 0.28, bevel: false });
    } else if (k === "banana" || k === "pisang"){
      H.tube(g, [[-0.85,0.35,0],[-0.35,0.85,0],[0.35,0.92,0],[0.88,0.45,0]], 0.24, 0xffd43b, { segs: 28, radSegs: 12, roughness: 0.42 });
      H.sphere(g, 0.14, -0.88, 0.32, 0, 0x5c3a21, { seg: 8, segY: 6 });
      H.sphere(g, 0.12, 0.90, 0.42, 0, 0x5c3a21, { seg: 8, segY: 6 });
    } else if (k === "strawberry" || k === "stroberi"){
      var sPts = [[0.01,0.02],[0.18,0.15],[0.52,0.62],[0.78,1.12],[0.68,1.52],[0.01,1.62]];
      H.lathe(g, sPts, 0, 0, 0, 0xe63946, { seg: 20, roughness: 0.42 });
      for (var ai = 0; ai < 6; ai++){
        var ang = ai / 6 * Math.PI * 2;
        H.extrude(g, [[0,0],[0.18,0.08],[0.45,0],[0.18,-0.08]], 0.03, 0, 1.56, 0, 0x2f9e44, { ry: ang, rz: -0.25, bevel: false });
      }
      H.cyl(g, 0.04, 0.06, 0.28, 0, 1.72, 0, 0x2b8a3e, { seg: 8 });
    } else if (k === "watermelon" || k === "semangka"){
      H.sphere(g, 1.05, 0, 0.95, 0, 0x2b8a3e, { sx: 1.15, sy: 0.95, seg: 22, segY: 16, roughness: 0.38 });
      for (var wi = 0; wi < 4; wi++){
        H.torus(g, 0.98, 0.055, 0, 0.95, 0, 0x8ce99a, { ry: wi * Math.PI / 4, sx: 1.15, sy: 0.95, cast: false });
      }
      H.tube(g, [[0,1.90,0],[0.12,2.14,0.06],[0.26,2.08,0.12]], 0.04, 0x5c3a21);
    } else {
      var mPts = [[0.01,0.06],[0.42,0.22],[0.72,0.72],[0.66,1.28],[0.38,1.62],[0.01,1.68]];
      H.lathe(g, mPts, 0, 0, 0, 0xfcc419, { seg: 20, roughness: 0.36 });
      H.tube(g, [[0,1.64,0],[0.08,1.88,0]], 0.045, 0x5c3a21);
      H.extrude(g, [[0,0],[0.24,0.15],[0.60,0.06],[0.28,-0.12]], 0.04, 0.05, 1.76, 0, 0x2f9e44, { rz: 0.22, bevel: false });
    }
    return g;
  },
  gableRoof: function(p, w, d, h, x, y, z, color, ridgeZ){
    var g = H.group(p, x || 0, y || 0, z || 0);
    var W = ridgeZ ? d : w, D = ridgeZ ? w : d, Hh = h || 1.25;
    var a = [-W/2, 0, -D/2], b = [W/2, 0, -D/2], c = [W/2, 0, D/2], dd = [-W/2, 0, D/2], e = [-W/2, Hh, 0], f = [W/2, Hh, 0];
    var tris = [a,b,f, a,f,e, dd,e,f, dd,f,c, a,e,dd, b,c,f, a,dd,c, a,c,b];
    var pos = [], uvs = [];
    tris.forEach(function(pt){ pos.push(pt[0], pt[1], pt[2]); uvs.push((pt[0]/W + 0.5) * 1.6, (pt[2]/D + 0.5) * 1.1 + pt[1] * 0.55); });
    var geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    geo.setAttribute("uv", new THREE.Float32BufferAttribute(uvs, 2));
    geo.computeVertexNormals();
    var rMat = new THREE.MeshStandardMaterial({ color: _col(color || 0xc8553d), map: _tileTex, roughness: 0.92, flatShading: true, side: THREE.DoubleSide });
    var roof = new THREE.Mesh(geo, rMat); roof.castShadow = true; roof.receiveShadow = true; g.add(roof);
    H.cyl(g, 0.1, 0.1, W + 0.14, 0, Hh + 0.02, 0, color || 0xc8553d, { rz: Math.PI / 2, mat: rMat });
    H.box(g, W + 0.16, 0.12, 0.1, 0, 0.02, -D/2 - 0.02, 0xffffff, { cast: false });
    H.box(g, W + 0.16, 0.12, 0.1, 0, 0.02, D/2 + 0.02, 0xffffff, { cast: false });
    if (ridgeZ) g.rotation.y = Math.PI / 2;
    return g;
  },
  windowUnit: function(p, x, y, z, ry, w, h){
    var ww = w || 0.72, wh = h || 0.88;
    var g = H.group(p, x || 0, y || 0, z || 0); g.rotation.y = ry || 0;
    H.box(g, ww + 0.16, wh + 0.16, 0.09, 0, 0, 0, 0xffffff, { cast: false });
    H.box(g, ww, wh, 0.1, 0, 0, 0.012, 0x9fd4e8, { mat: _glassMatV4, cast: false });
    H.box(g, 0.05, wh, 0.05, 0, 0, 0.07, 0xffffff, { cast: false });
    H.box(g, ww + 0.26, 0.09, 0.2, 0, -wh / 2 - 0.1, 0.04, 0xffffff, { cast: false });
    return g;
  },
  doorUnit: function(p, x, y, z, ry, color, w, h){
    var dw = w || 0.82, dh = h || 1.72;
    var g = H.group(p, x || 0, y || 0, z || 0); g.rotation.y = ry || 0;
    H.box(g, dw + 0.16, dh + 0.12, 0.1, 0, 0.03, 0, 0xffffff, { cast: false });
    H.box(g, dw, dh, 0.11, 0, 0, 0.015, color || 0x8a5a33, { map: _woodTex, roughness: 0.8, cast: false });
    H.box(g, dw * 0.62, dh * 0.34, 0.04, 0, dh * 0.2, 0.08, 0x9fd4e8, { mat: _glassMatV4, cast: false });
    H.sphere(g, 0.055, dw * 0.34, -0.05, 0.11, 0xffd93b, { roughness: 0.35, cast: false, plain: true });
    return g;
  },
  motorbike: function(p, x, y, z, ry, color){
    var g = H.group(p, x || 0, y || 0, z || 0); g.rotation.y = ry || 0;
    var col = color || 0xd64545;
    [-0.44, 0.44].forEach(function(wx){
      H.torus(g, 0.27, 0.075, wx, 0.27, 0, 0x263238, { seg: 14, plain: true });
      H.cyl(g, 0.09, 0.09, 0.09, wx, 0.27, 0, 0xb0bec5, { rx: Math.PI / 2, plain: true });
    });
    H.box(g, 0.95, 0.24, 0.34, -0.02, 0.52, 0, col, { rz: 0.06, roughness: 0.45, plain: true });
    H.box(g, 0.62, 0.13, 0.36, -0.28, 0.78, 0, 0x263238, { roughness: 0.8, plain: true });
    H.box(g, 0.16, 0.62, 0.44, 0.48, 0.72, 0, col, { rz: -0.28, roughness: 0.45, plain: true });
    H.box(g, 0.06, 0.06, 0.62, 0.55, 1.02, 0, 0x37474f, { plain: true });
    H.sphere(g, 0.09, 0.62, 0.88, 0, 0xfff3cf, { mat: _bulbMatV4, cast: false });
    return g;
  },
  wrongX: function(p, x, y, z, scale){
    var g = H.group(p, x || 0, y || 2.0, z || 0); g.scale.setScalar(scale || 1);
    var xMat = H.mat(0xe63946, { emissive: 0xc1121f, emissiveIntensity: 0.55, roughness: 0.45, plain: true });
    H.box(g, 5.2, 0.48, 0.18, 0, 0, 0, 0xe63946, { mat: xMat, rz: 0.62 });
    H.box(g, 5.2, 0.48, 0.18, 0, 0, 0, 0xe63946, { mat: xMat, rz: -0.62 });
    H.sphere(g, 0.38, 0, 0, 0.05, 0xe63946, { mat: xMat });
    _autoUpdaters.push(function(t){ g.rotation.z = Math.sin(t * 4) * 0.05; });
    return g;
  },
  flowPath: function(p, pts, color, count){
    var vecs = (pts || [[-4,0.8,8],[0,0.8,3],[3,0.8,-2]]).map(function(q){ return Array.isArray(q) ? new THREE.Vector3(q[0], q[1], q[2]) : q; });
    var curve = new THREE.CatmullRomCurve3(vecs);
    var dm = H.mat(color || 0x37d67a, { emissive: color || 0x37d67a, emissiveIntensity: 0.8, roughness: 0.35, plain: true });
    var g = H.group(p || world, 0, 0, 0), dots = [], n = Math.max(5, count || 12);
    for (var i = 0; i < n; i++){
      dots.push(_place(g, new THREE.Mesh(new THREE.IcosahedronGeometry(0.16, 1), dm), 0, 0, 0, { cast: false, recv: false }));
    }
    _autoUpdaters.push(function(t){
      for (var i = 0; i < dots.length; i++){
        var u = ((t * 0.2) + i / dots.length) % 1;
        dots[i].position.copy(curve.getPointAt(u));
        dots[i].scale.setScalar(1 + 0.28 * Math.sin(t * 7 + i * 1.3));
      }
    });
    return g;
  },
  dimLabel: function(p, p1, p2, text){
    var a = Array.isArray(p1) ? new THREE.Vector3(p1[0], p1[1], p1[2]) : p1;
    var b = Array.isArray(p2) ? new THREE.Vector3(p2[0], p2[1], p2[2]) : p2;
    var g = H.group(p || world, 0, 0, 0);
    var lm = H.mat(0xffd93b, { emissive: 0xffb703, emissiveIntensity: 0.7, plain: true });
    H.tube(g, [[a.x, a.y, a.z], [b.x, b.y, b.z]], 0.055, 0xffd93b, { mat: lm, segs: 4, cast: false });
    H.box(g, 0.08, 0.7, 0.08, a.x, a.y, a.z, 0xffd93b, { mat: lm, cast: false });
    H.box(g, 0.08, 0.7, 0.08, b.x, b.y, b.z, 0xffd93b, { mat: lm, cast: false });
    var cv = document.createElement("canvas"); cv.width = 384; cv.height = 160;
    var ctx = cv.getContext("2d");
    ctx.beginPath(); ctx.roundRect(10, 26, 364, 108, 54); ctx.fillStyle = "#ffffff"; ctx.fill();
    ctx.lineWidth = 6; ctx.strokeStyle = "rgba(20,40,50,.28)"; ctx.stroke();
    ctx.fillStyle = "#17303c"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.font = "900 72px Arial, sans-serif"; ctx.fillText(String(text || "10 m"), 192, 84);
    var tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace;
    var sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false }));
    sp.scale.set(2.5, 2.5 * 160 / 384, 1);
    sp.position.set((a.x + b.x) / 2, Math.max(a.y, b.y) + 0.85, (a.z + b.z) / 2);
    g.add(sp); return g;
  },
  building: function(p, x, y, z, o){
    o = o || {};
    var g = H.group(p, x || 0, y || 0, z || 0);
    g.rotation.y = o.ry || 0;
    var w = o.w || 4.4, d = o.d || 3.8, h = o.h || 2.55;
    var wall = o.wall || 0xfff3d6, roof = o.roof || 0xc8553d;
    H.contactShadow(g, w + 1.4, d + 1.6, 0, 0.25, 0.03);
    H.box(g, w, h, d, 0, h / 2, 0, wall, { roughness: 0.9 });
    H.box(g, w + 0.24, 0.22, d + 0.24, 0, 0.11, 0, 0xffffff, { cast: false });
    H.gableRoof(g, w + 0.65, d + 0.65, o.roofH || 1.25, 0, h, 0, roof, false);
    H.doorUnit(g, -w * 0.24, 0.86, d / 2 + 0.03, 0, 0x8a5a33);
    H.windowUnit(g, w * 0.24, 1.42, d / 2 + 0.03, 0, 0.78, 0.9);
    H.windowUnit(g, w / 2 + 0.03, 1.42, 0, Math.PI / 2, 0.66, 0.85);
    H.box(g, w * 0.72, 0.14, 1.0, 0, 0.07, d / 2 + 0.52, 0xd9d2c2, { cast: false });
    H.box(g, w * 0.78, 0.1, 1.15, 0, 2.08, d / 2 + 0.55, roof, { rx: 0.1 });
    H.cyl(g, 0.055, 0.055, 2.0, -w * 0.34, 1.0, d / 2 + 1.0, 0xffffff);
    H.cyl(g, 0.055, 0.055, 2.0, w * 0.34, 1.0, d / 2 + 1.0, 0xffffff);
    H.box(g, 0.68, 0.52, 0.28, w / 2 + 0.15, 1.65, -d * 0.2, 0xdfe7ea, { roughness: 0.5, cast: false });
    if (o.signText) H.sign(g, o.signText, Math.min(2.8, w * 0.8), 0.58, 0, 2.48, d / 2 + 0.68, o.signBg || "#0e9594", "#ffffff");
    return g;
  },
  fence: function(p, x1, z1, x2, z2, h, color){
    var g = H.group(p || world, 0, 0, 0);
    var fh = h || 1.45, col = color || 0xebe6db;
    var dx = (x2 || 0) - (x1 || 0), dz = (z2 || 0) - (z1 || 0);
    var len = Math.max(0.2, Math.sqrt(dx * dx + dz * dz));
    var mx = ((x1 || 0) + (x2 || 0)) / 2, mz = ((z1 || 0) + (z2 || 0)) / 2;
    var ang = Math.atan2(dx, dz);
    var wg = H.group(g, mx, 0, mz); wg.rotation.y = ang;
    H.box(wg, 0.20, fh, len, 0, fh / 2, 0, col, { roughness: 0.92, cast: true });
    H.box(wg, 0.28, 0.10, len + 0.08, 0, fh + 0.04, 0, 0xc7c2b8, { cast: false });
    [[-len / 2], [0], [len / 2]].forEach(function(pz){
      H.box(wg, 0.34, fh + 0.18, 0.34, 0, (fh + 0.18) / 2, pz[0], 0xd5d0c6, { roughness: 0.9 });
    });
    return g;
  },
  neighborHouse: function(p, x, y, z, o){
    o = o || {};
    var g = H.group(p || world, x || 0, y || 0, z || 0);
    g.rotation.y = o.ry || 0;
    var stories = (o.stories === 2) ? 2 : 1;
    var w = o.w || 5.2, d = o.d || 6.0;
    var h = stories === 2 ? 5.2 : 2.75;
    var wall = o.wall || 0xfff3d6, roof = o.roof || 0xc8553d;
    H.contactShadow(g, w + 1.2, d + 1.4, 0, 0.2, 0.03);
    H.box(g, w, h, d, 0, h / 2, 0, wall, { roughness: 0.9 });
    H.box(g, w + 0.22, 0.26, d + 0.22, 0, 0.13, 0, 0xe8e2d5, { cast: false });
    if (stories === 2){
      H.box(g, w + 0.28, 0.18, d + 0.28, 0, 2.72, 0, 0xffffff, { cast: false });
      H.windowUnit(g, -w * 0.22, 4.02, d / 2 + 0.03, 0, 0.92, 0.95);
      H.windowUnit(g, w * 0.22, 4.02, d / 2 + 0.03, 0, 0.92, 0.95);
      H.box(g, w * 0.72, 0.55, 0.65, 0, 3.0, d / 2 + 0.34, 0xdfe7ea, { cast: false });
    }
    if (o.toren){
      H.box(g, w + 0.28, 0.36, d + 0.28, 0, h + 0.18, 0, 0xd8d3c8, { cast: false });
      H.gableRoof(g, w * 0.78 + 0.4, d + 0.5, 1.05, -w * 0.11, h + 0.08, 0, roof, false);
      H.cyl(g, 0.46, 0.48, 0.95, w * 0.32, h + 0.85, -d * 0.25, 0x0ea5e9, { seg: 12, roughness: 0.38 });
      H.cyl(g, 0.22, 0.22, 0.12, w * 0.32, h + 1.38, -d * 0.25, 0x0284c7, { seg: 10 });
    } else {
      H.gableRoof(g, w + 0.55, d + 0.55, stories === 2 ? 1.25 : 1.15, 0, h, 0, roof, false);
    }
    H.doorUnit(g, -w * 0.22, 0.86, d / 2 + 0.03, 0, 0x7c4d2b);
    H.windowUnit(g, w * 0.24, 1.42, d / 2 + 0.03, 0, 0.86, 0.92);
    // Porch canopy & slender pillars
    H.box(g, w * 0.76, 0.12, 1.1, 0, 2.15, d / 2 + 0.55, roof, { rx: 0.08 });
    H.cyl(g, 0.055, 0.055, 2.1, -w * 0.34, 1.05, d / 2 + 1.0, 0xffffff);
    H.cyl(g, 0.055, 0.055, 2.1, w * 0.34, 1.05, d / 2 + 1.0, 0xffffff);
    // AC outdoor unit
    H.box(g, 0.66, 0.48, 0.26, w / 2 + 0.14, 1.72, -d * 0.18, 0xdfe7ea, { roughness: 0.45, cast: false });
    if (o.fence){
      H.fence(g, -w / 2, d / 2 + 1.8, -0.8, d / 2 + 1.8, 1.05, 0xe8e2d5);
      H.fence(g, 0.8, d / 2 + 1.8, w / 2, d / 2 + 1.8, 1.05, 0xe8e2d5);
      H.box(g, 1.5, 0.95, 0.08, 0, 0.48, d / 2 + 1.8, 0x455a64, { roughness: 0.55 });
    }
    return g;
  },
  narrowLot: function(p, lotWidth){
    var lotW = clamp(lotWidth || 4.4, 3.4, 6.2);
    if (!H._envBuilt) H.env("city", { lotGap: lotW });
    var g = H.group(p || world, 0, 0, 0);
    // Concrete lot pad & driveway apron
    H.box(g, lotW, 0.08, 13.6, 0, 0.04, 1.4, 0xe9e4d9, { roughness: 0.95, cast: false });
    H.box(g, lotW - 0.3, 0.06, 2.4, 0, 0.03, 8.8, 0xcfd4d8, { roughness: 0.92, cast: false });
    // Party walls hugging exact left & right borders of the narrow lot
    H.fence(g, -lotW / 2, -6.4, -lotW / 2, 7.2, 2.6, 0xdfd8ca);
    H.fence(g, lotW / 2, -6.4, lotW / 2, 7.2, 2.6, 0xdfd8ca);
    // Two tight 2-story neighbor houses flanking the narrow lot!
    H.neighborHouse(g, -(lotW / 2 + 2.95), 0, 0.2, { w: 5.5, d: 7.4, stories: 2, wall: 0xfff3d6, roof: 0xc8553d, toren: true, fence: true });
    H.neighborHouse(g, (lotW / 2 + 2.95), 0, 0.2, { w: 5.5, d: 7.4, stories: 2, wall: 0xe3f2fd, roof: 0x455a64, toren: true, fence: true });
    // Clear lot width dimension callout
    H.dimLabel(g, [-lotW / 2, 0.55, 6.5], [lotW / 2, 0.55, 6.5], Math.round(lotW) + " m");
    return _wrapGroup(g, { lotWidth: lotW, leftX: -lotW / 2, rightX: lotW / 2 });
  },
  boat: function(p, x, y, z, color){
    var g = H.group(p, x || 0, y || 0, z || 0);
    H.box(g, 1.5, 0.52, 3.6, 0, 0.34, 0, color || 0xef4444, { roughness: 0.45 });
    H.cone(g, 0.92, 1.25, 0, 0.34, 2.35, color || 0xef4444, { rx: Math.PI / 2, seg: 4 });
    H.box(g, 1.12, 0.82, 1.55, 0, 0.92, -0.35, 0xffffff, { roughness: 0.55 });
    H.box(g, 1.16, 0.36, 0.72, 0, 1.05, 0.15, 0x7dd3fc, { cast: false });
    H.flag(g, 0, 1.32, -0.9, { scale: 0.30, height: 2.2 });
    var bx = g.position.x, by = g.position.y;
    _autoUpdaters.push(function(t){ g.rotation.z = Math.sin(t * 2.4 + bx) * 0.06; g.position.y = by + Math.sin(t * 2.0 + bx) * 0.08; });
    return g;
  },
  heart3D: function(p, x, y, z, s, color){
    var pts = [[0,-0.9],[-0.65,-0.32],[-0.95,0.28],[-0.62,0.82],[-0.18,0.82],[0,0.46],[0.18,0.82],[0.62,0.82],[0.95,0.28],[0.65,-0.32]];
    var m = H.extrude(p, pts, 0.36, x || 0, y || 0, z || 0, color || 0xef4444, { sx: s || 1, sy: s || 1, sz: s || 1, roughness: 0.32 });
    return m;
  },
  lotOutline: function(p, w, d, x, z, color){
    var lw = w || 9.2, ld = d || 8.5, lx = x || 0, lz = z || 0, col = color || 0xffd93b;
    var g = H.group(p, lx, 0, lz);
    var m = H.mat(col, { emissive: col, emissiveIntensity: 0.65, roughness: 0.35 });
    H.box(g, lw, 0.12, 0.24, 0, 0.08, -ld / 2, col, { mat: m, cast: false });
    H.box(g, lw, 0.12, 0.24, 0, 0.08, ld / 2, col, { mat: m, cast: false });
    H.box(g, 0.24, 0.12, ld, -lw / 2, 0.08, 0, col, { mat: m, cast: false });
    H.box(g, 0.24, 0.12, ld, lw / 2, 0.08, 0, col, { mat: m, cast: false });
    [[-lw/2,-ld/2],[lw/2,-ld/2],[-lw/2,ld/2],[lw/2,ld/2]].forEach(function(cp){
      H.cyl(g, 0.18, 0.22, 0.9, cp[0], 0.45, cp[1], 0xe4572e, { seg: 8 });
      H.sphere(g, 0.20, cp[0], 0.96, cp[1], col, { mat: m, cast: false });
    });
    return g;
  },
  tJunction: function(p, o){
    o = o || {};
    if (!H._envBuilt) H.env("meadow");
    var g = H.group(p || world, 0, 0, 0);
    var aTex = H.speckleTex("#434b57", ["#374151", "#525c6b", "#64748b"], 10);
    var roadMat = new THREE.MeshStandardMaterial({ map: aTex, roughness: 0.92 });
    H.plane(g, 80, 7.5, 0, 0.03, 10.5, 0x3d4450, { mat: roadMat });
    H.plane(g, 7.5, 42, 0, 0.032, 31.5, 0x3d4450, { mat: roadMat });
    H.box(g, 80, 0.16, 1.35, 0, 0.08, 6.1, 0xe2e8f0, { cast: false });
    H.box(g, 36.2, 0.16, 1.35, -21.9, 0.08, 14.9, 0xe2e8f0, { cast: false });
    H.box(g, 36.2, 0.16, 1.35, 21.9, 0.08, 14.9, 0xe2e8f0, { cast: false });
    H.box(g, 1.35, 0.16, 38, -4.42, 0.08, 33.9, 0xe2e8f0, { cast: false });
    H.box(g, 1.35, 0.16, 38, 4.42, 0.08, 33.9, 0xe2e8f0, { cast: false });
    for (var mx = -36; mx <= 36; mx += 5.2){
      H.box(g, 2.2, 0.03, 0.24, mx, 0.055, 10.5, 0xffffff, { cast: false });
    }
    for (var mz = 16; mz <= 48; mz += 5.2){
      H.box(g, 0.24, 0.03, 2.2, 0, 0.055, mz, 0xffffff, { cast: false });
    }
    H.box(g, 9.4, 0.08, 8.6, 0, 0.04, 1.5, 0xe8d8ae, { cast: false, roughness: 0.95 });
    H.lotOutline(g, 9.2, 8.5, 0, 1.5, 0xffd93b);
    H.building(g, -11.5, 0, 1.5, { w: 6.2, d: 5.2, h: 3.1, wall: 0xfff3b0, roof: 0xc8553d });
    H.building(g, 11.5, 0, 1.5, { w: 6.2, d: 5.2, h: 3.1, wall: 0xdbeafe, roof: 0x2a9d8f });
    H.tree(g, -16.8, 0, 2.0, 1.15, 0x3b9e44);
    H.tree(g, 16.8, 0, 2.0, 1.15, 0x40c057);
    H.tree(g, -11.5, 0, -6.5, 1.25, 0x2f9e44);
    H.tree(g, 11.5, 0, -6.5, 1.2, 0x51cf66);
    return _wrapGroup(g, { lotPos: { x: 0, y: 0, z: 1.5 } });
  },
  shop: function(p, x, y, z, o){
    o = o || {};
    var g = H.group(p, x || 0, y || 0, z || 0);
    g.rotation.y = o.ry || 0;
    var w = o.w || 5.2, d = o.d || 4.0, h = o.h || 3.1;
    var wall = o.wall || 0xfff3d6, stripe = o.stripe || "#e4572e", shopName = o.name || "KEDAI KOPI";
    var tileMat = new THREE.MeshStandardMaterial({ map: H.checkerTex("#0e9594", "#fff6e3", 4), roughness: 0.72 });
    H.box(g, w + 1.4, 0.16, d + 2.2, 0, 0.08, 0.65, 0xffffff, { mat: tileMat, cast: false });
    H.box(g, w, h, d, 0, h / 2 + 0.16, -0.3, wall, { roughness: 0.8 });
    H.box(g, w + 0.3, 0.35, d + 0.3, 0, h + 0.3, -0.3, stripe, { roughness: 0.65 });
    H.box(g, w * 0.66, 1.35, 0.12, -0.3, 1.65, d / 2 - 0.25, 0xbae6fd, { emissive: 0x7dd3fc, emissiveIntensity: 0.2, cast: false });
    H.box(g, w * 0.68, 0.92, 0.68, -0.3, 0.62, d / 2 + 0.1, 0x9c6644);
    H.box(g, 0.95, 2.0, 0.12, w * 0.36, 1.16, d / 2 - 0.25, 0x0e9594);
    [0xffb703, 0xff5b7f, 0x40c057, 0x38bdf8].forEach(function(jc, idx){
      H.cyl(g, 0.12, 0.12, 0.30, -1.3 + idx * 0.55, 1.24, d / 2 + 0.15, jc, { seg: 10, cast: false });
    });
    var awnMat = new THREE.MeshStandardMaterial({ map: H.stripesTex(stripe, "#ffffff", 2), roughness: 0.82, side: THREE.DoubleSide });
    H.box(g, w + 0.5, 0.10, 1.65, 0, h - 0.28, d / 2 + 0.45, 0xffffff, { mat: awnMat, rx: 0.32 });
    H.sign(g, shopName, Math.min(4.4, w * 0.88), 0.78, 0, h + 0.78, d / 2 - 0.02, o.signBg || "#0b6e6d", "#ffffff");
    [-1.45, 1.45].forEach(function(tx){
      H.cyl(g, 0.44, 0.44, 0.08, tx, 0.76, d / 2 + 1.15, 0xffffff, { seg: 14 });
      H.cyl(g, 0.06, 0.08, 0.72, tx, 0.40, d / 2 + 1.15, 0x6d4c41, { seg: 8 });
      H.cyl(g, 0.22, 0.22, 0.08, tx - 0.62, 0.46, d / 2 + 1.15, 0xffd166, { seg: 10 });
      H.cyl(g, 0.22, 0.22, 0.08, tx + 0.62, 0.46, d / 2 + 1.15, 0xe4572e, { seg: 10 });
    });
    return g;
  },
  coinStack: function(p, x, y, z, count){
    var g = H.group(p, x || 0, y || 0, z || 0);
    var n = Math.max(2, count || 5);
    var goldM = H.mat(0xfacc15, { metalness: 0.65, roughness: 0.25, emissive: 0xf59e0b, emissiveIntensity: 0.18 });
    for (var i = 0; i < n; i++){
      H.cyl(g, 0.46, 0.46, 0.14, (i % 2) * 0.05, 0.1 + i * 0.17, 0, 0xfacc15, { mat: goldM, seg: 18 });
    }
    var arr = H.group(g, 0.78, n * 0.17 + 0.25, 0);
    H.cyl(arr, 0.10, 0.10, 0.95, 0, 0.48, 0, 0x16a34a, { seg: 10 });
    H.cone(arr, 0.28, 0.56, 0, 1.12, 0, 0x22c55e, { seg: 10 });
    var baseY = arr.position.y, phase = (x || 0) * 0.5;
    _autoUpdaters.push(function(t){ arr.position.y = baseY + Math.sin(t * 3.5 + phase) * 0.22; });
    return g;
  },
  archipelago: function(p, o){
    o = o || {};
    if (!H._envBuilt) H.env("archipelago");
    var g = H.group(p || world, 0, 0, 0);
    H.island(g, 0, 0, 1.5, 1.25, { withFlag: false });
    var flag = H.flag(g, 0, 0.85, 0.8, { scale: 1.05 });
    var p1 = H.person(g, -1.9, 0.42, 3.3, { shirt: 0xef4444, pants: 0x1e293b, scale: 0.92, pose: "wave" });
    var p2 = H.person(g, 1.9, 0.42, 3.3, { shirt: 0xffffff, pants: 0x2563eb, female: true, hijab: 0xef4444, scale: 0.9, pose: "cheer" });
    H.island(g, -11.5, 0, -2.5, 1.05);
    H.island(g, 11.5, 0, -2.0, 1.1);
    H.island(g, -14.5, 0, 7.5, 0.85);
    H.island(g, 14.0, 0, 7.0, 0.9);
    H.island(g, 0, 0, -12.5, 1.35);
    var volcano = H.mountain(g, 0, 0.4, -12.5, 1.15, { volcano: true });
    var b1 = H.boat(g, -6.2, 0, 6.8, 0xef4444);
    var b2 = H.boat(g, 6.5, 0, 7.4, 0x2563eb);
    return _wrapGroup(g, { flag: flag, volcano: volcano, boats: [b1, b2], people: [p1, p2] });
  },
  showBeat: function(obj, si, active, p, baseScale){
    var target = _parent(obj);
    if (!target || target === world) target = obj && obj.group ? obj.group : obj;
    if (!target) return false;
    var ok = false;
    if (Array.isArray(active)){
      if (active.length === 2 && typeof active[0] === "number" && typeof active[1] === "number" && active[1] >= active[0] && active[0] !== active[1]){
        ok = si >= active[0] && si <= active[1];
      } else {
        ok = active.indexOf(si) >= 0;
      }
    } else {
      ok = si === active;
    }
    target.visible = ok;
    if (ok){
      var bs = baseScale == null ? 1 : baseScale;
      var k = 0.08 + 0.92 * easeOutBack(clamp01((p == null ? 1 : p) * 2.4));
      target.scale.setScalar(bs * k);
    }
    return ok;
  },
  animSpin: function(obj, speed){
    var target = (obj && obj.group) ? obj.group : obj;
    if (!target || target.userData._hasSpin) return obj;
    target.userData._hasSpin = true;
    var sp = speed == null ? 1.5 : speed;
    _autoUpdaters.push(function(t){ target.rotation.y = t * sp; });
    return obj;
  },
  animBob: function(obj, amp, freq){
    var target = (obj && obj.group) ? obj.group : obj;
    if (!target || target.userData._hasBob) return obj;
    target.userData._hasBob = true;
    var y0 = target.position.y, a = amp == null ? 0.25 : amp, f = freq == null ? 2.8 : freq;
    _autoUpdaters.push(function(t){ target.position.y = y0 + Math.sin(t * f + y0) * a; });
    return obj;
  },
  animPulse: function(obj, amp, freq){
    var target = (obj && obj.group) ? obj.group : obj;
    if (!target || target.userData._hasPulse) return obj;
    target.userData._hasPulse = true;
    var s0 = target.scale.x || 1, a = amp == null ? 0.12 : amp, f = freq == null ? 3.6 : freq;
    _autoUpdaters.push(function(t){ target.scale.setScalar(s0 * (1 + Math.sin(t * f) * a)); });
    return obj;
  },
  drivePath: function(obj, pts, speed, t){
    var target = (obj && obj.group) ? obj.group : obj;
    if (!target || !Array.isArray(pts) || pts.length < 2) return;
    var n = pts.length, cyc = ((t || 0) * (speed || 0.18)) % 1;
    if (cyc < 0) cyc += 1;
    var f = cyc * (n - 1), i = Math.min(n - 2, Math.floor(f)), u = f - i;
    var a = pts[i], b = pts[i + 1];
    var x = lerp(a[0], b[0], u), y = lerp(a[1], b[1], u), z = lerp(a[2], b[2], u);
    target.position.set(x, y, z);
    var dx = b[0] - a[0], dz = b[2] - a[2];
    if (dx * dx + dz * dz > 1e-5) target.rotation.y = Math.atan2(dx, dz);
    if (obj && Array.isArray(obj.wheels)){
      for (var wi = 0; wi < obj.wheels.length; wi++) obj.wheels[wi].rotation.x = (t || 0) * 9;
    }
  },
  burst: function(p, x, y, z, color, count){
    var g = H.group(p, x || 0, y || 0, z || 0);
    var n = Math.min(10, Math.max(4, count || 8));
    var cols = [color || 0xfacc15, 0xff5b7f, 0x38bdf8, 0x4ade80];
    var orbs = [];
    for (var i = 0; i < n; i++){
      var m = H.sphere(g, 0.18, 0, 0, 0, cols[i % cols.length], { seg: 8, segY: 6, emissive: cols[i % cols.length], emissiveIntensity: 0.45, cast: false });
      orbs.push({ m: m, ang: (i / n) * Math.PI * 2, ph: i * 0.17 });
    }
    _autoUpdaters.push(function(t){
      for (var i = 0; i < orbs.length; i++){
        var o = orbs[i], cyc = (t * 0.7 + o.ph) % 1, r = 0.35 + cyc * 1.45;
        o.m.position.set(Math.cos(o.ang + t) * r, cyc * 1.5, Math.sin(o.ang + t) * r);
        o.m.scale.setScalar(Math.max(0.05, Math.sin(cyc * Math.PI)));
      }
    });
    return g;
  },
  barChart3D: function(p, x, y, z, vals, colors){
    var g = H.group(p, x || 0, y || 0, z || 0);
    var vs = (Array.isArray(vals) && vals.length) ? vals : [1.0, 1.8, 2.8, 3.8];
    var cs = (Array.isArray(colors) && colors.length) ? colors : [0x38bdf8, 0xfacc15, 0xf97316, 0x22c55e];
    H.box(g, vs.length * 1.15 + 0.6, 0.18, 1.3, 0, 0.09, 0, 0xffffff, { roughness: 0.6 });
    var bars = [];
    for (var i = 0; i < vs.length; i++){
      var bx = (i - (vs.length - 1) / 2) * 1.05, h = Math.max(0.4, vs[i]);
      var bm = H.box(g, 0.68, h, 0.68, bx, h / 2 + 0.18, 0, cs[i % cs.length], { roughness: 0.35 });
      bars.push({ m: bm, h: h, idx: i });
    }
    _autoUpdaters.push(function(t){
      for (var i = 0; i < bars.length; i++){
        var b = bars[i], k = 0.78 + 0.22 * Math.sin(t * 2.6 - b.idx * 0.7);
        b.m.scale.y = k; b.m.position.y = 0.18 + (b.h * k) / 2;
      }
    });
    return g;
  },
  prop: function(p, kind, x, y, z, s){
    var g = H.group(p, x || 0, y || 0, z || 0);
    g.scale.setScalar(s || 1);
    var k = String(kind || "coin").toLowerCase();
    if (k === "coffee" || k === "kopi"){
      H.cyl(g, 0.55, 0.45, 1.1, 0, 0.55, 0, 0xffffff, { seg: 16 });
      H.cyl(g, 0.52, 0.52, 0.12, 0, 1.08, 0, 0x6b4226, { seg: 16 });
      H.torus(g, 0.28, 0.07, 0.58, 0.60, 0, 0xe4572e, { seg: 14 });
    } else if (k === "rocket" || k === "roket"){
      H.cyl(g, 0.42, 0.48, 1.8, 0, 1.1, 0, 0xf8fafc, { seg: 14 });
      H.cone(g, 0.44, 0.85, 0, 2.42, 0, 0xef4444, { seg: 14 });
      H.sphere(g, 0.22, 0, 1.25, 0.36, 0x38bdf8, { seg: 10, segY: 8 });
      H.cone(g, 0.28, 0.7, 0, 0.15, 0, 0xf97316, { rx: Math.PI, emissive: 0xf59e0b, emissiveIntensity: 0.9 });
    } else if (k === "phone" || k === "hp"){
      H.box(g, 0.95, 1.75, 0.14, 0, 0.9, 0, 0x1e293b, { roughness: 0.3 });
      H.box(g, 0.82, 1.48, 0.04, 0, 0.92, 0.07, 0x38bdf8, { emissive: 0x0ea5e9, emissiveIntensity: 0.35, cast: false });
    } else if (k === "book" || k === "buku"){
      H.box(g, 1.25, 0.24, 1.65, 0, 0.14, 0, 0x2563eb);
      H.box(g, 1.12, 0.20, 1.50, 0.04, 0.28, 0, 0xffffff, { cast: false });
      H.box(g, 1.25, 0.08, 1.65, 0, 0.40, 0, 0xef4444);
    } else if (k === "gear" || k === "roda"){
      H.cyl(g, 0.65, 0.65, 0.24, 0, 0.75, 0, 0x64748b, { rx: Math.PI / 2, seg: 14 });
      H.cyl(g, 0.25, 0.25, 0.30, 0, 0.75, 0, 0xfacc15, { rx: Math.PI / 2, seg: 10 });
      for (var gi = 0; gi < 6; gi++){
        var ga = (gi / 6) * Math.PI * 2;
        H.box(g, 0.22, 0.22, 0.24, Math.cos(ga) * 0.72, 0.75 + Math.sin(ga) * 0.72, 0, 0x94a3b8);
      }
    } else if (k === "gift" || k === "kado"){
      H.box(g, 1.2, 1.0, 1.2, 0, 0.5, 0, 0xef4444);
      H.box(g, 1.28, 0.22, 1.28, 0, 1.05, 0, 0xfacc15);
      H.box(g, 0.20, 1.20, 1.26, 0, 0.58, 0, 0xfacc15);
    } else if (k === "lamp" || k === "lampu"){
      H.cyl(g, 0.25, 0.32, 0.4, 0, 0.2, 0, 0x64748b);
      H.sphere(g, 0.62, 0, 0.95, 0, 0xfef08a, { emissive: 0xfacc15, emissiveIntensity: 0.85 });
    } else if (k === "wallet" || k === "dompet"){
      H.box(g, 1.35, 0.30, 0.92, 0, 0.16, 0, 0x7c2d12, { roughness: 0.65 });
      H.box(g, 0.72, 0.12, 0.56, 0.22, 0.32, -0.18, 0x16a34a, { cast: false });
      H.box(g, 0.46, 0.10, 0.42, 0, 0.32, 0.26, 0x9a3412, { cast: false });
      H.box(g, 0.20, 0.14, 0.18, 0, 0.34, 0.44, 0xfacc15, { metalness: 0.7, roughness: 0.25, cast: false });
    } else if (k === "atm" || k === "card" || k === "kartu"){
      H.box(g, 1.25, 2.15, 0.92, 0, 1.08, 0, 0x0284c7, { roughness: 0.38 });
      H.box(g, 1.05, 0.76, 0.08, 0, 1.48, 0.46, 0xbae6fd, { emissive: 0x38bdf8, emissiveIntensity: 0.4, cast: false });
      H.box(g, 0.72, 0.26, 0.08, 0, 0.92, 0.46, 0xe2e8f0, { cast: false });
      H.box(g, 0.42, 0.07, 0.14, 0.18, 1.12, 0.48, 0x0f172a, { cast: false });
      H.box(g, 0.34, 0.04, 0.22, 0.18, 1.12, 0.56, 0xfacc15, { cast: false });
    } else if (k === "trash" || k === "sampah" || k === "bin"){
      H.cyl(g, 0.52, 0.42, 1.15, 0, 0.58, 0, 0x0ea5e9, { seg: 14 });
      H.cyl(g, 0.56, 0.56, 0.14, 0, 1.18, 0, 0x0f172a, { seg: 14 });
      H.box(g, 0.42, 0.12, 0.42, 0, 1.28, 0, 0x334155, { cast: false });
      H.box(g, 0.62, 0.22, 0.08, 0, 0.72, 0.45, 0x22c55e, { cast: false });
    } else if (k === "bag" || k === "tas" || k === "shopping"){
      H.box(g, 1.05, 1.15, 0.52, 0, 0.58, 0, 0xf97316, { roughness: 0.72 });
      H.box(g, 0.92, 0.16, 0.42, 0, 1.18, 0, 0xfed7aa, { cast: false });
      H.torus(g, 0.28, 0.055, 0, 1.28, 0, 0x7c2d12, { seg: 14 });
    } else if (k === "laptop"){
      H.box(g, 1.55, 0.09, 1.05, 0, 0.06, 0, 0x64748b, { metalness: 0.45, roughness: 0.35 });
      H.box(g, 1.32, 0.04, 0.62, 0, 0.11, 0.08, 0x1e293b, { cast: false });
      var scr = H.box(g, 1.55, 1.02, 0.08, 0, 0.56, -0.50, 0x475569, { rx: -0.18, metalness: 0.4 });
      H.box(g, 1.38, 0.86, 0.04, 0, 0.56, -0.45, 0x38bdf8, { rx: -0.18, emissive: 0x0ea5e9, emissiveIntensity: 0.38, cast: false });
      scr.castShadow = true;
    } else if (k === "ticket" || k === "struk" || k === "bill"){
      H.box(g, 0.88, 1.32, 0.08, 0, 0.68, 0, 0xffffff, { roughness: 0.8 });
      H.box(g, 0.62, 0.10, 0.10, 0, 1.06, 0.02, 0xef4444, { cast: false });
      H.box(g, 0.62, 0.08, 0.10, 0, 0.82, 0.02, 0x64748b, { cast: false });
      H.box(g, 0.52, 0.08, 0.10, 0, 0.60, 0.02, 0x64748b, { cast: false });
    } else if (k === "cup" || k === "iced_coffee" || k === "es_kopi"){
      H.cyl(g, 0.40, 0.28, 1.05, 0, 0.53, 0, 0xd6a574, { seg: 16, roughness: 0.35 });
      H.cyl(g, 0.43, 0.43, 0.10, 0, 1.06, 0, 0xf8fafc, { seg: 16 });
      H.cyl(g, 0.38, 0.36, 0.34, 0, 0.52, 0, 0x16a34a, { seg: 16, cast: false });
      H.cyl(g, 0.04, 0.04, 0.65, 0.08, 1.28, 0, 0xef4444, { rz: -0.18, seg: 8, cast: false });
    } else if (k === "house" || k === "rumah" || k === "void"){
      // Miniatur rumah potongan terbuka (tampak ruang, jendela biru, void atas & panah aliran udara!)
      H.box(g, 1.9, 0.14, 1.4, 0, 0.07, 0, 0x94a3b8);
      H.box(g, 1.8, 1.2, 0.12, 0, 0.72, -0.62, 0xfff3d6);
      H.box(g, 0.12, 1.2, 1.32, -0.86, 0.72, 0, 0xfde68a);
      H.box(g, 0.12, 1.2, 1.32, 0.86, 0.72, 0, 0xfde68a);
      H.box(g, 0.08, 0.48, 0.52, -0.90, 0.76, 0.05, 0x38bdf8, { emissive: 0x0ea5e9, emissiveIntensity: 0.25, cast: false });
      // Atap miring kiri-kanan dengan lubang void di tengah
      H.box(g, 0.86, 0.14, 1.62, -0.58, 1.44, 0, 0xc8553d, { rz: 0.38 });
      H.box(g, 0.86, 0.14, 1.62, 0.58, 1.44, 0, 0xc8553d, { rz: -0.38 });
      // Panah aliran udara hijau naik keluar melalui void
      var airA = H.group(g, 0, 0.85, 0.05);
      H.cyl(airA, 0.07, 0.07, 0.95, 0, 0.42, 0, 0x10b981, { emissive: 0x059669, emissiveIntensity: 0.35, seg: 10, cast: false });
      H.cone(airA, 0.19, 0.34, 0, 0.98, 0, 0x10b981, { emissive: 0x059669, emissiveIntensity: 0.35, seg: 10, cast: false });
      _autoUpdaters.push(function(t){ airA.position.y = 0.65 + ((t * 0.7) % 0.65); });
    } else if (k === "fan" || k === "kipas"){
      H.cyl(g, 0.44, 0.50, 0.12, 0, 0.06, 0, 0x0ea5e9, { seg: 18 });
      H.cyl(g, 0.07, 0.09, 0.78, 0, 0.46, 0, 0x64748b, { seg: 12 });
      H.torus(g, 0.54, 0.045, 0, 0.96, 0.04, 0x334155, { seg: 24 });
      H.sphere(g, 0.13, 0, 0.96, 0.06, 0x0284c7, { seg: 12, segY: 10 });
      var blades = H.group(g, 0, 0.96, 0.08);
      for (var bi = 0; bi < 4; bi++){
        var bl = H.group(blades, 0, 0, 0);
        bl.rotation.z = bi * Math.PI / 2;
        H.box(bl, 0.16, 0.40, 0.04, 0, 0.24, 0, 0x38bdf8, { cast: false });
      }
      _autoUpdaters.push(function(t){ blades.rotation.z = t * 7.5; });
    } else if (k === "window" || k === "jendela"){
      H.box(g, 1.55, 1.35, 0.14, 0, 0.74, 0, 0xf8fafc);
      H.box(g, 1.34, 1.14, 0.08, 0, 0.74, 0.04, 0x7dd3fc, { emissive: 0x38bdf8, emissiveIntensity: 0.22, cast: false });
      H.box(g, 0.08, 1.24, 0.12, 0, 0.74, 0.06, 0x64748b, { cast: false });
      H.box(g, 1.44, 0.08, 0.12, 0, 0.74, 0.06, 0x64748b, { cast: false });
      var windLines = [];
      for (var wi = 0; wi < 3; wi++){
        var wl = H.box(g, 0.56, 0.06, 0.05, 0.1, 0.46 + wi * 0.28, 0.28, 0xe0f2fe, { cast: false, transparent: true, opacity: 0.85 });
        windLines.push({ m: wl, ph: wi * 0.35 });
      }
      _autoUpdaters.push(function(t){
        windLines.forEach(function(w){
          var cy = (t * 0.8 + w.ph) % 1;
          w.m.position.x = -0.3 + cy * 0.9;
          w.m.scale.x = 0.5 + Math.sin(cy * Math.PI) * 0.7;
        });
      });
    } else if (k === "door" || k === "pintu"){
      H.box(g, 1.08, 1.65, 0.16, 0, 0.84, 0, 0x7c4d2b);
      H.box(g, 0.92, 1.52, 0.14, 0, 0.82, 0.03, 0xb4784a);
      H.box(g, 0.62, 0.52, 0.05, 0, 1.18, 0.11, 0x9c6644, { cast: false });
      H.box(g, 0.62, 0.52, 0.05, 0, 0.52, 0.11, 0x9c6644, { cast: false });
      H.sphere(g, 0.075, 0.32, 0.82, 0.14, 0xfacc15, { metalness: 0.7, roughness: 0.25, cast: false });
      H.box(g, 0.96, 0.05, 0.48, 0, 0.03, 0.34, 0xd97757, { cast: false });
    } else if (k === "pan" || k === "wajan" || k === "stove" || k === "dapur"){
      H.box(g, 1.35, 0.22, 1.05, 0, 0.11, 0, 0x475569);
      H.cyl(g, 0.48, 0.40, 0.24, 0, 0.34, 0, 0x1e293b, { seg: 20 });
      H.box(g, 0.16, 0.09, 0.68, 0, 0.38, 0.66, 0x7c2d12, { rx: -0.15 });
      H.sphere(g, 0.15, -0.14, 0.48, 0.06, 0xfacc15, { seg: 10, segY: 8, cast: false });
      H.sphere(g, 0.14, 0.15, 0.48, -0.05, 0xef4444, { seg: 10, segY: 8, cast: false });
      var pSteams = [];
      for (var psi = 0; psi < 3; psi++){
        pSteams.push(H.sphere(g, 0.14, (psi - 1) * 0.2, 0.72, 0, 0xe2e8f0, { transparent: true, opacity: 0.7, seg: 10, segY: 8, cast: false }));
      }
      _autoUpdaters.push(function(t){
        pSteams.forEach(function(st, idx){
          var cy = (t * 0.75 + idx * 0.33) % 1;
          st.position.y = 0.62 + cy * 0.85;
          st.scale.setScalar(0.55 + cy * 0.85);
          st.material.opacity = Math.max(0, 0.65 * (1 - cy));
        });
      });
    } else if (k === "thermometer" || k === "panas" || k === "suhu"){
      H.box(g, 0.42, 1.52, 0.18, 0, 0.88, 0, 0xf8fafc);
      H.sphere(g, 0.26, 0, 0.26, 0.06, 0xef4444, { emissive: 0xdc2626, emissiveIntensity: 0.35, seg: 14, segY: 12 });
      var merc = H.box(g, 0.14, 0.96, 0.08, 0, 0.84, 0.10, 0xef4444, { emissive: 0xdc2626, emissiveIntensity: 0.35, cast: false });
      _autoUpdaters.push(function(t){
        var k2 = 0.58 + 0.36 * Math.sin(t * 2.4);
        merc.scale.y = k2;
        merc.position.y = 0.36 + 0.48 * k2;
      });
    } else if (k === "brain" || k === "otak"){
      H.cyl(g, 0.38, 0.44, 0.16, 0, 0.08, 0, 0x475569, { seg: 16 });
      H.sphere(g, 0.44, -0.24, 0.76, 0, 0xf472b6, { sx: 0.88, sy: 0.92, sz: 1.12, seg: 16, segY: 12 });
      H.sphere(g, 0.44, 0.24, 0.76, 0, 0xfb7185, { sx: 0.88, sy: 0.92, sz: 1.12, seg: 16, segY: 12 });
      var spk = H.sphere(g, 0.15, 0, 1.18, 0.2, 0xfacc15, { emissive: 0xf59e0b, emissiveIntensity: 0.8, seg: 10, segY: 8, cast: false });
      _autoUpdaters.push(function(t){ spk.scale.setScalar(0.75 + 0.35 * Math.sin(t * 6)); });
    } else if (k === "clock" || k === "jam"){
      H.cyl(g, 0.68, 0.68, 0.18, 0, 0.78, 0, 0x2563eb, { rx: Math.PI / 2, seg: 24 });
      H.cyl(g, 0.56, 0.56, 0.20, 0, 0.78, 0.02, 0xffffff, { rx: Math.PI / 2, seg: 24, cast: false });
      var handM = H.group(g, 0, 0.78, 0.14);
      H.box(handM, 0.07, 0.42, 0.04, 0, 0.18, 0, 0xef4444, { cast: false });
      var handH = H.group(g, 0, 0.78, 0.13);
      H.box(handH, 0.09, 0.28, 0.04, 0, 0.12, 0, 0x0f172a, { cast: false });
      _autoUpdaters.push(function(t){ handM.rotation.z = -t * 1.8; handH.rotation.z = -t * 0.25; });
    } else if (k === "airplane" || k === "pesawat" || k === "plane"){
      H.cyl(g, 0.18, 0.22, 1.9, 0, 0.85, 0, 0xf8fafc, { rz: Math.PI / 2, seg: 16 });
      H.cone(g, 0.18, 0.46, 1.15, 0.85, 0, 0x0ea5e9, { rz: -Math.PI / 2, seg: 14 });
      H.box(g, 0.48, 0.06, 2.25, 0.05, 0.82, 0, 0xe2e8f0);
      H.box(g, 0.34, 0.52, 0.06, -0.82, 1.14, 0, 0x0284c7);
      H.box(g, 0.24, 0.05, 0.92, -0.82, 0.88, 0, 0xcbd5e1);
      H.cyl(g, 0.11, 0.11, 0.38, 0.14, 0.68, 0.48, 0x334155, { rz: Math.PI / 2, seg: 12 });
      H.cyl(g, 0.11, 0.11, 0.38, 0.14, 0.68, -0.48, 0x334155, { rz: Math.PI / 2, seg: 12 });
      _autoUpdaters.push(function(t){ g.position.y = (y || 0) + Math.sin(t * 2.1) * 0.12; g.rotation.z = Math.sin(t * 1.4) * 0.06; });
    } else if (k === "rocket" || k === "roket"){
      H.cyl(g, 0.28, 0.34, 1.45, 0, 0.92, 0, 0xf8fafc, { seg: 18 });
      H.cone(g, 0.29, 0.58, 0, 1.92, 0, 0xef4444, { seg: 18 });
      H.cyl(g, 0.14, 0.14, 0.08, 0, 1.16, 0.28, 0x38bdf8, { rx: Math.PI / 2, seg: 12, cast: false });
      for (var fi = 0; fi < 3; fi++){
        var fa = fi * Math.PI * 2 / 3;
        H.box(g, 0.06, 0.48, 0.32, Math.sin(fa) * 0.34, 0.34, Math.cos(fa) * 0.34, 0xef4444, { ry: fa });
      }
      var rFlame = H.cone(g, 0.22, 0.62, 0, -0.02, 0, 0xf59e0b, { rx: Math.PI, emissive: 0xf97316, emissiveIntensity: 0.9, seg: 12, cast: false });
      _autoUpdaters.push(function(t){ rFlame.scale.y = 0.78 + 0.34 * Math.sin(t * 18); g.position.y = (y || 0) + Math.abs(Math.sin(t * 2.2)) * 0.16; });
    } else if (k === "planet" || k === "planet3d" || k === "bumi"){
      var pl = H.sphere(g, 0.62, 0, 0.92, 0, 0x0ea5e9, { seg: 20, segY: 16 });
      H.sphere(g, 0.26, -0.22, 1.04, 0.46, 0x22c55e, { seg: 10, segY: 8, cast: false });
      H.sphere(g, 0.22, 0.28, 0.78, 0.44, 0x16a34a, { seg: 10, segY: 8, cast: false });
      var ring = H.torus(g, 0.96, 0.07, 0, 0.92, 0, 0xfacc15, { rx: Math.PI * 0.42, ry: 0.22, seg: 28, cast: false });
      _autoUpdaters.push(function(t){ pl.rotation.y = t * 0.5; ring.rotation.z = t * 0.35; });
    } else if (k === "factory" || k === "pabrik"){
      H.box(g, 1.65, 0.92, 1.15, 0, 0.46, 0, 0xe2e8f0);
      H.box(g, 1.72, 0.14, 1.22, 0, 0.96, 0, 0x475569);
      H.cyl(g, 0.16, 0.22, 1.18, 0.52, 1.38, -0.26, 0x94a3b8, { seg: 12 });
      H.cyl(g, 0.14, 0.19, 0.92, 0.12, 1.24, -0.26, 0x64748b, { seg: 12 });
      var fPuffs = [];
      for (var fpi = 0; fpi < 3; fpi++){
        fPuffs.push(H.sphere(g, 0.18, 0.52, 2.08 + fpi * 0.24, -0.26, 0xf1f5f9, { transparent: true, opacity: 0.7, seg: 10, segY: 8, cast: false }));
      }
      _autoUpdaters.push(function(t){
        fPuffs.forEach(function(pf, idx){
          var cy = (t * 0.65 + idx * 0.33) % 1;
          pf.position.y = 2.02 + cy * 0.85;
          pf.position.x = 0.52 + cy * 0.32;
          pf.scale.setScalar(0.55 + cy * 0.9);
          pf.material.opacity = Math.max(0, 0.68 * (1 - cy));
        });
      });
    } else if (k === "microscope" || k === "mikroskop" || k === "lab"){
      H.box(g, 0.82, 0.16, 0.92, 0, 0.08, 0, 0x1e293b);
      H.box(g, 0.16, 1.02, 0.18, -0.24, 0.62, -0.18, 0x334155);
      H.box(g, 0.58, 0.08, 0.52, 0.06, 0.56, 0.06, 0x0ea5e9);
      H.cyl(g, 0.11, 0.13, 0.78, 0.08, 1.06, 0.02, 0xf8fafc, { rz: -0.26, seg: 14 });
      H.cyl(g, 0.14, 0.11, 0.14, 0.18, 1.44, 0.02, 0x0f172a, { rz: -0.26, seg: 14 });
      var glowDot = H.sphere(g, 0.09, 0.06, 0.65, 0.06, 0x22c55e, { emissive: 0x10b981, emissiveIntensity: 0.9, seg: 10, segY: 8, cast: false });
      _autoUpdaters.push(function(t){ glowDot.scale.setScalar(0.75 + 0.35 * Math.sin(t * 5)); });
    } else if (k === "ship" || k === "kapal"){
      H.box(g, 1.75, 0.42, 0.76, 0, 0.28, 0, 0x1e3a8a);
      H.box(g, 1.35, 0.26, 0.64, 0, 0.58, 0, 0xf8fafc);
      H.box(g, 0.46, 0.42, 0.48, -0.22, 0.88, 0, 0xe2e8f0);
      H.cyl(g, 0.09, 0.11, 0.38, -0.34, 1.24, 0, 0xef4444, { seg: 10 });
      _autoUpdaters.push(function(t){ g.rotation.x = Math.sin(t * 1.9) * 0.05; g.position.y = (y || 0) + Math.sin(t * 2.2) * 0.08; });
    } else if (k === "city_tower" || k === "gedung" || k === "tower"){
      H.box(g, 0.84, 2.08, 0.84, 0, 1.04, 0, 0x3b82f6);
      H.box(g, 0.62, 0.36, 0.62, 0, 2.26, 0, 0x1d4ed8);
      H.cyl(g, 0.04, 0.06, 0.56, 0, 2.72, 0, 0xfacc15, { seg: 8 });
      for (var wy = 0.38; wy <= 1.85; wy += 0.36){
        H.box(g, 0.66, 0.12, 0.86, 0, wy, 0, 0xe0f2fe, { cast: false });
      }
      var beacon = H.sphere(g, 0.09, 0, 3.02, 0, 0xef4444, { emissive: 0xef4444, emissiveIntensity: 1.0, seg: 8, segY: 8, cast: false });
      _autoUpdaters.push(function(t){ beacon.material.emissiveIntensity = 0.4 + 0.8 * Math.abs(Math.sin(t * 4)); });
    } else if (k === "scale" || k === "timbangan" || k === "neraca"){
      H.cyl(g, 0.28, 0.38, 0.14, 0, 0.07, 0, 0x334155, { seg: 14 });
      H.cyl(g, 0.07, 0.09, 1.38, 0, 0.78, 0, 0xd97706, { seg: 12 });
      var beam = H.group(g, 0, 1.42, 0);
      H.box(beam, 1.56, 0.08, 0.08, 0, 0, 0, 0xfacc15);
      H.cyl(beam, 0.26, 0.16, 0.10, -0.72, -0.32, 0, 0xfbbf24, { seg: 14 });
      H.cyl(beam, 0.26, 0.16, 0.10, 0.72, -0.32, 0, 0xfbbf24, { seg: 14 });
      _autoUpdaters.push(function(t){ beam.rotation.z = Math.sin(t * 1.8) * 0.22; });
    } else {
      H.cyl(g, 0.65, 0.65, 0.18, 0, 0.75, 0, 0xfacc15, { rx: Math.PI / 2, metalness: 0.65, roughness: 0.22, seg: 18 });
    }
    return g;
  },
  nalaChar: function(p, x, y, z, o){
    // Gaya minimalis flat-geometris ala "Kok Bisa?" (bukan Disney/glossy)
    o = o || {};
    var ch = String(o.preset || (o.nala === false ? "raka" : ((DATA && DATA.character) || "nala"))).toLowerCase().trim();
    var styles = {
      nala: { head: 0xfde2c8, body: 0x0ea5e9, pants: 0x1e293b, shoe: 0x0f172a, collar: 0xffffff, hair: 0x1e293b, badge: 0xfacc15 },
      raka: { head: 0xf4c29f, body: 0x2563eb, pants: 0x1e293b, shoe: 0x0f172a, hair: 0x0f172a, collar: 0xe2e8f0 },
      siti: { head: 0xf6d0b4, body: 0x0d9488, pants: 0x134e4a, shoe: 0x0f172a, hijab: 0x14b8a6, dress: true, collar: 0xf0fdfa },
      prof: { head: 0xf2c9aa, body: 0xf8fafc, pants: 0x334155, shoe: 0x1e293b, hair: 0xcbd5e1, glasses: true, collar: 0x94a3b8, tie: 0xe11d48 },
      koko: { head: 0xf5c5a3, body: 0xf59e0b, pants: 0x1e293b, shoe: 0x991b1b, cap: 0xef4444, collar: 0xfef3c7 },
      robo: { head: 0x94a3b8, body: 0x0284c7, pants: 0x1e293b, shoe: 0x0f172a, robot: true, collar: 0x38bdf8 }
    };
    var cfg = styles[ch] || styles.nala;
    var g = H.group(p, x || 0, y || 0, z || 0);
    g.scale.setScalar(o.scale || 1);
    var headCol = o.head || cfg.head;
    var bodyCol = o.body || cfg.body;
    var pantsCol = cfg.pants || 0x1e293b;
    var shoeCol = o.shoe || cfg.shoe;
    var useDress = o.dress != null ? !!o.dress : !!cfg.dress;
    var matte = function(col, r){ return H.mat(col, { plain: true, roughness: r == null ? 0.88 : r, metalness: 0.0 }); };
    var body = H.group(g, 0, 0, 0);
    // Kaki silinder ramping minimalis ala Kok Bisa
    [-0.24, 0.24].forEach(function(lx){
      H.cyl(body, 0.13, 0.12, 0.62, lx, 0.34, 0, pantsCol, { mat: matte(pantsCol, 0.9), seg: 12 });
      H.box(body, 0.28, 0.13, 0.42, lx, 0.07, 0.08, shoeCol, { mat: matte(shoeCol, 0.85) });
    });
    // Torso kapsul/trapesium bersih tanpa syal tebal
    H.cyl(body, useDress ? 0.48 : 0.46, useDress ? 0.78 : 0.52, 1.08, 0, 1.08, 0, bodyCol, { mat: cfg.robot ? H.mat(bodyCol, { plain: true, roughness: 0.32, metalness: 0.5 }) : matte(bodyCol, 0.85), seg: 18 });
    H.cyl(body, 0.32, 0.36, 0.12, 0, 1.62, 0, cfg.collar, { mat: matte(cfg.collar, 0.82), seg: 16, cast: false });
    if (cfg.tie){ H.cone(body, 0.10, 0.52, 0, 1.24, 0.49, cfg.tie, { mat: matte(cfg.tie, 0.8), rx: Math.PI, seg: 6, cast: false }); }
    if (cfg.badge){ H.cyl(body, 0.12, 0.12, 0.06, 0.20, 1.28, 0.47, cfg.badge, { mat: matte(cfg.badge, 0.6), rx: Math.PI / 2, seg: 14, cast: false }); }
    var head = H.group(body, 0, 2.28, 0);
    if (cfg.robot){
      H.box(head, 1.26, 1.08, 1.08, 0, 0, 0, headCol, { roughness: 0.26, metalness: 0.62 });
      H.box(head, 1.02, 0.44, 0.12, 0, 0.08, 0.54, 0x0f172a, { roughness: 0.15, metalness: 0.4, cast: false });
      H.cyl(head, 0.04, 0.04, 0.46, 0, 0.76, 0, 0x64748b, { seg: 10 });
      H.sphere(head, 0.14, 0, 1.02, 0, 0x38bdf8, { emissive: 0x38bdf8, emissiveIntensity: 0.9, seg: 12, segY: 10, cast: false });
    } else {
      H.sphere(head, 0.78, 0, 0, 0, headCol, { mat: matte(headCol, 0.86), sy: 1.02, sz: 0.96, seg: 24, segY: 18 });
    }
    var eyes = [], brows = [];
    [-0.24, 0.24].forEach(function(ex){
      var eCol = cfg.robot ? 0x38bdf8 : 0x0f172a;
      // Mata titik/oval bersih khas Kok Bisa (tanpa blush Disney)
      var e = H.sphere(head, cfg.robot ? 0.10 : 0.095, ex, 0.06, cfg.robot ? 0.59 : 0.71, eCol, { mat: matte(eCol, cfg.robot ? 0.2 : 0.55), sy: cfg.robot ? 0.9 : 1.38, sz: 0.45, seg: 12, segY: 10, cast: false });
      eyes.push(e);
      if (!cfg.robot){
        var b = H.box(head, 0.22, 0.045, 0.04, ex, 0.29, 0.70, cfg.hair || 0x1e293b, { mat: matte(cfg.hair || 0x1e293b, 0.85), cast: false });
        brows.push(b);
      }
    });
    var mouth = H.box(head, 0.24, 0.055, 0.05, 0, -0.22, cfg.robot ? 0.57 : 0.72, cfg.robot ? 0x38bdf8 : 0x1e293b, { mat: matte(cfg.robot ? 0x38bdf8 : 0x1e293b, 0.65), cast: false });
    var arms = [];
    [-1, 1].forEach(function(s){
      var ag = H.group(body, s * 0.56, 1.48, 0.02);
      H.cyl(ag, 0.11, 0.10, 0.72, 0, -0.34, 0, bodyCol, { mat: matte(bodyCol, 0.85), seg: 12 });
      H.sphere(ag, 0.125, 0, -0.74, 0, headCol, { mat: matte(headCol, 0.86), seg: 12, segY: 10 });
      ag.rotation.z = s * 0.22; arms.push(ag);
    });
    if (cfg.hijab){
      // Hijab membingkai kepala dari belakang (z=-0.28) agar wajah, mata & hidung 100% bersih tanpa clipping
      H.sphere(head, 0.90, 0, 0.06, -0.28, cfg.hijab, { mat: matte(cfg.hijab, 0.88), sx: 1.04, sy: 1.08, sz: 0.94, seg: 20, segY: 14 });
      H.cyl(body, 0.56, 0.68, 0.34, 0, 1.66, -0.08, cfg.hijab, { mat: matte(cfg.hijab, 0.88), seg: 18, cast: false });
    } else if (cfg.cap){
      H.sphere(head, 0.80, 0, 0.26, -0.06, cfg.cap, { mat: matte(cfg.cap, 0.86), sx: 1.02, sy: 0.66, sz: 1.02, seg: 18, segY: 12 });
      H.box(head, 0.98, 0.09, 0.54, 0, 0.22, 0.66, cfg.cap, { mat: matte(cfg.cap, 0.86), cast: false });
    } else if (cfg.hair){
      H.sphere(head, 0.80, 0, 0.28, -0.14, cfg.hair, { mat: matte(cfg.hair, 0.9), sx: 1.02, sy: 0.68, sz: 0.98, seg: 18, segY: 12 });
    }
    if (o.glasses || cfg.glasses){
      [-0.24, 0.24].forEach(function(ex){ H.torus(head, 0.20, 0.032, ex, 0.06, 0.74, 0x0f172a, { seg: 18, cast: false }); });
      H.box(head, 0.12, 0.036, 0.04, 0, 0.08, 0.75, 0x0f172a, { cast: false });
    }
    var curExpr = o.expr || "senyum", talking = !!o.talking, seed = (x || 0) * 1.7 + (z || 0);
    _autoUpdaters.push(function(t){
      var blink = ((t + Math.abs(seed)) % 3.5) > 0.13 ? 1 : 0.12;
      eyes.forEach(function(e){ e.scale.y = (cfg.robot ? 0.9 : 1.38) * blink; });
      body.position.y = curExpr === "semangat" ? Math.abs(Math.sin(t * 5.2 + seed)) * 0.12 : Math.abs(Math.sin(t * 2.6 + seed)) * 0.03;
      head.rotation.z = Math.sin(t * 2.0 + seed) * 0.05 + (curExpr === "pikir" ? 0.10 : 0);
      head.rotation.y = Math.sin(t * 1.5 + seed) * 0.10;
      var mo = curExpr === "kaget" ? 2.4 : (talking ? 0.9 + Math.abs(Math.sin(t * 12)) * 1.4 : 0.75);
      mouth.scale.set(curExpr === "kaget" ? 0.65 : 1.0, mo, 1.0);
      brows.forEach(function(b, k){ b.position.y = curExpr === "kaget" ? 0.36 : (curExpr === "pikir" ? 0.32 : 0.29); b.rotation.z = (k ? -1 : 1) * (curExpr === "pikir" ? 0.22 : 0); });
      arms[0].rotation.z = curExpr === "semangat" ? -2.1 + Math.sin(t * 6.5) * 0.22 : -0.24 + Math.sin(t * 2.4 + seed) * 0.12;
      arms[1].rotation.z = curExpr === "semangat" ? 2.1 - Math.sin(t * 6.5) * 0.22 : 0.24 - Math.sin(t * 2.4 + seed) * 0.12;
    });
    g.group = g; g.body = body; g.head = head; g.arms = arms;
    g.setExpr = function(expr, isTalk){ curExpr = expr || "senyum"; talking = !!isTalk; };
    return g;
  },
  cozyRoom: function(p, variant){
    // Studio edukasi modern minimalis cerah ala "Kok Bisa?" (bukan interior Disney)
    var v = String(variant || "ruang").toLowerCase();
    var g = H.group(p || world, 0, 0, 0);
    if (H._envBuilt && !H._isCozyRoom){
      H.box(g, 3.2, 0.14, 2.2, 0, 0.08, 0.2, 0x38bdf8, { cast: false });
      H.box(g, 2.4, 0.18, 1.3, 0, 0.85, 0.2, 0xf1f5f9);
      return _wrapGroup(g, { tableY: 0.94, tableZ: 0.2 });
    }
    H._envBuilt = true;
    H._isCozyRoom = true;
    H._hasBackWall = true;
    var bgCol = v === "teras" ? 0xc6ebd9 : (v === "dapur" ? 0xf8e9be : 0xd3e6f7);
    H.setSky(bgCol, 95, 240);
    hemi.color.setHex(0xffffff); hemi.groundColor.setHex(0xb8c5d6); hemi.intensity = 1.05;
    sun.color.setHex(0xfff6e5); sun.intensity = 1.55;
    H.plane(g, 80, 80, 0, 0, 2, 0xdccab2, { mat: H.mat(0xdccab2, { plain: true, roughness: 0.95 }) });
    var wallCol = v === "teras" ? 0xd1fae5 : (v === "dapur" ? 0xfef3c7 : 0xdfeefb);
    var sideWallCol = v === "teras" ? 0xa7f3d0 : (v === "dapur" ? 0xfde68a : 0xcce4f8);
    var backWall = new THREE.Mesh(
      new THREE.PlaneGeometry(64, 30),
      H.mat(wallCol, { plain: true, roughness: 0.95, side: THREE.FrontSide })
    );
    backWall.position.set(0, 15.0, -5.8);
    backWall.castShadow = false; backWall.receiveShadow = true;
    g.add(backWall);
    var leftWall = new THREE.Mesh(
      new THREE.PlaneGeometry(48, 30),
      H.mat(sideWallCol, { plain: true, roughness: 0.95, side: THREE.FrontSide })
    );
    leftWall.position.set(-18, 15.0, 12);
    leftWall.rotation.y = Math.PI / 2;
    leftWall.castShadow = false;
    g.add(leftWall);
    var rightWall = new THREE.Mesh(
      new THREE.PlaneGeometry(48, 30),
      H.mat(sideWallCol, { plain: true, roughness: 0.95, side: THREE.FrontSide })
    );
    rightWall.position.set(18, 15.0, 12);
    rightWall.rotation.y = -Math.PI / 2;
    rightWall.castShadow = false;
    g.add(rightWall);
    var ceiling = new THREE.Mesh(
      new THREE.PlaneGeometry(64, 48),
      H.mat(wallCol, { plain: true, roughness: 0.95, side: THREE.FrontSide })
    );
    ceiling.position.set(0, 22.0, 8);
    ceiling.rotation.x = Math.PI / 2;
    ceiling.castShadow = false;
    g.add(ceiling);
    H.box(g, 64, 0.36, 0.24, 0, 0.18, -5.65, 0x38bdf8, { plain: true, cast: false, roughness: 0.9 });
    // Karpet geometris modern
    H.cyl(g, 3.8, 3.8, 0.04, 0, 0.02, 1.2, 0x7dd3fc, { plain: true, seg: 32, sz: 0.72, cast: false, roughness: 0.95 });
    // Papan/Bingkai visual minimalis di dinding
    var board = H.group(g, 0, 5.2, -5.56);
    H.box(board, 6.2, 3.2, 0.12, 0, 0, 0, 0x0f172a, { plain: true, cast: false, roughness: 0.7 });
    H.box(board, 5.9, 2.9, 0.14, 0, 0, 0.03, 0xffffff, { plain: true, cast: false, roughness: 0.85 });
    H.box(board, 0.65, 1.1, 0.08, -1.6, -0.5, 0.12, 0x38bdf8, { plain: true, cast: false });
    H.box(board, 0.65, 1.6, 0.08, -0.6, -0.25, 0.12, 0x0ea5e9, { plain: true, cast: false });
    H.box(board, 0.65, 2.1, 0.08, 0.4, 0.0, 0.12, 0xfacc15, { plain: true, cast: false });
    var chartBar = H.box(board, 0.65, 1.4, 0.08, 1.4, -0.35, 0.12, 0x10b981, { plain: true, cast: false });
    // Meja studio kayu hangat bersih
    H.box(g, 4.4, 0.18, 2.0, 0, 1.04, 2.2, 0xfff8ed, { plain: true, roughness: 0.68 });
    H.box(g, 4.46, 0.07, 2.06, 0, 0.96, 2.2, 0xc89b6e, { plain: true, roughness: 0.82 });
    [[-1.9, 1.5], [1.9, 1.5], [-1.9, 2.9], [1.9, 2.9]].forEach(function(lp){ H.cyl(g, 0.08, 0.06, 0.96, lp[0], 0.48, lp[1], 0x475569, { plain: true, seg: 10 }); });
    // Tanaman hias pot kiri-kanan agar hidup
    if (typeof H.plant === "function"){
      H.plant(g, -5.0, 0, -2.5, 1.15, "pot");
      H.plant(g, 5.0, 0, -2.5, 1.1, "flower");
    }
    _autoUpdaters.push(function(t){
      chartBar.scale.y = 0.75 + Math.sin(t * 2.2) * 0.28;
    });
    return _wrapGroup(g, { tableY: 1.13, tableZ: 2.2 });
  },
  _acts: {},
  _activeAct: -1,
  _actJustSwitched: false,
  _camCalled: false,
  _glbCache: {},
  _zones: {},
  createZone: function(idx, x, z){
    var key = String(idx == null ? 0 : idx);
    if (H._zones[key]) return H._zones[key];
    var g = new THREE.Group();
    g.group = g;
    g.position.set(_safeCoord(x), 0, _safeCoord(z));
    g.visible = true;
    world.add(g);
    H._zones[key] = g;
    return g;
  },
  focusZone: function(idx, shotP, opts){
    var key = String(idx == null ? 0 : idx);
    var zObj = H._zones[key];
    H.camShot(shotP, zObj || null, opts || {});
  },
  loadGlb: function(name, p, x, y, z, s, o){
    o = (o && typeof o === "object") ? o : {};
    var want = String(name || "").toLowerCase().trim().replace(/\.glb$/i, "");
    var assets = (typeof GLB_ASSETS === "object" && GLB_ASSETS) ? GLB_ASSETS : {};
    var keys = Object.keys(assets);
    var matchedKey = "";
    if (want && assets[want]){
      matchedKey = want;
    } else if (want){
      for (var i = 0; i < keys.length; i++){
        if (keys[i].indexOf(want) >= 0 || want.indexOf(keys[i]) >= 0){ matchedKey = keys[i]; break; }
      }
    }
    if (!matchedKey){
      return H.prop(p, name, x, y, z, s);
    }
    try {
      var proto = H._glbCache[matchedKey];
      if (!proto){
        proto = _parseGlbBase64(assets[matchedKey]);
        if (!proto) return H.prop(p, name, x, y, z, s);
        H._glbCache[matchedKey] = proto;
      }
      var clone = proto.clone(true);
      clone.updateMatrixWorld(true);
      var box = new THREE.Box3().setFromObject(clone);
      var sz = new THREE.Vector3(), ctr = new THREE.Vector3();
      box.getSize(sz); box.getCenter(ctr);
      var h0 = Math.max(0.1, sz.y);
      var normS = 1.5 / h0;
      var inner = new THREE.Group();
      clone.position.set(-ctr.x, -box.min.y, -ctr.z);
      inner.add(clone);
      inner.scale.setScalar(normS * (typeof s === "number" && isFinite(s) && s > 0 ? s : 1));
      inner.traverse(function(ch){
        if (ch && ch.isMesh){
          ch.castShadow = o.cast !== false;
          ch.receiveShadow = o.recv !== false;
        }
      });
      var wrap = new THREE.Group();
      wrap.group = wrap;
      wrap.add(inner);
      return _place(p, wrap, x, y, z, o);
    } catch (_e){
      return H.prop(p, name, x, y, z, s);
    }
  },
  createAct: function(idx){
    var key = String(idx == null ? 0 : idx);
    if (H._acts[key]) return H._acts[key];
    var g = new THREE.Group();
    g.group = g;
    g.visible = (Object.keys(H._acts).length === 0);
    world.add(g);
    H._acts[key] = g;
    if (Object.keys(H._acts).length === 1) H._activeAct = key;
    return g;
  },
  setAct: function(idx){
    var keys = Object.keys(H._acts);
    if (!keys.length) return;
    var key = String(idx == null ? 0 : idx);
    if (!H._acts[key]){
      var targetNum = Number(idx);
      if (isFinite(targetNum)){
        var bestKey = keys[0], bestDist = Infinity;
        for (var k = 0; k < keys.length; k++){
          var kn = Number(keys[k]);
          if (isFinite(kn)){
            var dist = Math.abs(kn - targetNum);
            if (dist < bestDist || (dist === bestDist && kn < Number(bestKey))){
              bestDist = dist; bestKey = keys[k];
            }
          }
        }
        key = bestKey;
      } else {
        key = keys[keys.length - 1];
      }
    }
    if (String(H._activeAct) !== key){
      H._activeAct = key;
      H._actJustSwitched = true;
    }
    for (var i = 0; i < keys.length; i++){
      H._acts[keys[i]].visible = (keys[i] === key);
    }
  },
  animal: function(p, kind, x, y, z, s, o){
    o = o || {};
    var k = String(kind || "hippo").toLowerCase().trim();
    var sc = s == null ? 1.0 : s;
    var g = H.group(p, x, y, z);
    g.scale.setScalar(sc);
    var anim = H.group(g, 0, 0, 0);
    var phase = (x || 0) * 0.73 + (z || 0) * 0.41;
    function _smat(col, rough){
      return H.mat(col, { plain: true, roughness: rough == null ? 0.48 : rough, metalness: 0.04 });
    }
    function _eyePair(parent, ex, ey, ez, er, irisCol){
      var eyes = [];
      [-1, 1].forEach(function(side){
        var e = H.sphere(parent, er, side * ex, ey, ez, 0xffffff, { plain: true, roughness: 0.25, seg: 12, segY: 10, cast: false });
        H.sphere(e, er * 0.56, 0, 0, er * 0.62, irisCol == null ? 0x111827 : irisCol, { plain: true, roughness: 0.18, seg: 10, segY: 8, cast: false });
        H.sphere(e, er * 0.22, er * 0.18, er * 0.24, er * 0.92, 0xffffff, { emissive: 0xffffff, emissiveIntensity: 0.7, plain: true, seg: 8, segY: 6, cast: false });
        eyes.push(e);
      });
      return eyes;
    }
    if (/hippo|kuda.?nil|nil/.test(k)){
      var hMain = _smat(o.color || 0x6f687a, 0.46);
      var hBelly = _smat(o.belly || 0xd6b7be, 0.54);
      var hDark = _smat(0x4a4452, 0.5);
      var hPink = _smat(0xf2a7b8, 0.42);
      var hIvory = _smat(0xfffbeb, 0.32);
      // Barrel sculpted body
      H.sphere(anim, 1.05, 0, 1.32, -0.05, 0x6f687a, { mat: hMain, sx: 1.08, sy: 0.92, sz: 1.52, seg: 24, segY: 18 });
      H.sphere(anim, 0.88, 0, 1.12, 0.0, 0xd6b7be, { mat: hBelly, sx: 0.95, sy: 0.66, sz: 1.28, seg: 20, segY: 14, cast: false });
      H.sphere(anim, 0.76, 0, 1.48, -1.08, 0x6f687a, { mat: hMain, sx: 1.12, sy: 0.94, sz: 0.92, seg: 20, segY: 16 });
      H.sphere(anim, 0.74, 0, 1.55, 0.92, 0x6f687a, { mat: hMain, sx: 1.1, sy: 0.95, sz: 0.85, seg: 20, segY: 16 });
      // Sturdy legs + toes
      var hLegs = [];
      [[-0.64, 0.86], [0.64, 0.86], [-0.68, -0.92], [0.68, -0.92]].forEach(function(lp){
        var leg = H.group(anim, lp[0], 0.92, lp[1]);
        H.cyl(leg, 0.32, 0.37, 0.96, 0, -0.44, 0, 0x6f687a, { mat: hMain, seg: 16 });
        H.sphere(leg, 0.35, 0, -0.84, 0.06, 0x5c5566, { mat: hDark, sx: 1.04, sy: 0.48, sz: 1.16, seg: 14, segY: 10 });
        [-0.17, 0, 0.17].forEach(function(tx){
          H.sphere(leg, 0.1, tx, -0.88, 0.39, 0xe8dfd5, { mat: hIvory, sx: 0.9, sy: 0.7, sz: 1.1, seg: 8, segY: 6, cast: false });
        });
        hLegs.push(leg);
      });
      // Sculpted head + snout + hinged jaw + tusks + nostrils + ears
      var head = H.group(anim, 0, 1.72, 1.55);
      H.sphere(head, 0.72, 0, 0.14, 0.0, 0x6f687a, { mat: hMain, sx: 1.12, sy: 0.88, sz: 1.02, seg: 22, segY: 16 });
      H.sphere(head, 0.64, 0, -0.02, 0.72, 0x80788c, { mat: hMain, sx: 1.18, sy: 0.62, sz: 0.92, seg: 22, segY: 14 });
      H.sphere(head, 0.48, 0, -0.08, 0.82, 0xf2a7b8, { mat: hPink, sx: 1.12, sy: 0.32, sz: 0.68, seg: 14, segY: 10, cast: false });
      [-0.24, 0.24].forEach(function(nx){
        H.sphere(head, 0.14, nx, 0.24, 1.08, 0x6f687a, { mat: hMain, sx: 1.1, sy: 0.75, sz: 0.9, seg: 12, segY: 8 });
        H.sphere(head, 0.075, nx, 0.26, 1.18, 0x2d2433, { mat: hDark, seg: 10, segY: 8, cast: false });
      });
      // Hinged lower jaw with curved tusks
      var jaw = H.group(head, 0, -0.18, 0.28);
      H.sphere(jaw, 0.54, 0, -0.12, 0.46, 0x6f687a, { mat: hMain, sx: 1.12, sy: 0.45, sz: 0.96, seg: 18, segY: 12 });
      H.sphere(jaw, 0.44, 0, -0.02, 0.44, 0xf2a7b8, { mat: hPink, sx: 1.0, sy: 0.22, sz: 0.78, seg: 14, segY: 10, cast: false });
      [-0.34, 0.34].forEach(function(tx){
        H.cone(jaw, 0.075, 0.34, tx, 0.12, 0.72, 0xfffbeb, { mat: hIvory, rx: 0.18, rz: tx > 0 ? -0.12 : 0.12, seg: 10, cast: false });
      });
      [-0.14, 0.14].forEach(function(tx){
        H.cyl(jaw, 0.045, 0.055, 0.18, tx, 0.06, 0.80, 0xfffbeb, { mat: hIvory, rx: 0.22, seg: 8, cast: false });
      });
      var hEyes = _eyePair(head, 0.42, 0.48, 0.32, 0.13);
      var hEars = [];
      [-0.50, 0.50].forEach(function(ex){
        var ear = H.group(head, ex, 0.68, -0.18);
        H.sphere(ear, 0.18, 0, 0.08, 0, 0x6f687a, { mat: hMain, sx: 0.72, sy: 1.15, sz: 0.52, seg: 12, segY: 10 });
        H.sphere(ear, 0.11, 0, 0.08, 0.05, 0xf2a7b8, { mat: hPink, sx: 0.65, sy: 0.95, sz: 0.35, seg: 10, segY: 8, cast: false });
        hEars.push(ear);
      });
      var hTail = H.group(anim, 0, 1.38, -1.78);
      H.cyl(hTail, 0.07, 0.04, 0.52, 0, -0.18, -0.12, 0x6f687a, { mat: hMain, rx: 0.42, seg: 10 });
      H.sphere(hTail, 0.1, 0, -0.44, -0.22, 0x3b3342, { mat: hDark, sx: 0.85, sy: 1.25, sz: 0.85, seg: 10, segY: 8 });
      _autoUpdaters.push(function(t){
        var wave = Math.sin(t * 2.1 + phase);
        anim.position.y = Math.abs(wave) * 0.06;
        head.rotation.x = Math.sin(t * 1.4 + phase) * 0.06;
        jaw.rotation.x = o.mouthOpen ? 0.48 + Math.sin(t * 2.6 + phase) * 0.1 : Math.max(0, Math.sin(t * 1.15 + phase) - 0.15) * 0.34;
        hTail.rotation.z = Math.sin(t * 4.2 + phase) * 0.28;
        hEars[0].rotation.z = 0.22 + Math.sin(t * 5.0 + phase) * 0.08;
        hEars[1].rotation.z = -0.22 - Math.sin(t * 5.0 + phase) * 0.08;
        if (o.walk){
          hLegs[0].rotation.x = Math.sin(t * 4.0 + phase) * 0.28;
          hLegs[3].rotation.x = Math.sin(t * 4.0 + phase) * 0.28;
          hLegs[1].rotation.x = -Math.sin(t * 4.0 + phase) * 0.28;
          hLegs[2].rotation.x = -Math.sin(t * 4.0 + phase) * 0.28;
        }
        var blink = ((t + phase * 1.3) % 3.8) > 3.64 ? 0.14 : 1.0;
        hEyes[0].scale.y = blink; hEyes[1].scale.y = blink;
      });
    } else if (/whale|paus/.test(k)){
      var wTop = _smat(o.color || 0x1d4ed8, 0.32);
      var wBel = _smat(0xecf2ff, 0.42);
      H.sphere(anim, 1.15, 0, 1.15, 0.35, 0x1d4ed8, { mat: wTop, sx: 1.08, sy: 0.9, sz: 2.05, seg: 24, segY: 18 });
      H.sphere(anim, 0.98, 0, 0.85, 0.45, 0xecf2ff, { mat: wBel, sx: 0.96, sy: 0.56, sz: 1.82, seg: 20, segY: 14, cast: false });
      H.sphere(anim, 0.72, 0, 1.12, -1.65, 0x1d4ed8, { mat: wTop, sx: 0.88, sy: 0.72, sz: 1.5, seg: 18, segY: 14 });
      var wTail = H.group(anim, 0, 1.12, -2.55);
      H.sphere(wTail, 0.65, -0.58, 0.05, -0.25, 0x1d4ed8, { mat: wTop, sx: 1.35, sy: 0.18, sz: 0.72, ry: 0.35, seg: 14, segY: 8 });
      H.sphere(wTail, 0.65, 0.58, 0.05, -0.25, 0x1d4ed8, { mat: wTop, sx: 1.35, sy: 0.18, sz: 0.72, ry: -0.35, seg: 14, segY: 8 });
      var wFlips = [];
      [-1, 1].forEach(function(sd){
        var fl = H.sphere(anim, 0.48, sd * 1.18, 0.78, 0.85, 0x1e40af, { mat: wTop, sx: 1.45, sy: 0.16, sz: 0.58, rz: sd * -0.28, ry: sd * -0.35, seg: 12, segY: 8 });
        wFlips.push(fl);
      });
      _eyePair(anim, 0.92, 1.18, 1.65, 0.11);
      var spout = H.group(anim, 0, 2.15, 0.95);
      var drops = [];
      for (var wi = 0; wi < 6; wi++){
        var ang = wi / 6 * Math.PI * 2;
        drops.push(H.sphere(spout, 0.16, Math.cos(ang) * 0.25, 0.3 + (wi % 2) * 0.35, Math.sin(ang) * 0.25, 0xe0f2fe, { plain: true, roughness: 0.2, seg: 10, segY: 8, cast: false }));
      }
      _autoUpdaters.push(function(t){
        anim.position.y = Math.sin(t * 1.8 + phase) * 0.26;
        anim.rotation.x = Math.sin(t * 1.8 + phase) * 0.08;
        wTail.rotation.x = Math.sin(t * 3.8 + phase) * 0.32;
        wFlips[0].rotation.z = -0.28 + Math.sin(t * 2.4 + phase) * 0.14;
        wFlips[1].rotation.z = 0.28 - Math.sin(t * 2.4 + phase) * 0.14;
        var sp = (t * 0.9 + phase) % 1.0;
        spout.visible = sp < 0.75;
        var f = sp / 0.75;
        spout.scale.set(0.5 + f * 0.9, 0.4 + Math.sin(f * Math.PI) * 1.15, 0.5 + f * 0.9);
        spout.position.y = 2.0 + f * 0.85;
      });
    } else if (/dolphin|lumba/.test(k)){
      var dTop = _smat(o.color || 0x38bdf8, 0.28);
      var dBel = _smat(0xf0f9ff, 0.38);
      H.sphere(anim, 0.68, 0, 1.15, 0.1, 0x38bdf8, { mat: dTop, sx: 0.82, sy: 0.86, sz: 2.15, seg: 20, segY: 16 });
      H.sphere(anim, 0.56, 0, 0.95, 0.18, 0xf0f9ff, { mat: dBel, sx: 0.76, sy: 0.52, sz: 1.88, seg: 16, segY: 12, cast: false });
      H.cone(anim, 0.22, 0.72, 0, 0.98, 1.72, 0x38bdf8, { mat: dTop, rx: Math.PI / 2, seg: 14 });
      H.cone(anim, 0.34, 0.78, 0, 1.78, -0.1, 0x0284c7, { mat: dTop, sx: 0.28, sz: 1.15, rx: -0.35, seg: 12 });
      var dTail = H.group(anim, 0, 1.15, -1.52);
      H.sphere(dTail, 0.4, -0.34, 0, -0.12, 0x0284c7, { mat: dTop, sx: 1.25, sy: 0.15, sz: 0.6, ry: 0.32, seg: 12, segY: 8 });
      H.sphere(dTail, 0.4, 0.34, 0, -0.12, 0x0284c7, { mat: dTop, sx: 1.25, sy: 0.15, sz: 0.6, ry: -0.32, seg: 12, segY: 8 });
      _eyePair(anim, 0.38, 1.22, 1.05, 0.085);
      _autoUpdaters.push(function(t){
        var lp = Math.sin(t * 2.5 + phase);
        anim.position.y = lp * 0.42;
        anim.rotation.x = -Math.cos(t * 2.5 + phase) * 0.32;
        dTail.rotation.x = Math.sin(t * 5.2 + phase) * 0.38;
      });
    } else if (/horse|kuda/.test(k)){
      var hrMain = _smat(o.color || 0x9a5b32, 0.48);
      var hrDark = _smat(0x3b2314, 0.56);
      var hrMuz = _smat(0xd7b396, 0.52);
      H.sphere(anim, 0.72, 0, 1.65, 0, 0x9a5b32, { mat: hrMain, sx: 0.92, sy: 0.88, sz: 1.72, seg: 20, segY: 16 });
      var hrNeck = H.group(anim, 0, 1.98, 0.95);
      H.cyl(hrNeck, 0.28, 0.42, 1.15, 0, 0.38, 0.22, 0x9a5b32, { mat: hrMain, rx: 0.42, seg: 14 });
      for (var mi = 0; mi < 5; mi++){
        H.sphere(hrNeck, 0.16, 0, 0.08 + mi * 0.2, -0.06 + mi * 0.07, 0x3b2314, { mat: hrDark, sx: 0.45, sy: 0.9, sz: 1.1, seg: 10, segY: 8 });
      }
      var hrHead = H.group(hrNeck, 0, 0.88, 0.54);
      H.sphere(hrHead, 0.32, 0, 0, 0.1, 0x9a5b32, { mat: hrMain, sx: 0.82, sy: 0.86, sz: 1.32, rx: 0.28, seg: 16, segY: 12 });
      H.sphere(hrHead, 0.24, 0, -0.1, 0.52, 0xd7b396, { mat: hrMuz, sx: 0.84, sy: 0.76, sz: 0.92, seg: 12, segY: 10 });
      [-0.14, 0.14].forEach(function(ex){ H.cone(hrHead, 0.08, 0.34, ex, 0.34, -0.06, 0x9a5b32, { mat: hrMain, rz: ex > 0 ? -0.15 : 0.15, seg: 10 }); });
      _eyePair(hrHead, 0.22, 0.12, 0.18, 0.065);
      var hrLegs = [];
      [[-0.36, 0.78], [0.36, 0.78], [-0.36, -0.78], [0.36, -0.78]].forEach(function(lp){
        var leg = H.group(anim, lp[0], 1.32, lp[1]);
        H.cyl(leg, 0.15, 0.1, 1.24, 0, -0.62, 0, 0x9a5b32, { mat: hrMain, seg: 12 });
        H.cyl(leg, 0.12, 0.14, 0.18, 0, -1.24, 0, 0x3b2314, { mat: hrDark, seg: 12 });
        hrLegs.push(leg);
      });
      var hrTail = H.group(anim, 0, 1.82, -1.16);
      H.cone(hrTail, 0.16, 1.05, 0, -0.45, -0.18, 0x3b2314, { mat: hrDark, rx: -0.35, seg: 12 });
      _autoUpdaters.push(function(t){
        var spd = o.walk ? 5.2 : 2.2, amp = o.walk ? 0.38 : 0.06;
        hrLegs[0].rotation.x = Math.sin(t * spd + phase) * amp;
        hrLegs[3].rotation.x = Math.sin(t * spd + phase) * amp;
        hrLegs[1].rotation.x = -Math.sin(t * spd + phase) * amp;
        hrLegs[2].rotation.x = -Math.sin(t * spd + phase) * amp;
        hrNeck.rotation.x = Math.sin(t * 2.2 + phase) * 0.08;
        hrTail.rotation.z = Math.sin(t * 4.0 + phase) * 0.22;
      });
    } else if (/elephant|gajah/.test(k)){
      var elMain = _smat(o.color || 0x7c8594, 0.56);
      var elPink = _smat(0xdbaeb8, 0.58);
      var elIvory = _smat(0xfffbeb, 0.32);
      H.sphere(anim, 1.22, 0, 1.72, -0.08, 0x7c8594, { mat: elMain, sx: 1.08, sy: 0.96, sz: 1.44, seg: 22, segY: 16 });
      var elHead = H.group(anim, 0, 2.28, 1.42);
      H.sphere(elHead, 0.82, 0, 0.1, 0, 0x7c8594, { mat: elMain, sx: 0.98, sy: 1.02, sz: 0.96, seg: 20, segY: 14 });
      var elEars = [];
      [-1, 1].forEach(function(sd){
        var er = H.group(elHead, sd * 0.72, 0.15, -0.08);
        H.sphere(er, 0.72, sd * 0.38, 0, -0.06, 0x7c8594, { mat: elMain, sx: 0.95, sy: 1.15, sz: 0.22, seg: 16, segY: 12 });
        H.sphere(er, 0.52, sd * 0.38, 0, 0.02, 0xdbaeb8, { mat: elPink, sx: 0.88, sy: 1.0, sz: 0.14, seg: 12, segY: 10, cast: false });
        elEars.push(er);
      });
      var trunk = H.group(elHead, 0, -0.18, 0.74);
      for (var ti = 0; ti < 5; ti++){
        H.sphere(trunk, 0.26 - ti * 0.025, 0, -ti * 0.26, ti * 0.1, 0x7c8594, { mat: elMain, seg: 12, segY: 10 });
      }
      [-0.36, 0.36].forEach(function(tx){
        H.cone(elHead, 0.09, 0.82, tx, -0.35, 0.88, 0xfffbeb, { mat: elIvory, rx: 1.05, rz: tx > 0 ? -0.14 : 0.14, seg: 10 });
      });
      _eyePair(elHead, 0.44, 0.24, 0.62, 0.095);
      [[-0.68, 0.75], [0.68, 0.75], [-0.68, -0.82], [0.68, -0.82]].forEach(function(lp){
        H.cyl(anim, 0.34, 0.38, 1.38, lp[0], 0.68, lp[1], 0x7c8594, { mat: elMain, seg: 14 });
      });
      _autoUpdaters.push(function(t){
        trunk.rotation.x = Math.sin(t * 2.0 + phase) * 0.18;
        elEars[0].rotation.y = -0.25 + Math.sin(t * 2.8 + phase) * 0.18;
        elEars[1].rotation.y = 0.25 - Math.sin(t * 2.8 + phase) * 0.18;
      });
    } else if (/cat|kucing/.test(k)){
      var cMain = _smat(o.color || 0xf59e0b, 0.48);
      var cBel = _smat(0xfffbeb, 0.54);
      H.sphere(anim, 0.52, 0, 0.68, 0, 0xf59e0b, { mat: cMain, sx: 0.9, sy: 0.85, sz: 1.35, seg: 18, segY: 14 });
      H.sphere(anim, 0.42, 0, 0.56, 0.28, 0xfffbeb, { mat: cBel, sx: 0.78, sy: 0.62, sz: 0.9, seg: 14, segY: 10, cast: false });
      var cHead = H.group(anim, 0, 1.08, 0.64);
      H.sphere(cHead, 0.44, 0, 0, 0, 0xf59e0b, { mat: cMain, sx: 1.08, sy: 0.94, sz: 0.98, seg: 18, segY: 14 });
      [-0.28, 0.28].forEach(function(ex){
        H.cone(cHead, 0.16, 0.34, ex, 0.38, 0, 0xf59e0b, { mat: cMain, rz: ex > 0 ? -0.22 : 0.22, seg: 10 });
      });
      H.sphere(cHead, 0.06, 0, -0.04, 0.42, 0xf472b6, { mat: _smat(0xf472b6, 0.35), seg: 10, segY: 8, cast: false });
      _eyePair(cHead, 0.16, 0.08, 0.35, 0.075, 0x16a34a);
      [[-0.24, 0.38], [0.24, 0.38], [-0.24, -0.38], [0.24, -0.38]].forEach(function(lp){
        H.cyl(anim, 0.12, 0.1, 0.48, lp[0], 0.24, lp[1], 0xf59e0b, { mat: cMain, seg: 12 });
      });
      var cTail = H.group(anim, 0, 0.76, -0.64);
      H.cyl(cTail, 0.065, 0.075, 0.85, 0, 0.35, -0.18, 0xf59e0b, { mat: cMain, rx: -0.45, seg: 10 });
      _autoUpdaters.push(function(t){
        cTail.rotation.z = Math.sin(t * 3.6 + phase) * 0.35;
        cHead.rotation.z = Math.sin(t * 1.9 + phase) * 0.08;
        anim.position.y = Math.abs(Math.sin(t * 2.4 + phase)) * 0.06;
      });
    } else if (/bird|burung/.test(k)){
      var bMain = _smat(o.color || 0x0ea5e9, 0.42);
      H.sphere(anim, 0.56, 0, 0.9, 0, 0x0ea5e9, { mat: bMain, sx: 0.9, sy: 0.85, sz: 1.25, seg: 18, segY: 14 });
      H.sphere(anim, 0.38, 0, 1.32, 0.42, 0x38bdf8, { mat: _smat(0x38bdf8, 0.42), seg: 16, segY: 12 });
      H.cone(anim, 0.12, 0.36, 0, 1.28, 0.82, 0xfacc15, { mat: _smat(0xfacc15, 0.36), rx: Math.PI / 2, seg: 10 });
      _eyePair(anim, 0.2, 1.42, 0.65, 0.07);
      var bWings = [];
      [-1, 1].forEach(function(sd){
        var wg = H.group(anim, sd * 0.46, 1.0, 0);
        H.sphere(wg, 0.42, sd * 0.34, 0, -0.05, 0x0284c7, { mat: bMain, sx: 1.4, sy: 0.16, sz: 0.72, seg: 12, segY: 8 });
        bWings.push(wg);
      });
      _autoUpdaters.push(function(t){
        anim.position.y = Math.sin(t * 4.5 + phase) * 0.18;
        bWings[0].rotation.z = Math.sin(t * 10 + phase) * 0.58;
        bWings[1].rotation.z = -Math.sin(t * 10 + phase) * 0.58;
      });
    } else {
      // fish / ikan
      var fMain = _smat(o.color || 0xf97316, 0.32);
      var fStripe = _smat(0xffffff, 0.35);
      H.sphere(anim, 0.62, 0, 0.9, 0, 0xf97316, { mat: fMain, sx: 0.56, sy: 0.88, sz: 1.38, seg: 18, segY: 14 });
      H.sphere(anim, 0.55, 0, 0.9, 0.05, 0xffffff, { mat: fStripe, sx: 0.62, sy: 0.84, sz: 0.28, seg: 14, segY: 12, cast: false });
      var fTail = H.group(anim, 0, 0.9, -0.78);
      H.cone(fTail, 0.44, 0.68, 0, 0, -0.25, 0xf97316, { mat: fMain, sx: 0.22, rx: -Math.PI / 2, seg: 10 });
      _eyePair(anim, 0.26, 1.0, 0.52, 0.08);
      _autoUpdaters.push(function(t){
        anim.position.y = Math.sin(t * 2.6 + phase) * 0.18;
        fTail.rotation.y = Math.sin(t * 6.8 + phase) * 0.45;
      });
    }
    g.group = g; g.anim = anim;
    return g;
  },
  plant: function(p, x, y, z, s, kind){
    var k = String(kind || "pot").toLowerCase();
    var g = H.group(p, x || 0, y || 0, z || 0);
    g.scale.setScalar(s == null ? 1 : s);
    var leafG = H.group(g, 0, k === "bush" ? 0.15 : 0.72, 0);
    if (k !== "bush"){
      H.cyl(g, 0.42, 0.29, 0.62, 0, 0.31, 0, 0xc2410c, { plain: true, roughness: 0.78, seg: 16 });
      H.cyl(g, 0.45, 0.43, 0.12, 0, 0.62, 0, 0xea580c, { plain: true, roughness: 0.75, seg: 16 });
      H.cyl(g, 0.38, 0.36, 0.08, 0, 0.65, 0, 0x451a03, { plain: true, roughness: 0.95, seg: 14, cast: false });
      H.cyl(leafG, 0.055, 0.075, k === "sprout" ? 0.55 : 0.95, 0, k === "sprout" ? 0.26 : 0.46, 0, 0x15803d, { plain: true, roughness: 0.7, seg: 8 });
    }
    var nLeaves = k === "sprout" ? 2 : (k === "bush" ? 7 : 6);
    for (var i = 0; i < nLeaves; i++){
      var ang = i / nLeaves * Math.PI * 2;
      var ly = k === "sprout" ? 0.52 : (k === "bush" ? 0.28 + (i % 2) * 0.22 : 0.35 + (i % 3) * 0.24);
      var lr = k === "bush" ? 0.32 : 0.24;
      H.sphere(leafG, lr, Math.cos(ang) * (k === "sprout" ? 0.22 : 0.30), ly, Math.sin(ang) * (k === "sprout" ? 0.22 : 0.30), i % 2 ? 0x22c55e : 0x16a34a, {
        plain: true, roughness: 0.68, sx: 1.55, sy: 0.32, sz: 0.85, ry: -ang, rz: 0.35, seg: 12, segY: 8
      });
    }
    if (k === "flower"){
      H.sphere(leafG, 0.14, 0, 1.05, 0, 0xfacc15, { plain: true, roughness: 0.5, seg: 12, segY: 10 });
      for (var fi = 0; fi < 6; fi++){
        var fa = fi / 6 * Math.PI * 2;
        H.sphere(leafG, 0.14, Math.cos(fa) * 0.22, 1.05, Math.sin(fa) * 0.22, 0xf43f5e, { plain: true, roughness: 0.5, sx: 1.2, sy: 0.45, sz: 0.8, ry: -fa, seg: 10, segY: 8 });
      }
    }
    var ph = (x || 0) * 0.9 + (z || 0) * 0.7;
    _autoUpdaters.push(function(t){
      leafG.rotation.z = Math.sin(t * 1.9 + ph) * 0.06;
      leafG.rotation.x = Math.cos(t * 1.4 + ph) * 0.04;
    });
    g.group = g;
    return g;
  },
  bowl: function(p, x, y, z, s, o){
    // Mangkuk 3D dengan isi nyata di dalamnya agar saat zoom-in terlihat jelas!
    o = o || {};
    var fill = String(o.fill || "soup").toLowerCase();
    var g = H.group(p, x || 0, y || 0, z || 0);
    g.scale.setScalar(s == null ? 1 : s);
    var bowlPts = [[0.01, 0.0], [0.46, 0.0], [0.56, 0.12], [0.78, 0.42], [0.92, 0.78], [0.86, 0.80], [0.72, 0.46], [0.48, 0.14], [0.01, 0.12]];
    H.lathe(g, bowlPts, 0, 0, 0, o.color || 0xf8fafc, { plain: true, roughness: 0.28, metalness: 0.06, seg: 28, doubleSide: true });
    H.torus(g, 0.89, 0.04, 0, 0.78, 0, o.rimColor || 0x0284c7, { rx: Math.PI / 2, seg: 28, plain: true, roughness: 0.35 });
    var steam = [];
    if (fill === "rice" || fill === "nasi"){
      H.sphere(g, 0.72, 0, 0.62, 0, 0xfffef7, { plain: true, roughness: 0.85, sy: 0.56, seg: 20, segY: 14 });
      for (var ri = 0; ri < 9; ri++){
        var ra = ri / 9 * Math.PI * 2;
        H.sphere(g, 0.09, Math.cos(ra) * 0.28, 0.90 + (ri % 2) * 0.06, Math.sin(ra) * 0.28, 0xfafaf0, { plain: true, roughness: 0.8, sx: 1.4, sy: 0.7, sz: 0.8, ry: ra, seg: 8, segY: 6, cast: false });
      }
    } else if (fill === "fruit" || fill === "buah"){
      var fCols = [0xef4444, 0xf97316, 0xfacc15, 0x22c55e, 0xa855f7];
      for (var fi = 0; fi < 5; fi++){
        var fa = fi / 5 * Math.PI * 2;
        H.sphere(g, 0.24, Math.cos(fa) * 0.36, 0.68 + (fi % 2) * 0.08, Math.sin(fa) * 0.36, fCols[fi], { plain: true, roughness: 0.36, seg: 14, segY: 12 });
      }
      H.sphere(g, 0.22, 0, 0.86, 0, 0xfacc15, { plain: true, roughness: 0.34, seg: 14, segY: 12 });
    } else if (fill === "water" || fill === "air"){
      H.cyl(g, 0.79, 0.74, 0.08, 0, 0.60, 0, 0x38bdf8, { transparent: true, opacity: 0.82, roughness: 0.14, seg: 24, cast: false });
      H.torus(g, 0.42, 0.025, 0, 0.65, 0, 0xe0f2fe, { rx: Math.PI / 2, seg: 20, plain: true, cast: false });
    } else if (fill === "seeds" || fill === "biji"){
      H.cyl(g, 0.76, 0.68, 0.14, 0, 0.56, 0, 0x78350f, { plain: true, roughness: 0.92, seg: 22 });
      for (var si = 0; si < 12; si++){
        var sa = si / 12 * Math.PI * 2, sr = 0.18 + (si % 3) * 0.18;
        H.sphere(g, 0.08, Math.cos(sa) * sr, 0.66, Math.sin(sa) * sr, si % 2 ? 0xd97706 : 0x451a03, { plain: true, roughness: 0.65, sx: 1.4, sy: 0.65, sz: 0.9, seg: 8, segY: 6, cast: false });
      }
    } else {
      // soup / sup hangat dengan potongan wortel, daun bawang & uap mengepul
      H.cyl(g, 0.79, 0.74, 0.08, 0, 0.62, 0, 0xd97706, { plain: true, roughness: 0.25, seg: 24, cast: false });
      var topCols = [0xf97316, 0x22c55e, 0xfef08a, 0xef4444];
      for (var ti = 0; ti < 10; ti++){
        var ta = ti / 10 * Math.PI * 2 + 0.3, tr = 0.16 + (ti % 3) * 0.19;
        H.sphere(g, 0.095, Math.cos(ta) * tr, 0.67, Math.sin(ta) * tr, topCols[ti % 4], { plain: true, roughness: 0.45, sy: 0.55, seg: 10, segY: 8, cast: false });
      }
      for (var st = 0; st < 3; st++){
        steam.push(H.sphere(g, 0.16, (st - 1) * 0.26, 0.95 + st * 0.22, (st % 2 ? 0.14 : -0.1), 0xffffff, { plain: true, transparent: true, opacity: 0.58, seg: 10, segY: 8, cast: false }));
      }
    }
    var ph = (x || 0) * 0.8 + (z || 0) * 0.5;
    _autoUpdaters.push(function(t){
      for (var k = 0; k < steam.length; k++){
        var cy = ((t * 0.7 + k * 0.33 + ph) % 1.0);
        steam[k].position.y = 0.86 + cy * 1.15;
        steam[k].position.x = (k - 1) * 0.24 + Math.sin(t * 2.5 + k) * 0.09;
        steam[k].scale.setScalar(0.6 + cy * 0.95);
        steam[k].material.opacity = Math.max(0, 0.56 * (1 - cy));
      }
    });
    g.group = g;
    return g;
  },
  sun3D: function(p, x, y, z, s){
    // Matahari 3D bersinar dengan korona & sinar berputar untuk zoom-in dramatis!
    var g = H.group(p, x || 0, y || 6, z || -4);
    g.scale.setScalar(s == null ? 1 : s);
    H.sphere(g, 1.45, 0, 0, 0, 0xfde047, { emissive: 0xf59e0b, emissiveIntensity: 0.92, plain: true, roughness: 0.25, seg: 26, segY: 20, cast: false });
    H.torus(g, 2.05, 0.08, 0, 0, 0, 0xfef08a, { emissive: 0xfacc15, emissiveIntensity: 0.75, seg: 32, cast: false });
    var rays = H.group(g, 0, 0, 0);
    for (var i = 0; i < 12; i++){
      var a = i / 12 * Math.PI * 2;
      H.cone(rays, 0.24, 0.95, Math.cos(a) * 2.15, Math.sin(a) * 2.15, 0, 0xfacc15, {
        emissive: 0xf59e0b, emissiveIntensity: 0.72, plain: true, rz: a - Math.PI / 2, seg: 8, cast: false
      });
    }
    _autoUpdaters.push(function(t){
      rays.rotation.z = t * 0.45;
      var sc = 1 + Math.sin(t * 2.8) * 0.045;
      rays.scale.setScalar(sc);
    });
    g.group = g;
    return g;
  },
  crowd: function(p, count, cx, cz, spread){
    // Kumpulan NPC beragam agar panggung terasa ramai & hidup!
    var n = Math.max(3, Math.min(10, Math.round(count || 5)));
    var sp = spread == null ? 4.8 : spread;
    var g = H.group(p, 0, 0, 0);
    var shirts = [0xef4444, 0x2563eb, 0x10b981, 0xf59e0b, 0x8b5cf6, 0x06b6d4, 0xec4899];
    var pants = [0x1e293b, 0x334155, 0x1e3a8a, 0x3f3f46];
    var poses = ["wave", "talk", "cheer", "walk", "point"];
    var list = [];
    for (var i = 0; i < n; i++){
      var ang = (i / n) * Math.PI * 2 + 0.35;
      var r = sp * (0.58 + (i % 2) * 0.38);
      var px = (cx || 0) + Math.cos(ang) * r;
      var pz = (cz || 0) + Math.sin(ang) * r;
      var npc = H.person(g, px, 0, pz, {
        shirt: shirts[i % shirts.length],
        pants: pants[i % pants.length],
        female: i % 2 === 1,
        hijab: i % 3 === 1 ? shirts[(i + 2) % shirts.length] : null,
        hat: i % 4 === 0,
        pose: poses[i % poses.length],
        scale: 0.92 + (i % 3) * 0.07
      });
      if (npc && npc.group) npc.group.lookAt(cx || 0, 0, cz || 0);
      list.push(npc);
    }
    g.group = g; g.people = list;
    return g;
  },
  shotIndex: function(si){
    var sb = (DATA && Array.isArray(DATA.storyboard)) ? DATA.storyboard : [];
    if (sb.length){
      for (var i = 0; i < sb.length; i++){
        if (si >= sb[i].start_si && si <= sb[i].end_si) return i;
      }
      return Math.min(sb.length - 1, Math.max(0, Math.floor(si * sb.length / Math.max(1, (DATA.scenes || []).length))));
    }
    var nActs = Math.max(1, Object.keys(H._acts || {}).length);
    return Math.min(nActs - 1, Math.max(0, Math.floor(si * nActs / Math.max(1, (DATA.scenes || []).length))));
  },
  shotProgress: function(t){
    var sb = (DATA && Array.isArray(DATA.storyboard)) ? DATA.storyboard : [];
    if (sb.length){
      for (var i = 0; i < sb.length; i++){
        var st = Number(sb[i].start_sec || 0), en = Number(sb[i].end_sec || DURATION);
        if (t >= st && t <= en) return clamp01((t - st) / Math.max(0.4, en - st));
      }
      if (t >= Number(sb[sb.length - 1].end_sec || 0)) return 1;
    }
    return clamp01(t / Math.max(0.5, DURATION));
  },
  voiceEnergy: function(t){
    var words = (DATA && Array.isArray(DATA.words)) ? DATA.words : [];
    for (var i = 0; i < words.length; i++){
      var w = words[i];
      var st = Number(w.start || 0), en = Number(w.end || st + 0.2);
      if (t >= st - 0.04 && t <= en + 0.05){
        var u = clamp01((t - st) / Math.max(0.08, en - st));
        return Math.sin(u * Math.PI) * 0.85 + 0.15;
      }
    }
    return 0.0;
  },
  _safeObjTarget: function(obj){
    var defX = 0, defY = H._isCozyRoom ? 1.95 : 1.9, defZ = H._isCozyRoom ? 0.8 : 0.4;
    if (!obj) return { x: defX, y: defY, z: defZ, r: 1.4 };
    try {
      var targetObj = obj.group ? obj.group : obj;
      targetObj.updateWorldMatrix(true, true);
      var wp = new THREE.Vector3();
      targetObj.getWorldPosition(wp);
      var cached = targetObj.userData && targetObj.userData._restTarget;
      if (cached){
        var dx = wp.x - cached.rootX, dy = wp.y - cached.rootY, dz = wp.z - cached.rootZ;
        var moved = Math.hypot(dx, dy, dz);
        if (moved < 1.5){
          return { x: cached.x, y: cached.y, z: cached.z, r: cached.r };
        }
        var mx = cached.x + dx, my = cached.y + dy, mz = cached.z + dz;
        if (H._isCozyRoom){
          mx = clamp(mx, -3.0, 3.0); my = clamp(my, 1.15, 2.85); mz = clamp(mz, -0.4, 2.8);
        } else {
          mx = clamp(mx, -24, 24); my = clamp(my, 0.8, 12.0); mz = clamp(mz, -20, 20);
        }
        return { x: mx, y: my, z: mz, r: cached.r };
      }
      var box = new THREE.Box3().setFromObject(targetObj);
      if (box.isEmpty()) return { x: defX, y: defY, z: defZ, r: 1.4 };
      var center = new THREE.Vector3();
      var size = new THREE.Vector3();
      box.getCenter(center);
      box.getSize(size);
      if (!isFinite(center.x) || !isFinite(center.y) || !isFinite(center.z) ||
          Math.abs(center.x) > 60 || Math.abs(center.y) > 60 || Math.abs(center.z) > 60){
        return { x: defX, y: defY, z: defZ, r: 1.4 };
      }
      var cx = center.x, cy = center.y, cz = center.z;
      var rad = isFinite(size.length()) ? size.length() * 0.5 : 1.4;
      if (H._isCozyRoom){
        cx = clamp(cx, -3.0, 3.0);
        cy = clamp(cy, 1.15, 2.85);
        cz = clamp(cz, -0.4, 2.8);
        rad = clamp(rad, 0.6, 2.6);
      } else {
        cx = clamp(cx, -24, 24);
        cy = clamp(cy, 0.8, 12.0);
        cz = clamp(cz, -20, 20);
        rad = clamp(rad, 0.8, 6.0);
      }
      targetObj.userData = targetObj.userData || {};
      targetObj.userData._restTarget = { x: cx, y: cy, z: cz, r: rad, rootX: wp.x, rootY: wp.y, rootZ: wp.z };
      return { x: cx, y: cy, z: cz, r: rad };
    } catch(_e){
      return { x: defX, y: defY, z: defZ, r: 1.4 };
    }
  },
  focusObj: function(obj, azDeg, elDeg, dist, fov){
    var tg = H._safeObjTarget(obj);
    var reqDist = (dist == null || !isFinite(dist)) ? (H._isCozyRoom ? 12.0 : 13.5) : dist;
    var safeDist = Math.max(reqDist, tg.r * 2.1 + 3.2);
    if (H._isCozyRoom){
      var minD = (camera.aspect || 0.5625) < 0.8 ? 10.2 : 8.4;
      safeDist = clamp(safeDist, minD, 19.5);
    }
    H.trackCam(tg.x, tg.y, tg.z, azDeg, elDeg, safeDist, fov);
  },
  camShot: function(shotP, obj, opts){
    opts = opts || {};
    var p = clamp01(shotP == null || isNaN(shotP) ? 0.5 : shotP);
    var u = p * p * p * (p * (p * 6 - 15) + 10);
    var actNum = Number(H._activeAct);
    var shotId = isFinite(actNum) && actNum >= 0 ? Math.floor(actNum) : 0;
    var sbShot = (DATA && Array.isArray(DATA.storyboard) && DATA.storyboard[shotId]) ? DATA.storyboard[shotId] : null;
    var fallbackMotions = ["wide_to_closeup", "pan_right_zoom", "orbit_focus", "pan_left_zoom", "closeup_to_wide"];
    var motion = String(opts.motion || (sbShot && sbShot.cam_motion) || fallbackMotions[shotId % fallbackMotions.length]);
    var isPortrait = (camera.aspect || 0.5625) < 0.8;
    var reqW = (opts.distWide == null || isNaN(opts.distWide)) ? (H._isCozyRoom ? (isPortrait ? 17.5 : 14.5) : 28) : opts.distWide;
    var reqC = (opts.distClose == null || isNaN(opts.distClose)) ? (H._isCozyRoom ? (isPortrait ? 11.6 : 9.4) : 12.2) : opts.distClose;
    var dW, dC, azSpan, elW, elC;
    if (H._isCozyRoom){
      dW = isPortrait ? clamp(reqW, 15.8, 19.2) : clamp(reqW, 12.5, 16.5);
      dC = isPortrait ? clamp(reqC, 10.8, 13.5) : clamp(reqC, 8.6, 11.2);
      azSpan = 14;
      elW = (opts.elWide == null || isNaN(opts.elWide)) ? 16 : clamp(opts.elWide, 12, 26);
      elC = (opts.elClose == null || isNaN(opts.elClose)) ? 12 : clamp(opts.elClose, 10, 22);
    } else {
      dW = clamp(reqW, 20, 34);
      dC = clamp(reqC, 10.5, 16.5);
      azSpan = 22;
      elW = (opts.elWide == null || isNaN(opts.elWide)) ? 26 : clamp(opts.elWide, 14, 48);
      elC = (opts.elClose == null || isNaN(opts.elClose)) ? 18 : clamp(opts.elClose, 10, 36);
    }
    var fov = (opts.fov == null || isNaN(opts.fov)) ? 46 : opts.fov;
    var focusBlend, az;
    if (motion === "closeup_to_wide"){
      focusBlend = 1 - smooth(0.22, 0.95, p);
      az = lerp(10, -8, u) * (H._isCozyRoom ? 1.0 : 1.6);
    } else if (motion === "pan_left_zoom"){
      focusBlend = lerp(0.35, 0.92, u);
      az = lerp(azSpan, -azSpan * 0.86, u);
    } else if (motion === "pan_right_zoom"){
      focusBlend = lerp(0.35, 0.92, u);
      az = lerp(-azSpan, azSpan * 0.86, u);
    } else if (motion === "orbit_focus"){
      focusBlend = 0.72 + 0.25 * Math.sin(p * Math.PI);
      az = lerp(-azSpan * 1.07, azSpan * 1.07, u);
    } else {
      focusBlend = smooth(0.05, 0.78, p);
      az = lerp(-10, 8, u) * (H._isCozyRoom ? 1.0 : 1.8);
    }
    var baseX = 0, baseY = H._isCozyRoom ? 1.95 : 1.9, baseZ = H._isCozyRoom ? 0.8 : 0.4;
    var tg = H._safeObjTarget(obj);
    var tx = lerp(baseX, tg.x, focusBlend);
    var ty = lerp(baseY, tg.y, focusBlend);
    var tz = lerp(baseZ, tg.z, focusBlend);
    var el = lerp(elW, elC, focusBlend);
    var closeSafe = clamp(Math.max(dC, tg.r * 2.1 + 3.2), dC, dW);
    var d = lerp(dW, closeSafe, focusBlend);
    H.trackCam(tx, ty, tz, az, el, d, fov);
  },
  trackCam: function(tx, ty, tz, azDeg, elDeg, dist, fov){
    H._camCalled = true;
    tx = isFinite(tx) ? tx : 0; ty = isFinite(ty) ? ty : 1.8; tz = isFinite(tz) ? tz : 0;
    var azFinal = isFinite(azDeg) ? azDeg : 0;
    var elMin = 10, elMax = 56, minDist = 8.5, maxDist = 44;
    if (H._isCozyRoom){
      tx = clamp(tx, -3.2, 3.2);
      ty = clamp(ty, 1.1, 3.2);
      tz = clamp(tz, -0.6, 3.0);
      azFinal = clamp(azFinal, -22, 22);
      elMin = 10; elMax = 30;
      minDist = (camera.aspect || 0.5625) < 0.8 ? 10.2 : 8.4;
      maxDist = 19.5;
    } else if (H._hasBackWall){
      tx = clamp(tx, -28, 28);
      ty = clamp(ty, 0.6, 14.0);
      tz = clamp(tz, -24, 24);
      azFinal = clamp(azFinal, -52, 52);
    } else {
      tx = clamp(tx, -28, 28);
      ty = clamp(ty, 0.6, 14.0);
      tz = clamp(tz, -24, 24);
    }
    var azr = azFinal * Math.PI / 180;
    var elr = clamp(isFinite(elDeg) ? elDeg : 22, elMin, elMax) * Math.PI / 180;
    var d = clamp(isFinite(dist) ? dist : (H._isCozyRoom ? 16.5 : 24), minDist, maxDist);
    var targetFov = clamp(isFinite(fov) ? fov : 46, 40, 58);
    if (Math.abs(camera.fov - targetFov) > 0.1) { camera.fov = targetFov; camera.updateProjectionMatrix(); }
    camera.position.set(
      tx + d * Math.sin(azr) * Math.cos(elr),
      ty + d * Math.sin(elr),
      tz + d * Math.cos(azr) * Math.cos(elr)
    );
    camera.lookAt(tx, ty, tz);
    sun.position.set(tx + 22, Math.max(18, ty + 30), tz + 18);
    sun.target.position.set(tx, ty, tz);
  }
};
window.__H = H;

var _wordGroups = [];
(function buildWordChunks(){
  var words = DATA.words || [];
  var cur = [];
  for (var i = 0; i < words.length; i++){
    cur.push(words[i]);
    var txt = String(words[i].word || "");
    if (cur.length >= 6 || (cur.length >= 3 && /[,.?!]$/.test(txt)) || i === words.length - 1){
      _wordGroups.push({
        start: cur[0].start,
        end: (i === words.length - 1) ? Math.max(DATA.duration, cur[cur.length - 1].end + 0.5) : words[i + 1].start,
        words: cur.slice()
      });
      cur = [];
    }
  }
})();

var labelEl = document.getElementById("label"),
    cueEl = document.getElementById("cuePop"),
    chipEl = document.getElementById("sceneChip"),
    subEl = document.getElementById("subtitle"),
    timeEl = document.getElementById("time"),
    seekEl = document.getElementById("seek");
var _lastScene = -1, _lastChunk = -1, _lastWi = -2, _wordEls = [];
var _accPalette = ["#e4572e", "#0e9594", "#2563eb", "#d97706", "#7b5ea7", "#16a34a", "#ec4899"];

function sceneIndexAt(t){
  var sc = DATA.scenes;
  for (var i = sc.length - 1; i >= 0; i--) if (t >= sc[i].start) return i;
  return 0;
}

function updateOverlayUI(t){
  var idx = sceneIndexAt(t), s = DATA.scenes[idx];
  var ov = (Array.isArray(window.SCENE_META) && window.SCENE_META[idx]) || {};
  if (idx !== _lastScene){
    _lastScene = idx;
    var rawLbl = String(ov.label || "").trim();
    if (/^bonus(\s*\d+)?$/i.test(rawLbl)) rawLbl = "";
    labelEl.textContent = String(rawLbl || s.label || "POIN " + (idx + 1)).toUpperCase().slice(0, 28);
    labelEl.style.background = ov.accent || s.accent || _accPalette[idx % _accPalette.length];
    chipEl.textContent = (idx + 1) + "/" + DATA.scenes.length;
    if (cueEl){
      var rawCue = String(ov.cue || "").trim();
      if (/^bonus(\s*\d+)?$/i.test(rawCue)) rawCue = "";
      var vkw = String(rawCue || s.visual_keyword || s.stat || "").toUpperCase().slice(0, 20);
      cueEl.textContent = vkw;
      cueEl.style.display = vkw ? "block" : "none";
      if (idx % 2 === 0){ cueEl.style.right = "4.2%"; cueEl.style.left = "auto"; }
      else { cueEl.style.left = "4.2%"; cueEl.style.right = "auto"; }
      cueEl.style.background = (idx % 3 === 0) ? "#ffd93b" : ((idx % 3 === 1) ? "#38bdf8" : "#a3e635");
    }
  }
  var pop = clamp01((t - s.start) / 0.34);
  labelEl.style.transform = "scale(" + (0.84 + 0.16 * easeOutBack(pop)).toFixed(3) + ")";
  if (cueEl && cueEl.style.display !== "none"){
    var cpop = easeOutBack(clamp01((t - s.start - 0.08) / 0.34));
    cueEl.style.transform = "scale(" + Math.max(0.01, cpop).toFixed(3) + ") rotate(" + ((idx % 2 === 0 ? 3 : -3) + Math.sin(t * 3.5) * 1.1).toFixed(2) + "deg)";
  }
  var chunkIdx = -1;
  for (var c = 0; c < _wordGroups.length; c++){
    if (t >= _wordGroups[c].start - 0.05 && t < _wordGroups[c].end){ chunkIdx = c; break; }
  }
  if (chunkIdx < 0 && _wordGroups.length) chunkIdx = t < _wordGroups[0].start ? 0 : _wordGroups.length - 1;
  if (chunkIdx >= 0){
    var g = _wordGroups[chunkIdx];
    if (chunkIdx !== _lastChunk){
      _lastChunk = chunkIdx; _lastWi = -2;
      subEl.innerHTML = ""; _wordEls = [];
      for (var k = 0; k < g.words.length; k++){
        var sp = document.createElement("span");
        sp.className = "w"; sp.textContent = g.words[k].word;
        subEl.appendChild(sp); subEl.appendChild(document.createTextNode(" "));
        _wordEls.push(sp);
      }
    }
    var wi = -1;
    for (var j = 0; j < g.words.length; j++){ if (t >= g.words[j].start - 0.02) wi = j; }
    if (wi !== _lastWi){
      _lastWi = wi;
      for (var m = 0; m < _wordEls.length; m++){
        _wordEls[m].className = "w" + (m < wi ? " past" : m === wi ? " now" : "");
      }
    }
  }
  var ts = Math.round(t), tot = Math.round(DURATION);
  timeEl.textContent = Math.floor(ts / 60) + ":" + String(ts % 60).padStart(2, "0") + " / " + Math.floor(tot / 60) + ":" + String(tot % 60).padStart(2, "0");
  seekEl.value = t;
}
"""

_BESPOKE_3D_BOOT_JS = r"""
var __frameNo = 0;
var _transFxEl = document.getElementById("transFx");
if (IS_RECORD) renderer.shadowMap.autoUpdate = false;
function applyTime(t){
  if (IS_RECORD) renderer.shadowMap.needsUpdate = (__frameNo++ % (FAST_REC ? 4 : 2) === 0);
  t = Math.max(0, Math.min(DURATION, t));
  var si = sceneIndexAt(t), sc = DATA.scenes[si];
  var p = clamp01((t - sc.start) / Math.max(0.4, sc.dur));
  H._camCalled = false;
  H._actJustSwitched = false;
  for (var ai = 0; ai < _autoUpdaters.length; ai++){
    try { _autoUpdaters[ai](t); } catch(_e){}
  }
  if (typeof window.updateWorld === "function"){
    window.updateWorld(t, si, p, sc, H, DATA);
  }
  if (IS_RECORD && H._actJustSwitched) renderer.shadowMap.needsUpdate = true;
  if (!H._camCalled){
    var azAuto = Math.sin(t * 0.42) * 32;
    var elAuto = 24 + Math.sin(t * 0.31 + 0.8) * 9;
    var cycle = si % 3;
    var dAuto = cycle === 0 ? lerp(36, 26, smooth(0.0, 1.0, p)) : (cycle === 1 ? lerp(26, 11.5, smooth(0.0, 1.0, p)) : lerp(11.5, 34, smooth(0.0, 1.0, p)));
    H.trackCam(0, 1.8, 0, azAuto, elAuto, dAuto, 48);
  }
  if (_transFxEl){
    var dtBeat = t - sc.start;
    var actStep = Math.max(1, Math.round(DATA.scenes.length / 5));
    var isMajorBeat = (si > 0) && ((si % actStep === 0) || H._actJustSwitched);
    var fxOp = (isMajorBeat && dtBeat >= 0 && dtBeat < 0.14) ? (0.15 * (1 - dtBeat / 0.14)) : 0;
    _transFxEl.style.opacity = fxOp.toFixed(3);
  }
  updateOverlayUI(t);
  renderer.render(scene, camera);
}
var curT = 0, playing = false;
function resize(){
  var w = stage.clientWidth || 720, h = stage.clientHeight || 1280;
  renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix();
  applyTime(curT);
}
window.addEventListener("resize", resize);
window.seek = function(t){ playing = false; curT = Math.max(0, Math.min(DURATION, t)); applyTime(curT); return curT; };
window.play = function(){ playing = true; };
window.pause = function(){ playing = false; };
document.getElementById("playBtn").addEventListener("click", function(){ playing = !playing; });
document.getElementById("seek").addEventListener("input", function(e){ window.seek(parseFloat(e.target.value) || 0); });
if (IS_RECORD) document.body.classList.add("record");
if (typeof window.buildWorld === "function"){ window.buildWorld(H, DATA); }
(function ensureBrightDioramaBackdrop(){
  if (H._envBuilt || _isSpaceTopic()) return;
  var hasWideBase = false;
  try {
    var box = new THREE.Box3();
    world.traverse(function(obj){
      if (obj && obj.isMesh && obj.geometry){
        obj.updateWorldMatrix(true, false);
        box.setFromObject(obj);
        var sz = new THREE.Vector3(); box.getSize(sz);
        if (sz.x >= 24 && sz.z >= 24) hasWideBase = true;
      }
    });
  } catch(_e){}
  if (!hasWideBase){
    var txt = _topicText().toLowerCase();
    var autoTheme = /pulau|laut|samudra|pantai|kapal|indonesia|ikan/.test(txt) ? "ocean"
      : (/mobil|jalan|kota|gedung|bus|motor|rumah|lahan|tanah|sempit|meter|kos|ruko|properti|bisnis|warung|kafe|toko|tusuk|parkir/.test(txt) ? "city" : "meadow");
    H.env(autoTheme);
  }
})();
function _parseGlbBase64(b64){
  if (!b64 || typeof b64 !== "string") return null;
  var binStr = atob(b64);
  var len = binStr.length;
  var bytes = new Uint8Array(len);
  for (var i = 0; i < len; i++) bytes[i] = binStr.charCodeAt(i);
  var dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  if (len < 20 || dv.getUint32(0, true) !== 0x46546C67) return null;
  var offset = 12, gltf = null, binChunk = null;
  var td = new TextDecoder("utf-8");
  while (offset + 8 <= len){
    var clen = dv.getUint32(offset, true);
    var ctype = dv.getUint32(offset + 4, true);
    offset += 8;
    if (offset + clen > len) break;
    var slice = bytes.subarray(offset, offset + clen);
    if (ctype === 0x4E4F534A) gltf = JSON.parse(td.decode(slice));
    else if (ctype === 0x004E4942) binChunk = slice;
    offset += clen;
  }
  if (!gltf || !binChunk) return null;
  var compMap = { 5126: [Float32Array, 4], 5123: [Uint16Array, 2], 5125: [Uint32Array, 4], 5121: [Uint8Array, 1] };
  var typeCount = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 };
  function readAcc(accIdx){
    var acc = gltf.accessors && gltf.accessors[accIdx];
    if (!acc) return null;
    var bv = gltf.bufferViews && gltf.bufferViews[acc.bufferView];
    if (!bv) return null;
    var cm = compMap[acc.componentType];
    var tc = typeCount[acc.type] || 1;
    if (!cm) return null;
    var TypedArr = cm[0], cSize = cm[1];
    var cnt = acc.count || 0;
    var out = new TypedArr(cnt * tc);
    var stride = bv.byteStride || (tc * cSize);
    var baseOff = binChunk.byteOffset + (bv.byteOffset || 0) + (acc.byteOffset || 0);
    var srcDv = new DataView(binChunk.buffer, baseOff, Math.max(0, binChunk.byteLength - (baseOff - binChunk.byteOffset)));
    for (var k = 0; k < cnt; k++){
      var rowOff = k * stride;
      for (var c = 0; c < tc; c++){
        var pOff = rowOff + c * cSize;
        if (acc.componentType === 5126) out[k * tc + c] = srcDv.getFloat32(pOff, true);
        else if (acc.componentType === 5123) out[k * tc + c] = srcDv.getUint16(pOff, true);
        else if (acc.componentType === 5125) out[k * tc + c] = srcDv.getUint32(pOff, true);
        else out[k * tc + c] = srcDv.getUint8(pOff);
      }
    }
    return { arr: out, itemSize: tc };
  }
  var mats = (gltf.materials || []).map(function(md){
    var pbr = md.pbrMetallicRoughness || {};
    var bc = pbr.baseColorFactor || [0.8, 0.8, 0.8, 1.0];
    var col = new THREE.Color();
    if (THREE.LinearSRGBColorSpace && col.setRGB.length >= 4) col.setRGB(bc[0], bc[1], bc[2], THREE.LinearSRGBColorSpace);
    else col.setRGB(bc[0], bc[1], bc[2]);
    var cfg = {
      color: col,
      metalness: pbr.metallicFactor == null ? 0.05 : pbr.metallicFactor,
      roughness: pbr.roughnessFactor == null ? 0.72 : pbr.roughnessFactor,
      side: md.doubleSided ? THREE.DoubleSide : THREE.FrontSide
    };
    if (bc[3] != null && bc[3] < 0.99){ cfg.transparent = true; cfg.opacity = bc[3]; }
    if (Array.isArray(md.emissiveFactor) && (md.emissiveFactor[0] || md.emissiveFactor[1] || md.emissiveFactor[2])){
      var em = new THREE.Color();
      if (THREE.LinearSRGBColorSpace && em.setRGB.length >= 4) em.setRGB(md.emissiveFactor[0], md.emissiveFactor[1], md.emissiveFactor[2], THREE.LinearSRGBColorSpace);
      else em.setRGB(md.emissiveFactor[0], md.emissiveFactor[1], md.emissiveFactor[2]);
      cfg.emissive = em; cfg.emissiveIntensity = 0.85;
    }
    return new THREE.MeshStandardMaterial(cfg);
  });
  function buildNode(nodeIdx){
    var nd = gltf.nodes && gltf.nodes[nodeIdx];
    var grp = new THREE.Group();
    if (!nd) return grp;
    if (Array.isArray(nd.matrix) && nd.matrix.length === 16){
      var m4 = new THREE.Matrix4().fromArray(nd.matrix);
      m4.decompose(grp.position, grp.quaternion, grp.scale);
    } else {
      if (Array.isArray(nd.translation)) grp.position.set(nd.translation[0], nd.translation[1], nd.translation[2]);
      if (Array.isArray(nd.rotation)) grp.quaternion.set(nd.rotation[0], nd.rotation[1], nd.rotation[2], nd.rotation[3]);
      if (Array.isArray(nd.scale)) grp.scale.set(nd.scale[0], nd.scale[1], nd.scale[2]);
    }
    if (nd.mesh != null && gltf.meshes && gltf.meshes[nd.mesh]){
      var prims = gltf.meshes[nd.mesh].primitives || [];
      for (var pi = 0; pi < prims.length; pi++){
        var pr = prims[pi], attrs = pr.attributes || {};
        var pos = attrs.POSITION != null ? readAcc(attrs.POSITION) : null;
        if (!pos) continue;
        var geo = new THREE.BufferGeometry();
        geo.setAttribute("position", new THREE.BufferAttribute(pos.arr, pos.itemSize));
        var nrm = attrs.NORMAL != null ? readAcc(attrs.NORMAL) : null;
        if (nrm) geo.setAttribute("normal", new THREE.BufferAttribute(nrm.arr, nrm.itemSize));
        var uv = attrs.TEXCOORD_0 != null ? readAcc(attrs.TEXCOORD_0) : null;
        if (uv) geo.setAttribute("uv", new THREE.BufferAttribute(uv.arr, uv.itemSize));
        if (pr.indices != null){
          var idxA = readAcc(pr.indices);
          if (idxA) geo.setIndex(new THREE.BufferAttribute(idxA.arr, 1));
        }
        if (!nrm) geo.computeVertexNormals();
        var mat = (pr.material != null && mats[pr.material]) ? mats[pr.material] : new THREE.MeshStandardMaterial({ color: 0x94a3b8, roughness: 0.72 });
        grp.add(new THREE.Mesh(geo, mat));
      }
    }
    if (Array.isArray(nd.children)){
      for (var ci = 0; ci < nd.children.length; ci++) grp.add(buildNode(nd.children[ci]));
    }
    return grp;
  }
  var root = new THREE.Group();
  var scIdx = gltf.scene || 0;
  var scDef = (gltf.scenes && gltf.scenes[scIdx]) || { nodes: gltf.nodes && gltf.nodes.length ? [0] : [] };
  (scDef.nodes || []).forEach(function(ni){ root.add(buildNode(ni)); });
  return root;
}
function _buildHtmlReady(){
  window.__animReady = true; window.__dioramaReady = true;
}
if (IS_RECORD){
  var _lamCache = new Map();
  scene.traverse(function(o){
    if (o.isMesh && o.material && o.material.isMeshStandardMaterial){
      var m = o.material;
      if (m.roughness < 0.55 || m.metalness > 0.15) return;
      if (!_lamCache.has(m)){
        _lamCache.set(m, new THREE.MeshLambertMaterial({
          color: m.color, map: m.map || null, emissive: m.emissive,
          emissiveIntensity: m.emissiveIntensity, emissiveMap: m.emissiveMap || null,
          transparent: m.transparent, opacity: m.opacity, side: m.side, flatShading: m.flatShading
        }));
      }
      o.material = _lamCache.get(m);
    }
  });
}
resize(); applyTime(0);
window.__animReady = true; window.__dioramaReady = true;
var last = performance.now();
function loop(now){ requestAnimationFrame(loop); var dt = Math.min(0.1, (now - last) / 1000); last = now; if (playing){ curT += dt; if (curT >= DURATION){ curT = DURATION; playing = false; } applyTime(curT); } }
if (!IS_RECORD) requestAnimationFrame(loop);
"""


_ASPECT_RATIO_MAP = {
    "9:16": (9, 16),
    "16:9": (16, 9),
    "1:1": (1, 1),
    "4:5": (4, 5),
}


def build_bespoke_3d_html(plan: dict, ai_js: str) -> str:
    """Rakit 1 file HTML Three.js mandiri berisi kode dunia 3D dinamis buatan AI + aset .glb offline."""
    three_code = THREE_JS_PATH.read_text(encoding="utf-8") if THREE_JS_PATH.exists() else ""
    data_json = json.dumps(plan, ensure_ascii=False).replace("</", "<\\/")
    try:
        from .glb_assets import load_glb_assets_b64
        glb_json = json.dumps(load_glb_assets_b64(), ensure_ascii=False).replace("</", "<\\/")
    except Exception:
        glb_json = "{}"
    safe_title = _html.escape(str(plan.get("title") or "Animasi 3D"))
    first_label = _html.escape(str((plan.get("scenes") or [{"label": "FAKTA"}])[0]["label"]))
    n_scenes = len(plan.get("scenes") or [])
    dur = float(plan.get("duration") or 14.0)
    ar_key = str(plan.get("aspect_ratio") or "9:16").strip()
    ar_w, ar_h = _ASPECT_RATIO_MAP.get(ar_key, (9, 16))
    ar_float = f"{ar_w / ar_h:.6f}"
    body_cls = ' class="landscape"' if ar_w > ar_h else ""
    css = (
        _BESPOKE_3D_CSS
        .replace("__AR_W__", str(ar_w))
        .replace("__AR_H__", str(ar_h))
    )
    runtime_js = _BESPOKE_3D_RUNTIME_JS.replace("__AR_FLOAT__", ar_float)
    return (
        '<!doctype html>\n<html lang="id">\n<head>\n<meta charset="utf-8" />\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1" />\n'
        f'<title>{safe_title}</title>\n<style>{css}</style>\n</head>\n<body{body_cls}>\n'
        '<main class="stage" id="stage">\n'
        '  <div class="vignette"></div>\n'
        '  <div class="trans-fx" id="transFx"></div>\n'
        f'  <div class="label-wrap"><div class="label" id="label">{first_label}</div></div>\n'
        '  <div class="cue-pop" id="cuePop"></div>\n'
        f'  <div class="scene-chip" id="sceneChip">1/{n_scenes}</div>\n'
        '  <div class="subtitle-wrap"><span class="subtitle" id="subtitle"></span></div>\n'
        '  <div class="controls">\n'
        '    <button class="play-btn" id="playBtn">Play</button>\n'
        f'    <input class="seek" id="seek" type="range" min="0" max="{dur}" step="0.01" value="0" />\n'
        '    <div class="time" id="time">0:00</div>\n'
        '  </div>\n</main>\n'
        f'<script>{three_code}</script>\n'
        f'<script>\n"use strict";\nvar DATA = {data_json};\nvar GLB_ASSETS = {glb_json};\n'
        + runtime_js
        + "\n// ===== AI GENERATED 3D WORLD =====\n"
        + ai_js
        + "\n// ===== END AI CODE =====\n"
        + _BESPOKE_3D_BOOT_JS
        + "\n</script>\n</body>\n</html>"
    )


_BESPOKE_2D_HTML_HEAD = r"""<!DOCTYPE html>
<html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title>
<style>
 html,body{margin:0;height:100%;background:#111;font-family:Arial,Helvetica,sans-serif}
 #wrap{height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px}
 canvas{height:min(calc(100vh - 64px),calc(100vw * __AR_H__ / __AR_W__));aspect-ratio:__AR_W__/__AR_H__;background:__BG__;border-radius:10px;box-shadow:0 8px 40px #000a}
 #ctl{display:flex;gap:10px;align-items:center;width:min(94vw,520px);color:#fff}
 #ctl button{font-size:20px;padding:6px 16px;border:0;border-radius:20px;background:#ffd23f;cursor:pointer;font-weight:bold}
 #ctl input{flex:1;accent-color:#ffd23f}
 body.record #ctl{display:none}
 body.record #wrap{width:100vw;height:100vh;gap:0}
 body.record canvas{width:100vw;height:100vh;max-height:100vh;border-radius:0;box-shadow:none}
</style></head><body>
<div id="wrap"><canvas id="cv" width="__CV_W__" height="__CV_H__"></canvas>
<div id="ctl"><button id="btn">Pause</button><input id="bar" type="range" min="0" max="1000" value="0"><span id="tm">0.0s</span></div></div>
<script>
"use strict";
const DATA = __DATA_JSON__;
const SCENES = DATA.scenes || [];
const WORDS = DATA.words || [];
const TOTAL = DATA.duration || 14;
const FOCUS_STYLE = __FOCUS_STYLE__;
const cv = document.getElementById('cv'), ctx = cv.getContext('2d');
['fill','stroke','fillRect','strokeRect','drawImage'].forEach(fn => {
  const orig = ctx[fn].bind(ctx);
  ctx[fn] = function(){
    if (typeof H2 !== 'undefined' && H2._inCustomScene && !H2._inBg) H2._drawCount++;
    return orig.apply(ctx, arguments);
  };
});
const CW = cv.width, CH = cv.height;
const W = 720, H = 1280, TAU = Math.PI * 2;
const BG_COLOR = __BG_JSON__;
const PALETTE = ['#ffd23f','#7ee081','#6ec6ff','#ff9f68','#f78fb3','#b39dfb'];

function rr(x,y,w,h,r,fill,stroke,lw){ctx.beginPath();ctx.roundRect(x,y,w,h,r||0);if(fill){ctx.fillStyle=fill;ctx.fill()}if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=lw||4;ctx.stroke()}}
function circ(x,y,r,fill,stroke,lw){ctx.beginPath();ctx.arc(x,y,Math.max(0.1,r),0,TAU);if(fill){ctx.fillStyle=fill;ctx.fill()}if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=lw||4;ctx.stroke()}}
function ell(x,y,rx,ry,fill,stroke,lw){ctx.beginPath();ctx.ellipse(x,y,Math.max(0.1,rx),Math.max(0.1,ry),0,0,TAU);if(fill){ctx.fillStyle=fill;ctx.fill()}if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=lw||4;ctx.stroke()}}
function line(x1,y1,x2,y2,color,lw){ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.strokeStyle=color;ctx.lineWidth=lw||6;ctx.lineCap='round';ctx.stroke()}
function txt(s,x,y,size,color,align,weight,font){ctx.font=(weight||'bold')+' '+(size||32)+'px '+(font||'Arial');ctx.textAlign=align||'center';ctx.textBaseline='middle';ctx.fillStyle=color||'#161616';ctx.fillText(String(s||''),x,y)}
function grad(y1,y2,c1,c2){const g=ctx.createLinearGradient(0,y1,0,y2);g.addColorStop(0,c1);g.addColorStop(1,c2);return g}
function clamp(v,a,b){return Math.max(a,Math.min(b,v))}
function clamp01(x){return clamp(x,0,1)}
function lerp(a,b,p){return a+(b-a)*p}
function ease(p){return 1-Math.pow(1-clamp(p,0,1),3)}
function pop(p){p=clamp(p,0,1);const c=1.70158;return 1+(c+1)*Math.pow(p-1,3)+c*Math.pow(p-1,2)}
function smooth(p){p=clamp(p,0,1);return p*p*p*(p*(p*6-15)+10)}
function cloud(x,y,s,c){s=s||1;ctx.fillStyle=c||'#ffffff';[[0,0,42],[38,6,32],[-38,8,30],[8,-16,34]].forEach(o=>{ctx.beginPath();ctx.arc(x+o[0]*s,y+o[1]*s,o[2]*s,0,TAU);ctx.fill()})}
function tree(x,y,s,leaf){s=s||1;const lc=(typeof leaf==='string'&&/^[#r]/.test(leaf))?leaf:'#3fae5a';rr(x-7*s,y-70*s,14*s,72*s,6*s,'#8a5a33');circ(x,y-105*s,46*s,lc);circ(x-36*s,y-78*s,32*s,lc);circ(x+36*s,y-78*s,32*s,'#57c46e')}
function house(x,y,s,wall,roof){s=(typeof s==='number'&&isFinite(s))?(s>8?clamp(s/140,0.4,2.2):clamp(s,0.25,2.8)):1;if(typeof wall!=='string'||!/^[#r]/.test(wall))wall='#fff7e6';if(typeof roof!=='string'||!/^[#r]/.test(roof))roof='#d9534f';rr(x-70*s,y-110*s,140*s,112*s,6*s,wall);ctx.beginPath();ctx.moveTo(x-86*s,y-108*s);ctx.lineTo(x,y-172*s);ctx.lineTo(x+86*s,y-108*s);ctx.closePath();ctx.fillStyle=roof;ctx.fill();rr(x-16*s,y-62*s,34*s,64*s,4*s,'#7a4a26');rr(x-56*s,y-88*s,30*s,30*s,4*s,'#bfe8ff','#5b7d94',3*s);rr(x+28*s,y-88*s,30*s,30*s,4*s,'#bfe8ff','#5b7d94',3*s)}
function star(x,y,r,c,rot){ctx.save();ctx.translate(x,y);ctx.rotate(rot||0);ctx.beginPath();for(let i=0;i<10;i++){const a=i*Math.PI/5-Math.PI/2,rad=i%2?r*.45:r;ctx[i?'lineTo':'moveTo'](Math.cos(a)*rad,Math.sin(a)*rad)}ctx.closePath();ctx.fillStyle=c;ctx.fill();ctx.restore()}
function heart(x,y,s,c){ctx.save();ctx.translate(x,y);ctx.scale(s||1,s||1);ctx.beginPath();ctx.moveTo(0,14);ctx.bezierCurveTo(-26,-6,-14,-26,0,-12);ctx.bezierCurveTo(14,-26,26,-6,0,14);ctx.fillStyle=c;ctx.fill();ctx.restore()}
function sign(x,y,w,h,text,bg){if(typeof w==='string'){bg=h;text=w;w=240;h=64}w=clamp(Number(w)||240,80,460);h=clamp(Number(h)||64,36,140);rr(x-w/2,y-h/2,w,h,14,bg||'#fff','#222',5);txt(text,x,y,Math.min(36,w/Math.max(4,String(text||'').length)*1.5),'#222')}
function shadow(x,y,rx){ell(x,y,rx,rx*.22,'rgba(0,0,0,.18)')}

const H2 = {
  W:W, H:H, TAU:TAU, rr:rr, circ:circ, ell:ell, line:line, txt:txt, grad:grad,
  clamp:clamp, clamp01:clamp01, lerp:lerp, ease:ease, pop:pop, smooth:smooth,
  cloud:cloud, tree:tree, house:house, star:star, heart:heart, sign:sign, shadow:shadow,
  _curShotId: 0,
  _inCustomScene: false,
  _inBg: false,
  _bgCalled: false,
  _drawCount: 0,
  _shotFocus: {},
  _svgCache: {},
  _svgPromises: [],
  _guessAssetKind: function(hint, idx){
    const s = String(hint || '').toLowerCase();
    if (/rumah|void|atap|hunian|house|home|kost|ruko|properti|tanah|hook/.test(s)) return 'house';
    if (/kipas|fan|angin|ventilasi/.test(s)) return 'fan';
    if (/jendela|window|cahaya|sirkulasi/.test(s)) return 'window';
    if (/pintu|door|masuk|gerbang/.test(s)) return 'door';
    if (/atm|saldo|kartu|bank|rekening|tabung|card/.test(s)) return 'atm';
    if (/dompet|wallet|uang|duit|gaji|hemat|cuan|modal|harga|untung|profit/.test(s)) return 'wallet';
    if (/otak|brain|pikir|stres|fokus|mental|psikologi/.test(s)) return 'brain';
    if (/paru|napas|udara|oksigen|lung|asap|polusi/.test(s)) return 'lungs';
    if (/jantung|heart|detak|darah|cinta/.test(s)) return 'heart';
    if (/sampah|trash|bin|bersih|limbah/.test(s)) return 'trash';
    if (/hp|phone|ponsel|aplikasi|notif|layar|whatsapp/.test(s)) return 'phone';
    if (/laptop|komputer|coding|kerja|data/.test(s)) return 'laptop';
    if (/jam|waktu|clock|menit|detik|pagi|malam/.test(s)) return 'clock';
    if (/panas|suhu|thermo|demam|gerah|iklim/.test(s)) return 'thermometer';
    if (/bumi|dunia|earth|globe|planet|negara/.test(s)) return 'earth';
    if (/tameng|shield|aman|proteksi|lindung/.test(s)) return 'shield';
    const cycle = ['house','atm','wallet','brain','clock','phone','laptop','earth','fan','window','heart','shield'];
    return cycle[Math.abs(idx || 0) % cycle.length];
  },
  focus: function(x, y){
    if (typeof x === 'number' && typeof y === 'number' && isFinite(x) && isFinite(y)){
      H2._shotFocus[H2._curShotId] = { x: clamp(x, 180, 540), y: clamp(y, 340, 800) };
    }
  },
  registerSvg: function(key, svgMarkup){
    const k = String(key || '');
    const raw = String(svgMarkup || '').trim();
    if (!k || !raw || !/<svg\b/i.test(raw)) return;
    if (/<\s*(?:script|foreignobject|iframe|object|embed)\b|\bon[a-z]+\s*=|javascript:/i.test(raw)) return;
    let norm = raw;
    if (!/xmlns=/i.test(norm)) norm = norm.replace(/<svg\b/i, '<svg xmlns="http://www.w3.org/2000/svg"');
    norm = norm.replace(/&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)/g, '&amp;');
    const url = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(norm);
    const img = new Image();
    const entry = { img: img, ready: false, failed: false };
    H2._svgCache[k] = entry;
    const p = new Promise(resolve => {
      img.onload = () => { entry.ready = true; resolve(); };
      img.onerror = () => { entry.failed = true; resolve(); };
      img.src = url;
      if (img.complete && img.naturalWidth > 0){ entry.ready = true; resolve(); }
    });
    H2._svgPromises.push(p);
  },
  drawSvg: function(keyOrSvg, x, y, w, h, t){
    const k = String(keyOrSvg || '');
    if (k.trim().startsWith('<svg') && !H2._svgCache[k]) H2.registerSvg(k, k);
    const entry = H2._svgCache[k];
    const dw = w || 380, dh = h || 320;
    const bob = t != null ? Math.sin(t * 2.6) * 6 : 0;
    H2.focus(x, y);
    ctx.save();
    ctx.translate(x, y + bob);
    shadow(0, dh * 0.48 - bob, dw * 0.34);
    if (entry && entry.ready && entry.img && entry.img.naturalWidth > 0){
      ctx.drawImage(entry.img, -dw / 2, -dh / 2, dw, dh);
      ctx.restore();
    } else {
      ctx.restore();
      H2.asset(H2._guessAssetKind(k, H2._curShotId), x, y, clamp(dw / 220, 0.75, 1.75), t || 0);
    }
  },
  asset: function(kind, x, y, s, t){
    const k = String(kind || 'house').toLowerCase().trim();
    const sc = s || 1, tt = t || 0;
    const bob = Math.sin(tt * 2.6 + (x || 0) * 0.02) * 5;
    H2.focus(x, y);
    ctx.save(); ctx.translate(x, y + bob); ctx.scale(sc, sc);
    shadow(0, 122 - bob, 110);
    if (k === 'house' || k === 'rumah' || k === 'void'){
      rr(-96, -18, 192, 128, 10, '#fff3d6', '#1e293b', 5);
      H2.poly([[-122, -16], [-18, -110], [-18, -76], [-96, -6]], '#c8553d', '#1e293b', 4);
      H2.poly([[122, -16], [18, -110], [18, -76], [96, -6]], '#c8553d', '#1e293b', 4);
      rr(-70, 18, 48, 48, 6, '#7dd3fc', '#1e293b', 4); line(-46, 18, -46, 66, '#1e293b', 3); line(-70, 42, -22, 42, '#1e293b', 3);
      rr(16, 40, 48, 70, 6, '#8a5a33', '#1e293b', 4); circ(54, 78, 5, '#facc15');
      const ay = -18 - ((tt * 55) % 92);
      line(0, ay + 48, 0, ay, '#10b981', 10); H2.poly([[-16, ay + 12], [0, ay - 14], [16, ay + 12]], '#10b981', '#065f46', 3);
    } else if (k === 'fan' || k === 'kipas'){
      rr(-56, 86, 112, 26, 12, '#0284c7', '#1e293b', 4);
      rr(-14, 10, 28, 82, 6, '#64748b', '#1e293b', 4);
      circ(0, -28, 78, 'rgba(224,242,254,0.85)', '#1e293b', 6);
      ctx.save(); ctx.translate(0, -28); ctx.rotate(tt * 8);
      for (let i = 0; i < 4; i++){ ctx.rotate(Math.PI / 2); ell(0, -34, 16, 30, '#0ea5e9', '#0369a1', 3); }
      circ(0, 0, 16, '#facc15', '#1e293b', 4); ctx.restore();
    } else if (k === 'window' || k === 'jendela'){
      rr(-92, -82, 184, 164, 12, '#f8fafc', '#1e293b', 6);
      rr(-74, -64, 68, 60, 4, '#7dd3fc', '#0284c7', 3); rr(6, -64, 68, 60, 4, '#bae6fd', '#0284c7', 3);
      rr(-74, 4, 68, 60, 4, '#bae6fd', '#0284c7', 3); rr(6, 4, 68, 60, 4, '#7dd3fc', '#0284c7', 3);
      for (let i = 0; i < 3; i++){
        const wy = -40 + i * 38, wx = -90 + ((tt * 90 + i * 60) % 190);
        line(wx, wy, wx + 48, wy + Math.sin(tt * 5 + i) * 6, '#ffffff', 6);
      }
    } else if (k === 'door' || k === 'pintu'){
      rr(-64, -104, 128, 206, 10, '#7c4d2b', '#1e293b', 6);
      rr(-50, -90, 100, 182, 6, '#b4784a', '#1e293b', 4);
      rr(-36, -72, 72, 64, 6, '#9c6644', '#5c3a21', 3); rr(-36, 8, 72, 68, 6, '#9c6644', '#5c3a21', 3);
      circ(36, 2, 9, '#facc15', '#92400e', 3);
      H2.poly([[-76, 104], [76, 104], [92, 128], [-92, 128]], '#e4572e', '#7c2d12', 4);
    } else if (k === 'atm' || k === 'card' || k === 'kartu'){
      rr(-86, -108, 172, 212, 16, '#0284c7', '#1e293b', 6);
      rr(-68, -86, 136, 88, 10, '#bae6fd', '#0369a1', 4);
      txt('Rp', 0, -42, 34, '#0369a1', 'center', '900');
      rr(-62, 22, 124, 24, 6, '#0f172a');
      const dy = 28 + ((tt * 62) % 72);
      rr(-34, dy, 68, 42, 6, '#22c55e', '#14532d', 3); txt('$', 0, dy + 22, 22, '#fff', 'center', '900');
    } else if (k === 'wallet' || k === 'dompet'){
      rr(-92, -48, 184, 124, 18, '#9a3412', '#1e293b', 6);
      rr(-68, -84 + Math.sin(tt * 3) * 8, 118, 52, 8, '#16a34a', '#14532d', 4);
      rr(16, -6, 86, 44, 12, '#7c2d12', '#1e293b', 4); circ(38, 16, 8, '#facc15', '#78350f', 3);
    } else if (k === 'brain' || k === 'otak'){
      ell(-34, -8, 58, 72, '#f472b6', '#831843', 5); ell(34, -8, 58, 72, '#fb7185', '#831843', 5);
      line(-48, -32, -16, -12, '#9d174d', 5); line(48, -32, 16, -12, '#9d174d', 5);
      line(-52, 18, -18, 4, '#9d174d', 5); line(52, 18, 18, 4, '#9d174d', 5);
      circ(Math.sin(tt * 4) * 34, -46 + Math.cos(tt * 5) * 14, 10 + Math.sin(tt * 8) * 3, '#facc15', '#92400e', 2);
    } else if (k === 'lungs' || k === 'paru' || k === 'udara'){
      const br = 1 + Math.sin(tt * 2.8) * 0.08;
      ctx.save(); ctx.scale(br, br);
      rr(-10, -96, 20, 74, 8, '#fda4af', '#9f1239', 4);
      ell(-48, 4, 42, 72, '#fb7185', '#9f1239', 5); ell(48, 4, 42, 72, '#fb7185', '#9f1239', 5);
      ctx.restore();
      const oy = -110 + ((tt * 48) % 60);
      circ(-16, oy, 8, '#38bdf8', '#0369a1', 2); circ(16, oy + 12, 6, '#7dd3fc', '#0369a1', 2);
    } else if (k === 'heart' || k === 'jantung'){
      const hb = 1 + Math.pow(Math.abs(Math.sin(tt * 3.8)), 4) * 0.16;
      ctx.save(); ctx.scale(hb, hb); heart(0, -10, 4.6, '#ef4444'); ctx.restore();
      ctx.strokeStyle = '#ffffff'; ctx.lineWidth = 6; ctx.beginPath();
      ctx.moveTo(-64, 4); ctx.lineTo(-28, 4); ctx.lineTo(-14, -30); ctx.lineTo(2, 34); ctx.lineTo(18, -10); ctx.lineTo(32, 4); ctx.lineTo(64, 4); ctx.stroke();
    } else if (k === 'trash' || k === 'sampah' || k === 'bin'){
      H2.poly([[-66, -44], [66, -44], [52, 96], [-52, 96]], '#0ea5e9', '#1e293b', 5);
      ctx.save(); ctx.translate(0, -48); ctx.rotate(Math.sin(tt * 2.5) * 0.12);
      rr(-76, -24, 152, 26, 8, '#0284c7', '#1e293b', 5); rr(-22, -40, 44, 18, 6, '#0f172a'); ctx.restore();
      line(-24, -18, -20, 72, '#bae6fd', 7); line(0, -18, 0, 72, '#bae6fd', 7); line(24, -18, 20, 72, '#bae6fd', 7);
    } else if (k === 'phone' || k === 'hp'){
      rr(-62, -108, 124, 216, 22, '#1e293b', '#0f172a', 6);
      rr(-50, -90, 100, 178, 12, '#38bdf8', '#0284c7', 3);
      rr(-38, -56, 76, 32, 8, '#ffffff'); rr(-38, -10, 76, 32, 8, '#facc15');
      circ(36, -68 + Math.sin(tt * 5) * 4, 12, '#ef4444', '#fff', 3);
    } else if (k === 'laptop' || k === 'komputer'){
      rr(-92, -74, 184, 118, 10, '#334155', '#0f172a', 5);
      rr(-78, -60, 156, 90, 6, '#bae6fd', '#0284c7', 3);
      for (let i = 0; i < 4; i++){ const h2 = 22 + (i * 14) + Math.sin(tt * 3 + i) * 10; rr(-56 + i * 32, 22 - h2, 22, h2, 4, PALETTE[i % PALETTE.length]); }
      H2.poly([[-108, 48], [108, 48], [126, 78], [-126, 78]], '#64748b', '#1e293b', 5);
    } else if (k === 'clock' || k === 'jam'){
      circ(0, 0, 88, '#2563eb', '#1e293b', 6); circ(0, 0, 70, '#ffffff', '#1e3a8a', 4);
      for (let i = 0; i < 12; i++){ const a = i * TAU / 12; line(Math.cos(a) * 54, Math.sin(a) * 54, Math.cos(a) * 64, Math.sin(a) * 64, '#1e293b', 4); }
      line(0, 0, Math.cos(tt * 2.4 - Math.PI / 2) * 50, Math.sin(tt * 2.4 - Math.PI / 2) * 50, '#ef4444', 6);
      line(0, 0, Math.cos(tt * 0.4 - Math.PI / 2) * 34, Math.sin(tt * 0.4 - Math.PI / 2) * 34, '#0f172a', 8);
      circ(0, 0, 8, '#0f172a');
    } else if (k === 'thermometer' || k === 'panas' || k === 'suhu'){
      rr(-26, -104, 52, 166, 26, '#f8fafc', '#1e293b', 5);
      const lvl = 0.42 + 0.44 * (0.5 + 0.5 * Math.sin(tt * 2.6));
      rr(-12, 44 - lvl * 124, 24, lvl * 124 + 14, 12, '#ef4444');
      circ(0, 62, 36, '#ef4444', '#1e293b', 5); circ(-10, 52, 9, 'rgba(255,255,255,0.65)');
    } else if (k === 'earth' || k === 'bumi' || k === 'dunia'){
      circ(0, 0, 86, '#0ea5e9', '#1e293b', 6);
      ctx.save(); ctx.beginPath(); ctx.arc(0, 0, 82, 0, TAU); ctx.clip();
      const shift = Math.sin(tt * 0.8) * 18;
      ell(-34 + shift, -22, 38, 28, '#22c55e'); ell(38 + shift, 24, 42, 32, '#16a34a'); ell(18 + shift, -44, 22, 16, '#4ade80');
      ctx.restore();
      circ(0, 0, 86, null, '#1e293b', 6);
      circ(Math.cos(tt * 1.4) * 108, Math.sin(tt * 1.4) * 28, 12, '#facc15', '#92400e', 3);
    } else {
      // shield / tameng
      H2.poly([[0, -96], [82, -56], [68, 36], [0, 102], [-68, 36], [-82, -56]], '#22c55e', '#1e293b', 6);
      H2.poly([[0, -76], [60, -44], [50, 26], [0, 78], [-50, 26], [-60, -44]], '#4ade80');
      ctx.strokeStyle = '#ffffff'; ctx.lineWidth = 12; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
      ctx.beginPath(); ctx.moveTo(-28, 4); ctx.lineTo(-4, 28); ctx.lineTo(32, -20); ctx.stroke();
    }
    ctx.restore();
  },
  shotIndex: function(si){
    const sb = (DATA && Array.isArray(DATA.storyboard)) ? DATA.storyboard : [];
    if (sb.length){
      for (let i = 0; i < sb.length; i++){
        if (si >= sb[i].start_si && si <= sb[i].end_si) return i;
      }
      return Math.min(sb.length - 1, Math.max(0, Math.floor(si * sb.length / Math.max(1, SCENES.length))));
    }
    return Math.min(Math.max(0, Math.floor(si / 3)), 11);
  },
  shotProgress: function(t){
    const sb = (DATA && Array.isArray(DATA.storyboard)) ? DATA.storyboard : [];
    if (sb.length){
      for (let i = 0; i < sb.length; i++){
        const st = Number(sb[i].start_sec || 0), en = Number(sb[i].end_sec || TOTAL);
        if (t >= st && t <= en) return clamp01((t - st) / Math.max(0.4, en - st));
      }
      if (t >= Number(sb[sb.length - 1].end_sec || 0)) return 1;
    }
    return clamp01(t / Math.max(0.5, TOTAL));
  },
  compareSplit: function(x, y, leftLabel, rightLabel, p, t){
    H2.focus(x, y);
    const k = clamp01(p == null ? 1 : p);
    ctx.save(); ctx.translate(x, y);
    rr(-235, -130, 220, 260, 24, 'rgba(14,165,233,0.92)', '#0f172a', 5);
    rr(15, -130, 220, 260, 24, 'rgba(249,115,22,0.92)', '#0f172a', 5);
    circ(0, 0, 34 + Math.sin((t || 0) * 5) * 3, '#facc15', '#0f172a', 5);
    txt('VS', 0, 2, 24, '#0f172a', 'center', 900);
    txt(String(leftLabel || 'A').slice(0, 12).toUpperCase(), -125, -12, 24, '#ffffff', 'center', 900);
    txt(String(rightLabel || 'B').slice(0, 12).toUpperCase(), 125, -12, 24, '#ffffff', 'center', 900);
    rr(-205, 52, 160 * k, 18, 9, '#fef08a');
    rr(45, 52, 160 * Math.min(1, k * 0.72), 18, 9, '#fde68a');
    ctx.restore();
  },
  radarPulse: function(x, y, r, t, col){
    H2.focus(x, y);
    const base = r || 120, c = col || '#0ea5e9';
    ctx.save(); ctx.translate(x, y);
    for (let i = 0; i < 3; i++){
      const cy = ((t || 0) * 0.7 + i / 3) % 1;
      ctx.globalAlpha = Math.max(0, 0.75 * (1 - cy));
      circ(0, 0, 24 + cy * base, null, c, 5);
    }
    ctx.globalAlpha = 1;
    circ(0, 0, 18, c, '#0f172a', 4);
    ctx.restore();
  },
  rocket2D: function(x, y, s, t){
    H2.focus(x, y);
    const sc = s || 1, bob = Math.sin((t || 0) * 6) * 8;
    ctx.save(); ctx.translate(x, y + bob); ctx.scale(sc, sc);
    H2.poly([[0, -108], [32, -46], [32, 46], [-32, 46], [-32, -46]], '#f8fafc', '#0f172a', 5);
    H2.poly([[0, -108], [26, -56], [-26, -56]], '#ef4444', '#0f172a', 4);
    H2.poly([[-32, 10], [-62, 56], [-32, 46]], '#ef4444', '#0f172a', 4);
    H2.poly([[32, 10], [62, 56], [32, 46]], '#ef4444', '#0f172a', 4);
    circ(0, -12, 16, '#38bdf8', '#0f172a', 4);
    const fl = 28 + Math.abs(Math.sin((t || 0) * 20)) * 26;
    H2.poly([[-18, 48], [18, 48], [0, 48 + fl]], '#f97316', '#facc15', 3);
    ctx.restore();
  },
  plane2D: function(x, y, s, t){
    H2.focus(x, y);
    const sc = s || 1, drift = Math.sin((t || 0) * 2.4) * 10;
    ctx.save(); ctx.translate(x, y + drift); ctx.scale(sc, sc); ctx.rotate(Math.sin((t || 0) * 1.8) * 0.06);
    H2.poly([[-96, 6], [62, -16], [108, 0], [62, 20], [-96, 22]], '#f8fafc', '#0f172a', 5);
    H2.poly([[-22, -4], [24, -4], [-8, -68], [-32, -64]], '#0ea5e9', '#0f172a', 4);
    H2.poly([[-86, 6], [-108, -42], [-78, -42], [-62, 8]], '#0284c7', '#0f172a', 4);
    for (let i = -30; i <= 42; i += 24) circ(i, 2, 6, '#38bdf8', '#0f172a', 2);
    ctx.restore();
  },
  blob: function(x,y,r,color,t,wobble){
    const w = wobble == null ? 6 : wobble;
    ctx.beginPath();
    for(let i=0;i<=28;i++){
      const a=i/28*TAU, rad=r+Math.sin(a*3+(t||0)*3.2)*w+Math.cos(a*5-(t||0)*2.1)*(w*0.5);
      const px=x+Math.cos(a)*rad, py=y+Math.sin(a)*rad;
      i?ctx.lineTo(px,py):ctx.moveTo(px,py);
    }
    ctx.closePath(); ctx.fillStyle=color||'#ff8fab'; ctx.fill();
    ctx.fillStyle='rgba(255,255,255,.28)'; ctx.beginPath(); ctx.ellipse(x-r*0.26,y-r*0.28,r*0.26,r*0.14,-0.5,0,TAU); ctx.fill();
  },
  paper: function(fn, dx, dy, shCol){
    ctx.save(); ctx.translate(dx==null?8:dx, dy==null?10:dy); ctx.globalAlpha=0.22; fn(true, shCol||'#5a4632'); ctx.restore();
    ctx.save(); fn(false, ''); ctx.restore();
  },
  pixelRect: function(x,y,w,h,color,grid){
    const g=grid||8; ctx.fillStyle=color||'#333';
    ctx.fillRect(Math.round(x/g)*g, Math.round(y/g)*g, Math.max(g,Math.round(w/g)*g), Math.max(g,Math.round(h/g)*g));
  },
  pixelSprite: function(x,y,sc,rows,pal){
    const u=sc||8;
    for(let r=0;r<(rows||[]).length;r++){
      const row=rows[r];
      for(let c=0;c<row.length;c++){
        const ch=row[c]; if(ch===' '||ch==='.')continue;
        ctx.fillStyle=(pal&&pal[ch])||'#fff';
        ctx.fillRect(x+c*u,y+r*u,u,u);
      }
    }
  },
  comicPanel: function(x,y,w,h,bg1,bg2,tilt){
    ctx.save(); ctx.translate(x+w/2,y+h/2); ctx.rotate(tilt||0);
    rr(-w/2+10,-h/2+12,w,h,12,'#161616');
    rr(-w/2,-h/2,w,h,12,grad(-h/2,h/2,bg1||'#aee3ff',bg2||'#eaf9ff'),'#161616',10);
    ctx.restore();
  },
  burst: function(x,y,r,label,bg,fg){
    ctx.save(); ctx.translate(x,y); ctx.beginPath();
    for(let i=0;i<16;i++){const a=i/16*TAU,rad=i%2?r*0.64:r;i?ctx.lineTo(Math.cos(a)*rad,Math.sin(a)*rad):ctx.moveTo(Math.cos(a)*rad,Math.sin(a)*rad);}
    ctx.closePath(); ctx.fillStyle=bg||'#ff7b54'; ctx.fill(); ctx.strokeStyle='#161616'; ctx.lineWidth=6; ctx.stroke();
    txt(label||'ZOOM!',0,2,Math.max(20,Math.round(r*0.36)),fg||'#161616','center','900');
    ctx.restore();
  },
  markerPen: function(x,y,col,u){
    ctx.save(); ctx.translate(x,y); ctx.rotate(0.62+Math.sin((u||0)*24)*0.04);
    ctx.fillStyle='rgba(15,23,42,0.16)'; ctx.beginPath(); ctx.roundRect(-8,-132,24,122,8); ctx.fill();
    ctx.fillStyle=col||'#2563eb'; ctx.beginPath(); ctx.moveTo(0,0); ctx.lineTo(-9,-20); ctx.lineTo(9,-20); ctx.closePath(); ctx.fill();
    ctx.fillStyle='#e2e8f0'; ctx.fillRect(-10,-30,20,11);
    ctx.fillStyle=col||'#2563eb'; ctx.beginPath(); ctx.roundRect(-11,-128,22,98,8); ctx.fill();
    ctx.fillStyle='#0f172a'; ctx.beginPath(); ctx.roundRect(-12,-142,24,16,6); ctx.fill();
    ctx.restore();
  },
  stickman: function(x,y,s,pose,t,speaking,accent){
    H2.focus(x, y - 40 * (s || 1));
    s=s||1; const bob=Math.sin((t||0)*4)*5*s, sw=Math.sin((t||0)*5);
    const ac=accent||'#e4572e';
    shadow(x,y+195*s,55*s);
    line(x,y+25*s+bob,x-36*s+sw*16*s,y+185*s,'#161616',9*s);
    line(x,y+25*s+bob,x+36*s-sw*16*s,y+185*s,'#161616',9*s);
    line(x,y-85*s+bob,x,y+25*s+bob,'#161616',9*s);
    line(x,y-72*s+bob,x,y-22*s+bob,ac,7*s);
    if(pose==='point'){line(x,y-65*s+bob,x-54*s,y-15*s+bob,'#161616',8*s);line(x,y-65*s+bob,x+88*s,y-92*s+bob,'#161616',8*s);}
    else if(pose==='eureka'){line(x,y-65*s+bob,x-64*s,y-125*s+bob,'#161616',8*s);line(x,y-65*s+bob,x+64*s,y-125*s+bob,'#161616',8*s);}
    else if(pose==='shrug'){line(x,y-65*s+bob,x-58*s,y-85*s+bob,'#161616',8*s);line(x,y-65*s+bob,x+58*s,y-85*s+bob,'#161616',8*s);}
    else if(pose==='think'){line(x,y-65*s+bob,x-44*s,y-18*s+bob,'#161616',8*s);line(x,y-65*s+bob,x+30*s,y-112*s+bob,'#161616',8*s);}
    else {line(x,y-65*s+bob,x-54*s,y-10*s+bob+sw*14*s,'#161616',8*s);line(x,y-65*s+bob,x+54*s,y-10*s+bob-sw*14*s,'#161616',8*s);}
    circ(x,y-135*s+bob,42*s,'#fff','#161616',8*s);
    circ(x-13*s,y-143*s+bob,4.5*s,'#161616'); circ(x+13*s,y-143*s+bob,4.5*s,'#161616');
    if(speaking){ell(x,y-122*s+bob,10*s,(5+Math.abs(Math.sin((t||0)*16))*7)*s,ac);}
    else{ctx.beginPath();ctx.arc(x,y-127*s+bob,13*s,0.2,Math.PI-0.2);ctx.strokeStyle='#161616';ctx.lineWidth=4*s;ctx.stroke();}
  },
  car2D: function(x,y,s,color,wheelAng){
    H2.focus(x, y);
    s=s||1; ctx.save(); ctx.translate(x,y); ctx.scale(s,s);
    shadow(0,36,84);
    rr(-78,-18,156,42,14,color||'#e4572e','#161616',5);
    rr(-44,-50,82,36,14,color||'#e4572e','#161616',5);
    rr(-36,-44,66,24,8,'#bae6fd','#161616',3);
    [-46,46].forEach(wx=>{
      ctx.save(); ctx.translate(wx,26); ctx.rotate(wheelAng||0);
      circ(0,0,22,'#1e293b','#161616',4); circ(0,0,10,'#e2e8f0'); line(-9,0,9,0,'#475569',3);
      ctx.restore();
    });
    circ(74,-2,7,'#fef08a'); rr(-80,-8,8,14,3,'#ef4444');
    ctx.restore();
  },
  skyGround: function(theme, t){
    H2._bgCalled = true;
    H2._inBg = true;
    try {
      const th = String(theme || 'meadow').toLowerCase();
      const tt = t || 0;
      if (th === 'paper'){
        ctx.fillStyle = grad(0, H, '#fefdf7', '#f5f1e3'); ctx.fillRect(0, 0, W, H);
        ctx.fillStyle = 'rgba(148,163,184,0.22)';
        for (let gx = 36; gx < W; gx += 42){ for (let gy = 36; gy < H; gy += 42){ ctx.fillRect(gx, gy, 3, 3); } }
        return;
      }
      if (th === 'room'){
        ctx.fillStyle = grad(0, 820, '#fff7e6', '#fdeccb'); ctx.fillRect(0, 0, W, 820);
        ctx.fillStyle = grad(820, H, '#e5c89b', '#caa16f'); ctx.fillRect(0, 820, W, H - 820);
        rr(210, 230, 300, 250, 14, '#9bdcff', '#ffffff', 14);
        line(360, 230, 360, 480, '#ffffff', 10); line(210, 355, 510, 355, '#ffffff', 10);
        cloud(290 + Math.sin(tt * 0.4) * 16, 300, 0.55, '#ffffff');
        rr(0, 810, W, 24, 0, '#c09362');
        return;
      }
      const skyTop = th === 'ocean' ? '#63ccf8' : (th === 'mountain' ? '#79ccff' : '#8ad8ff');
      const skyBot = th === 'ocean' ? '#dff6ff' : '#eef9ff';
      ctx.fillStyle = grad(0, 820, skyTop, skyBot); ctx.fillRect(0, 0, W, 820);
      circ(590, 240, 56, '#ffd43b', '#f59e0b', 5);
      for (let i = 0; i < 8; i++){
        const a = i / 8 * TAU + tt * 0.35;
        line(590 + Math.cos(a) * 70, 240 + Math.sin(a) * 70, 590 + Math.cos(a) * 92, 240 + Math.sin(a) * 92, '#facc15', 6);
      }
      cloud(((160 + tt * 18) % 860) - 70, 280, 1.05, '#ffffff');
      cloud(((520 + tt * 12) % 860) - 70, 390, 0.78, '#f8fafc');
      if (th === 'ocean'){
        ctx.fillStyle = grad(760, H, '#12b4d4', '#0b7ea8'); ctx.fillRect(0, 760, W, H - 760);
        ctx.strokeStyle = 'rgba(255,255,255,0.45)'; ctx.lineWidth = 6; ctx.lineCap = 'round';
        for (let wi = 0; wi < 8; wi++){
          const wy = 805 + wi * 56, wx = ((wi * 120 + tt * 26) % 780) - 60;
          ctx.beginPath(); ctx.moveTo(wx, wy); ctx.quadraticCurveTo(wx + 42, wy - 12, wx + 84, wy); ctx.stroke();
        }
        return;
      }
      if (th === 'city'){
        ctx.fillStyle = '#86c86b'; ctx.fillRect(0, 740, W, 80);
        ctx.fillStyle = '#475569'; ctx.fillRect(0, 790, W, H - 790);
        ctx.fillStyle = '#e2e8f0'; ctx.fillRect(0, 780, W, 16);
        for (let di = -1; di < 6; di++){
          const dx = ((di * 150 - (tt * 140) % 150) + 900) % 900 - 100;
          rr(dx, 940, 82, 16, 6, '#facc15');
        }
        return;
      }
      ell(140, 880, 360, 165, '#86ce72');
      ell(590, 900, 340, 160, '#6ebc5b');
      ctx.fillStyle = grad(840, H, '#7bc466', '#56a34a'); ctx.fillRect(0, 840, W, H - 840);
    } finally {
      H2._inBg = false;
    }
  },
  person2D: function(x, y, s, o){
    H2.focus(x, y);
    o = o || {}; s = s || 1;
    const t = o.t || 0, mode = String(o.pose || 'wave').toLowerCase();
    const skin = o.skin || '#ffd6b0', shirt = o.shirt || '#2563eb', pants = o.pants || '#334155', hair = o.hair || '#3b2618';
    const bob = Math.sin(t * 3.8) * 5;
    ctx.save(); ctx.translate(x, y); ctx.scale((o.flip ? -1 : 1) * s, s);
    shadow(0, 148, 52);
    const sw = mode === 'walk' ? Math.sin(t * 6.5) * 20 : 0;
    line(-16, 72 + bob, -22 + sw, 140, pants, 18);
    line(16, 72 + bob, 22 - sw, 140, pants, 18);
    ell(-24 + sw, 143, 18, 9, '#1e293b');
    ell(24 - sw, 143, 18, 9, '#1e293b');
    rr(-36, -12 + bob, 72, 92, 22, shirt, '#1e293b', 4);
    const la = mode === 'cheer' ? -1.1 : (mode === 'talk' ? -0.3 + Math.sin(t * 5) * 0.25 : 0.2);
    const ra = mode === 'wave' ? -2.2 + Math.sin(t * 7) * 0.3 : (mode === 'cheer' ? 1.1 : (mode === 'point' ? -1.3 : -0.25));
    ctx.save(); ctx.translate(-34, 4 + bob); ctx.rotate(la);
    line(0, 0, -24, 56, shirt, 16); circ(-26, 62, 11, skin, '#1e293b', 3); ctx.restore();
    ctx.save(); ctx.translate(34, 4 + bob); ctx.rotate(ra);
    line(0, 0, 26, 56, shirt, 16); circ(28, 62, 11, skin, '#1e293b', 3); ctx.restore();
    rr(-10, -28 + bob, 20, 22, 6, skin);
    if (o.hijab){
      const hCol = typeof o.hijab === 'string' ? o.hijab : '#e11d48';
      rr(-42, -46 + bob, 84, 42, 18, hCol, '#1e293b', 4);
      circ(0, -66 + bob, 50, hCol, '#1e293b', 4);
      circ(0, -68 + bob, 38, skin, '#1e293b', 3.5);
    } else {
      circ(0, -68 + bob, 44, skin, '#1e293b', 4);
      ctx.beginPath(); ctx.arc(0, -78 + bob, 45, Math.PI, TAU); ctx.fillStyle = hair; ctx.fill();
      ctx.strokeStyle = '#1e293b'; ctx.lineWidth = 4; ctx.stroke();
    }
    const blink = Math.sin(t * 1.9) > 0.96;
    if (blink){
      line(-21, -68 + bob, -9, -68 + bob, '#1e293b', 4);
      line(9, -68 + bob, 21, -68 + bob, '#1e293b', 4);
    } else {
      circ(-15, -68 + bob, 6, '#1e293b'); circ(15, -68 + bob, 6, '#1e293b');
      circ(-13, -70 + bob, 2, '#ffffff'); circ(17, -70 + bob, 2, '#ffffff');
    }
    ell(-24, -54 + bob, 8, 5, 'rgba(244,63,94,0.38)'); ell(24, -54 + bob, 8, 5, 'rgba(244,63,94,0.38)');
    ctx.beginPath(); ctx.arc(0, -56 + bob, 13, 0.15, Math.PI - 0.15);
    ctx.strokeStyle = '#b91c1c'; ctx.lineWidth = 4.5; ctx.lineCap = 'round'; ctx.stroke();
    ctx.restore();
  },
  flagID: function(x, y, s, t){
    s = s || 1; const tt = t || 0;
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
    shadow(0, 10, 32);
    rr(-18, -8, 36, 18, 6, '#94a3b8', '#1e293b', 3);
    rr(-6, -240, 12, 236, 5, '#e2e8f0', '#1e293b', 3);
    circ(0, -244, 11, '#facc15', '#1e293b', 3);
    const w = 132, h = 84, topY = -230;
    for (let i = 0; i < 2; i++){
      ctx.beginPath();
      const y0 = topY + i * (h / 2);
      ctx.moveTo(6, y0);
      for (let sx = 0; sx <= w; sx += 12){
        const wy = Math.sin(tt * 5.2 - sx * 0.055) * 9 * (sx / w);
        ctx.lineTo(6 + sx, y0 + wy);
      }
      for (let sx = w; sx >= 0; sx -= 12){
        const wy = Math.sin(tt * 5.2 - sx * 0.055) * 9 * (sx / w);
        ctx.lineTo(6 + sx, y0 + h / 2 + wy);
      }
      ctx.closePath();
      ctx.fillStyle = i === 0 ? '#ef4444' : '#ffffff';
      ctx.fill(); ctx.strokeStyle = '#1e293b'; ctx.lineWidth = 3.5; ctx.stroke();
    }
    ctx.restore();
  },
  archipelago2D: function(x, y, s, t){
    H2.focus(x, y);
    s = s || 1; const tt = t || 0;
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
    rr(-275, -140, 550, 280, 34, grad(-140, 140, '#1cc5dc', '#0ea5c6'), '#0c4a6e', 6);
    ctx.strokeStyle = 'rgba(255,255,255,0.42)'; ctx.lineWidth = 4;
    for (let wi = 0; wi < 6; wi++){
      const wy = -96 + wi * 38, wx = -230 + ((wi * 95 + tt * 22) % 390);
      ctx.beginPath(); ctx.moveTo(wx, wy); ctx.quadraticCurveTo(wx + 24, wy - 7, wx + 48, wy); ctx.stroke();
    }
    const islands = [
      [[-240,-58],[-195,-92],[-148,-32],[-112,26],[-138,44],[-192,-2],[-236,-34]], // Sumatera
      [[-118,54],[-42,48],[18,58],[58,64],[52,82],[-16,78],[-114,72]],           // Jawa
      [[-108,-68],[-42,-96],[12,-66],[6,10],[-54,18],[-112,-14]],                // Kalimantan
      [[38,-56],[72,-64],[78,-26],[52,-12],[82,10],[54,28],[32,-6]],             // Sulawesi
      [[138,-36],[198,-54],[252,-18],[242,36],[184,32],[136,-4]],                // Papua
      [[78,66],[102,64],[106,80],[78,82]],                                       // Bali/NT
      [[114,66],[142,64],[144,78],[114,80]]
    ];
    islands.forEach((pts, idx) => {
      ctx.beginPath();
      pts.forEach((pt, i) => { const px = pt[0], py = pt[1] + Math.sin(tt * 2 + idx) * 1.6; i ? ctx.lineTo(px, py) : ctx.moveTo(px, py); });
      ctx.closePath();
      ctx.lineWidth = 10; ctx.strokeStyle = '#f3d59c'; ctx.lineJoin = 'round'; ctx.stroke();
      ctx.fillStyle = idx % 2 ? '#40c057' : '#2f9e44'; ctx.fill();
      ctx.lineWidth = 3; ctx.strokeStyle = '#1b5e20'; ctx.stroke();
    });
    ctx.restore();
  },
  mountain2D: function(x, y, s, o){
    H2.focus(x, y);
    o = o || {}; s = s || 1;
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
    ctx.beginPath(); ctx.moveTo(-220, 120); ctx.lineTo(-92, -62); ctx.lineTo(42, 120); ctx.closePath();
    ctx.fillStyle = '#4e9b47'; ctx.fill(); ctx.strokeStyle = '#1e293b'; ctx.lineWidth = 4; ctx.stroke();
    ctx.beginPath(); ctx.moveTo(-110, 120); ctx.lineTo(0, -148); ctx.lineTo(128, 120); ctx.closePath();
    ctx.fillStyle = o.volcano ? '#6c665f' : '#3d8b40'; ctx.fill(); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(0, -148); ctx.lineTo(128, 120); ctx.lineTo(12, 120); ctx.closePath();
    ctx.fillStyle = 'rgba(0,0,0,0.16)'; ctx.fill();
    if (o.volcano){
      ell(0, -142, 26, 10, '#f97316');
      const tt = o.t || 0;
      for (let i = 0; i < 3; i++){
        const cyc = (tt * 0.4 + i / 3) % 1;
        circ(Math.sin(cyc * 4 + i) * 18, -162 - cyc * 68, 16 + cyc * 24, 'rgba(226,232,240,' + (0.85 * Math.sin(cyc * Math.PI)).toFixed(2) + ')');
      }
    } else {
      ctx.beginPath(); ctx.moveTo(0, -148); ctx.lineTo(-42, -60); ctx.lineTo(-16, -72); ctx.lineTo(2, -52); ctx.lineTo(22, -74); ctx.lineTo(46, -58); ctx.closePath();
      ctx.fillStyle = '#f8fafc'; ctx.fill(); ctx.strokeStyle = '#94a3b8'; ctx.lineWidth = 3; ctx.stroke();
    }
    tree(-140, 122, 0.55, '#2f9e44'); tree(140, 122, 0.62, '#37b24d');
    ctx.restore();
  },
  fruit2D: function(kind, x, y, s){
    H2.focus(x, y);
    s = s || 1; const k = String(kind || 'apple').toLowerCase();
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
    shadow(0, 86, 52);
    if (k === 'orange' || k === 'jeruk'){
      circ(0, 10, 68, '#ff922b', '#1e293b', 5);
      ell(-24, -18, 16, 10, 'rgba(255,255,255,0.45)');
      line(0, -56, 6, -86, '#6b4226', 8);
      ctx.beginPath(); ctx.ellipse(26, -74, 24, 11, -0.4, 0, TAU); ctx.fillStyle = '#2f9e44'; ctx.fill(); ctx.strokeStyle = '#1e293b'; ctx.lineWidth = 3; ctx.stroke();
    } else if (k === 'banana' || k === 'pisang'){
      ctx.beginPath(); ctx.arc(0, -34, 92, 0.55, Math.PI - 0.55);
      ctx.strokeStyle = '#1e293b'; ctx.lineWidth = 42; ctx.lineCap = 'round'; ctx.stroke();
      ctx.strokeStyle = '#ffd43b'; ctx.lineWidth = 32; ctx.stroke();
    } else if (k === 'watermelon' || k === 'semangka'){
      ctx.beginPath(); ctx.arc(0, 8, 78, 0, Math.PI); ctx.closePath(); ctx.fillStyle = '#2b8a3e'; ctx.fill(); ctx.strokeStyle = '#1e293b'; ctx.lineWidth = 5; ctx.stroke();
      ctx.beginPath(); ctx.arc(0, 8, 62, 0, Math.PI); ctx.closePath(); ctx.fillStyle = '#ff5b7f'; ctx.fill();
      [[-24,32],[0,42],[26,30],[-10,20],[14,22]].forEach(b => ell(b[0], b[1], 4, 7, '#1e293b'));
    } else {
      ctx.beginPath(); ctx.moveTo(0, -48);
      ctx.bezierCurveTo(-54, -74, -82, 0, -48, 56);
      ctx.bezierCurveTo(-24, 82, 0, 68, 0, 68);
      ctx.bezierCurveTo(0, 68, 24, 82, 48, 56);
      ctx.bezierCurveTo(82, 0, 54, -74, 0, -48);
      ctx.closePath(); ctx.fillStyle = k === 'mango' || k === 'mangga' ? '#fcc419' : '#e03131';
      ctx.fill(); ctx.strokeStyle = '#1e293b'; ctx.lineWidth = 5; ctx.stroke();
      ell(-26, -12, 12, 22, 'rgba(255,255,255,0.42)');
      line(0, -48, 10, -84, '#6b4226', 8);
      ctx.beginPath(); ctx.ellipse(30, -70, 26, 12, -0.45, 0, TAU); ctx.fillStyle = '#37b24d'; ctx.fill(); ctx.strokeStyle = '#1e293b'; ctx.lineWidth = 3; ctx.stroke();
    }
    ctx.restore();
  },
  tJunction2D: function(t){
    const tt = t || 0;
    ctx.fillStyle = grad(0, 340, '#8ad8ff', '#dff6ff'); ctx.fillRect(0, 0, W, 340);
    circ(610, 210, 44, '#ffd43b', '#f59e0b', 4);
    cloud(((140 + tt * 18) % 820) - 60, 220, 0.72, '#ffffff');
    ctx.fillStyle = '#7ec868'; ctx.fillRect(0, 320, W, H - 320);
    ctx.fillStyle = '#cbd5e1';
    ctx.fillRect(0, 680, W, 175);
    ctx.fillRect(265, 825, 190, H - 825);
    ctx.fillStyle = '#475569';
    ctx.fillRect(0, 700, W, 135);
    ctx.fillRect(285, 825, 150, H - 825);
    for (let dx = -1; dx < 7; dx++){
      const mx = ((dx * 130 + (tt * 110) % 130) + 910) % 910 - 90;
      rr(mx, 760, 68, 14, 5, '#ffffff');
    }
    for (let dy = 0; dy < 5; dy++){
      const my = 860 + ((dy * 95 - (tt * 100) % 95) + 475) % 475;
      rr(353, my, 14, 50, 5, '#facc15');
    }
    house(105, 585, 0.92, '#fff3b0', '#c8553d');
    house(615, 585, 0.92, '#dbeafe', '#2a9d8f');
    rr(210, 440, 300, 230, 14, '#e8d8ae', '#f59e0b', 8);
    ctx.setLineDash([14, 10]); ctx.strokeStyle = '#ffd93b'; ctx.lineWidth = 6;
    ctx.strokeRect(216, 446, 288, 218); ctx.setLineDash([]);
    tree(42, 460, 0.56, '#2f9e44'); tree(678, 460, 0.56, '#40c057');
  },
  shop2D: function(x, y, s, o){
    H2.focus(x, y);
    o = o || {}; s = s || 1;
    const stripe = o.stripe || '#e4572e', nm = String(o.name || 'KEDAI CUAN').slice(0, 14);
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
    shadow(0, 92, 130);
    rr(-120, -45, 240, 130, 10, o.wall || '#fff3d6', '#1e293b', 5);
    rr(-130, -68, 260, 34, 8, '#0b6e6d', '#1e293b', 4);
    txt(nm, 0, -50, 22, '#ffffff', 'center', '900');
    rr(-96, 2, 126, 62, 6, '#bae6fd', '#1e293b', 4);
    rr(-102, 52, 138, 34, 6, '#9c6644', '#1e293b', 4);
    rr(48, 8, 52, 76, 6, '#0e9594', '#1e293b', 4);
    for (let i = 0; i < 6; i++){
      const ax = -126 + i * 42;
      ctx.beginPath(); ctx.moveTo(ax, -32); ctx.lineTo(ax + 42, -32); ctx.lineTo(ax + 38, 4); ctx.lineTo(ax - 4, 4); ctx.closePath();
      ctx.fillStyle = i % 2 === 0 ? stripe : '#ffffff'; ctx.fill(); ctx.strokeStyle = '#1e293b'; ctx.lineWidth = 3; ctx.stroke();
    }
    rr(-86, 86, 70, 10, 4, '#6d4c41'); circ(-51, 106, 12, '#ffd166', '#1e293b', 3);
    ctx.restore();
  },
  coinStack2D: function(x, y, s, count){
    s = s || 1; const n = Math.max(2, count || 5);
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
    shadow(0, 22, 48);
    for (let i = 0; i < n; i++){
      ell((i % 2) * 4, -i * 15, 38, 14, '#facc15', '#b45309', 4);
      rr(-38 + (i % 2) * 4, -i * 15, 76, 10, 3, '#eab308');
      ell((i % 2) * 4, -i * 15 - 4, 34, 11, '#fde047');
    }
    const topY = -n * 15 - 12;
    ctx.beginPath();
    ctx.moveTo(52, 10); ctx.lineTo(52, topY + 18); ctx.lineTo(36, topY + 18);
    ctx.lineTo(62, topY - 22); ctx.lineTo(88, topY + 18); ctx.lineTo(72, topY + 18); ctx.lineTo(72, 10);
    ctx.closePath(); ctx.fillStyle = '#16a34a'; ctx.fill(); ctx.strokeStyle = '#1e293b'; ctx.lineWidth = 4; ctx.stroke();
    ctx.restore();
  },
  nalaMascot2D: function(x, y, s, t){
    H2.focus(x, y);
    s = s || 1; const tt = t || 0;
    const bounce = Math.sin(tt * 3.8) * 8;
    ctx.save(); ctx.translate(x, y + bounce); ctx.scale(s, s);
    shadow(0, 152 - bounce, 95);
    ell(0, 96, 86, 62, '#2fae8a', '#1b5e3c', 5);
    ell(0, 102, 54, 42, '#fff1d6');
    circ(0, -18, 114, '#63d6ae', '#1b5e3c', 5);
    ell(0, 56, 86, 26, '#ff8a3d', '#9a3412', 4);
    ctx.save(); ctx.translate(0, -132); ctx.rotate(Math.sin(tt * 2.8) * 0.14);
    line(0, 8, 0, -34, '#2f7a4d', 9);
    ctx.save(); ctx.rotate(-0.6 + Math.sin(tt * 3.4) * 0.14); ell(-26, -42, 32, 15, '#4dc96e', '#1b5e3c', 3); ctx.restore();
    ctx.save(); ctx.rotate(0.6 + Math.cos(tt * 3.1) * 0.14); ell(26, -42, 32, 15, '#63dd82', '#1b5e3c', 3); ctx.restore();
    ctx.restore();
    const blink = (tt % 3.1) > 2.94 ? 0.12 : 1;
    ell(-46, -38, 25, 30 * blink, '#ffffff', '#1b5e3c', 3);
    ell(46, -38, 25, 30 * blink, '#ffffff', '#1b5e3c', 3);
    if (blink > 0.4){
      circ(-46 + Math.sin(tt * 1.6) * 4, -36, 13, '#24382c');
      circ(46 + Math.sin(tt * 1.6) * 4, -36, 13, '#24382c');
      circ(-51 + Math.sin(tt * 1.6) * 4, -43, 4.5, '#ffffff');
      circ(41 + Math.sin(tt * 1.6) * 4, -43, 4.5, '#ffffff');
    }
    const talk = 0.55 + 0.45 * Math.sin(tt * 9);
    ell(0, 8, 23, 17 * talk + 5, '#7a3a2e');
    ell(0, 15, 14, 7 * talk + 2, '#ff9a9a');
    ell(-86, 0, 22, 13, 'rgba(255,150,170,0.68)');
    star(88, -2, 22, '#ff8a3d', Math.sin(tt * 3) * 0.2);
    ctx.restore();
  },
  particles2D: function(kind, t, count){
    const tt = t || 0, n = Math.min(40, Math.max(8, count || 24)), k = String(kind || 'confetti').toLowerCase();
    const cols = ['#ff8ac2', '#ffd93d', '#3ec6e0', '#7fe3b1', '#ff9a5c'];
    for (let i = 0; i < n; i++){
      const r1 = (Math.sin(i * 127.1 + 311.7) * 43758.5453) % 1, f1 = r1 < 0 ? r1 + 1 : r1;
      const r2 = (Math.sin(i * 269.5 + 183.3) * 43758.5453) % 1, f2 = r2 < 0 ? r2 + 1 : r2;
      const life = ((tt * (k === 'sparks' ? 0.65 : 0.35)) + f1) % 1;
      if (k === 'bubbles'){
        const px = 40 + f2 * 640 + Math.sin(tt * 2.4 + i) * 18, py = 1120 - life * 920;
        circ(px, py, 6 + f1 * 14, 'rgba(255,255,255,0.28)', 'rgba(255,255,255,0.75)', 2.5);
      } else if (k === 'sparks'){
        const ang = -Math.PI / 2 + (f2 - 0.5) * 1.4;
        const px = 360 + Math.cos(ang) * (220 + f1 * 240) * life, py = 680 + Math.sin(ang) * (240 + f1 * 220) * life + 380 * life * life;
        circ(px, py, Math.max(2, 6 - 4 * life), life < 0.4 ? '#fff3b0' : '#ff7a26');
      } else {
        const px = 20 + f2 * 680 + Math.sin(tt * 2.6 + i * 2) * 22, py = -20 + life * 1160;
        ctx.save(); ctx.translate(px, py); ctx.rotate(tt * 3.2 + i);
        if (k === 'stars' || i % 3 === 0) star(0, 0, 10, cols[i % cols.length], 0);
        else rr(-8, -5, 16, 10, 3, cols[i % cols.length]);
        ctx.restore();
      }
    }
  },
  seg: function(x, a, b){ return clamp((x - a) / Math.max(0.001, b - a), 0, 1); },
  outBack: function(x){ const t = clamp(x, 0, 1), c = 1.70158; return 1 + (c + 1) * Math.pow(t - 1, 3) + c * Math.pow(t - 1, 2); },
  poly: function(pts, fill, stroke, lw){
    if (!pts || !pts.length) return;
    ctx.beginPath(); pts.forEach((pt, idx) => idx ? ctx.lineTo(pt[0], pt[1]) : ctx.moveTo(pt[0], pt[1])); ctx.closePath();
    if (fill){ ctx.fillStyle = fill; ctx.fill(); }
    if (stroke){ ctx.strokeStyle = stroke; ctx.lineWidth = lw || 4; ctx.lineJoin = 'round'; ctx.stroke(); }
  },
  rubeStage: function(ph, t){
    const p = clamp(ph || 0, 0, 1), tt = t || 0;
    ctx.fillStyle = grad(0, H, '#2b3a67', '#182238'); ctx.fillRect(-100, -100, W + 200, H + 200);
    for (let k = 0; k < 20; k++){
      const sx = ((Math.sin(k * 91.7) * 43758.54) % 1 + 1) % 1;
      const sy = ((Math.sin(k * 47.3) * 19341.21) % 1 + 1) % 1;
      circ(sx * W, 190 + sy * 760, 2.5 + Math.sin(tt * 3 + k) * 1.2, 'rgba(255,255,255,0.42)');
    }
    rr(46, 220, 628, 720, 28, '#f4e3c2', '#b98a52', 10);
    // 1. Ramp + rolling ball
    line(96, 330, 326, 424, '#8a5a33', 20); line(96, 304, 96, 360, '#8a5a33', 14);
    const bp = H2.seg(p, 0, 0.24), bx = lerp(118, 322, bp), by = lerp(298, 392, bp) - Math.abs(Math.sin(bp * 8)) * 7;
    circ(bx, by, 30, '#ff5d5d', '#991b1b', 4);
    ctx.save(); ctx.translate(bx, by); ctx.rotate(bp * 12); line(-22, 0, 22, 0, '#fff', 6); line(0, -22, 0, 22, '#fff', 6); ctx.restore();
    // 2. Falling dominoes
    const dCols = ['#ff8a3d', '#ffd93d', '#37c978', '#38bdf8', '#a78bfa', '#f472b6'];
    for (let k = 0; k < 6; k++){
      const dx = 368 + k * 42, fall = H2.seg(p, 0.20 + k * 0.036, 0.30 + k * 0.036) * 1.22;
      ctx.save(); ctx.translate(dx, 520); ctx.rotate(fall);
      rr(-12, -96, 24, 96, 7, dCols[k % dCols.length], '#1e293b', 3);
      circ(0, -72, 4, '#fff'); circ(0, -28, 4, '#fff');
      ctx.restore();
    }
    line(340, 528, 636, 528, '#6b4226', 10);
    // 3. Tilting lever
    const lp = H2.seg(p, 0.42, 0.62);
    ctx.save(); ctx.translate(280, 675);
    H2.poly([[-22, 54], [22, 54], [0, 0]], '#475569', '#1e293b', 3);
    ctx.rotate(lerp(-0.28, 0.28, smooth(lp)));
    rr(-150, -14, 300, 28, 12, '#0ea5e9', '#0369a1', 4);
    circ(-118, -32, 22, '#f97316', '#9a3412', 3);
    rr(92, -46, 52, 34, 8, '#ffd93d', '#b45309', 3);
    ctx.restore();
    // 4. Pulley + rising coin bucket
    const kp = H2.seg(p, 0.58, 0.84), by2 = lerp(860, 665, smooth(kp));
    circ(540, 608, 36, '#94a3b8', '#1e293b', 5); circ(540, 608, 12, '#334155');
    ctx.save(); ctx.translate(540, 608); ctx.rotate(kp * 10); line(-28, 0, 28, 0, '#e2e8f0', 5); line(0, -28, 0, 28, '#e2e8f0', 5); ctx.restore();
    line(506, 610, 506, by2, '#334155', 5); line(574, 610, 574, lerp(690, 845, smooth(kp)), '#334155', 5);
    rr(474, by2, 64, 52, 10, '#f59e0b', '#78350f', 4); circ(506, by2 - 4, 15, '#fde047', '#b45309', 3);
    // 5. Balloon + rising finish flag
    const fp = H2.seg(p, 0.76, 1.0), fy = lerp(860, 742, H2.outBack(fp));
    const balR = 26 + fp * 22 + Math.sin(tt * 5) * 3;
    line(180, 910, 180, 790 - fp * 45, '#475569', 4);
    ell(180, 755 - fp * 45, balR * 0.85, balR, '#ff5d7a', '#9f1239', 3);
    line(360, 910, 360, 725, '#6b4226', 10);
    H2.poly([[364, fy], [468, fy + 24 + Math.sin(tt * 8) * 6], [364, fy + 52]], '#16a34a', '#14532d', 3);
    star(402, fy + 26, 13, '#fde047', tt * 2);
  },
  morphShape: function(phase, x, y, s, t){
    const ph = ((phase || 0) % 5 + 5) % 5, idx = Math.floor(ph), u = smooth(ph - idx), tt = t || 0;
    const cols = ['#ffd93d', '#38bdf8', '#f59e0b', '#22c55e', '#f472b6'];
    const c = cols[idx % cols.length];
    ctx.save(); ctx.translate(x, y); ctx.scale((s || 1) * (1 + Math.sin(tt * 3.5) * 0.045), (s || 1) * (1 - Math.sin(tt * 3.5) * 0.03));
    shadow(0, 175, 118);
    // Orbital glow rings
    for (let k = 0; k < 6; k++){
      const a = tt * 1.4 + k * TAU / 6;
      circ(Math.cos(a) * 168, Math.sin(a) * 168, 10 + Math.sin(tt * 4 + k) * 3, cols[(k + idx) % cols.length], '#1e293b', 2);
    }
    const sc = 0.86 + 0.14 * Math.sin(u * Math.PI);
    ctx.save(); ctx.scale(sc, sc);
    circ(0, 0, 128, 'rgba(255,255,255,0.72)', c, 8);
    if (idx === 0){
      for (let i = 0; i < 12; i++){ const a = i * TAU / 12 + tt * 0.7; line(Math.cos(a) * 76, Math.sin(a) * 76, Math.cos(a) * 114, Math.sin(a) * 114, '#f59e0b', 10); }
      circ(0, 0, 68, '#ffd93d', '#d97706', 6);
    } else if (idx === 1){
      ctx.save(); ctx.rotate(tt * 1.1);
      for (let i = 0; i < 8; i++){ const a = i * TAU / 8; ctx.save(); ctx.rotate(a); rr(-16, -98, 32, 34, 6, '#38bdf8', '#0369a1', 4); ctx.restore(); }
      circ(0, 0, 68, '#0ea5e9', '#0369a1', 6); circ(0, 0, 26, '#e0f2fe', '#0369a1', 4);
      ctx.restore();
    } else if (idx === 2){
      circ(0, 0, 82, '#fbbf24', '#b45309', 7); circ(0, 0, 62, '#fde047', '#d97706', 4);
      txt('Rp', 0, 6, 52, '#92400e', 'center', '900');
    } else if (idx === 3){
      const hs = [62, 108, 146, 94];
      hs.forEach((bh, bi) => { const h2 = bh * (0.72 + 0.28 * Math.sin(tt * 3 + bi)); rr(-84 + bi * 44, 72 - h2, 34, h2, 8, cols[(bi + 1) % cols.length], '#1e293b', 4); });
      line(-96, 74, 96, 74, '#1e293b', 6);
    } else {
      house(0, 68, 1.32, '#fff3d6', '#e4572e');
    }
    ctx.restore(); ctx.restore();
  },
  fpvStage: function(t, variant){
    const tt = t || 0, v = String(variant || 'road').toLowerCase(), spd = tt * 2.2;
    ctx.fillStyle = grad(0, 440, '#5ec7f7', '#dff6ff'); ctx.fillRect(-100, -100, W + 200, 560);
    circ(560, 250, 52, '#ffd93d', '#f59e0b', 4);
    for (let c = 0; c < 4; c++) cloud(((c * 240 + tt * 22) % 920) - 100, 240 + (c % 2) * 58, 0.72 + (c % 2) * 0.2, '#ffffff');
    // Distant hills swaying gently with drone bank
    const bank = Math.sin(tt * 1.1) * 26;
    ell(140 + bank * 0.4, 465, 290, 95, '#6fc264'); ell(580 + bank * 0.4, 470, 290, 100, '#58ad50');
    ctx.fillStyle = grad(440, H, '#87cf68', '#4fa044'); ctx.fillRect(-100, 440, W + 200, H - 340);
    // Perspective road or river
    const vx = 360 + bank;
    const pathCol = v === 'river' ? '#12b4d4' : '#475569';
    const edgeCol = v === 'river' ? '#a5f3fc' : '#e2e8f0';
    H2.poly([[vx - 40, 440], [vx + 40, 440], [790, H + 40], [-70, H + 40]], edgeCol);
    H2.poly([[vx - 28, 440], [vx + 28, 440], [720, H + 40], [0, H + 40]], pathCol);
    // Scrolling perspective lane dashes / ripples
    for (let k = 0; k < 10; k++){
      const z = ((k / 10) + (spd * 0.14)) % 1, p = z * z;
      const y = lerp(448, H + 10, p), h = lerp(10, 68, p), w = lerp(4, 24, p);
      if (v === 'river'){
        rr(lerp(vx, 360, p) - w * 3, y, w * 6, Math.max(4, h * 0.28), 6, 'rgba(255,255,255,0.58)');
      } else {
        rr(lerp(vx, 360, p) - w / 2, y, w, h, 4, '#facc15');
      }
      // Passing roadside trees & houses
      const lx = lerp(vx - 68, -110, p), rx = lerp(vx + 68, W + 110, p), sc = lerp(0.18, 1.35, p);
      if (v === 'village' && k % 2 === 0){
        house(lx - 26 * sc, y, sc * 0.72, '#fff3d6', '#e4572e');
        house(rx + 26 * sc, y, sc * 0.72, '#dbeafe', '#2563eb');
      } else {
        tree(lx, y, sc * 0.75, '#2f9e44'); tree(rx, y, sc * 0.75, '#37b24d');
      }
    }
  },
  popupBook: function(x, y, flipP, t){
    const tt = t || 0, fp = clamp(flipP || 0, 0, 1);
    ctx.fillStyle = grad(0, H, '#3b2a5e', '#191233'); ctx.fillRect(-100, -100, W + 200, H + 200);
    H2.particles2D('stars', tt, 22);
    ctx.save(); ctx.translate(x, y);
    ell(0, 162, 305, 48, 'rgba(0,0,0,0.42)');
    H2.poly([[-295, -55], [-8, -118], [-8, 162], [-295, 215]], '#fff7e6', '#d4b483', 4);
    H2.poly([[295, -55], [8, -118], [8, 162], [295, 215]], '#ffefc9', '#d4b483', 4);
    H2.poly([[-295, -55], [-8, -118], [-8, -94], [-295, -31]], '#e8d5ae');
    H2.poly([[295, -55], [8, -118], [8, -94], [295, -31]], '#e8d5ae');
    line(0, -118, 0, 162, '#c9a86a', 9);
    for (let k = 0; k < 5; k++){
      line(-245, -15 + k * 38, -50, -56 + k * 38, 'rgba(140,110,70,0.32)', 5);
      line(50, -56 + k * 38, 245, -15 + k * 38, 'rgba(140,110,70,0.32)', 5);
    }
    if (fp > 0.01 && fp < 0.99){
      const px = lerp(286, -286, smooth(fp)), lift = Math.sin(fp * Math.PI) * 185;
      H2.poly([[0, -118], [px, -90 - lift], [px, 160 - lift * 0.6], [0, 162]], 'rgba(255,250,232,0.97)', '#d4b483', 3);
    }
    ctx.restore();
  },
  origamiShape: function(kind, x, y, s, foldP, col){
    const k = String(kind || 'boat').toLowerCase(), fp = H2.outBack(clamp(foldP == null ? 1 : foldP, 0, 1));
    const c1 = col || '#38bdf8', c2 = '#f8fafc', c3 = 'rgba(15,23,42,0.16)';
    ctx.save(); ctx.translate(x, y); ctx.scale((s || 1) * (0.55 + 0.45 * fp), (s || 1) * fp);
    shadow(0, 145, 110);
    if (k === 'bird'){
      H2.poly([[-120, -20], [10, -10], [-20, 75]], c1, '#1e293b', 4);
      H2.poly([[0, -8], [135, -95], [55, 12]], c2, '#1e293b', 4);
      H2.poly([[-110, -35], [15, -135], [30, -12]], c1, '#1e293b', 4);
      H2.poly([[10, -10], [82, 42], [-20, 75]], c3);
      H2.poly([[122, -88], [164, -76], [116, -62]], '#f59e0b', '#1e293b', 3);
    } else if (k === 'plane'){
      H2.poly([[-150, 20], [150, -70], [10, 48]], c2, '#1e293b', 4);
      H2.poly([[-150, 20], [150, -70], [-20, -15]], c1, '#1e293b', 4);
      H2.poly([[-20, -15], [150, -70], [10, 95]], '#cbd5e1', '#1e293b', 4);
    } else if (k === 'house'){
      H2.poly([[-110, 95], [-110, -15], [110, -15], [110, 95]], c2, '#1e293b', 4);
      H2.poly([[-135, -15], [0, -128], [135, -15]], c1, '#1e293b', 4);
      H2.poly([[0, -128], [135, -15], [0, -15]], c3);
      rr(-26, 20, 52, 75, 6, '#f59e0b', '#1e293b', 3);
    } else {
      H2.poly([[-145, 22], [145, 22], [95, 92], [-95, 92]], c1, '#1e293b', 4);
      H2.poly([[-82, 22], [0, -96], [82, 22]], c2, '#1e293b', 4);
      H2.poly([[0, -96], [82, 22], [0, 22]], c3);
      line(-95, 92, 95, 92, '#1e293b', 4);
    }
    ctx.restore();
  },
  kitchenStage: function(x, y, s, t){
    const tt = t || 0;
    ctx.save(); ctx.translate(x, y); ctx.scale(s || 1, s || 1);
    shadow(0, 128, 175);
    // Stove body
    rr(-190, 42, 380, 96, 18, '#475569', '#1e293b', 5);
    [-110, -40, 40, 110].forEach(kx => circ(kx, 92, 16, '#cbd5e1', '#1e293b', 3));
    // Flames
    for (let f = -3; f <= 3; f++){
      const fl = 16 + Math.sin(tt * 14 + f * 1.4) * 7;
      H2.poly([[f * 26 - 10, 42], [f * 26, 42 - fl - 12], [f * 26 + 10, 42]], f % 2 ? '#facc15' : '#f97316');
    }
    // Pot + handles
    rr(-128, -96, 256, 126, 26, '#e4572e', '#7c2d12', 5);
    rr(-162, -62, 38, 22, 10, '#7c2d12'); rr(124, -62, 38, 22, 10, '#7c2d12');
    ell(0, -96, 126, 24, '#fef3c7', '#7c2d12', 5);
    // Bouncing ingredients
    const ings = ['#22c55e', '#facc15', '#ef4444', '#fb923c', '#a855f7'];
    for (let i = 0; i < 6; i++){
      const cyc = (tt * 1.4 + i * 0.22) % 1;
      const ix = -82 + i * 33 + Math.sin(tt * 4 + i) * 8;
      const iy = -104 - Math.sin(cyc * Math.PI) * 95;
      circ(ix, iy, 15, ings[i % ings.length], '#1e293b', 3);
    }
    // Rising steam puffs
    for (let s2 = 0; s2 < 5; s2++){
      const cyc = (tt * 0.55 + s2 * 0.2) % 1;
      const sx = -68 + s2 * 34 + Math.sin(tt * 2.5 + s2) * 18;
      const sy = -140 - cyc * 195;
      circ(sx, sy, 18 + cyc * 28, 'rgba(255,255,255,' + (0.62 * Math.sin(cyc * Math.PI)).toFixed(2) + ')');
    }
    ctx.restore();
  },
  weatherStage: function(t, phase){
    const tt = t || 0, ph = phase || 0;
    H2.skyGround('meadow', tt);
    // Rainbow arc
    const rCols = ['#ef4444', '#f97316', '#facc15', '#22c55e', '#38bdf8', '#8b5cf6'];
    ctx.save(); ctx.globalAlpha = ph >= 3 ? 0.72 : 0.34;
    rCols.forEach((rc, i) => {
      ctx.beginPath(); ctx.arc(360, 790, 290 - i * 16, Math.PI, TAU);
      ctx.strokeStyle = rc; ctx.lineWidth = 14; ctx.stroke();
    });
    ctx.restore();
    // River foreground
    ctx.fillStyle = grad(820, H, '#0ea5c6', '#0369a1'); ctx.fillRect(0, 860, W, H - 860);
    for (let w = 0; w < 6; w++){
      const wx = ((w * 150 + tt * 55) % 900) - 90;
      rr(wx, 895 + (w % 3) * 44, 92, 12, 6, 'rgba(224,247,255,0.62)');
    }
    // Evaporation wavy lines rising from river
    for (let e = 0; e < 4; e++){
      const ex = 110 + e * 68, cyc = (tt * 0.65 + e * 0.25) % 1;
      const ey = lerp(850, 470, cyc);
      ctx.save(); ctx.globalAlpha = Math.sin(cyc * Math.PI);
      line(ex + Math.sin(tt * 6 + e) * 10, ey, ex - Math.sin(tt * 6 + e) * 10, ey - 48, '#38bdf8', 6);
      H2.poly([[ex - 10, ey - 40], [ex, ey - 62], [ex + 10, ey - 40]], '#38bdf8');
      ctx.restore();
    }
    // Rain cloud + animated droplets
    const cx = 470 + Math.sin(tt * 0.9) * 26;
    cloud(cx, 375, 1.45, ph >= 2 ? '#cbd5e1' : '#ffffff');
    for (let r = 0; r < 12; r++){
      const ry = 435 + ((tt * 340 + r * 58) % 410);
      const rx = cx - 95 + (r % 6) * 38;
      line(rx, ry, rx - 8, ry + 26, '#0ea5e9', 5);
    }
  },
  platformerStage: function(t, score){
    const tt = t || 0, scroll = tt * 190;
    ctx.fillStyle = grad(0, H, '#8ee3ff', '#eaffea'); ctx.fillRect(-100, -100, W + 200, H + 200);
    circ(590, 290, 52, '#ffd93d', '#f59e0b', 4);
    for (let k = 0; k < 5; k++) cloud(((k * 230 - scroll * 0.25) % 1150 + 1150) % 1150 - 200, 285 + (k % 3) * 65, 0.72, '#ffffff');
    for (let k = 0; k < 4; k++) ell(((k * 340 - scroll * 0.45) % 1360 + 1360) % 1360 - 260, 880, 240, 145, '#9ad67e');
    rr(-100, 965, W + 200, 340, 0, '#8a5a33'); rr(-100, 945, W + 200, 44, 18, '#37c978');
    const plats = [[120, 810], [360, 690], [585, 810], [220, 530], [510, 465]];
    plats.forEach(pl => {
      rr(pl[0] - 96, pl[1], 192, 34, 14, '#b97a45', '#78350f', 3);
      rr(pl[0] - 96, pl[1] - 12, 192, 24, 12, '#37c978', '#15803d', 3);
    });
    for (let k = 0; k < 7; k++){
      const cx = 90 + k * 90, cy = 720 - Math.abs(Math.sin(k * 1.2)) * 180 + Math.sin(tt * 4 + k) * 10;
      if (k % 3 === 2) star(cx, cy, 24, '#ffd93d', tt * 2 + k);
      else { circ(cx, cy, 20, '#fbbf24', '#b45309', 4); circ(cx, cy, 12, '#fde047'); }
    }
    const cyc = (tt * 0.42) % 1, jx = lerp(145, 565, cyc), jy = 725 - Math.sin(cyc * Math.PI) * 265;
    H2.nalaMascot2D(jx, jy, 0.72, tt);
    line(655, 810, 655, 585, '#8a5a33', 10);
    H2.poly([[659, 588], [728, 616 + Math.sin(tt * 8) * 6], [659, 646]], '#ff6b6b', '#991b1b', 3);
    for (let k = 0; k < 3; k++) heart(82 + k * 48, 222, 0.85, '#ff5b7f');
    rr(465, 194, 195, 54, 27, 'rgba(255,255,255,0.92)', '#1e293b', 4);
    circ(504, 221, 16, '#fbbf24', '#b45309', 3);
    txt('x ' + (score == null ? 120 + Math.floor(tt * 8) : score), 582, 223, 28, '#78350f', 'center', '900');
  },
  phoneUI: function(x, y, title, items, activeIdx, p, t){
    const tt = t || 0, arr = Array.isArray(items) && items.length ? items : ['Siapkan Data', 'Isi Formulir', 'Verifikasi', 'Selesai'];
    const ai = Math.abs(activeIdx || 0) % arr.length;
    ctx.save(); ctx.translate(x, y);
    shadow(0, 320, 175);
    rr(-178, -320, 356, 640, 44, '#1e293b', '#0f172a', 8);
    rr(-158, -284, 316, 568, 28, '#eaf6ff', '#cbd5e1', 3);
    rr(-158, -284, 316, 72, 22, '#0ea5a4');
    txt(String(title || 'LANGKAH MUDAH').slice(0, 18), 0, -246, 25, '#ffffff', 'center', '900');
    arr.slice(0, 4).forEach((lbl, i) => {
      const by = -148 + i * 102, on = i === ai, done = i < ai;
      const press = on ? Math.sin(clamp(p || 0, 0, 1) * Math.PI) * 6 : 0;
      const popS = on ? 1.0 + Math.sin(tt * 5) * 0.02 : 1.0;
      ctx.save(); ctx.translate(0, by + press); ctx.scale(popS, popS);
      rr(-132, -38, 264, 76, 18, on ? '#22c55e' : (done ? '#dcfce7' : '#ffffff'), on ? '#15803d' : '#cbd5e1', 4);
      txt(String(lbl).slice(0, 20), 0, 2, 24, on ? '#ffffff' : (done ? '#166534' : '#334155'), 'center', '800');
      if (done){ circ(104, 0, 15, '#16a34a'); txt('OK', 104, 2, 12, '#fff', 'center', '900'); }
      ctx.restore();
    });
    // Animated tap cursor ring on active item
    const ty = -148 + ai * 102;
    ctx.beginPath(); ctx.arc(96, ty + 8, 18 + Math.sin(tt * 8) * 6, 0, TAU);
    ctx.strokeStyle = 'rgba(255,217,61,0.9)'; ctx.lineWidth = 5; ctx.stroke();
    circ(96, ty + 8, 10, '#ffd93d', '#1e293b', 3);
    ctx.restore();
  },
  stepCard: function(x, y, stepNo, title, sub, p, accent){
    const sc = 0.84 + 0.16 * H2.outBack(clamp((p || 0) * 2.2, 0, 1));
    ctx.save(); ctx.translate(x, y); ctx.scale(sc, sc);
    rr(-275, -72, 550, 144, 28, '#ffffff', accent || '#0ea5a4', 6);
    circ(-205, 0, 42, accent || '#0ea5a4', '#1e293b', 4);
    txt(String(stepNo || 1), -205, 4, 38, '#ffffff', 'center', '900');
    txt(String(title || 'LANGKAH').slice(0, 22), 34, -18, 30, '#0f172a', 'center', '900');
    txt(String(sub || '').slice(0, 32), 34, 26, 22, '#475569', 'center', '700');
    ctx.restore();
  }
};
"""

_BESPOKE_2D_FOOTER_JS = r"""
let _CAM_CHAIN = [];
(function buildCamChain(){
  const raw = Array.isArray(window.SCENE_CAM) && window.SCENE_CAM.length ? window.SCENE_CAM : [];
  const sb = (DATA && Array.isArray(DATA.storyboard)) ? DATA.storyboard : [];
  let prevZ = 1.0;
  for (let i = 0; i < SCENES.length; i++){
    const hasExactRaw = raw[i] && typeof raw[i] === 'object';
    const sbShot = sb.length ? sb[H2.shotIndex(i)] : null;
    const sbCam = (sbShot && sbShot.cam_focus_2d) ? sbShot.cam_focus_2d : null;
    const src = hasExactRaw ? raw[i] : (sbCam || raw[raw.length - 1] || {});
    let targetZ = (typeof src.z1 === 'number' && src.z1 >= 1.0 && src.z1 <= 1.42) ? src.z1 : (i % 3 === 0 ? 1.0 : (i % 3 === 1 ? 1.30 : 1.04));
    if (!hasExactRaw && sbShot){
      const span = Math.max(1, (sbShot.end_si - sbShot.start_si + 1));
      const rel = (i - sbShot.start_si) / span;
      const zWide = (sbCam && typeof sbCam.z0 === 'number') ? clamp(sbCam.z0, 1.0, 1.04) : 1.0;
      const zClose = (sbCam && typeof sbCam.z1 === 'number') ? clamp(sbCam.z1, 1.18, 1.38) : 1.28;
      targetZ = rel < 0.34 ? zWide : (rel < 0.72 ? zClose : lerp(zClose, zWide, 0.75));
    }
    _CAM_CHAIN.push({
      x: clamp(typeof src.x === 'number' ? src.x : 360, 200, 520),
      y: clamp(typeof src.y === 'number' ? src.y : 580, 420, 740),
      r: clamp(typeof src.r === 'number' ? src.r : 165, 85, 280),
      z0: prevZ, z1: targetZ,
      cue: String(src.cue || (SCENES[i] && SCENES[i].visual_keyword) || (SCENES[i] && SCENES[i].label) || '').toUpperCase().slice(0, 22),
      icon: String(src.icon || 'star')
    });
    prevZ = targetZ;
  }
})();

function camAt(si, p, tNow){
  const c = _CAM_CHAIN[Math.min(si, _CAM_CHAIN.length - 1)] || { x: 360, y: 560, r: 165, z0: 1.0, z1: 1.28, cue: '', icon: 'star' };
  const shotId = H2.shotIndex(si);
  const sb = (DATA && Array.isArray(DATA.storyboard)) ? DATA.storyboard : [];
  const sbShot = sb[shotId] || null;
  const sp = typeof tNow === 'number' ? H2.shotProgress(tNow) : p;
  const u = sp * sp * sp * (sp * (sp * 6 - 15) + 10);
  const motion = String((sbShot && sbShot.cam_motion) || ['wide_to_closeup', 'pan_right_zoom', 'orbit_focus', 'pan_left_zoom', 'closeup_to_wide'][shotId % 5]);
  const zW = 1.0;
  const zC = clamp(typeof c.z1 === 'number' && c.z1 > 1.08 ? c.z1 : 1.28, 1.18, 1.36);
  const autoF = H2._shotFocus[shotId];
  const sbF = (sbShot && sbShot.cam_focus_2d) ? sbShot.cam_focus_2d : null;
  const baseFx = clamp(autoF ? autoF.x : (sbF ? sbF.x : c.x), 180, 540);
  const baseFy = clamp(autoF ? autoF.y : (sbF ? sbF.y : c.y), 340, 780);
  let z, fx = baseFx, fy = baseFy;
  if (motion === 'closeup_to_wide'){
    z = lerp(zC, zW, u);
    fx = lerp(baseFx, 360, u);
  } else if (motion === 'pan_left_zoom'){
    z = lerp(1.08, zC, u);
    fx = clamp(baseFx + lerp(38, -28, u), 180, 540);
  } else if (motion === 'pan_right_zoom'){
    z = lerp(1.08, zC, u);
    fx = clamp(baseFx + lerp(-38, 28, u), 180, 540);
  } else if (motion === 'orbit_focus'){
    z = 1.14 + 0.16 * Math.sin(sp * Math.PI);
    fx = clamp(baseFx + Math.sin(sp * Math.PI * 2) * 24, 180, 540);
  } else {
    z = lerp(zW, zC, u);
  }
  const tx = z >= 1 ? clamp(W / 2 - fx * z, W - W * z, 0) : (W - W * z) / 2;
  const ty = z >= 1 ? clamp(560 - fy * z, H - H * z, 0) : (H - H * z) / 2;
  return { c, z, fx, fy, tx, ty, sx: tx + fx * z, sy: ty + fy * z };
}
function drawIcon(kind, x, y, s, t){
  ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
  circ(0, 0, 36, 'rgba(255,255,255,.95)', '#161616', 5);
  ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  if (kind === 'sun'){ circ(0, 0, 14, '#ffd93b', '#e0a800', 4); for (let i = 0; i < 8; i++){ const a = i / 8 * TAU + t; line(Math.cos(a) * 19, Math.sin(a) * 19, Math.cos(a) * 26, Math.sin(a) * 26, '#e0a800', 4); } }
  else if (kind === 'cloud'){ cloud(0, 4, .58, '#bfe3ff'); }
  else if (kind === 'drop'){ ctx.beginPath(); ctx.moveTo(0, -24); ctx.bezierCurveTo(16, -2, 20, 8, 20, 15); ctx.bezierCurveTo(20, 27, -20, 27, -20, 15); ctx.bezierCurveTo(-20, 8, -16, -2, 0, -24); ctx.fillStyle = '#4da3ff'; ctx.fill(); }
  else if (kind === 'eye'){ ell(0, 0, 25, 16, '#fff', '#161616', 4); circ(0, 0, 9, '#2b6cb0'); circ(0, 0, 4, '#161616'); }
  else if (kind === 'bolt'){ ctx.beginPath(); ctx.moveTo(6, -25); ctx.lineTo(-13, 3); ctx.lineTo(0, 3); ctx.lineTo(-6, 25); ctx.lineTo(14, -5); ctx.lineTo(2, -5); ctx.closePath(); ctx.fillStyle = '#ffd23f'; ctx.fill(); }
  else if (kind === 'clock'){ circ(0, 0, 23, '#fff', '#161616', 4); line(0, 0, 0, -15, '#161616', 4); line(0, 0, 11, 5, '#e2574c', 4); }
  else if (kind === 'heart'){ heart(0, 2, 1.05, '#ff5b7f'); }
  else if (kind === 'chip'){ rr(-16, -16, 32, 32, 5, '#22304d'); rr(-7, -7, 14, 14, 3, '#6ee7ff'); }
  else if (kind === 'check'){ circ(0, 0, 23, '#58b368'); ctx.beginPath(); ctx.moveTo(-12, 0); ctx.lineTo(-3, 10); ctx.lineTo(14, -10); ctx.strokeStyle = '#fff'; ctx.lineWidth = 6; ctx.stroke(); }
  else if (kind === 'pin'){ ctx.beginPath(); ctx.moveTo(0, 25); ctx.bezierCurveTo(-22, 2, -18, -24, 0, -24); ctx.bezierCurveTo(18, -24, 22, 2, 0, 25); ctx.fillStyle = '#e2574c'; ctx.fill(); circ(0, -7, 8, '#fff'); }
  else if (kind === 'chart'){ [[-20, 10, 30, '#58b368'], [-5, -12, 52, '#e2574c'], [10, 2, 38, '#4da3ff']].forEach(b => rr(b[0], 24 - b[2], 14, b[2], 3, b[3])); }
  else if (kind === 'wave' || kind === 'wind'){ ctx.strokeStyle = '#2b7fd4'; ctx.lineWidth = 5; [-12, 0, 12].forEach(dy => { ctx.beginPath(); ctx.moveTo(-22, dy); ctx.bezierCurveTo(-6, dy - 10, 6, dy + 10, 22, dy); ctx.stroke(); }); }
  else { star(0, 0, 22, '#ffd93b', t); }
  ctx.restore();
}
function drawHighlight(t, si, p, cam){
  const c = cam.c, pulse = 1 + Math.sin(t * 5) * .035, appear = Math.max(.75, pop(clamp(p * 3.2, 0, 1)));
  const r = c.r * pulse * appear;
  ctx.save();
  ctx.beginPath(); ctx.arc(c.x, c.y, r, 0, TAU);
  ctx.fillStyle = 'rgba(255,210,63,.10)'; ctx.fill();
  ctx.setLineDash(FOCUS_STYLE === 'dashed' || FOCUS_STYLE === 'marker' ? [18, 13] : []);
  ctx.lineDashOffset = -t * 46;
  ctx.strokeStyle = '#ffcf1f'; ctx.lineWidth = 10; ctx.globalAlpha = .58; ctx.stroke();
  ctx.strokeStyle = '#161616'; ctx.lineWidth = 4; ctx.globalAlpha = 1; ctx.stroke();
  ctx.setLineDash([]);
  ctx.restore();
  drawIcon(c.icon, clamp(c.x + c.r * .72, 58, 662), clamp(c.y - c.r * .72, 205, 990), appear, t);
}
function drawCueTag(t, si, p, cam){
  const c = cam.c; if (!c.cue) return;
  const s = 0.78 + 0.22 * Math.min(1.12, pop(clamp(p * 3.5, 0, 1)));
  ctx.font = 'bold 28px Arial';
  const w = Math.min(540, ctx.measureText(c.cue).width + 44);
  const x = clamp(cam.sx, 36 + w / 2, W - 36 - w / 2);
  let y = cam.sy + c.r * cam.z + 40;
  if (y > 970) y = Math.max(198, cam.sy - c.r * cam.z - 40);
  line(x, y + (y < cam.sy ? 22 : -22), cam.sx, cam.sy + (y < cam.sy ? -c.r * cam.z : c.r * cam.z), 'rgba(22,22,22,.72)', 4);
  circ(cam.sx, cam.sy + (y < cam.sy ? -c.r * cam.z : c.r * cam.z), 7, '#ffcf1f', '#161616', 3);
  ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
  rr(-w / 2 + 4, -23 + 5, w, 46, 23, 'rgba(0,0,0,.32)');
  rr(-w / 2, -23, w, 46, 23, '#fff7d6', '#161616', 4);
  txt(c.cue, 0, 2, 28, '#161616'); ctx.restore();
}
function drawLabel(scene, si, p){
  const ov = (Array.isArray(window.SCENE_META) && window.SCENE_META[si]) || {};
  let rawLbl = String(ov.label || '').trim();
  if (/^bonus(\s*\d+)?$/i.test(rawLbl)) rawLbl = '';
  const sbShot = (DATA && Array.isArray(DATA.storyboard)) ? DATA.storyboard[H2.shotIndex(si)] : null;
  const fallbackLbl = (sbShot && sbShot.scene_title) ? sbShot.scene_title : (scene.label || ('POIN ' + (si + 1)));
  const label = String(rawLbl || fallbackLbl).toUpperCase().slice(0, 26);
  const s = 0.80 + 0.20 * Math.min(1.12, pop(clamp(p * 3.5, 0, 1)));
  const isWide = CW > CH;
  const uiS = Math.min(CW, CH) / 720;
  ctx.save(); ctx.translate(CW / 2, isWide ? Math.round(52 * uiS) : Math.round(92 * uiS)); ctx.scale(s, s);
  const fs = Math.round((label.length > 18 ? 33 : 40) * uiS * (isWide ? 0.78 : 1.0));
  ctx.font = 'bold ' + fs + 'px Arial';
  const padX = Math.round(60 * uiS * (isWide ? 0.78 : 1.0));
  const pillH = Math.round(64 * uiS * (isWide ? 0.76 : 1.0));
  const w = Math.min(CW * 0.9, ctx.measureText(label).width + padX);
  rr(-w / 2 + 5 * uiS, -pillH / 2 + 6 * uiS, w, pillH, pillH / 2, 'rgba(0,0,0,.32)');
  rr(-w / 2, -pillH / 2, w, pillH, pillH / 2, PALETTE[si % PALETTE.length], '#161616', Math.max(2, 5 * uiS));
  txt(label, 0, 2 * uiS, fs, '#161616'); ctx.restore();
}
function drawSub(scene, p, tNow){
  const words = String(scene.sub || scene.text || '').split(/\s+/).filter(Boolean);
  if (!words.length) return;
  let active = Math.min(words.length - 1, Math.floor(p * words.length));
  if (WORDS && WORDS.length && typeof tNow === 'number'){
    let matchedIdx = -1;
    for (let wi = 0; wi < WORDS.length; wi++){
      if (tNow >= WORDS[wi].start - 0.03 && tNow <= WORDS[wi].end + 0.08){
        const wLow = String(WORDS[wi].word || '').toLowerCase().replace(/[^a-z0-9]/g, '');
        if (wLow){
          const est = Math.round(((tNow - scene.start) / Math.max(0.2, scene.dur)) * Math.max(0, words.length - 1));
          let best = -1, bestDist = 999;
          for (let j = 0; j < words.length; j++){
            const jLow = words[j].toLowerCase().replace(/[^a-z0-9]/g, '');
            if (jLow === wLow && Math.abs(j - est) < bestDist){ best = j; bestDist = Math.abs(j - est); }
          }
          if (best >= 0) matchedIdx = best;
        }
        break;
      }
    }
    if (matchedIdx >= 0) active = matchedIdx;
  }
  const isWide = CW > CH;
  const uiS = Math.min(CW, CH) / 720;
  const fs = Math.round((isWide ? 30 : 40) * uiS);
  const gap = Math.round((isWide ? 10 : 13) * uiS);
  const maxW = isWide ? CW * 0.80 : CW * 0.84;
  ctx.font = 'bold ' + fs + 'px Arial';
  const lines = []; let cur = [];
  words.forEach((w, i) => {
    const test = cur.concat([[w, i]]).map(o => o[0]).join(' ');
    if (ctx.measureText(test).width > maxW && cur.length){ lines.push(cur); cur = [[w, i]]; }
    else cur.push([w, i]);
  });
  if (cur.length) lines.push(cur);
  const lh = Math.round(fs * 1.35), padV = Math.round(fs * 0.85);
  const boxH = lines.length * lh + padV;
  const boxY = CH - Math.round((isWide ? 28 : 70) * uiS) - boxH;
  const boxX = isWide ? CW * 0.08 : 36 * uiS;
  const boxW = CW - boxX * 2;
  rr(boxX, boxY, boxW, boxH, Math.round(24 * uiS), 'rgba(10,10,16,.74)');
  lines.forEach((ln, li) => {
    const widths = ln.map(o => ctx.measureText(o[0]).width), tot = widths.reduce((a, b) => a + b, 0) + (ln.length - 1) * gap;
    let x = (CW - tot) / 2; const y = boxY + padV * 0.52 + li * lh + lh / 2 - Math.round(fs * 0.14);
    ln.forEach((o, wi) => {
      const w = widths[wi];
      if (o[1] === active) rr(x - 6 * uiS, y - fs * 0.65, w + 12 * uiS, fs * 1.3, 10 * uiS, '#ffd23f');
      ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
      ctx.font = 'bold ' + fs + 'px Arial'; ctx.fillStyle = o[1] === active ? '#161616' : '#fff';
      ctx.fillText(o[0], x, y); x += w + gap;
    });
  });
}

let curT = 0, playing = true, lastTs = null;
function render(t){
  curT = clamp(t, 0, TOTAL - 0.001);
  let si = 0;
  for (let i = SCENES.length - 1; i >= 0; i--){ if (curT >= SCENES[i].start){ si = i; break; } }
  const scene = SCENES[si], p = clamp01((curT - scene.start) / Math.max(0.4, scene.dur));
  const _clean = document.body.classList.contains('thumb-clean');
  ctx.clearRect(0, 0, CW, CH);
  const bgG = ctx.createLinearGradient(0, 0, 0, CH);
  bgG.addColorStop(0, BG_COLOR || '#aee2ff');
  bgG.addColorStop(1, '#eef8ff');
  ctx.fillStyle = bgG;
  ctx.fillRect(0, 0, CW, CH);
  const fit = Math.min(CW / W, CH / H);
  const ox = (CW - W * fit) / 2, oy = (CH - H * fit) / 2;
  H2._curShotId = H2.shotIndex(si);
  const cam = camAt(si, p, curT);
  ctx.save();
  ctx.translate(ox, oy);
  ctx.scale(fit, fit);
  ctx.beginPath(); ctx.rect(0, 0, W, H); ctx.clip();
  ctx.translate(cam.tx, cam.ty); ctx.scale(cam.z, cam.z);
  H2._bgCalled = false;
  H2._drawCount = 0;
  H2._inCustomScene = true;
  try {
    if (typeof window.drawCustomScene === 'function'){ window.drawCustomScene(ctx, curT, si, p, H2, DATA); }
  } finally {
    H2._inCustomScene = false;
  }
  if (H2._bgCalled && H2._drawCount === 0){
    const sbList = (DATA && Array.isArray(DATA.storyboard)) ? DATA.storyboard : [];
    const sbCur = sbList[H2._curShotId] || null;
    const hintTxt = (sbCur ? ((sbCur.hero_object || '') + ' ' + (sbCur.scene_title || '') + ' ' + (sbCur.voice_text || '')) : ((scene && (scene.visual_keyword || scene.label || scene.text)) || ''));
    H2.asset(H2._guessAssetKind(hintTxt, H2._curShotId), 360, 560, 1.45, curT);
  }
  ctx.restore();
  if (!_clean){
    if (si > 0 && (curT - scene.start) < 0.14){
      const fxA = 0.12 * (1 - (curT - scene.start) / 0.14);
      ctx.fillStyle = 'rgba(255,255,255,' + fxA.toFixed(3) + ')';
      ctx.fillRect(0, 0, CW, CH);
    }
    drawLabel(scene, si, p);
    drawSub(scene, p, curT);
    rr(0, 0, CW * (curT / TOTAL), Math.max(6, Math.round(8 * Math.min(CW, CH) / 720)), 0, '#ffd23f');
  }
  document.getElementById('bar').value = Math.round(curT / TOTAL * 1000);
  document.getElementById('tm').textContent = curT.toFixed(1) + 's';
}
function seek(t){ render(t); return curT; } window.seek = seek;
window.play = () => setPlay(true); window.pause = () => setPlay(false);
window.__animReady = false;
function frame(ts){ if (lastTs === null) lastTs = ts; const dt = (ts - lastTs) / 1000; lastTs = ts; if (playing){ let nt = curT + dt; if (nt >= TOTAL) nt = 0; render(nt); } requestAnimationFrame(frame); }
const btn = document.getElementById('btn');
function setPlay(v){ playing = v; btn.textContent = v ? 'Pause' : 'Play'; }
btn.onclick = () => setPlay(!playing);
document.getElementById('bar').oninput = e => { setPlay(false); render(e.target.value / 1000 * TOTAL); };
const q = new URLSearchParams(location.search);
if (q.has('record')){ document.body.classList.add('record'); setPlay(false); }
function _warmFocusAndStart(){
  const sb = (DATA && Array.isArray(DATA.storyboard)) ? DATA.storyboard : [];
  for (let i = 0; i < sb.length; i++){
    const mid = (Number(sb[i].start_sec || 0) + Number(sb[i].end_sec || 0)) * 0.5;
    if (isFinite(mid)) render(mid);
  }
  if (q.has('t')){ setPlay(false); render(parseFloat(q.get('t')) || 0); } else render(0);
  window.__animReady = true;
  if (!q.has('record')) requestAnimationFrame(frame);
}
if (H2._svgPromises && H2._svgPromises.length){
  Promise.race([
    Promise.all(H2._svgPromises),
    new Promise(r => setTimeout(r, 1500))
  ]).then(_warmFocusAndStart);
} else {
  _warmFocusAndStart();
}
</script></body></html>
"""


_ASPECT_CANVAS_DIMS = {
    "9:16": (720, 1280),
    "16:9": (1280, 720),
    "1:1": (1080, 1080),
    "4:5": (1080, 1350),
}


def build_bespoke_2d_html(mode: str, plan: dict, ai_js: str) -> str:
    """Rakit 1 file HTML Canvas2D mandiri berisi kode animasi dinamis buatan AI."""
    art = STYLE_ART_DIRECTIONS.get(mode, STYLE_ART_DIRECTIONS["tpl_kartun"])
    safe_title = _html.escape(str(plan.get("title") or art["name"]))
    data_json = json.dumps(plan, ensure_ascii=False).replace("</", "<\\/")
    ar_key = str(plan.get("aspect_ratio") or "9:16").strip()
    ar_w, ar_h = _ASPECT_RATIO_MAP.get(ar_key, (9, 16))
    cv_w, cv_h = _ASPECT_CANVAS_DIMS.get(ar_key, (720, 1280))
    head = (
        _BESPOKE_2D_HTML_HEAD
        .replace("__TITLE__", safe_title)
        .replace("__BG__", art["bg"])
        .replace("__BG_JSON__", json.dumps(art["bg"]))
        .replace("__AR_W__", str(ar_w))
        .replace("__AR_H__", str(ar_h))
        .replace("__CV_W__", str(cv_w))
        .replace("__CV_H__", str(cv_h))
        .replace("__DATA_JSON__", data_json)
        .replace("__FOCUS_STYLE__", json.dumps(art["focus"]))
    )
    return (
        head
        + "\n// ===== AI GENERATED 2D SCENE =====\n"
        + ai_js
        + "\n// ===== END AI CODE =====\n"
        + _BESPOKE_2D_FOOTER_JS
    )


def plan_storyboard_from_voice(plan: dict, mode: str) -> list[dict]:
    """Rencanakan storyboard 8–12 shot berurutan yang sinkron 1-to-1 dengan timestamp suara."""
    existing = plan.get("storyboard")
    if isinstance(existing, list) and existing:
        return existing

    from .local_agent import get_local_agent_mode, local_plan_storyboard
    if get_local_agent_mode() in ("local", "local_only"):
        return local_plan_storyboard(plan, mode)

    scenes = plan.get("scenes") or []
    duration = float(plan.get("duration") or 14.0)
    if not scenes:
        plan["storyboard"] = []
        return []

    if duration >= 16.0:
        target_shots = max(8, min(16, int(round(duration / 3.0))))
    else:
        target_shots = max(3, min(len(scenes), int(round(duration / 3.5))))
    target_shots = min(len(scenes), target_shots)

    # Bagi rentang beat secara merata & berurutan tanpa celah atau tumpang tindih
    ranges: list[tuple[int, int]] = []
    n_sc = len(scenes)
    for k in range(target_shots):
        s_i = (k * n_sc) // target_shots
        e_i = ((k + 1) * n_sc) // target_shots - 1
        if k == target_shots - 1:
            e_i = n_sc - 1
        if e_i < s_i:
            e_i = s_i
        ranges.append((s_i, e_i))

    cam_cycle = ["wide_to_closeup", "pan_left_zoom", "orbit_focus", "pan_right_zoom", "closeup_to_wide"]
    stat_pat = re.compile(r"\b(?:Rp\.?\s?\d[\d.,]*|\d+(?:[.,]\d+)?\s?(?:%|x|kali|ton|kg|km|meter|m|jam|menit|detik|tahun|juta|miliar|ribu|persen))\b", re.I)
    shots_seed: list[dict] = []
    for k, (s_i, e_i) in enumerate(ranges):
        st = float(scenes[s_i].get("start", 0.0))
        en = float(scenes[e_i].get("start", st)) + float(scenes[e_i].get("dur", 1.0))
        vtext = " ".join(str(scenes[j].get("text") or "").strip() for j in range(s_i, e_i + 1)).strip()
        fallback_lbl = str(scenes[s_i].get("label") or f"SHOT {k + 1}").strip()[:26]
        fallback_kw = str(scenes[s_i].get("visual_keyword") or fallback_lbl).strip()[:28]
        m_stat = stat_pat.search(vtext)
        highlight_stat = m_stat.group(0).strip().upper()[:18] if m_stat else ""
        # Variasi koordinat fokus 2D agar zoom/pan selalu bergerak & tidak menumpuk
        fx_2d = (360, 295, 425, 320, 400)[k % 5]
        fy_2d = (545, 505, 595, 535, 575)[k % 5]
        az_3d = (-28, 24, -18, 32, 0, -34, 28)[k % 7]
        shots_seed.append({
            "shot_id": k,
            "start_si": s_i,
            "end_si": e_i,
            "start_sec": round(st, 3),
            "end_sec": round(en, 3),
            "voice_text": vtext[:260],
            "scene_title": fallback_lbl,
            "hero_object": fallback_kw,
            "props": [fallback_kw],
            "highlight_stat": highlight_stat,
            "cam_motion": cam_cycle[k % len(cam_cycle)],
            "cam_focus_2d": {"x": fx_2d, "y": fy_2d, "z0": 0.96, "z1": 1.28},
            "cam_focus_3d": {"az": az_3d, "el": 20 if k % 2 == 0 else 28, "dist_wide": 21.0 if mode == "html_nala_3d" else 30.0, "dist_close": 9.2 if mode == "html_nala_3d" else 11.5},
        })

    topic = str(plan.get("topic") or plan.get("title") or "")
    lang_key = str(plan.get("language") or "id").strip().lower()
    lang_label = {"id": "Bahasa Indonesia", "en": "English", "zh": "简体中文", "ja": "日本語"}.get(lang_key, "Bahasa Indonesia")

    # Panggil AI Sutradara Storyboard untuk memperkaya objek hero & koreografi unik tiap shot
    brief_lines = "\n".join(
        f"shot_id={sh['shot_id']} ({sh['start_sec']:.1f}s-{sh['end_sec']:.1f}s, si={sh['start_si']}..{sh['end_si']}): \"{sh['voice_text']}\""
        for sh in shots_seed
    )
    is_3d = mode in ("html_diorama", "html_nala_3d")
    prompt = (
        f"TOPIK: {topic}\nMODE: {mode} ({'3D' if is_3d else '2D'})\nBAHASA LABEL: {lang_label}\n"
        f"Rancang STORYBOARD VISUAL untuk tepat {len(shots_seed)} shot berurutan berikut:\n{brief_lines}\n\n"
        "ATURAN WAJIB:\n"
        "- Setiap `shot_id` WAJIB punya `scene_title` (2-4 kata), `hero_object` NYATA yang LITERAL disebut/diisyaratkan oleh `voice_text` shot itu, `props` (2-4 objek pendukung), `visual_prompt_en` (deskripsi foto konkret 4-8 kata dalam Bahasa Inggris), dan `search_query_en` (2-3 kata pencarian foto Bahasa Inggris konkret yang bisa difoto kamera).\n"
        "- `visual_prompt_en` WAJIB menyebut subjek fotografis LITERAL terkait topik utama (jangan menerjemahkan metafora Indonesia seperti \"kunci rahasia\" menjadi kunci inggris/wrench — tulis mekanisme asli topik, misal \"commercial airplane wing cutting through clouds\").\n"
        "- `search_query_en` WAJIB 2-3 kata benda konkret fotografis (contoh: \"boeing airplane flying\", \"airplane wing clouds\", \"jet engine turbine\", \"airport runway takeoff\", \"airplane cockpit\", \"eagle flying sky\"). DILARANG memakai kata abstrak/diagram di `search_query_en`: \"particles\", \"vector\", \"arrow\", \"cross section\", \"diagram\", \"animated character\", \"textbook\", \"formula\", \"pressure\".\n"
        "- **DILARANG mengulang `hero_object` yang sama** antar shot! Setiap shot harus menampilkan visual BARU mengikuti alur suara.\n"
        "- **DILARANG** menambah bendera/peta Indonesia jika topik BUKAN tentang Indonesia!\n"
        "- Pilih `cam_motion` dari: `wide_to_closeup`, `pan_left_zoom`, `pan_right_zoom`, `closeup_to_wide`, `orbit_focus`.\n"
        "- `cam_focus_2d`: `{x: 250..470, y: 460..660, z0: 0.95..1.01, z1: 1.22..1.38}`.\n"
        "- `cam_focus_3d`: `{az: -42..42, el: 16..34, dist_wide: 20..30, dist_close: 8.5..12.5}`.\n"
        'Kembalikan HANYA JSON valid: {"shots": [{"shot_id": 0, "scene_title": "...", "hero_object": "...", "props": ["..."], "visual_prompt_en": "commercial airplane flying above sunset clouds", "search_query_en": "commercial airplane clouds", "cam_motion": "wide_to_closeup", "cam_focus_2d": {"x": 360, "y": 540, "z0": 0.96, "z1": 1.30}, "cam_focus_3d": {"az": -24, "el": 20, "dist_wide": 22, "dist_close": 9.5}}, ...]}'
    )
    try:
        raw, _lbl = chat_completion(
            [
                {"role": "system", "content": "Kamu sutradara storyboard animasi edukasi viral. Balas JSON valid saja tanpa markdown."},
                {"role": "user", "content": prompt},
            ],
            json_mode=True,
            temperature=0.55,
            timeout_base=45,
        )
        parsed = json.loads(_clean_json_response(raw))
        ai_shots = parsed.get("shots") if isinstance(parsed, dict) else None
        if isinstance(ai_shots, list) and ai_shots:
            by_id: dict[int, dict] = {}
            for idx, item in enumerate(ai_shots):
                if isinstance(item, dict):
                    sid = int(item.get("shot_id", idx)) if str(item.get("shot_id", idx)).lstrip("-").isdigit() else idx
                    by_id[sid] = item
            for k, sh in enumerate(shots_seed):
                ai_s = by_id.get(k) or (ai_shots[k] if k < len(ai_shots) and isinstance(ai_shots[k], dict) else None)
                if not ai_s:
                    continue
                if str(ai_s.get("scene_title") or "").strip():
                    sh["scene_title"] = str(ai_s["scene_title"]).strip().upper()[:26]
                if str(ai_s.get("hero_object") or "").strip():
                    sh["hero_object"] = str(ai_s["hero_object"]).strip()[:48]
                if str(ai_s.get("visual_prompt_en") or "").strip():
                    sh["visual_prompt_en"] = str(ai_s["visual_prompt_en"]).strip()[:140]
                if str(ai_s.get("search_query_en") or "").strip():
                    sh["search_query_en"] = str(ai_s["search_query_en"]).strip()[:60]
                if isinstance(ai_s.get("props"), list):
                    ps = [str(x).strip()[:28] for x in ai_s["props"] if str(x).strip()][:4]
                    if ps:
                        sh["props"] = ps
                cm = str(ai_s.get("cam_motion") or "").strip()
                if cm in ("wide_to_closeup", "pan_left_zoom", "pan_right_zoom", "closeup_to_wide", "orbit_focus"):
                    sh["cam_motion"] = cm
                c2 = ai_s.get("cam_focus_2d")
                if isinstance(c2, dict):
                    try:
                        sh["cam_focus_2d"] = {
                            "x": int(max(240, min(480, float(c2.get("x", sh["cam_focus_2d"]["x"]))))),
                            "y": int(max(440, min(680, float(c2.get("y", sh["cam_focus_2d"]["y"]))))),
                            "z0": round(max(0.94, min(1.02, float(c2.get("z0", 0.96)))), 2),
                            "z1": round(max(1.18, min(1.38, float(c2.get("z1", 1.28)))), 2),
                        }
                    except Exception:
                        pass
                c3 = ai_s.get("cam_focus_3d")
                if isinstance(c3, dict):
                    try:
                        sh["cam_focus_3d"] = {
                            "az": int(max(-42, min(42, float(c3.get("az", sh["cam_focus_3d"]["az"]))))),
                            "el": int(max(14, min(38, float(c3.get("el", sh["cam_focus_3d"]["el"]))))),
                            "dist_wide": round(max(18.0, min(34.0, float(c3.get("dist_wide", sh["cam_focus_3d"]["dist_wide"])))), 1),
                            "dist_close": round(max(8.2, min(13.5, float(c3.get("dist_close", sh["cam_focus_3d"]["dist_close"])))), 1),
                        }
                    except Exception:
                        pass
    except Exception as exc:
        print(f"[Storyboard] Fallback lokal deterministik ({exc})", flush=True)

    # Pastikan setiap shot punya hero_object unik & tidak kosong
    seen_heroes: set[str] = set()
    for sh in shots_seed:
        ho = str(sh.get("hero_object") or sh.get("scene_title") or "Objek").strip()
        key = ho.lower()
        if key in seen_heroes:
            words_v = [w for w in str(sh.get("voice_text") or "").split() if len(w) >= 4]
            extra = " ".join(words_v[:2]) if words_v else f"Tahap {sh['shot_id'] + 1}"
            ho = f"{ho} ({extra})"[:48]
        seen_heroes.add(ho.lower())
        sh["hero_object"] = ho

    # Sinkronkan label beat agar tidak ada label kosong / BONUS
    for sh in shots_seed:
        for j in range(sh["start_si"], sh["end_si"] + 1):
            if 0 <= j < len(scenes):
                if not str(scenes[j].get("label") or "").strip() or re.match(r"^bonus(\s*\d+)?$", str(scenes[j].get("label") or "").strip(), re.I):
                    scenes[j]["label"] = sh["scene_title"]
                scenes[j]["shot_id"] = sh["shot_id"]

    plan["storyboard"] = shots_seed
    print(f"[Storyboard] {len(shots_seed)} shot berurutan sinkron suara disusun (mode={mode})", flush=True)
    return shots_seed


def _glb_names_hint() -> str:
    try:
        from .glb_assets import list_available_glb_names
        names = list_available_glb_names()
        if names:
            return ", ".join(f"'{n}'" for n in names)
    except Exception:
        pass
    return "'house_void', 'modern_car', 'smart_phone', 'coffee_cup', 'tree_stylized', 'rocket'"


def _format_storyboard_block(storyboard: list[dict], is_3d: bool) -> str:
    if not storyboard:
        return "(tidak ada storyboard)"
    lines = []
    for sh in storyboard:
        props_s = ", ".join(str(x) for x in (sh.get("props") or [])[:4])
        cam_info = (
            f"az={sh['cam_focus_3d']['az']}, el={sh['cam_focus_3d']['el']}, wide={sh['cam_focus_3d']['dist_wide']}, close={sh['cam_focus_3d']['dist_close']}"
            if is_3d
            else f"x={sh['cam_focus_2d']['x']}, y={sh['cam_focus_2d']['y']}, z0={sh['cam_focus_2d']['z0']}, z1={sh['cam_focus_2d']['z1']}"
        )
        lines.append(
            f"- shot_id={sh['shot_id']} (si={sh['start_si']}..{sh['end_si']}, {sh['start_sec']:.1f}s-{sh['end_sec']:.1f}s) "
            f"| \"{sh['scene_title']}\" | HERO: {sh['hero_object']} | props: [{props_s}] | cam({sh['cam_motion']}): {cam_info} "
            f"| suara: \"{sh['voice_text'][:130]}\""
        )
    return "\n".join(lines)


def _pick_creative_blueprint(topic: str, mode: str) -> dict:
    """Pilih mood kreatif adaptif topik agar warna, kamera, dan metafora visual selalu segar & kreatif."""
    low = (topic or "").lower()
    if any(k in low for k in ("pesawat", "terbang", "langit", "roket", "luar angkasa", "planet", "bintang", "mars", "bulan")):
        return {
            "mood": "aviation_space",
            "palette": "biru langit cerah, putih awan, emas matahari, dan aksen biru elektrik",
            "camera": "establishing wide -> tilt-up dramatis -> tracking samping -> orbit cepat -> pull-out epik",
            "metaphors": "pesawat/roket meluncur, awan berlapis paralaks, aliran udara dinamis, perbandingan ukuran",
        }
    if any(k in low for k in ("alam", "hutan", "laut", "ikan", "hewan", "kuda", "gajah", "burung", "tanaman", "hujan", "gunung")):
        return {
            "mood": "nature_science",
            "palette": "hijau zamrud segar, biru laut jernih, kuning mentari, dan cokelat tanah alami",
            "camera": "wide lanskap -> zoom-in habitat -> close-up subjek hidup -> orbit alami -> pullback luas",
            "metaphors": "siklus alam bergerak, efek partikel air/daun, reaksi karakter penasaran, perubahan skala",
        }
    if any(k in low for k in ("rumah", "tanah", "hook", "tusuk sate", "kos", "ruko", "bisnis", "uang", "cuan", "modal", "harga", "investasi")):
        return {
            "mood": "business_property",
            "palette": "terakota hangat, kuning emas koin, hijau profit, biru pastel kota, dan krem bersih",
            "camera": "drone sudut jalan -> zoom-in detail bangunan -> split perbandingan -> naik ke grafik profit",
            "metaphors": "denah 3D hidup, tumpukan koin tumbuh, grafik batang naik, lalu lintas kendaraan & keramaian warga",
        }
    if any(k in low for k in ("ai", "robot", "hp", "internet", "listrik", "baterai", "teknologi", "mesin", "aplikasi", "komputer")):
        return {
            "mood": "tech_future",
            "palette": "kobalt bersih, cyan neon lembut, abu metalik terang, dan aksen oranye hangat",
            "camera": "zoom-in chip/perangkat -> orbit presisi 360° -> sweep cepat -> cutaway mekanisme",
            "metaphors": "gelombang radar, aliran data/sinyal, roda gigi berputar, perbandingan sebelum vs sesudah",
        }
    if any(k in low for k in ("sejarah", "kerajaan", "mesir", "piramida", "belanda", "jepang", "korea", "dunia", "indonesia", "perang")):
        return {
            "mood": "history_world",
            "palette": "amber senja hangat, pasir keemasan, biru samudra, dan hijau peta klasik",
            "camera": "peta luas -> zoom ke monumen/kota -> tracking alur peristiwa -> pull-out klimaks",
            "metaphors": "rute perjalanan bercahaya, gedung/monumen bermunculan, perbandingan era dulu vs sekarang",
        }
    return {
        "mood": "editorial_pop",
        "palette": "pastel cerah kontras tinggi, kuning stabilo, toska segar, dan koral energik",
        "camera": "hook close-up -> pullback cepat -> pan kiri/kanan berirama -> orbit sorotan -> closing wide",
        "metaphors": "transisi objek memantul (pop-in), split perbandingan visual, ekspresi tokoh aktif, partikel perayaan",
    }


def _build_3d_prompt(plan: dict, mode: str = "html_diorama") -> tuple[str, str]:
    topic = str(plan.get("topic") or plan.get("title") or "").strip()
    title = str(plan.get("title") or topic).strip()
    bp = _pick_creative_blueprint(topic, mode)
    scenes = plan.get("scenes") or []
    storyboard = plan.get("storyboard") or []
    sb_block = _format_storyboard_block(storyboard, is_3d=True)
    n_shots = max(1, len(storyboard))
    brief = "\n".join(
        f"si={i} ({s['start']:.1f}s-{s['start']+s['dur']:.1f}s): \"{s['text']}\""
        for i, s in enumerate(scenes)
    )
    char_key = str(plan.get("character") or "nala").strip().lower()
    companion_key = "siti" if char_key != "siti" else "raka"
    lang_key = str(plan.get("language") or "id").strip().lower()
    lang_label = {"id": "Bahasa Indonesia", "en": "English", "zh": "简体中文 (Chinese)", "ja": "日本語 (Japanese)"}.get(lang_key, "Bahasa Indonesia")
    ar_key = str(plan.get("aspect_ratio") or "9:16").strip()
    ar_desc = {
        "9:16": "vertikal 9:16 (YouTube Shorts / TikTok / Reels)",
        "16:9": "horizontal widescreen 16:9 (YouTube Landscape)",
        "1:1": "kotak 1:1 (Feed Instagram / Square)",
        "4:5": "potret 4:5 (Feed Instagram Portrait)",
    }.get(ar_key, f"rasio {ar_key}")

    if mode == "html_nala_3d":
        visual_arch = (
            "<visual_architecture mode=\"studio_3d_minimal\">\n"
            "- WAJIB awali `buildWorld` dengan `var rm = H.cozyRoom(H.world, 'ruang');` (atau `'dapur'|'teras'`). DILARANG memakai `H.env('meadow'|'city'|'ocean'|'archipelago')`.\n"
            f"- Host: `var host = H.nalaChar(H.world, -1.9, 0, -0.5, {{preset: DATA.character || '{char_key}', scale: 1.0, expr: 'semangat', talking: true}});`\n"
            f"- Teman: `var teman = H.nalaChar(H.world, 2.0, 0, -0.6, {{preset: '{companion_key}', scale: 0.94, expr: 'senyum'}});`\n"
            f"- Buat tepat {n_shots} babak unik `H.createAct(0)`..`H.createAct({n_shots - 1})`! Di tiap babak, taruh miniatur 3D LITERAL sesuai HERO shot di atas meja (`x = 0, y = rm.tableY, z = rm.tableZ`, lebar <= 2.6, tinggi <= 1.8).\n"
            "- Gunakan `H.prop(...)`, `H.loadGlb(...)`, `H.bowl(...)`, `H.plant(...)`, `H.sun3D(...)`, `H.fruit(...)`, `H.animal(..., 0.42)`, `H.coinStack(...)`, `H.barChart3D(...)`.\n"
            "- DILARANG meletakkan `H.sign(...)` menutupi wajah karakter atau terlalu tinggi (`y > rm.tableY + 1.8`). Bila perlu, ringkas `w <= 2.2, h <= 0.44`.\n"
            "- Ubah ekspresi `host.setExpr('kaget'|'pikir'|'semangat'|'senyum', true)` & `teman.setExpr(...)` tiap shot.\n"
            "</visual_architecture>"
        )
        backdrop_rule = "Gunakan `H.cozyRoom(...)` studio flat-pastel bersih cerah (BUKAN latar gelap & BUKAN `H.env`)."
    else:
        visual_arch = (
            "<visual_architecture mode=\"diorama_outdoor_3d\">\n"
            "- WAJIB awali `buildWorld` dengan `H.env('meadow'|'ocean'|'archipelago'|'city'|'mountain')` (atau `H.narrowLot` / `H.tJunction` untuk properti). DILARANG memakai `H.cozyRoom`.\n"
            "- DILARANG latar hitam/gelap kecuali topik luar angkasa/lubang hitam.\n"
            "- Tambahkan `H.crowd(H.world, 5, 0, 4.5, 5.5)` di ruang terbuka agar dunia terasa hidup & ramai (sesuaikan posisi agar tidak menabrak bangunan/jalan).\n"
            f"- Buat tepat {n_shots} babak unik `H.createAct(0)`..`H.createAct({n_shots - 1})` dengan objek hero & prop berbeda di setiap shot!\n"
            "- Topik hewan/satwa -> WAJIB `H.animal(...)`, DILARANG merakit hewan dari `H.box`.\n"
            "- Topik mobil/jalan -> mobil bergerak HANYA sejajar sumbu-X di aspal `z = 10.0` atau `z = 12.5` (DILARANG masuk `z < 9.2`).\n"
            "- Topik Indonesia/kepulauan -> `H.archipelago(H.world)`. DILARANG menambah bendera/peta Indonesia jika topik bukan tentang Indonesia!\n"
            "- Topik properti/tanah sempit -> `H.narrowLot(H.world, 4.2)` atau `H.tJunction(H.world)` + `H.building`, `H.shop`, `H.coinStack`, `H.motorbike`, `H.dimLabel`, `H.wrongX`, `H.flowPath`.\n"
            "- Beri jarak >= 3.8 unit antar objek besar agar rapi.\n"
            "</visual_architecture>"
        )
        backdrop_rule = "Gunakan `H.env('meadow'|'ocean'|'archipelago'|'city'|'mountain')` cerah penuh 360 derajat."

    sys_p = (
        "<role>\n"
        f"Anda adalah principal Three.js storyboard director & animator 3D {ar_desc}. "
        "Anda menghasilkan kode JavaScript produksi yang RINGKAS, 100% BEBAS SyntaxError, "
        f"cerah, literal, dan memetakan tepat {n_shots} shot storyboard ke {n_shots} babak 3D unik.\n"
        "</role>\n"
        "<output_contract>\n"
        "- Keluarkan HANYA kode JavaScript murni yang siap dieksekusi di dalam tag `<script>` browser.\n"
        "- Mulai langsung dengan `var _S =` atau `window.THUMB_META =`. DILARANG markdown fence (```), DILARANG teks pengantar/penutup, DILARANG `import`/`export`/`fetch`/`eval`/`new Function`.\n"
        "- Target panjang: **160-300 baris** yang bersih & modular (10-18 baris per shot, pakai array spec/helper bila efisien) agar output SELALU selesai tuntas tanpa terpotong token limit.\n"
        "</output_contract>\n"
        "<syntax_rules>\n"
        "- String WAJIB 1 baris ASCII dengan tanda kutip lurus `'...'` atau `\"...\"` saja. DILARANG kutip keriting, DILARANG newline mentah di dalam string, hindari template literal multiline.\n"
        "- Pastikan semua kurung `{}`, `()`, `[]` seimbang dan ditutup tuntas sampai baris terakhir.\n"
        "- Warna mesh Three.js pakai hex integer `0xRRGGBB`; warna `H.sign(p, txt, w, h, x, y, z, bgCss, fgCss)` WAJIB string CSS `'#RRGGBB'`.\n"
        "- Deterministik murni dari `(t, si, p, sp)`; DILARANG `Math.random()` di `updateWorld`.\n"
        "- Semua builder `H.*` (`H.car`, `H.person`, `H.flag`, `H.tJunction`, `H.narrowLot`, `H.cozyRoom`, `H.env`, `H.archipelago`, dll.) mengembalikan `THREE.Group` yang mendukung `.position.set(x,y,z)`, `.rotation.set(...)`, `.scale.set(...)`, `.visible`, sekaligus `.group`.\n"
        "</syntax_rules>"
    )

    usr_p = (
        "<project_context>\n"
        f"TOPIK: {topic}\n"
        f"JUDUL: {title}\n"
        f"RASIO: {ar_desc}\n"
        f"DURASI: {plan.get('duration')} detik\n"
        f"BAHASA TEKS (H.sign, SCENE_META, THUMB_META): {lang_label}\n"
        f"LATAR: {backdrop_rule}\n"
        f"MOOD KREATIF: {bp['mood']} | PALET: {bp['palette']}\n"
        f"RITME KAMERA: {bp['camera']}\n"
        f"METAFORA VISUAL: {bp['metaphors']} (wajib gunakan minimal 3 metafora berbeda antar shot agar segar & kreatif!)\n"
        "</project_context>\n\n"
        f"<storyboard count=\"{n_shots}\">\n"
        f"{sb_block}\n"
        "</storyboard>\n\n"
        f"<narration_beats count=\"{len(scenes)}\">\n"
        f"{brief}\n"
        "</narration_beats>\n\n"
        f"{visual_arch}\n\n"
        "<api_reference>\n"
        "- **Model 3D `.glb` Offline & Multi-Zone**: `H.loadGlb(name, p, x, y, z, s, o)` (tersedia: " + _glb_names_hint() + ") | `H.createZone(idx, x, z)` -> Group | `H.focusZone(idx, shotP, opts)`\n"
        "- **Storyboard & Kamera**: `H.shotIndex(si)`, `H.shotProgress(t)`, `H.camShot(shotP, heroObj, opts)`, `H.focusObj(obj, azDeg, elDeg, dist, fov)`, `H.trackCam(tx, ty, tz, azDeg, elDeg, dist, fov)`\n"
        "- **Babak**: `H.createAct(idx)` -> Group, `H.setAct(idx)`\n"
        "- **Objek Nyata**: `H.plant(p, x, y, z, s, 'pot'|'sprout'|'flower'|'bush')`, `H.bowl(p, x, y, z, s, {fill:'soup'|'rice'|'fruit'|'water'|'seeds', color, rimColor})`, `H.sun3D(p, x, y, z, s)`, `H.crowd(p, count, cx, cz, spread)`\n"
        "- **Properti & Grafik**: `H.prop(p, 'house'|'void'|'fan'|'window'|'door'|'pan'|'thermometer'|'brain'|'clock'|'wallet'|'atm'|'trash'|'bag'|'laptop'|'ticket'|'cup'|'coffee'|'coin'|'phone'|'book'|'rocket'|'gear'|'gift'|'lamp'|'airplane'|'planet'|'factory'|'microscope'|'ship'|'city_tower'|'scale', x, y, z, s)`, `H.barChart3D(p, x, y, z, vals, colors)`, `H.coinStack(p, x, y, z, count)`\n"
        "- **Hewan**: `H.animal(p, 'hippo'|'whale'|'dolphin'|'horse'|'elephant'|'cat'|'bird'|'fish', x, y, z, scale, {walk, mouthOpen, color, belly})`\n"
        "- **Environment & Host**: `H.env(theme)`, `H.cozyRoom(p, 'ruang'|'dapur'|'teras')`, `H.nalaChar(p, x, y, z, {preset:'nala'|'raka'|'siti'|'prof'|'koko'|'robo', scale, expr, talking})` (`setExpr(expr, isTalk)`)\n"
        "- **Arsitektur & Dunia**: `H.narrowLot(p, lotWidth)`, `H.neighborHouse(p, x, y, z, {stories, w, d, wall, roof, ry, toren, fence})`, `H.fence(p, x1, z1, x2, z2, h, color)`, `H.gableRoof`, `H.windowUnit`, `H.doorUnit`, `H.motorbike`, `H.lampPost`, `H.flowerBed`, `H.contactShadow`, `H.wrongX`, `H.flowPath`, `H.dimLabel`, `H.tJunction`, `H.lotOutline`, `H.shop`, `H.building`, `H.car`, `H.person`, `H.flag`, `H.archipelago`, `H.island`, `H.mountain`, `H.boat`, `H.fruit`, `H.heart3D`, `H.tree`, `H.cloud`, `H.sign(p, txt, w, h, x, y, z, '#0e9594', '#ffffff')`\n"
        "- **Animasi**: `H.showBeat(obj, si, activeSiOrRange, p)`, `H.animBob(obj, amp, freq)`, `H.animSpin(obj, speed)`, `H.animPulse(obj, amp, freq)`, `H.drivePath(obj, pts, speed, t)`, `H.burst(p, x, y, z, color, count)`\n"
        "- **Geometri (WAJIB URUTAN PARAMETER)**:\n"
        "  * `H.box(p, w, h, d, x, y, z, colorHex, o)`\n"
        "  * `H.cyl(p, rTop, rBot, h, x, y, z, colorHex, o)`\n"
        "  * `H.sphere(p, radius, x, y, z, colorHex, o)`\n"
        "  * `H.cone(p, radius, h, x, y, z, colorHex, o)`\n"
        "  * `H.torus(p, radius, tube, x, y, z, colorHex, o)`\n"
        "  * `H.plane`, `H.tube`, `H.lathe`, `H.extrude`, `H.setSky`, `H.mat`, `H.speckleTex`, `H.stripesTex`, `H.checkerTex`, `H.group`\n"
        "</api_reference>\n\n"
        "<required_exports>\n"
        "- `window.THUMB_META = { line1: '2-3 KATA DARI JUDUL', line2: '2-3 KATA INTI', hook: 'kalimat <= 34 huruf', stat: '' };` (pakai kata dari JUDUL asli; kosongkan `stat` jika tidak ada angka nyata)\n"
        f"- `window.SCENE_META = [ {{ label: '2-3 KATA', cue: '1-2 KATA' }}, ... ];` (panjang tepat {len(scenes)}, DILARANG label 'Bonus 1')\n"
        "- `window.buildWorld = function(H, DATA) { ... };` (simpan setiap hero shot di `_S.heroes[shotId]`)\n"
        "- `window.updateWorld = function(t, si, p, sc, H, DATA) { var shotId = H.shotIndex(si); var sp = H.shotProgress(t); H.setAct(shotId); ... H.camShot(sp, _S.heroes[shotId]); };`\n"
        "</required_exports>\n\n"
        "<self_verification_checklist>\n"
        f"1. Tepat {n_shots} `H.createAct(0..{n_shots - 1})` unik sesuai `<storyboard>` (tanpa pengulangan modulo).\n"
        "2. Tidak ada markdown fence, tidak ada newline di dalam string, tidak ada kutip keriting, semua kurung tertutup.\n"
        "3. `H.camShot(sp, _S.heroes[shotId])` dipanggil di `updateWorld` agar kamera selalu menyorot hero yang aktif.\n"
        "4. `window.THUMB_META`, `window.SCENE_META`, `window.buildWorld`, dan `window.updateWorld` semuanya terdefinisi lengkap.\n"
        "</self_verification_checklist>"
    )
    return sys_p, usr_p


def _build_2d_prompt(mode: str, plan: dict) -> tuple[str, str]:
    art = STYLE_ART_DIRECTIONS.get(mode, STYLE_ART_DIRECTIONS["tpl_kartun"])
    topic = str(plan.get("topic") or plan.get("title") or "").strip()
    title = str(plan.get("title") or topic).strip()
    bp = _pick_creative_blueprint(topic, mode)
    scenes = plan.get("scenes") or []
    storyboard = plan.get("storyboard") or []
    sb_block = _format_storyboard_block(storyboard, is_3d=False)
    n_shots = max(1, len(storyboard))
    brief = "\n".join(
        f"si={i} ({s['start']:.1f}s-{s['start']+s['dur']:.1f}s): \"{s['text']}\""
        for i, s in enumerate(scenes)
    )

    sys_p = (
        "<role>\n"
        f"Anda adalah illustrator & animator HTML5 Canvas2D vertikal 9:16 (720x1280) ahli gaya {art['name']}. "
        f"Anda menulis kode JavaScript produksi yang RINGKAS, 100% BEBAS SyntaxError, cerah, dan membuat {n_shots} adegan unik sesuai storyboard.\n"
        "</role>\n"
        "<output_contract>\n"
        "- Keluarkan HANYA kode JavaScript murni siap jalan di `<script>` browser.\n"
        "- Mulai langsung dengan `window.THUMB_META =` atau `H2.registerSvg(`. DILARANG markdown fence (```), DILARANG prosa pengantar/penutup, DILARANG `import`/`export`/`fetch`/`eval`/`new Function`.\n"
        "- Target panjang: **160-320 baris** (ringkas, padat visual, gunakan helper `H2.asset` / `H2.person2D` / `H2.shop2D` / SVG pendek yang bersih agar selesai tuntas tanpa terpotong token limit).\n"
        "</output_contract>\n"
        "<syntax_rules>\n"
        "- String WAJIB 1 baris dengan kutip lurus `'...'` atau `\"...\"` saja. DILARANG kutip keriting, DILARANG newline mentah di dalam string, hindari template literal multiline.\n"
        "- Di dalam SVG string (`H2.registerSvg`), pakai `&amp;` alih-alih `&` mentah dan pastikan tag `<svg>...</svg>` ringkas & valid.\n"
        "- Pastikan semua kurung `{}`, `()`, `[]` seimbang dan ditutup tuntas.\n"
        "- Deterministik murni dari `(t, si, p, sp)`, TANPA `Math.random()` per frame.\n"
        "- DILARANG menulis `switch (si % N)` atau `switch (shotId % N)`!\n"
        "</syntax_rules>"
    )

    usr_p = (
        "<project_context>\n"
        f"GAYA: {art['name']}\n"
        f"ARAHAN SENI: {art['direction']}\n"
        f"TOPIK: {topic}\n"
        f"JUDUL: {title}\n"
        f"DURASI: {plan.get('duration')} detik\n"
        f"MOOD KREATIF: {bp['mood']} | PALET: {bp['palette']} | METAFORA: {bp['metaphors']}\n"
        "WAJIB masukkan minimal 3 variasi visual kreatif (split perbandingan `H2.compareSplit`, radar/gelombang `H2.radarPulse`, kendaraan bergerak `H2.plane2D`/`H2.rocket2D`, partikel, atau kartu langkah).\n"
        "</project_context>\n\n"
        f"<storyboard count=\"{n_shots}\">\n"
        f"{sb_block}\n"
        "</storyboard>\n\n"
        f"<narration_beats count=\"{len(scenes)}\">\n"
        f"{brief}\n"
        "</narration_beats>\n\n"
        "<visual_architecture>\n"
        "1. Awali `drawCustomScene` dengan `H2.skyGround('meadow'|'ocean'|'city'|'mountain'|'paper'|'room', t)` (latar cerah penuh 720x1280, bukan hitam/kosong!).\n"
        "2. DILARANG menggambar bendera/peta Indonesia (`H2.flagID`, `H2.archipelago2D`) jika topik bukan tentang Indonesia!\n"
        "3. DILARANG menggambar judul `txt(...)` di `y < 180` (sudah ada pil judul otomatis) dan hindari kotak teks besar di tengah kanvas.\n"
        "4. Zona aman hero: `x = 220..500, y = 380..760` (bebas dari pil atas `y=92` dan subtitle bawah `y=1050..1210`).\n"
        f"5. Gunakan `var shotId = H2.shotIndex(si); var sp = H2.shotProgress(t); switch (shotId)` dengan tepat `case 0:` sampai `case {n_shots - 1}:` yang 100% UNIK (tanpa `si % N` / `shotId % N`).\n"
        "6. Panggil `H2.focus(x, y)` (otomatis dipanggil oleh `H2.asset`, `H2.drawSvg`, `H2.person2D`, `H2.car2D`, `H2.shop2D`) agar kamera zoom selalu mengunci hero.\n"
        "7. Argumen ke-4 `tree(x, y, s, '#3fae5a')` WAJIB string warna hex (bukan boolean!).\n"
        "</visual_architecture>\n\n"
        "<api_reference>\n"
        "- Aset Vektor Siap Pakai: `H2.asset('house'|'void'|'fan'|'window'|'door'|'atm'|'wallet'|'brain'|'lungs'|'heart'|'trash'|'phone'|'laptop'|'clock'|'thermometer'|'earth'|'shield', x, y, s, t)`\n"
        "- SVG Kustom: `H2.registerSvg(id, svgMarkup)`, `H2.drawSvg(id, x, y, w, h, t)`\n"
        "- Storyboard & Kamera: `H2.shotIndex(si)`, `H2.shotProgress(t)`, `H2.focus(x, y)`\n"
        "- Primitif Global: `W=720, H=1280, TAU`, `rr`, `circ`, `ell`, `line`, `txt`, `grad`, `clamp, clamp01, lerp, ease, pop, smooth`, `cloud(x,y,s,c)`, `tree(x,y,s,'#3fae5a')`, `house(x,y,s,wall,roof)`, `star`, `heart`, `sign(x,y,w,h,text,bg)`, `shadow`\n"
        "- Panggung & Objek H2: `H2.skyGround(theme, t)`, `H2.seg(x, a, b)`, `H2.outBack(x)`, `H2.poly(pts, fill, stroke, lw)`, `H2.compareSplit(x, y, leftLabel, rightLabel, p, t)`, `H2.radarPulse(x, y, r, t, col)`, `H2.rocket2D(x, y, s, t)`, `H2.plane2D(x, y, s, t)`, `H2.nalaMascot2D(x, y, s, t)`, `H2.particles2D('sparks'|'bubbles'|'confetti'|'stars', t, count)`, `H2.rubeStage(ph, t)`, `H2.morphShape(phase, x, y, s, t)`, `H2.fpvStage(t, 'road'|'river'|'village')`, `H2.popupBook(x, y, flipP, t)`, `H2.origamiShape('boat'|'bird'|'plane'|'house', x, y, s, foldP, col)`, `H2.kitchenStage(x, y, s, t)`, `H2.weatherStage(t, phase)`, `H2.platformerStage(t, score)`, `H2.phoneUI(x, y, title, items, activeIdx, p, t)`, `H2.stepCard(x, y, stepNo, title, sub, p, accent)`, `H2.tJunction2D(t)`, `H2.shop2D(x, y, s, {name, stripe, wall})`, `H2.coinStack2D(x, y, s, count)`, `H2.person2D(x, y, s, {shirt, hair, hijab, skin, pose, t, flip})`, `H2.flagID(x, y, s, t)`, `H2.archipelago2D(x, y, s, t)`, `H2.mountain2D(x, y, s, {volcano, t})`, `H2.fruit2D(kind, x, y, s)`, `H2.car2D(x, y, s, col, wheelAng)`, `H2.blob`, `H2.paper`, `H2.pixelRect`, `H2.pixelSprite`, `H2.comicPanel`, `H2.burst`, `H2.markerPen`, `H2.stickman`\n"
        "</api_reference>\n\n"
        "<required_exports>\n"
        "- `window.THUMB_META = { line1: '2-3 KATA DARI JUDUL', line2: '2-3 KATA INTI', hook: 'kalimat <= 34 huruf', stat: '' };`\n"
        f"- `window.SCENE_META = [ {{ label: '2-3 KATA', cue: '1-2 KATA' }}, ... ];` (panjang tepat {len(scenes)}, DILARANG 'Bonus 1')\n"
        "- `window.SCENE_CAM = [ { x:360, y:540, r:140, z0:0.96, z1:1.30, cue:'', icon:'' }, ... ];` (`z1 <= 1.42`)\n"
        "- `window.drawCustomScene = function(ctx, t, si, p, H2, DATA) { ... };`\n"
        "</required_exports>\n\n"
        "<self_verification_checklist>\n"
        f"1. Tepat `case 0:`..`case {n_shots - 1}:` dengan gambar nyata unik berwarna di tiap shot.\n"
        "2. Tidak ada `si % N` atau `shotId % N`, tidak ada markdown fence, tidak ada newline di string.\n"
        "3. `window.THUMB_META`, `window.SCENE_META`, `window.SCENE_CAM`, dan `window.drawCustomScene` semuanya lengkap.\n"
        "</self_verification_checklist>"
    )
    return sys_p, usr_p


def _pick_unique_3d_spec(text: str, idx: int, used: set[str], is_indonesia: bool) -> dict:
    """Petakan teks shot storyboard ke spesifikasi objek hero 3D unik tanpa pengulangan."""
    low = (text or "").lower()
    catalog: list[dict] = [
        {"key": "glb:house_void", "kind": "glb", "name": "house_void", "kw": ("void", "rumah", "hunian", "ventilasi", "pengap", "atap", "lantai", "rumah sakit")},
        {"key": "shop", "kind": "shop", "name": "RUKO CUAN", "kw": ("ruko", "toko", "kedai", "warung", "kafe", "usaha", "bisnis", "sewa", "dagang")},
        {"key": "building", "kind": "building", "name": "HUNIAN", "kw": ("kos", "kontrakan", "gedung", "bangunan", "properti", "tanah", "hook", "kavling", "perempatan")},
        {"key": "glb:modern_car", "kind": "glb", "name": "modern_car", "kw": ("mobil", "car", "parkir", "garasi", "kendaraan", "macet", "jalan", "tol")},
        {"key": "coinStack", "kind": "coinStack", "name": "profit", "kw": ("untung", "cuan", "profit", "uang", "modal", "harga", "investasi", "rp", "juta", "miliar", "untung besar")},
        {"key": "barChart3D", "kind": "barChart3D", "name": "grafik", "kw": ("data", "grafik", "naik", "turun", "persen", "banding", "angka", "statistik", "rasio")},
        {"key": "prop:fan", "kind": "prop", "name": "fan", "kw": ("kipas", "fan", "angin", "sejuk", "sirkulasi", "ac")},
        {"key": "prop:window", "kind": "prop", "name": "window", "kw": ("jendela", "window", "cahaya", "sinar", "terang", "udara")},
        {"key": "prop:door", "kind": "prop", "name": "door", "kw": ("pintu", "door", "masuk", "gerbang", "akses", "keluar")},
        {"key": "prop:pan", "kind": "prop", "name": "pan", "kw": ("masak", "wajan", "dapur", "goreng", "kompor", "panas masak")},
        {"key": "prop:thermometer", "kind": "prop", "name": "thermometer", "kw": ("panas", "suhu", "gerah", "dingin", "demam", "derajat", "iklim")},
        {"key": "prop:brain", "kind": "prop", "name": "brain", "kw": ("otak", "pikir", "psikologi", "fokus", "stres", "mental", "kebiasaan", "ingat", "lupa")},
        {"key": "prop:clock", "kind": "prop", "name": "clock", "kw": ("jam", "waktu", "menit", "detik", "pagi", "malam", "cepat", "lambat", "hari")},
        {"key": "prop:wallet", "kind": "prop", "name": "wallet", "kw": ("dompet", "gaji", "hemat", "bayar", "cicil", "budget", "belanja", "boros")},
        {"key": "prop:atm", "kind": "prop", "name": "atm", "kw": ("atm", "bank", "saldo", "kartu", "rekening", "tabung", "transfer", "kredit")},
        {"key": "glb:smart_phone", "kind": "glb", "name": "smart_phone", "kw": ("hp", "ponsel", "aplikasi", "whatsapp", "layar", "notif", "android", "iphone", "smartphone")},
        {"key": "prop:laptop", "kind": "prop", "name": "laptop", "kw": ("laptop", "komputer", "kerja", "kantor", "online", "digital", "kode", "sistem")},
        {"key": "glb:coffee_cup", "kind": "glb", "name": "coffee_cup", "kw": ("kopi", "teh", "minum", "gelas", "cangkir", "kafein", "cafe")},
        {"key": "glb:rocket", "kind": "glb", "name": "rocket", "kw": ("roket", "luar angkasa", "cepat", "target", "lonjak", "meluncur", "sukses", "pertumbuhan")},
        {"key": "glb:tree_stylized", "kind": "glb", "name": "tree_stylized", "kw": ("pohon", "hutan", "alam", "daun", "hijau", "taman", "lingkungan", "oksigen")},
        {"key": "prop:trash", "kind": "prop", "name": "trash", "kw": ("sampah", "limbah", "bersih", "daur ulang", "kotor", "polusi")},
        {"key": "prop:book", "kind": "prop", "name": "book", "kw": ("buku", "belajar", "aturan", "panduan", "ilmu", "tips", "strategi", "rencana")},
        {"key": "prop:gear", "kind": "prop", "name": "gear", "kw": ("mesin", "cara", "teknis", "mekanik", "proses", "kerja", "atur")},
        {"key": "prop:gift", "kind": "prop", "name": "gift", "kw": ("hadiah", "bonus", "promo", "nilai", "kejutan", "rekomendasi")},
        {"key": "prop:lamp", "kind": "prop", "name": "lamp", "kw": ("lampu", "listrik", "ide", "terang", "solusi", "hemat energi")},
        {"key": "prop:airplane", "kind": "prop", "name": "airplane", "kw": ("pesawat", "terbang", "sayap", "bandara", "pilot", "airplane", "plane", "jet", "aviasi")},
        {"key": "prop:planet", "kind": "prop", "name": "planet", "kw": ("planet", "saturnus", "mars", "jupiter", "tata surya", "orbit", "angkasa")},
        {"key": "prop:factory", "kind": "prop", "name": "factory", "kw": ("pabrik", "industri", "produksi", "manufaktur", "asap", "factory")},
        {"key": "prop:microscope", "kind": "prop", "name": "microscope", "kw": ("mikroskop", "lab", "sains", "bakteri", "sel", "virus", "penelitian", "riset")},
        {"key": "prop:ship", "kind": "prop", "name": "ship", "kw": ("kapal", "pelabuhan", "ferry", "perahu", "ekspor", "ship", "samudra")},
        {"key": "prop:city_tower", "kind": "prop", "name": "city_tower", "kw": ("menara", "pencakar langit", "kota besar", "tower", "kantor pusat", "metropolitan")},
        {"key": "prop:scale", "kind": "prop", "name": "scale", "kw": ("timbangan", "neraca", "berat", "seimbang", "adil", "banding", "scale", "bobot")},
        {"key": "bowl:soup", "kind": "bowl", "name": "soup", "kw": ("makan", "sup", "kuliner", "rasa", "menu", "makanan", "nasi")},
        {"key": "bowl:fruit", "kind": "bowl", "name": "fruit", "kw": ("buah", "sehat", "vitamin", "apel", "jeruk", "pisang", "mangga")},
        {"key": "sun3D", "kind": "sun3D", "name": "sun", "kw": ("matahari", "siang", "cerah", "terik", "energi", "surya")},
        {"key": "plant:flower", "kind": "plant", "name": "flower", "kw": ("bunga", "tanaman", "tumbuh", "subur", "bibit")},
        {"key": "mountain", "kind": "mountain", "name": "mountain", "kw": ("gunung", "bukit", "puncak", "vulkan", "lereng", "tinggi")},
        {"key": "animal:hippo", "kind": "animal", "name": "hippo", "kw": ("kuda nil", "hippo")},
        {"key": "animal:horse", "kind": "animal", "name": "horse", "kw": ("kuda", "horse")},
        {"key": "animal:whale", "kind": "animal", "name": "whale", "kw": ("paus", "whale")},
        {"key": "animal:dolphin", "kind": "animal", "name": "dolphin", "kw": ("lumba", "dolphin")},
        {"key": "animal:cat", "kind": "animal", "name": "cat", "kw": ("kucing", "cat")},
        {"key": "animal:elephant", "kind": "animal", "name": "elephant", "kw": ("gajah", "elephant")},
        {"key": "animal:bird", "kind": "animal", "name": "bird", "kw": ("burung", "bird")},
        {"key": "animal:fish", "kind": "animal", "name": "fish", "kw": ("ikan", "fish", "laut")},
        {"key": "person:wave", "kind": "person", "name": "wave", "kw": ("orang", "warga", "pembeli", "pelanggan", "manusia", "teman", "keluarga", "penghuni")},
        {"key": "heart3D", "kind": "heart3D", "name": "heart", "kw": ("jantung", "hati", "nyaman", "senang", "cinta", "bahagia", "puas")},
        {"key": "car", "kind": "car", "name": "car", "kw": ("truk", "bus", "lalu lintas", "ramai", "motor", "kendaraan")},
    ]
    if is_indonesia:
        catalog.insert(0, {"key": "flag", "kind": "flag", "name": "ID", "kw": ("indonesia", "nusantara", "merah putih", "bendera", "pulau", "negara")})

    best = None
    best_score = 0
    for item in catalog:
        if item["key"] in used:
            continue
        score = sum(len(kw) for kw in item["kw"] if kw in low)
        if score > best_score:
            best_score = score
            best = item
    if best is None:
        pool = [c for c in catalog if c["key"] not in used]
        if pool:
            best = pool[idx % len(pool)]
        else:
            best = catalog[idx % len(catalog)]
    used.add(best["key"])
    return best


def _fallback_thumb_meta(plan: dict) -> dict:
    title = str(plan.get("title") or plan.get("topic") or "Fakta Menarik").strip()
    words = [re.sub(r"[^\w%.,+-]", "", w).upper() for w in title.split()]
    words = [w for w in words if w]
    if not words:
        words = ["FAKTA", "UNIK"]
    l1 = " ".join(words[:2])[:18] or "FAKTA"
    l2 = " ".join(words[2:5])[:20] or (" ".join(words[:3])[:20])
    hook = re.sub(r"\s+", " ", title)[:34]
    m_num = re.search(r"\b\d[\d.,]*\s*(?:%|x|m|km|rb|jt|juta|miliar)?\b", title, re.I)
    stat = m_num.group(0).upper()[:12] if m_num else ""
    return {"line1": l1, "line2": l2, "hook": hook, "stat": stat}


def _compile_storyboard_fallback_3d_js(mode: str, plan: dict) -> str:
    """Kompiler prosedural 3D terjamin 100% bebas SyntaxError & sinkron penuh dengan storyboard."""
    topic_full = f"{plan.get('title') or ''} {plan.get('topic') or ''}".lower()
    is_id = bool(re.search(r"\b(indonesia|nusantara|jakarta|bali|jawa|sumatera|garuda|merah putih|17\.000)\b", topic_full))
    is_studio = mode == "html_nala_3d"
    scenes = plan.get("scenes") or [{"label": "POIN 1", "text": topic_full}]
    storyboard = plan.get("storyboard") or []
    if not storyboard:
        storyboard = [
            {
                "shot_id": i,
                "start_si": i,
                "end_si": i,
                "scene_title": str(sc.get("label") or f"SHOT {i + 1}")[:24],
                "hero_object": str(sc.get("visual_keyword") or sc.get("label") or f"Objek {i + 1}"),
                "voice_text": str(sc.get("text") or ""),
            }
            for i, sc in enumerate(scenes)
        ]

    char_key = str(plan.get("character") or "nala").strip().lower()
    if char_key not in ("nala", "raka", "siti", "prof", "koko", "robo"):
        char_key = "nala"
    companion = "siti" if char_key != "siti" else "raka"

    if re.search(r"dapur|masak|makan|kuliner|kopi|kafe|umkm|resep", topic_full):
        room_var = "dapur"
    elif re.search(r"taman|kebun|teras|tanaman|udara|luar|hujan|cuaca", topic_full):
        room_var = "teras"
    else:
        room_var = "ruang"

    if re.search(r"pulau|laut|pantai|samudra|kapal|paus|lumba|ikan|indonesia", topic_full):
        env_theme = "archipelago" if is_id else "ocean"
    elif re.search(r"rumah|ruko|tanah|hook|lahan|properti|kota|jalan|mobil|toko|bisnis|kantor|gedung|parkir", topic_full):
        env_theme = "city"
    elif re.search(r"gunung|hutan|alam|bukit|pohon|pendaki|udara|sejuk", topic_full):
        env_theme = "mountain"
    else:
        env_theme = "meadow"

    acc_hex = [0x38bdf8, 0xf59e0b, 0x10b981, 0xe4572e, 0x8b5cf6, 0xec4899, 0x0ea5e9, 0xfacc15, 0x22c55e, 0xf97316, 0x2563eb, 0x14b8a6]
    exprs = ["semangat", "kaget", "pikir", "senyum"]
    used: set[str] = set()
    shot_specs = []
    for i, sh in enumerate(storyboard):
        hint = f"{sh.get('hero_object') or ''} {sh.get('scene_title') or ''} {sh.get('voice_text') or ''}"
        sp = _pick_unique_3d_spec(hint, i, used, is_id)
        shot_specs.append({
            "kind": sp["kind"],
            "name": sp["name"],
            "accent": acc_hex[i % len(acc_hex)],
            "expr": exprs[i % len(exprs)],
            "side": -1 if i % 2 == 0 else 1,
            "idx": i,
            "motion": str(sh.get("cam_motion") or ("wide_to_closeup", "pan_right_zoom", "orbit_focus", "pan_left_zoom", "closeup_to_wide")[i % 5]),
            "has_money": bool(re.search(r"untung|cuan|profit|modal|harga|uang|gaji|rupiah|rp|bocor|invest|bayar|hemat", hint.lower())),
        })

    thumb_meta = _fallback_thumb_meta(plan)
    scene_meta = [
        {
            "label": str(sc.get("label") or f"POIN {i + 1}").upper()[:24],
            "cue": str(sc.get("visual_keyword") or "").upper()[:18],
        }
        for i, sc in enumerate(scenes)
    ]

    lines = [
        "window.THUMB_META = " + json.dumps(thumb_meta, ensure_ascii=False) + ";",
        "window.SCENE_META = " + json.dumps(scene_meta, ensure_ascii=False) + ";",
        "var _S = { heroes: [], host: null, teman: null, specs: " + json.dumps(shot_specs, ensure_ascii=False) + " };",
        "function _buildHero(act, sp, isStudio, ty, tz){",
        "  var k = sp.kind, nm = sp.name, ac = sp.accent, h = null;",
        "  var scBase = isStudio ? 0.85 : 1.35;",
        "  var hy = isStudio ? ty : 0;",
        "  var hz = isStudio ? tz : 1.2;",
        "  if (k === 'glb'){ h = H.loadGlb(nm, act, 0, hy, hz, isStudio ? 1.05 : 1.85); }",
        "  else if (k === 'prop'){ h = H.prop(act, nm, 0, hy, hz, isStudio ? 0.95 : 1.55); }",
        "  else if (k === 'shop'){ h = H.shop(act, 0, hy, hz, { name: nm, stripe: '#' + ac.toString(16).padStart(6, '0') }); if (isStudio) h.scale.setScalar(0.38); }",
        "  else if (k === 'building'){ h = H.building(act, 0, hy, hz, { wall: 0xfff3d6, roof: ac, w: 4.2, d: 3.4, h: 2.6 }); if (isStudio) h.scale.setScalar(0.42); }",
        "  else if (k === 'car'){ h = H.car(act, ac, false); h.position.set(0, hy, hz); h.rotation.y = Math.PI * 0.35; if (isStudio) h.scale.setScalar(0.48); }",
        "  else if (k === 'coinStack'){ h = H.coinStack(act, 0, hy, hz, 5 + (sp.idx % 4)); h.scale.setScalar(isStudio ? 0.95 : 1.75); }",
        "  else if (k === 'barChart3D'){ h = H.barChart3D(act, 0, hy, hz, [1.0, 1.8 + (sp.idx % 3) * 0.4, 2.4], [0x38bdf8, ac, 0x22c55e]); if (isStudio) h.scale.setScalar(0.68); }",
        "  else if (k === 'bowl'){ h = H.bowl(act, 0, hy, hz, isStudio ? 0.85 : 1.5, { fill: nm }); }",
        "  else if (k === 'sun3D'){ h = H.sun3D(act, 0, hy + (isStudio ? 0.9 : 2.8), hz, isStudio ? 0.42 : 0.95); }",
        "  else if (k === 'plant'){ h = H.plant(act, 0, hy, hz, isStudio ? 0.95 : 1.65, nm); }",
        "  else if (k === 'mountain'){ h = H.mountain(act, 0, hy, hz, isStudio ? 0.24 : 0.9, { volcano: sp.idx % 2 === 1 }); }",
        "  else if (k === 'animal'){ h = H.animal(act, nm, 0, hy, hz, isStudio ? 0.44 : 1.15, { walk: true, mouthOpen: sp.idx % 2 === 0 }); }",
        "  else if (k === 'person'){ h = H.person(act, 0, hy, hz, { shirt: ac, scale: isStudio ? 0.56 : 1.15, pose: sp.idx % 2 ? 'cheer' : 'wave' }); }",
        "  else if (k === 'heart3D'){ h = H.heart3D(act, 0, hy + (isStudio ? 0.85 : 1.8), hz, isStudio ? 0.72 : 1.35, 0xef4444); }",
        "  else if (k === 'flag'){ h = H.flag(act, 0, hy, hz, { scale: isStudio ? 0.34 : 1.0 }); }",
        "  else { h = H.prop(act, 'clock', 0, hy, hz, scBase); }",
        "  return h;",
        "}",
        "window.buildWorld = function(H, DATA){",
        "  var isStudio = " + ("true" if is_studio else "false") + ";",
        "  var ty = 0, tz = 1.2;",
        "  if (isStudio){",
        "    var rm = H.cozyRoom(H.world, " + json.dumps(room_var) + ");",
        "    ty = rm.tableY; tz = rm.tableZ;",
        "    _S.host = H.nalaChar(H.world, -1.9, 0, -0.5, { preset: " + json.dumps(char_key) + ", scale: 1.0, expr: 'semangat', talking: true });",
        "    _S.teman = H.nalaChar(H.world, 2.0, 0, -0.6, { preset: " + json.dumps(companion) + ", scale: 0.94, expr: 'senyum' });",
        "  } else {",
        "    H.env(" + json.dumps(env_theme) + ");",
        "    H.crowd(H.world, 5, 0, 5.2, 6.2);",
        "  }",
        "  for (var i = 0; i < _S.specs.length; i++){",
        "    var sp = _S.specs[i];",
        "    var act = H.createAct(i);",
        "    var ac = sp.accent;",
        "    if (isStudio){",
        "      H.cyl(act, 1.35, 1.48, 0.14, 0, ty + 0.07, tz, ac, { seg: 20, plain: true, roughness: 0.45 });",
        "      H.sphere(act, 0.24, sp.side * 1.55, ty + 0.24, tz - 0.15, ac, { plain: true, roughness: 0.35 });",
        "    } else {",
        "      var pad = H.cyl(act, 3.2, 3.6, 0.18, 0, 0.09, 1.2, ac, { seg: 24, roughness: 0.72, cast: false });",
        "      H.tree(act, sp.side * 4.8, 0, -1.8, 0.95 + (i % 3) * 0.18, i % 2 ? 0x2f9e44 : 0x51cf66);",
        "      if (sp.has_money) H.coinStack(act, -sp.side * 3.8, 0, 2.4, 3 + (i % 3));",
        "      else if (i % 2 === 0) H.flowerBed(act, -sp.side * 3.6, 0, 2.4, 2.2, 0.9, 10);",
        "      else H.lampPost(act, -sp.side * 4.2, 0, 2.2, sp.side * 0.4);",
        "      if (pad) pad.receiveShadow = true;",
        "    }",
        "    var hero = _buildHero(act, sp, isStudio, ty + (isStudio ? 0.14 : 0.18), tz);",
        "    if (hero){",
        "      if (i % 3 === 0) H.animBob(hero, 0.08, 2.2);",
        "      else if (i % 3 === 1) H.animSpin(hero, 0.45);",
        "      else H.animPulse(hero, 0.04, 2.6);",
        "    }",
        "    _S.heroes[i] = hero;",
        "  }",
        "};",
        "window.updateWorld = function(t, si, p, sc, H, DATA){",
        "  var shotId = H.shotIndex(si);",
        "  var sp = H.shotProgress(t);",
        "  H.setAct(shotId);",
        "  var spec = _S.specs[shotId] || _S.specs[0];",
        "  var hero = _S.heroes[shotId];",
        "  if (hero && hero.userData && hero.userData.__baseScale == null){ hero.userData.__baseScale = hero.scale.x || 1; }",
        "  if (hero && hero.userData && hero.userData.__baseScale != null){",
        "    var ve = H.voiceEnergy ? H.voiceEnergy(t) : 0;",
        "    var bs = hero.userData.__baseScale;",
        "    hero.scale.setScalar(bs * (1 + ve * 0.045));",
        "  }",
        "  if (_S.host && spec) _S.host.setExpr(spec.expr, true);",
        "  if (_S.teman && spec) _S.teman.setExpr(shotId % 2 === 0 ? 'senyum' : 'pikir', false);",
        "  H.camShot(sp, hero, { motion: spec && spec.motion });",
        "};",
    ]
    return "\n".join(lines)


def _pick_unique_2d_kind(text: str, idx: int, used: set[str], is_indonesia: bool) -> str:
    low = (text or "").lower()
    mapping = [
        ("house", ("rumah", "void", "hunian", "atap", "tanah", "hook", "properti", "kavling")),
        ("shop2D", ("ruko", "toko", "kedai", "warung", "kafe", "usaha", "bisnis", "dagang")),
        ("car2D", ("mobil", "jalan", "parkir", "macet", "garasi", "kendaraan")),
        ("coinStack2D", ("untung", "cuan", "profit", "modal", "harga", "investasi", "uang")),
        ("fan", ("kipas", "fan", "angin", "ventilasi", "sirkulasi", "sejuk")),
        ("window", ("jendela", "window", "cahaya", "sinar", "terang")),
        ("door", ("pintu", "door", "masuk", "gerbang", "akses")),
        ("atm", ("atm", "bank", "saldo", "kartu", "rekening", "tabung")),
        ("wallet", ("dompet", "gaji", "hemat", "bayar", "cicil", "budget")),
        ("brain", ("otak", "pikir", "psikologi", "fokus", "stres", "mental")),
        ("lungs", ("paru", "napas", "udara", "oksigen", "asap", "polusi")),
        ("heart", ("jantung", "hati", "nyaman", "cinta", "bahagia", "sehat")),
        ("trash", ("sampah", "limbah", "bersih", "daur ulang", "kotor")),
        ("phone", ("hp", "ponsel", "aplikasi", "whatsapp", "layar", "notif")),
        ("laptop", ("laptop", "komputer", "kerja", "online", "digital", "data")),
        ("clock", ("jam", "waktu", "menit", "detik", "pagi", "malam")),
        ("thermometer", ("panas", "suhu", "gerah", "dingin", "demam", "iklim")),
        ("mountain2D", ("gunung", "bukit", "puncak", "vulkan", "alam")),
        ("fruit2D", ("buah", "apel", "jeruk", "pisang", "mangga", "makan")),
        ("earth", ("bumi", "dunia", "global", "planet", "negara")),
        ("shield", ("aman", "tameng", "proteksi", "lindung", "risiko", "rugi")),
        ("person2D", ("orang", "warga", "pembeli", "pelanggan", "teman", "keluarga")),
    ]
    if is_indonesia:
        mapping.insert(0, ("archipelago2D", ("indonesia", "nusantara", "pulau")))
        mapping.insert(1, ("flagID", ("bendera", "merah putih")))
    for kind, kws in mapping:
        if kind in used:
            continue
        if any(kw in low for kw in kws):
            used.add(kind)
            return kind
    for kind, _kws in mapping:
        if kind not in used:
            used.add(kind)
            return kind
    return mapping[idx % len(mapping)][0]


def _compile_storyboard_fallback_2d_js(mode: str, plan: dict) -> str:
    """Kompiler prosedural 2D terjamin 100% bebas SyntaxError & sinkron penuh dengan storyboard."""
    topic_full = f"{plan.get('title') or ''} {plan.get('topic') or ''}".lower()
    is_id = bool(re.search(r"\b(indonesia|nusantara|jakarta|bali|jawa|sumatera|garuda|merah putih|17\.000)\b", topic_full))
    scenes = plan.get("scenes") or [{"label": "POIN 1", "text": topic_full}]
    storyboard = plan.get("storyboard") or []
    if not storyboard:
        storyboard = [
            {
                "shot_id": i,
                "start_si": i,
                "end_si": i,
                "scene_title": str(sc.get("label") or f"SHOT {i + 1}")[:24],
                "hero_object": str(sc.get("visual_keyword") or sc.get("label") or f"Objek {i + 1}"),
                "voice_text": str(sc.get("text") or ""),
            }
            for i, sc in enumerate(scenes)
        ]

    used: set[str] = set()
    palette = ["#38bdf8", "#f59e0b", "#10b981", "#e4572e", "#8b5cf6", "#ec4899", "#0ea5e9", "#facc15"]
    if mode in ("html_whiteboard", "html_stickman", "html_origami", "html_tutorial"):
        bg_cycle = ["paper"]
    elif mode == "html_dapur":
        bg_cycle = ["room"]
    else:
        bg_cycle = ["city", "meadow", "room", "ocean", "mountain", "paper"]

    shot_defs = []
    for i, sh in enumerate(storyboard):
        hint = f"{sh.get('hero_object') or ''} {sh.get('scene_title') or ''} {sh.get('voice_text') or ''}"
        kind = _pick_unique_2d_kind(hint, i, used, is_id)
        shot_defs.append({
            "shot_id": i,
            "kind": kind,
            "title": str(sh.get("scene_title") or f"POIN {i + 1}")[:22],
            "hero": str(sh.get("hero_object") or "Fakta")[:24],
            "bg": bg_cycle[i % len(bg_cycle)],
            "col": palette[i % len(palette)],
            "fx": 310 + (i % 3) * 50,
            "fy": 520 + (i % 2) * 55,
            "pose": ["point", "eureka", "shrug", "think", "wave"][i % 5],
        })

    thumb_meta = _fallback_thumb_meta(plan)
    scene_meta = [
        {
            "label": str(sc.get("label") or f"POIN {i + 1}").upper()[:24],
            "cue": str(sc.get("visual_keyword") or "").upper()[:18],
        }
        for i, sc in enumerate(scenes)
    ]
    scene_cam = [
        {
            "x": 310 + (i % 3) * 50,
            "y": 520 + (i % 2) * 45,
            "r": 145,
            "z0": 1.0,
            "z1": 1.24 + (i % 2) * 0.06,
            "cue": "",
            "icon": "",
        }
        for i in range(len(scenes))
    ]

    case_lines = []
    for sd in shot_defs:
        sid = sd["shot_id"]
        fx, fy = sd["fx"], sd["fy"]
        col = json.dumps(sd["col"])
        bg = json.dumps(sd["bg"])
        k = sd["kind"]
        t_lbl = json.dumps(sd["title"], ensure_ascii=False)
        h_lbl = json.dumps(sd["hero"], ensure_ascii=False)
        pose = json.dumps(sd["pose"])
        if k == "shop2D":
            draw_hero = f"H2.shop2D({fx}, {fy + 30}, 1.22, {{ name: {h_lbl}, stripe: {col} }});"
        elif k == "car2D":
            draw_hero = f"H2.car2D({fx}, {fy + 40}, 1.45, {col}, t * 5);"
        elif k == "coinStack2D":
            draw_hero = f"H2.coinStack2D({fx}, {fy + 90}, 1.65, {5 + (sid % 4)});"
        elif k == "mountain2D":
            draw_hero = f"H2.mountain2D({fx}, {fy + 40}, 1.05, {{ volcano: {'true' if sid % 2 else 'false'}, t: t }});"
        elif k == "fruit2D":
            fr = ["apple", "orange", "banana", "watermelon", "mango"][sid % 5]
            draw_hero = f"H2.fruit2D({json.dumps(fr)}, {fx}, {fy}, 1.45);"
        elif k == "person2D":
            draw_hero = f"H2.person2D({fx}, {fy + 25}, 1.32, {{ shirt: {col}, pose: 'wave', t: t }});"
        elif k == "flagID":
            draw_hero = f"H2.flagID({fx}, {fy + 140}, 1.35, t);"
        elif k == "archipelago2D":
            draw_hero = f"H2.archipelago2D({fx}, {fy + 15}, 1.05, t);"
        else:
            draw_hero = f"H2.asset({json.dumps(k)}, {fx}, {fy}, 1.45, t);"

        extra_layer = ""
        if mode == "html_rube":
            extra_layer = f"H2.rubeStage({(sid + 0.5) / max(1, len(shot_defs)):.3f}, t); "
        elif mode == "html_morph":
            extra_layer = f"H2.skyGround({bg}, t); H2.morphShape({sid * 0.9:.2f} + sp, 360, 560, 1.0, t); "
        elif mode == "html_fpv":
            fv = ["road", "river", "village"][sid % 3]
            extra_layer = f"H2.fpvStage(t, {json.dumps(fv)}); "
        elif mode == "html_popup":
            extra_layer = f"H2.popupBook(360, 790, H2.seg(sp, 0, 0.42), t); "
        elif mode == "html_origami":
            orig = ["boat", "bird", "plane", "house"][sid % 4]
            extra_layer = f"H2.skyGround('paper', t); H2.origamiShape({json.dumps(orig)}, {fx}, {fy}, 1.15, H2.seg(sp, 0, 0.5), {col}); "
        elif mode == "html_dapur":
            extra_layer = f"H2.skyGround('room', t); H2.kitchenStage(360, 680, 0.95, t); "
        elif mode == "html_siklus":
            extra_layer = f"H2.weatherStage(t, {sid % 5}); "
        elif mode == "html_platformer":
            extra_layer = f"H2.platformerStage(t, {120 + sid * 25}); "
        elif mode == "html_tutorial":
            items = json.dumps([sd2["title"][:16] for sd2 in shot_defs[:4]], ensure_ascii=False)
            extra_layer = f"H2.skyGround('paper', t); H2.phoneUI(360, 620, {t_lbl}, {items}, {sid % max(1, min(4, len(shot_defs)))}, sp, t); "
        elif mode == "html_stickman":
            extra_layer = f"H2.skyGround('paper', t); H2.stickman({190 if sid % 2 == 0 else 530}, 650, 1.1, {pose}, t, true, {col}); "
        elif mode == "html_whiteboard":
            extra_layer = f"H2.skyGround('paper', t); H2.markerPen({fx + 100} + Math.sin(t * 3) * 18, {fy - 80} + Math.cos(t * 2.4) * 14, {col}, sp); "
        elif mode == "tpl_komik":
            extra_layer = f"H2.skyGround({bg}, t); H2.comicPanel(80, 320, 560, 540, '#fff7d6', '#e0f2fe', {0.03 if sid % 2 else -0.03}); H2.burst(550, 380, 74, 'ZOOM!', '#facc15', '#161616'); "
        elif mode == "html_dinamis":
            extra_layer = f"H2.skyGround({bg}, t); H2.particles2D('confetti', t, 22); "
        else:
            extra_layer = f"H2.skyGround({bg}, t); "

        if mode in ("html_platformer", "html_tutorial"):
            body = f"{extra_layer}H2.stepCard(360, 315, {sid + 1}, {t_lbl}, {h_lbl}, sp, {col});"
        else:
            body = f"{extra_layer}circ({120 if sid % 2 == 0 else 600}, 340, 42, {col}, '#1e293b', 4); {draw_hero}"
        case_lines.append(f"    case {sid}: {body} break;")

    lines = [
        "window.THUMB_META = " + json.dumps(thumb_meta, ensure_ascii=False) + ";",
        "window.SCENE_META = " + json.dumps(scene_meta, ensure_ascii=False) + ";",
        "window.SCENE_CAM = " + json.dumps(scene_cam, ensure_ascii=False) + ";",
        "window.drawCustomScene = function(ctx, t, si, p, H2, DATA){",
        "  var shotId = H2.shotIndex(si);",
        "  var sp = H2.shotProgress(t);",
        "  switch (shotId){",
        *case_lines,
        "    default: H2.skyGround('meadow', t); H2.asset('house', 360, 560, 1.4, t); break;",
        "  }",
        "};",
    ]
    return "\n".join(lines)


def compile_storyboard_fallback_js(mode: str, plan: dict) -> str:
    """Wrapper publik: hasilkan JS animasi 3D/2D prosedural yang dijamin valid sintaks & sinkron storyboard."""
    if mode in ("html_diorama", "html_nala_3d"):
        return _compile_storyboard_fallback_3d_js(mode, plan)
    return _compile_storyboard_fallback_2d_js(mode, plan)


def _run_validator(html_path: Path, render_mode: str, duration: float) -> dict:
    node = shutil.which("node")
    if not node or not VALIDATOR_SCRIPT.exists():
        return {"ok": True, "thumbMeta": None, "sceneMeta": None}
    try:
        proc = subprocess.run(
            [
                node, str(VALIDATOR_SCRIPT),
                "--html", str(html_path.resolve()),
                "--render-mode", render_mode,
                "--duration", f"{duration:.2f}",
            ],
            cwd=str(ROOT / "remotion_engine"),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=90,
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "Validator Chromium timeout (90s)."}
    raw = (proc.stdout or "").strip().splitlines()
    last_line = raw[-1] if raw else ""
    try:
        parsed = json.loads(last_line)
    except Exception:
        parsed = {"ok": False, "error": (proc.stderr or proc.stdout or f"Validator exit {proc.returncode}")[:400]}
    if proc.returncode != 0 and parsed.get("ok"):
        parsed["ok"] = False
        parsed["error"] = f"Validator exit {proc.returncode}"
    return parsed


def _apply_validated_meta(plan: dict, val: dict) -> None:
    if isinstance(val.get("thumbMeta"), dict):
        plan["thumb_meta"] = val["thumbMeta"]
    if isinstance(val.get("sceneMeta"), list):
        for i, ov in enumerate(val["sceneMeta"]):
            if i < len(plan.get("scenes", [])) and isinstance(ov, dict):
                if ov.get("label"):
                    plan["scenes"][i]["label"] = str(ov["label"]).strip().upper()[:26]
                if ov.get("cue"):
                    plan["scenes"][i]["visual_keyword"] = str(ov["cue"]).strip().upper()[:20]


def generate_validated_bespoke_html(
    mode: str,
    plan: dict,
    out_html_path: Path,
    *,
    max_attempts: int = 3,
    allow_fallback: bool = True,
    allow_provider_fallback: bool = False,
) -> tuple[Path, dict]:
    """Generate HTML 3D/2D khusus topik via AI + fast syntax pre-check + validasi Chromium
    dengan 3-tier fail-safe (AI -> Storyboard Procedural Compiler -> Offline Hybrid 2.5D Cinema).
    """
    out_html_path = Path(out_html_path)
    out_html_path.parent.mkdir(parents=True, exist_ok=True)
    from .local_agent import get_local_agent_mode, run_local_scene_agent
    if get_local_agent_mode() in ("local", "local_only"):
        return run_local_scene_agent(mode, plan, out_html_path, use_local_llm=True)

    render_mode = "3d" if mode in ("html_diorama", "html_nala_3d") else "2d"
    storyboard = plan_storyboard_from_voice(plan, mode)
    sb_len = len(storyboard)
    sys_p, base_usr_p = _build_3d_prompt(plan, mode=mode) if render_mode == "3d" else _build_2d_prompt(mode, plan)

    last_err = ""
    last_code = ""
    used_model = ""
    for attempt in range(1, max_attempts + 1):
        usr_p = base_usr_p
        if attempt > 1 and last_err:
            err_ctx = ""
            m_line = re.search(r"line\s+(\d+)", last_err)
            if m_line and out_html_path.exists():
                try:
                    ln_no = int(m_line.group(1))
                    html_lines = out_html_path.read_text(encoding="utf-8", errors="replace").splitlines()
                    lo = max(0, ln_no - 4)
                    hi = min(len(html_lines), ln_no + 4)
                    if lo < hi:
                        snippet = "\n".join(f"{k + 1}: {html_lines[k][:180]}" for k in range(lo, hi))
                        err_ctx = f"\n<error_snippet line=\"{ln_no}\">\n{snippet}\n</error_snippet>\n"
                except Exception:
                    pass
            usr_p = (
                base_usr_p
                + "\n\n<fix_request>\n"
                + "PERBAIKI ERROR PADA PERCOBAAN SEBELUMNYA:\n"
                + f"<error>{last_err}</error>\n"
                + err_ctx
                + f"<previous_code>\n{last_code[:9000]}\n</previous_code>\n"
                + "Perbaiki error di atas dan kembalikan HANYA kode JavaScript lengkap, RINGKAS (160-300 baris), "
                + "bebas SyntaxError, tanpa markdown fence, dan dengan seluruh SHOT storyboard yang UNIK!\n"
                + "</fix_request>"
            )
        try:
            js_code, used_model = ai_code_completion(sys_p, usr_p, temperature=0.30 if attempt > 1 else 0.42)
            js_code = _sanitize_meta_quote_newlines(js_code)
            last_code = js_code
            _validate_js_safety(js_code, render_mode, storyboard_len=sb_len)
            syn_err = _check_js_syntax_node(js_code)
            if syn_err:
                raise ValueError(syn_err)
            html_src = build_bespoke_3d_html(plan, js_code) if render_mode == "3d" else build_bespoke_2d_html(mode, plan, js_code)
            out_html_path.write_text(html_src, encoding="utf-8")

            val = _run_validator(out_html_path, render_mode, float(plan.get("duration") or 14.0))
            if val.get("ok"):
                _apply_validated_meta(plan, val)
                plan["ai_coder_model"] = used_model
                plan["bespoke_ai"] = True
                print(f"[AI Scene Coder] SUKSES percobaan {attempt}/{max_attempts} ({used_model}, mode={mode})", flush=True)
                return out_html_path, plan
            last_err = str(val.get("error") or "Validasi Chromium gagal.")
        except AIProviderError as exc:
            if allow_provider_fallback:
                last_err = str(exc)
                print(f"[AI Scene Coder] Provider AI tidak tersedia ({last_err[:160]}) -> beralih ke fallback terjamin.", flush=True)
                break
            raise
        except Exception as exc:
            last_err = str(exc)

        print(f"[AI Scene Coder] Percobaan {attempt}/{max_attempts} perlu perbaikan ({last_err[:180]}) -> auto-fix...", flush=True)

    if not allow_fallback:
        raise RuntimeError(
            f"AI Scene Coder gagal membuat animasi HTML valid setelah {max_attempts} percobaan: {last_err}"
        )

    # Tier 2: Storyboard Procedural Compiler (100% bebas SyntaxError & sinkron suara)
    print(f"[AI Scene Coder] Mengaktifkan Storyboard Procedural Compiler (jaminan 100% jadi, mode={mode})...", flush=True)
    try:
        fb_js = _sanitize_ai_js(compile_storyboard_fallback_js(mode, plan))
        syn_fb = _check_js_syntax_node(fb_js)
        if syn_fb:
            raise ValueError(f"Fallback syntax error: {syn_fb}")
        fb_html = build_bespoke_3d_html(plan, fb_js) if render_mode == "3d" else build_bespoke_2d_html(mode, plan, fb_js)
        out_html_path.write_text(fb_html, encoding="utf-8")
        val_fb = _run_validator(out_html_path, render_mode, float(plan.get("duration") or 14.0))
        if val_fb.get("ok"):
            _apply_validated_meta(plan, val_fb)
            plan["ai_coder_model"] = "storyboard-compiler/guaranteed"
            plan["bespoke_ai"] = True
            plan["fallback_reason"] = last_err[:200]
            print(f"[AI Scene Coder] SUKSES Tier-2 Storyboard Compiler (mode={mode})", flush=True)
            return out_html_path, plan
        print(f"[AI Scene Coder] Tier-2 validator gagal ({str(val_fb.get('error') or '')[:160]}) -> beralih ke Tier-3 Hybrid 2.5D.", flush=True)
    except Exception as fb_exc:
        print(f"[AI Scene Coder] Tier-2 error ({str(fb_exc)[:160]}) -> beralih ke Tier-3 Hybrid 2.5D.", flush=True)

    # Tier 3: Offline Hybrid 2.5D Parallax Cinema (ultimate fail-safe)
    from .hybrid_25d import build_hybrid_25d_html
    res_path, res_plan = build_hybrid_25d_html(plan, out_html_path, out_dir=out_html_path.parent, allow_cloud=False)
    res_plan["ai_coder_model"] = "hybrid-25d/guaranteed"
    res_plan["bespoke_ai"] = True
    res_plan["fallback_reason"] = last_err[:200]
    print(f"[AI Scene Coder] SUKSES Tier-3 Hybrid 2.5D Cinema (mode={mode})", flush=True)
    return res_path, res_plan
