@echo off
cd /d "%~dp0"
python -I "%~dp0astra.py" --terra --pick
if errorlevel 1 pause
