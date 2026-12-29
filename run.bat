@echo off
title FileSense AI — Launcher
cd /d "%~dp0"

echo ========================================================
echo   FileSense AI v1.0.0 — Intelligent File Management
echo   Developer: Mashal Khan
echo ========================================================
echo.

if exist "dist\FileSense-AI-Portable.exe" (
    echo Starting FileSense-AI-Portable.exe...
    start "" "dist\FileSense-AI-Portable.exe"
    exit /b 0
)

if exist "dist\win-unpacked\FileSense AI.exe" (
    echo Starting FileSense AI desktop app...
    start "" "dist\win-unpacked\FileSense AI.exe"
    exit /b 0
)

if exist "node_modules\electron\dist\electron.exe" (
    echo Starting FileSense AI in Electron dev mode...
    start "" "node_modules\electron\dist\electron.exe" .
    exit /b 0
)

echo Launching FileSense AI Python backend directly...
start "" http://127.0.0.1:51789
python backend\app.py
