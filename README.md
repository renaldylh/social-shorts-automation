---
title: Social Shorts Studio Bot
emoji: 🎬
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
---

# Sistem Otomatisasi Shorts Pengetahuan Umum

Sistem ini dibuat untuk alur **semi-otomatis, bukan full-auto tanpa cek**:
AI membuat ide dan naskah, kamu menyetujui draf yang persis akan terbit,
baru sistem menyiapkan paket upload dan (kalau sudah terhubung) menerbitkannya.

Niche default: pengetahuan umum gaya penjelasan benda sehari-hari,
dengan hook pertanyaan seperti “Kenapa...?” — dibuat orisinal, bukan
menyalin konten kreator lain.

## Yang bisa dan tidak bisa dilakukan sistem ini

Bisa:
- Membuat bank topik dan naskah Shorts 30–50 detik
- Membuat storyboard scene, teks layar, caption per platform, dan hashtag
- Membuat voiceover lewat ElevenLabs kalau API key tersedia
- Menyimpan antrean draf → disetujui → diterbitkan, lengkap dengan log
- Menjalankan mode `dry-run` tanpa menerbitkan apa pun
- Menyiapkan paket siap upload untuk Studio tiap platform

Tidak bisa / tidak dijanjikan:
- Menjamin viral, views, atau lolos algoritma
- Menerbitkan ke semua platform hanya dengan satu “API key” generik.
  Tiap platform punya cara otorisasi sendiri (lihat `docs` di bawah).
- Membuat animasi 3D final secara otomatis dari storyboard. Sistem ini
  menghasilkan prompt scene dan naskah; render animasi tetap lewat tool
  video yang kamu pilih, lalu digabung dengan voiceover.
- Memakai musik berhak cipta seenaknya. Pakai musik bebas royalti dari
  library resmi tiap platform dan cek lisensinya.

## Instalasi cepat (komputer / server)

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# isi .env dengan key kamu saja, jangan commit file .env
```

Jalankan:

```bash
# === MODE 1-KLIK FULL OTOMATIS (OPSI 1: Video MP4 Langsung Jadi!) ===
python -m app.main auto --topic "Kenapa es batu di freezer bisa menyusut sendiri?" --style 2

# === ATAU MODE SEMI-OTOMATIS BERTAHAP (OPSI 2: Draf -> Approve -> Klip -> Assemble) ===
python -m app.main topics
python -m app.main generate --topic "Kenapa air kloset sengaja disisain?" --style 2
python -m app.main list
python -m app.main approve <id-draf>
python -m app.main publish <id-draf> --dry-run

# Setelah klip di-render dari Kling/Runway, rakit video final:
python -m app.main assemble \
  --clips data/output/<id-draf>/clips \
  --narration data/output/<id-draf>/voiceover.mp3 \
  --script data/output/<id-draf>/voice_script.txt \
  --output data/output/<id-draf>/video-final.mp4 \
  --style 2
```

Mode `--live` hanya jalan kalau draf sudah `approved` dan kredensial
platform yang bersangkutan sudah terisi. Kalau belum, sistem berhenti
dengan pesan yang jelas, bukan menerbitkan setengah-setengah.

## Komposisi video baku (sudah disetujui, jangan diubah per video)

Supaya tidak perlu banyak penyesuaian tiap video, semua pengaturan
video final dikunci di satu tempat: `app/video.py` (`SUBTITLE`) dan
`config.json` (`video`).

- **Format:** vertikal 9:16, 720x1280.
- **Animasi (3 opsi, pilih satu per video):**
  - **Opsi 1:** low-poly 3D, selalu berlatar Indonesia — warung kopi,
    kantin kampus, kos, angkringan, jalan Jakarta dengan batik dan motor.
  - **Opsi 2:** anime Jepang 2D, nuansa edukasi anak klasik — warna cerah,
    ekspresif, penjelasan langkah demi langkah lewat cerita anak penasaran
    dan pekerja ahli. Karakternya orisinal, bukan karakter Doraemon itu
    sendiri dan bukan robot kucing biru; yang diambil hanya nuansanya.
  - **Opsi 3:** kartun 2D datar menyatu (single-reference) — inilah gaya
    video aspal kartun dan draf kloset/septic kartun: outline hitam tebal,
    warna flat, tokoh orisinal yang sama di semua scene, latar Indonesia.
    Metodenya wajib satu gambar referensi (lihat di bawah), bukan generate
    ulang tokoh per scene. Opsi 3 ini BUKAN opsi 2 (anime Jepang).
  - Pilih dengan `--style 1`, `--style 2`, atau `--style 3` di `generate` dan `assemble`,
    atau ubah `video.animation.style` di `config.json`. Definisi gaya ada
    di `app/video.py` `ANIMATION_STYLES`.
- **Supaya animasi menyatu, tidak terlihat AI per scene:** jangan generate
  tiap klip dari teks saja, karena tiap klip akan menggambar ulang tokohnya.
  Buat satu gambar referensi karakter dulu (kartun 2D datar, outline tebal,
  warna flat, pakaian dan latar sama), lalu animasikan gambar yang sama
  untuk semua scene, hanya aksinya yang berubah. Cara ini yang dipakai
  di video contoh aspal terbaru: pekerja dan anaknya sama di semua scene.
- **Subtitle:** di **bawah** (bukan tengah), **latar kuning**, teks
  **hitam tebal**, **kecil** (26px), satu baris per frasa pendek
  (maks ~35 karakter). Dibakar dengan ffmpeg `drawtext` + `box`,
  bukan filter subtitle/ASS biasa — karena box kuning ASS terbukti
  tidak muncul (jadi hitam/transparan) di beberapa build ffmpeg.
- **Suara:** narasi dipakai pada kecepatan normal. Video mentah yang
  sedikit diperlambat (`setpts`) supaya pas dengan narasi. Jangan
  pernah memperlambat audio sampai 70% — itu yang membuat suara
  terdengar robot di versi awal.
- **Naskah:** gaya ngobrol natural Indonesia, bukan formal kaku.
  Lihat `app/prompts.py`.

Perintah `assemble` juga menulis `subtitle.srt` di folder output
untuk arsip / upload manual, tapi yang dibakar ke video adalah
versi drawtext yang sama, supaya yang dilihat penonton persis
dengan yang dicek di frame.

Syarat `assemble` di server hosting sendiri: `ffmpeg` + `ffprobe`
terinstal, dan font DejaVu Sans Bold (`apt install fonts-dejavu-core`
di Debian/Ubuntu, atau install font yang sama di server lain).

## API key yang bisa disambungkan

Isi di `.env` (lihat `.env.example`):

| Variabel | Fungsi |
|---|---|
| `AI_API_KEY`, `AI_BASE_URL`, `AI_MODEL` | Naskah AI. Default diarahkan ke DeepSeek yang kompatibel OpenAI. Isi model sesuai akunmu, mis. `deepseek-chat`. |
| `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID` | Voiceover utama. Kalau kosong / kuota habis / ditolak, otomatis fallback ke Edge TTS gratis. gTTS TIDAK dipakai otomatis karena suaranya terlalu robot — hanya kalau `VOICE_PROVIDER=gtts` atau `ALLOW_GTTS_FALLBACK=true`. |
| `META_ACCESS_TOKEN`, `META_INSTAGRAM_ID`, `META_FACEBOOK_PAGE_ID` | Instagram / Facebook via Graph API (butuh token dan izin resmi Meta). |
| `THREADS_ACCESS_TOKEN`, `THREADS_USER_ID` | Threads API. |
| `YOUTUBE_API_KEY` / OAuth | YouTube Data API untuk Shorts. OAuth penuh tidak disertakan di template ini; paket upload tetap bisa dipakai di YouTube Studio. |
| `TIKTOK_ACCESS_TOKEN` | TikTok Content Posting API. Tanpa token resmi, pakai TikTok Studio. |

> Keamanan: jangan pernah menaruh key asli di `config.json`, di chat,
> atau di repo publik. Semua rahasia hanya di `.env` yang ada di
> `.gitignore`.

## Alur kerja mingguan yang mudah dirawat

1. `generate` beberapa draf sekaligus, satu kali seminggu.
2. Buka file di `data/drafts/`, edit kalau perlu, lalu `approve`.
3. `publish --dry-run` dulu untuk memeriksa caption dan paket output.
4. Baru `publish --live` untuk platform yang sudah terhubung.
5. Untuk platform yang belum terhubung API-nya, upload paket di
   `data/output/<id>/` lewat Studio masing-masing.
6. Catat performa di `data/published.json`, lalu ubah satu variabel
   saja minggu berikutnya (mis. hook, durasi, atau format).

## Struktur proyek

```
config.json                 Pengaturan platform, jadwal, dan format
data/topics.json            Bank topik awal (bisa ditambah)
data/drafts/                Draf menunggu persetujuan
data/approved/              Draf yang sudah disetujui
data/output/<id>/           Paket siap upload per draf
data/published.json         Log publikasi
app/
  config.py                 Baca .env dan config.json
  ai.py                     Klien AI kompatibel OpenAI (DeepSeek dsb.)
  prompts.py                Template naskah gaya penjelasan penasaran
  voice.py                  ElevenLabs TTS (opsional)
  subtitles.py              Pecah naskah jadi frasa subtitle baku
  video.py                  Rakit video final: klip + narasi + subtitle bawah latar kuning
  storyboard.py             Scene berlatar Indonesia, teks layar, caption per platform
  queue.py                  Antrean draf / approve / log
  publishers.py             Publisher per platform + mode dry-run
  main.py                   CLI utama
```

## Menjalankan di server dengan Docker

```bash
docker compose up --build -d
docker compose logs -f
```

Container hanya menjalankan CLI / scheduler sesuai perintahmu, bukan
server publik. Jangan membuka port container ke internet tanpa
autentikasi. Untuk jadwal otomatis di server, pakai cron host:

```bash
# contoh: cek antrean setiap Senin 09:00
0 9 * * 1 cd /path/ke/proyek && .venv/bin/python -m app.main status
```

## Perawatan

- Tambah topik di `data/topics.json`, jangan ubah kode untuk tiap video.
- Satu template naskah di `app/prompts.py` untuk semua video.
- Kalau satu platform mengubah API-nya, yang diubah hanya file
  publisher platform itu di `app/publishers.py`.
- Kalau ada publish yang gagal, periksa dulu `data/published.json`
  sebelum mengulang, supaya tidak terbit ganda.
