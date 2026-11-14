@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Please run setup_observatory.ps1 first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" launch_observatory.py
if errorlevel 1 pause

