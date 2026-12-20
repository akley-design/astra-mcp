@echo off
cd /d "%~dp0"
python -I "%~dp0astra.py" --pick
if errorlevel 1 pause
