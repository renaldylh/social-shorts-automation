@echo off
title Anime Shorts Studio - Web Remote Dashboard
cd /d "%~dp0"
echo ========================================================
echo   MENJALANKAN ANIME SHORTS STUDIO (MOBILE WEB REMOTE)
echo ========================================================
echo Buka di browser Komputer : http://localhost:5000
echo Buka di browser HP (Wi-Fi): http://IP_KOMPUTER_ANDA:5000
echo ========================================================
python -m app.web_ui
pause
