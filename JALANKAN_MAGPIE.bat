@echo off
chcp 65001 >nul
title Magpie AI Gateway Runner
cls
echo ======================================================================
echo    🪶 MAGPIE LOCAL AI GATEWAY RUNNER (PORT: 3425)
echo ======================================================================
echo.

where magpie >nul 2>nul
if %errorlevel% neq 0 (
    echo [PERHATIAN] Magpie belum terpasang di sistem PATH Anda.
    echo.
    echo Pilihan Pemasangan Magpie:
    echo [1] Install via Go (go install github.com/yetone/magpie@latest)
    echo [2] Unduh binary Windows (.exe) dari GitHub Releases
    echo [3] Keluar
    echo.
    set /p pasang="Pilih opsi pemasangan (1-3) [Default 1]: "
    if "%pasang%"=="2" (
        echo Membuka halaman unduhan Magpie...
        start https://github.com/yetone/magpie-releases/releases
        pause
        exit /b
    ) else if "%pasang%"=="3" (
        exit /b
    ) else (
        where go >nul 2>nul
        if %errorlevel% neq 0 (
            echo [GAGAL] Kompiler Go tidak ditemukan. Silakan unduh manual dari:
            echo https://github.com/yetone/magpie-releases/releases
            start https://github.com/yetone/magpie-releases/releases
            pause
            exit /b
        )
        echo Mengunduh dan mengompilasi Magpie via Go...
        go install github.com/yetone/magpie@latest
        if %errorlevel% neq 0 (
            echo [GAGAL] Gagal memasang via Go. Silakan unduh binary langsung dari GitHub releases.
            pause
            exit /b
        )
        echo [SUKSES] Magpie berhasil dipasang ke GOPATH/bin!
    )
)

echo.
echo Memulai Magpie AI Gateway di 127.0.0.1:3425 ...
echo (Tekan Ctrl+C untuk menghentikan server gateway)
echo.
magpie
pause
