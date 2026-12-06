@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0reset-storage.ps1" Everything
pause
