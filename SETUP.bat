@echo off
title YT Manga Studio - One-Click Setup
cd /d "%~dp0"
echo Installing Python requirements...
python -m pip install -q -r cloud\requirements.txt
echo.
python cloud\connect_all.py
pause
