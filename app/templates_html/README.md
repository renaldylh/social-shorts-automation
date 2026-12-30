# Template Animasi HTML

12 template animasi vertikal 9:16 (720x1280) dalam satu file HTML mandiri per template.
Tidak butuh internet, aset, atau library eksternal. Label pil di atas dan subtitle
karaoke kata-per-kata di bawah sudah termasuk, mengikuti gaya video diorama tanah L.

## Daftar template

1. `01-stickman.html` — Stickman: kenapa langit biru
2. `02-karakter-kartun.html` — Karakter kartun 2D: dari mana hujan
3. `03-karakter-chibi.html` — Karakter chibi/anime: sinar matahari pagi
4. `04-maskot-hewan.html` — Maskot kucing: kenapa kucing tidur lama
5. `05-robot.html` — Robot: bagaimana internet bekerja
6. `06-whiteboard.html` — Whiteboard: fotosintesis
7. `07-paper-cutout.html` — Paper cutout: gunung dan awan
8. `08-pixel-art.html` — Pixel art: game zaman dulu
9. `09-clay.html` — Clay/plastisin: bentuk awan
10. `10-komik.html` — Komik panel: pahlawan hemat air
11. `11-infografis.html` — Infografis bergerak: sampah plastik
12. `12-peta-perjalanan.html` — Peta perjalanan: kereta Jakarta-Yogyakarta

Setiap template berisi 5 adegan contoh, total sekitar 25 detik.

## Cara membuka

Klik dua kali file `.html`-nya, atau buka dari browser. Animasi langsung berputar.
Ada tombol Play/Pause dan slider waktu di bawah animasi.

## Cara mengganti naskah/topik

Buka file dengan editor teks, cari bagian `const SCENES = [...]` di dekat atas
bagian `<script>`. Ganti isinya:

- `dur` — durasi adegan dalam detik
- `label` — teks label pil di atas
- `sub` — narasi/subtitle adegan itu (kata aktif otomatis berwarna kuning)

Jumlah adegan boleh ditambah atau dikurangi. Simpan, lalu buka lagi di browser.
Gambar/karakter per gaya ada di fungsi `drawStyle(t, si, p)`:
`t` = waktu total, `si` = nomor adegan (mulai 0), `p` = kemajuan adegan 0-1.

## Cara merekam jadi MP4 (nanti, bila mau)

- Buka file dengan tambahan `?record=1` di akhir alamat untuk menyembunyikan
  tombol/slider, lalu rekam layar browser area animasinya.
- Atau render frame-per-frame memakai fungsi `window.seek(t)` yang deterministik:
  panggil `seek(0)`, `seek(1/30)`, `seek(2/30)`, dan seterusnya, tangkap canvas
  tiap langkah, lalu rakit dengan ffmpeg dan tambahkan suara/musik.
- Tambahan `?t=12.5` membuka animasi berhenti di detik 12,5 (berguna untuk cek frame).

## Kesesuaian teks-gambar + zoom in/out (semua template)

Setiap template sekarang punya pemetaan `CAM` di dalam file: tiap adegan
menunjuk elemen visual yang disebut teksnya. Saat kalimat tampil, elemen itu
disorot lingkaran berdenyut + label penunjuk + ikon kecil, dan kamera
zoom in atau zoom out mengikuti subjeknya. Polanya beraneka ragam per gaya:
whiteboard zoom ke sketsa yang digambar, peta zoom mengikuti kota/rute,
infografis zoom ke batang dan angka yang disebut, komik zoom panel dan
karakter, pixel mengikuti karakter, maskot zoom ke kucing, dan seterusnya.
Label pil atas dan subtitle karaoke tetap diam dan terbaca penuh karena
digambar di luar transformasi kamera.

Kalau mengganti topik di `SCENES`, sesuaikan juga `CAM` (x, y = pusat elemen,
r = radius sorotan, z0 -> z1 = zoom awal ke akhir adegan, cue = label
penunjuk, icon = ikon penguat) agar sorotan selalu menunjuk hal yang disebut
subtitle. Nilai z1 satu adegan sama dengan z0 adegan berikutnya supaya
zoom tidak patah antaradegan.
