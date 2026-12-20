#!/bin/sh
cd "$(dirname "$0")"
[ -f server_config.json ] || cp server_config.example.json server_config.json
pip install -r requirements.txt
python3 hse_server.py
