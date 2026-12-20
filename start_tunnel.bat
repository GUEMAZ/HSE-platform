@echo off
cd /d "%~dp0"
cloudflared tunnel --protocol http2 --url http://localhost:8000
pause
