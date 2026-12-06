@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" agent.py --chat
pause
