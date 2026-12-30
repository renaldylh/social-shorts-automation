@echo off
chcp 65001 >nul
title Sinkron Secret .env ke GitHub Actions Cloud
echo ==========================================================
echo   SINKRONISASI AMAN .env -^> GITHUB ACTIONS SECRETS
echo   (Nilai API key dienkripsi PyNaCl, tidak pernah dicetak)
echo ==========================================================
python -m app.sync_secrets --restart
echo.
pause
