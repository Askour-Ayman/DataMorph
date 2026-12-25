@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv
    if errorlevel 1 goto pythonerror
)
if not exist ".venv\ready10" (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto installerror
    echo ready > ".venv\ready10"
)
".venv\Scripts\python.exe" local.py
if errorlevel 1 pause
exit /b
:pythonerror
echo Install Python 3.12 with the py launcher and try again.
pause
exit /b 1
:installerror
echo Check your connection and follow the installation steps in README.md.
pause
exit /b 1
