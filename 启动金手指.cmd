@echo off
chcp 65001 >nul
cd /d "%~dp0"
pythonw fefw_trainer.py
if errorlevel 1 python fefw_trainer.py
