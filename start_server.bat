@echo off
cd /d "%~dp0"
echo Starting Smart Restaurant Python (Flask + SQLite) Server...
start "" http://127.0.0.1:5000
python app.py
pause
