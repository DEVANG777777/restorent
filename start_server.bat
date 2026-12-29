@echo off
cd /d "%~dp0"
set FLASK_HOST=127.0.0.1
set FLASK_PORT=5000
set FLASK_DEBUG=0
echo ============================================================
echo   Smart Restaurant Python - Opening All 5 Panels in Browser
echo   1) Master Admin   : http://127.0.0.1:5000/tab/admin/quick_login/master_admin
echo   2) Manager        : http://127.0.0.1:5000/tab/manager/quick_login/manager
echo   3) Waiter         : http://127.0.0.1:5000/tab/waiter/quick_login/waiter
echo   4) Kitchen / Chef : http://127.0.0.1:5000/tab/kitchen/quick_login/chef
echo   5) Cashier        : http://127.0.0.1:5000/tab/cashier/quick_login/cashier
echo ============================================================
python app.py --open-tabs
pause
