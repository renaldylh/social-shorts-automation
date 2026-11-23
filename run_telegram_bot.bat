@echo off
title Telegram Studio Bot - Social Shorts Automation
cd /d "%~dp0"
echo ============================================================
echo   MEMULAI TELEGRAM STUDIO BOT (@socialbyaldy_bot)
echo   Kirim /start di Telegram untuk mengontrol studio dari HP!
echo ============================================================
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m app.telegram_bot
) else (
    python -m app.telegram_bot
)
pause
