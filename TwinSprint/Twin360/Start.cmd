@echo off
cd /d "%~dp0"
if exist "..\.venv\Scripts\python.exe" (
  "..\.venv\Scripts\python.exe" run_existing.py
) else (
  python run_existing.py
)
pause
