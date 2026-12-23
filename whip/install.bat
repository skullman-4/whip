@echo off
rem Registers Whip to start at logon with admin rights (one UAC prompt now, none afterwards).
cd /d "%~dp0"
rem admin rights need a Python that normal programs cannot change; without one Whip starts with normal rights
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0ensure_python.ps1" -Machine
if errorlevel 1 powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0ensure_python.ps1"
if errorlevel 1 exit /b 1
for /f "usebackq delims=" %%P in (`powershell -NoProfile -Command "Get-Content -Encoding UTF8 -TotalCount 1 '%LOCALAPPDATA%\Whip\python.txt'"`) do set "PY=%%P"
"%PY%" setup_task.py install
timeout /t 4 /nobreak >nul
start "" http://localhost:7373
