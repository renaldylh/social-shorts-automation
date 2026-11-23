@echo off
title Anime Shorts Studio - Telegram Multi-Agent Bot
cd /d "%~dp0"
echo ========================================================
echo   MENJALANKAN MULTI-AGENT SHORTS VIA BOT TELEGRAM
echo ========================================================
echo Pastikan TELEGRAM_BOT_TOKEN sudah diisi di file .env
echo Kontrol studio produksi langsung dari smartphone Anda!
echo ========================================================
python -m app.telegram_bot
pause
