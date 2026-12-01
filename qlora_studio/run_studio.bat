@echo off
cd /d "%~dp0.."
python qlora_studio\qlora_studio_pyqt5.py
if errorlevel 1 pause
