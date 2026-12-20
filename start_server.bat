@echo off
cd /d "%~dp0"
if not exist server_config.json copy server_config.example.json server_config.json
pip install -r requirements.txt
python hse_server.py
pause
