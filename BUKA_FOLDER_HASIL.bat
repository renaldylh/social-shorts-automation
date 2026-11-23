@echo off
cd /d "%~dp0"
if not exist "data\output" mkdir "data\output"
explorer.exe "data\output"
