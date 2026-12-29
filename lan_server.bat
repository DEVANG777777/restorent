@echo off
cd /d "%~dp0"
set FLASK_HOST=0.0.0.0
set FLASK_PORT=5000
set FLASK_DEBUG=0
echo ====================================================
echo   Smart Restaurant - LAN Server (Phone QR Ready)
echo   Listening on 0.0.0.0:%FLASK_PORT% (debug=0)
echo ====================================================
python -c "from helpers import get_lan_ip; ip = get_lan_ip() or 'YOUR-PC-IP'; print(f'Customer / Phone URL: http://{ip}:5000')"
python app.py
pause
