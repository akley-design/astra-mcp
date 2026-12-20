@echo off
cd /d "%~dp0"
python -I "%~dp0astra.py" --pick --full
if errorlevel 1 pause
