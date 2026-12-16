@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0backend"
.venv\Scripts\python.exe -m scripts.share_ai
pause
