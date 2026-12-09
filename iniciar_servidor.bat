@echo off
cd /d %~dp0

start "CruciWord Uvicorn" cmd /k "cd /d %~dp0 && python -m uvicorn app.main:app --host 192.168.100.70 --port 8000 --reload"

timeout /t 2 /nobreak >nul
start "" chrome --incognito http://192.168.100.70:8000

pause