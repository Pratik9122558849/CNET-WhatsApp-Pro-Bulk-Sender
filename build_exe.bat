@echo off
setlocal enabledelayedexpansion

echo ========================================================
echo Building CNET WhatsApp Pro - Bulk Sender (Windows .exe)
echo ========================================================

python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python was not found in PATH.
    exit /b 1
)

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install pyinstaller pillow

echo Running PyInstaller (--onedir --windowed --icon=src/logo.ico)...
python -m PyInstaller ^
  --noconfirm ^
  --clean ^
  --onedir ^
  --windowed ^
  --icon=src/logo.ico ^
  --add-data "src\lang\translations.json;src\lang" ^
  --add-data "src\logging.ini;src" ^
  --add-data "src\logo.png;src" ^
  --add-data "src\logo.ico;src" ^
  --add-data "assets\cnet_logo.png;assets" ^
  --hidden-import=pythonjsonlogger.jsonlogger ^
  --hidden-import=src.logcolor ^
  --hidden-import=PyQt5.sip ^
  CNET-WhatsApp-Pro-Bulk-Sender-releases.py

if errorlevel 1 (
    echo [ERROR] Build failed.
    exit /b 1
)

echo.
echo [SUCCESS] Standalone Windows folder built at:
echo   dist\CNET-WhatsApp-Pro-Bulk-Sender-releases\CNET-WhatsApp-Pro-Bulk-Sender-releases.exe
echo Copy the entire folder to any Windows PC without Python installed.
pause
