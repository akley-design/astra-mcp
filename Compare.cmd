@echo off
cd /d "%~dp0"
python -I "%~dp0astra.py" --compare
pause
