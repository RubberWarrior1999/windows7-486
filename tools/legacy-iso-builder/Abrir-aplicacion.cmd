@echo off
cd /d "%~dp0"
python build_iso.py --gui
if errorlevel 1 pause
