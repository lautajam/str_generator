@echo off
rem Genera dist\Transcriptor\Transcriptor.exe
cd /d "%~dp0"
if not exist .venv python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m PyInstaller --noconfirm --clean Transcriptor.spec
echo.
echo Listo: dist\Transcriptor\Transcriptor.exe
pause
