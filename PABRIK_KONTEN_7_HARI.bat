@echo off
chcp 65001 >nul
title Pabrik Konten 7 Hari (21 Video Shorts Otomatis)
cls
echo ======================================================================
echo    🏭 PABRIK KONTEN 7 HARI (21 VIDEO VERTICAL HD OTOMATIS)
echo ======================================================================
echo.
echo  Sistem akan otomatis:
echo  1. Mengumpulkan 21 topik viral (Sains, Tips & Trik, Kuis, Wikipedia).
echo  2. Menulis naskah dengan Seamless Infinite Loop (Retensi tinggi).
echo  3. Merakit video 9:16 HD + Subtitle Hormozi + Neon Progress Bar.
echo  4. Membuat Cover + Pinned Comment Affiliate + Utas Threads & X.
echo  5. Menjadwalkan otomatis ke Jam Emas FYP (07:30, 12:15, 19:45 WIB).
echo.
echo ======================================================================
echo  Tekan tombol apa saja untuk memulai proses produksi...
echo ======================================================================
pause >nul

echo.
echo [MEMULAI PROSES PRODUKSI...]
echo.
python -m app.main batch --weekly
echo.
echo ======================================================================
echo  PRODUKSI 21 VIDEO SELESAI!
echo  Periksa folder hasil di: data\output\
echo  Jadwal tayang ada di  : data\upload_queue.json
echo ======================================================================
echo.
pause
