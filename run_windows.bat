@echo off
cd /d "%~dp0"
where py >nul 2>&1 || (echo Python launcher not found & pause & exit /b 1)
if not exist data mkdir data
if not exist logs mkdir logs
echo NetworkLab HTTP + WebSocket server: http://localhost:8080
py main.py
pause
