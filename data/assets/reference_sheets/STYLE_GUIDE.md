# Panduan Gaya Visual & Arah Kreatif Rujukan (`reference_sheets`)

Dokumen ini menjadi rujukan resmi arah artistik untuk produksi seri **Animasi Edukasi & Cerita Anak/Dewasa Indonesia**.

## 1. Daftar Sheet Tersimpan
- `01_characters_cast_sheet.jpg` — Pemeran karakter chibi 3D lengkap (`Cecep`, `Neneng`, `Aceng`, `Imas`, `Otoy`, `Emen`, `Otong`).
- `02_props_gadgets_snacks_fx.jpg` — Gadget ajaib (*Alarm Plagiarisme*, *Palu Stempel Raksasa*, *Gunting Kreatif*, *Tabung Ide*, *Tablet Batik*), jajanan legendaris (*Telur Gulung*, *Es Serut*, *Cilok*, *Arum Manis*, *Es Dung-Dung*), mainan jadul (*Layang-layang*, *Gasing*, *Kelereng*), efek visual komik (`WAAAH!`, `POW!`, `ZAAAP!`), & properti prestasi.
- `03_props_school_home_fx3d.jpg` — Alat sekolah & kreasi, balon kata 3D (`IDE!`, `!`, `?`, debu lari), properti kelas & rumah (*meja kayu*, *papan tulis*, *peta Indonesia*, *TV tabung*, *teko lurik*), serta kuliner nusantara (*gorengan*, *bakso*, *es teh plastik*, *nasi bungkus*).
- `04_props_kampung_buildings.jpg` — Bangunan & kendaraan ikonik lokal: *Rumah Kampung*, *Warung Kelontong*, *Pos Ronda*, *Gapura Kampung*, *Masjid Kampung*, *Gerobak Kaki Lima*, *Sawah & Saung*, *Becak*, *Angkot*, dan pepohonan tropis.
- `05_backdrops_kampung_kota.jpg` — Latar panorama penuh 2D cat air: **Latar Perkampungan** (atas) dan **Latar Perkotaan Indonesia** (bawah).

## 2. Arah Visual Kombinasi (Hybrid Look)
1. **Karakter & Properti Utama**: 3D chibi hangat dengan pencahayaan lembut ramah keluarga (seperti film animasi anak Indonesia), dipadukan dengan balon kata/FX pop-up dinamis (`WAAAH!`, `IDE!`, debu asap lari).
2. **Latar Belakang**: Lukisan 2D anime/cat-air bertema lokal Indonesia (`Latar Perkampungan` vs `Latar Perkotaan`), memberi kontras bersih agar karakter dan objek 3D menonjol jelas.
3. **Porsi Layar**: 80%+ area layar fokus pada interaksi adegan karakter + properti + latar hidup, bukan sekadar kartu teks statis.

## 3. Ide Pembagian Suara Karakter
- **Imas / Narator**: pembawa cerita hangat, jernih, dan runtut (`id-ID-GadisNeural`).
- **Otong / Cecep / Aceng**: celetukan tanya, reaksi kaget, dan fakta kejutan (`id-ID-ArdiNeural` dengan prosodi & formant dinamis).
- **Neneng / Emen**: suara antusias tinggi untuk hook atau reaksi komikal.

## 4. Rencana Integrasi ke Mesin Remotion (Iterasi Berikutnya)
1. Potong (*crop + alpha matting*) pose masing-masing karakter & properti dari sheet `01..04` menjadi sprite PNG transparan di `remotion_engine/public/assets/cast/` dan `props/`.
2. Potong & *upscale* (`05_backdrops_kampung_kota.jpg`) menjadi latar pan/parallax lebar (`1920px+`) untuk adegan kampung & kota di Remotion.
3. Hubungkan sprite karakter multi-pose (`cecep`, `neneng`, `aceng`, `imas`, `otoy`, `emen`, `otong`) ke komponen `ActionScenes.tsx` & `BeatSpec` (`characterPose`) sehingga animator bisa mengganti pose sesuai dialog beat.
