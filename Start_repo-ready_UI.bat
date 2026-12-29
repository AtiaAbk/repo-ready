@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m repo_ready --ui
) else (
    set "PYTHONPATH=src"
    python -m repo_ready --ui
)
if errorlevel 1 pause
