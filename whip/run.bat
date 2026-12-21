@echo off
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0ensure_python.ps1"
if errorlevel 1 exit /b 1
for /f "usebackq delims=" %%P in (`powershell -NoProfile -Command "Get-Content -Encoding UTF8 -TotalCount 1 '%LOCALAPPDATA%\Whip\python.txt'"`) do set "PY=%%P"
schtasks /query /tn Whip >nul 2>&1
if %errorlevel%==0 (
  rem installed as a logon task: start it (runs elevated, no prompt) and open the page
  schtasks /run /tn Whip >nul
  timeout /t 2 /nobreak >nul
  start "" http://localhost:7373
) else (
  "%PY%" server.py
  pause
)
