@echo off
chcp 65001 >nul
cd /d "%~dp0extension\test"
echo Trang demo mã QR: http://localhost:5600/demo-qr.html
echo Để cửa sổ này mở trong lúc demo. Đóng cửa sổ để tắt.
start "" "http://localhost:5600/demo-qr.html"
"%~dp0backend\.venv\Scripts\python.exe" -m http.server 5600 --bind 127.0.0.1
pause
