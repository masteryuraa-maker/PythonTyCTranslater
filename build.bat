@echo off
cd /d "%~dp0"
taskkill /f /im PyConvert.exe >nul 2>&1
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
.venv\Scripts\python.exe -m PyInstaller --clean --noconsole --onefile --icon="assets/logo2.ico" --add-data "assets;assets" --name="PyConvert" main.py
pause