@echo off
rem Removes the Whip logon task and stops Whip (one UAC prompt). This folder and your settings stay.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0ensure_python.ps1" -Check
if errorlevel 1 exit /b 1
for /f "usebackq delims=" %%P in (`powershell -NoProfile -Command "Get-Content -Encoding UTF8 -TotalCount 1 '%LOCALAPPDATA%\Whip\python.txt'"`) do set "PY=%%P"
"%PY%" setup_task.py uninstall
