@echo off
cd /d "%~dp0"
if not exist ".venv-release\Scripts\python.exe" (
    echo First-time setup: install Python 3.12, then run py -3.12 setup_demo.py
    pause
    exit /b 1
)
".venv-release\Scripts\python.exe" run_demo.py
if errorlevel 1 pause
