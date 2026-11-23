@echo off
title SOCIAL SHORTS AUTOMATION - GENERATOR VIDEO OTOMATIS
cd /d "%~dp0"

:: Cek apakah python terinstal
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo.
    echo ========================================================
    echo [ERROR] Python tidak terdeteksi di komputer Anda!
    echo Silakan install Python 3.10+ dari https://www.python.org
    echo Pastikan centang "Add Python to PATH" saat menginstall.
    echo ========================================================
    echo.
    pause
    exit /b 1
)

:: Jalankan menu interaktif
python -m app.menu

if %errorlevel% neq 0 (
    echo.
    echo Program selesai dengan kode error %errorlevel%.
    pause
)
