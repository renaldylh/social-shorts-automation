@echo off
chcp 65001 >nul
title Menjalankan Model AI Lokal (Ollama)
cls
echo ======================================================================
echo    🎌 MENJALANKAN MODEL AI LOKAL (DEEPSEEK R1 / LLAMA 3 OFFLINE)
echo ======================================================================
echo.

where ollama >nul 2>nul
if %errorlevel% neq 0 (
    echo [PERHATIAN] Ollama belum terpasang di komputer Anda.
    echo.
    echo Cara Pasang Ollama (100%% Gratis, Sekali Klik):
    echo 1. Unduh penginstal Windows di: https://ollama.com/download
    echo 2. Pasang/Install Ollama di laptop/komputer Anda.
    echo 3. Jalankan kembali file .bat ini!
    echo.
    echo Membuka halaman unduhan Ollama di browser Anda...
    start https://ollama.com/download
    echo.
    pause
    exit /b
)

echo [OK] Ollama terdeteksi!
echo.
echo Pilih Model AI Lokal yang Ingin Dijalankan:
echo [1] DeepSeek-R1 (1.5B)  -- Super cepat, hemat RAM (Cocok untuk semua laptop)
echo [2] GLM-4 (9B)          -- Zhipu AI, sangat cerdas & naskah Indonesia alami
echo [3] Qwen 2.5 (3B / 7B)  -- Alibaba, raja struktur sains & akurasi JSON
echo [4] Llama 3 (8B)        -- Meta AI populer
echo.
set /p pilihan="Masukkan nomor pilihan Anda (1-4) [Default 1]: "

if "%pilihan%"=="2" (
    echo Memulai GLM-4...
    ollama run glm4
) else if "%pilihan%"=="3" (
    echo Memulai Qwen 2.5...
    ollama run qwen2.5:3b
) else if "%pilihan%"=="4" (
    echo Memulai Llama 3...
    ollama run llama3
) else (
    echo Memulai DeepSeek-R1 (1.5B)...
    ollama run deepseek-r1:1.5b
)
pause
