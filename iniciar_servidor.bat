@echo off
cd /d %~dp0
python -m uvicorn app.main:app --host 192.168.100.70 --port 8000 --reload
pause