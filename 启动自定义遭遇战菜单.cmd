@echo off
chcp 65001 >nul
cd /d "%~dp0"
start "" pythonw custom_encounter_menu.py
if errorlevel 1 (
    python custom_encounter_menu.py
    pause
)
