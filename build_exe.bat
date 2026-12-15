@echo off
setlocal enabledelayedexpansion
if not defined APP_VERSION set "APP_VERSION=1.0.0"

echo ========================================================
echo Building CNET WhatsApp Pro - Bulk Sender (Windows .exe)
echo ========================================================

python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python was not found in PATH.
    exit /b 1
)

if not exist "%~dp0download_windows_browser.ps1" (
    echo [ERROR] download_windows_browser.ps1 is missing.
    echo Download the complete updated project folder, including this PowerShell file, then run this script again.
    exit /b 1
)

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install pyinstaller pillow

echo Downloading portable Chrome and matching ChromeDriver...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0download_windows_browser.ps1"
if errorlevel 1 (
    echo [ERROR] Chrome for Testing download or extraction failed.
    exit /b 1
)

echo Preparing executable version metadata for %APP_VERSION%...
powershell -NoProfile -Command "$v=$env:APP_VERSION; $p=$v.Split('.'); $tuple='(' + ($p -join ', ') + ', 0)'; $content=(Get-Content windows_version_info.txt -Raw).Replace('(1, 0, 0, 0)',$tuple).Replace('1.0.0.0',($v+'.0')); New-Item -ItemType Directory -Force build | Out-Null; Set-Content -Path build\windows_version_info.txt -Value $content"
if errorlevel 1 (
    echo [ERROR] Could not prepare executable version metadata.
    exit /b 1
)

echo Running PyInstaller (--onedir --windowed --icon=src/logo.ico)...
python -m PyInstaller ^
  --noconfirm ^
  --clean ^
  --onedir ^
  --windowed ^
  --icon=src/logo.ico ^
  --version-file=build\windows_version_info.txt ^
  --name=CNET-WhatsApp-Pro-Bulk-Sender-releases ^
  --add-data "src\lang\translations.json;src\lang" ^
  --add-data "src\logging.ini;src" ^
  --add-data "src\logo.png;src" ^
  --add-data "src\logo.ico;src" ^
  --add-data "assets\cnet_logo.png;assets" ^
  --hidden-import=pythonjsonlogger.jsonlogger ^
  --hidden-import=src.logcolor ^
  --hidden-import=PyQt5.sip --collect-all selenium ^
  CNET-WhatsApp-Pro-Bulk-Sender-releases.py

if errorlevel 1 (
    echo [ERROR] Build failed.
    exit /b 1
)

if not exist "dist\CNET-WhatsApp-Pro-Bulk-Sender-releases\runtime" mkdir "dist\CNET-WhatsApp-Pro-Bulk-Sender-releases\runtime"
xcopy "runtime\*" "dist\CNET-WhatsApp-Pro-Bulk-Sender-releases\runtime\" /E /I /Y >nul
if errorlevel 1 (
    echo [ERROR] Could not copy the bundled browser into the app output.
    exit /b 1
)

set "ISCC=ISCC.exe"
where ISCC.exe >nul 2>&1
if errorlevel 1 set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (
    echo [ERROR] Inno Setup 6 was not found. Install it from https://jrsoftware.org/isinfo.php
    echo The standalone app is ready, but the setup installer was not created.
    exit /b 1
)

echo Creating setup installer with Inno Setup...
"%ISCC%" windows_installer.iss /DAppVersion=%APP_VERSION%
if errorlevel 1 (
    echo [ERROR] Installer compilation failed.
    exit /b 1
)

echo.
echo [SUCCESS] Standalone Windows folder built at:
echo   dist\CNET-WhatsApp-Pro-Bulk-Sender-releases\CNET-WhatsApp-Pro-Bulk-Sender-releases.exe
echo Setup installer built at:
echo   dist\installer\CNET-WhatsApp-Pro-Bulk-Sender-Setup-v%APP_VERSION%.exe
if not defined GITHUB_ACTIONS pause
