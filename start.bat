@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -3 -m venv .venv || python -m venv .venv
.venv\Scripts\python -m pip install -q -U -r requirements.txt
.venv\Scripts\python server.py
pause
