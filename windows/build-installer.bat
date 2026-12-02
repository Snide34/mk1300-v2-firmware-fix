@echo off
setlocal
cd /d "%~dp0\.."

where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher not found. Install Python 3.10+ and enable Add Python to PATH.
  pause
  exit /b 1
)

py -3 -m pip install --upgrade pip
if errorlevel 1 exit /b 1
py -3 -m pip install hidapi pyinstaller
if errorlevel 1 exit /b 1

py -3 -m PyInstaller --noconfirm --clean --windowed --name MK1300-Control-Center --add-data "mk1300;mk1300" mk1300\windows_gui.py
if errorlevel 1 exit /b 1

set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (
  echo Inno Setup 6 not found.
  echo Install it from https://jrsoftware.org/isinfo.php, then run this script again.
  pause
  exit /b 1
)

"%ISCC%" windows\mk1300-gui-installer.iss
if errorlevel 1 exit /b 1

echo.
echo Installer created in: installer-output\MK1300-Control-Center-Setup-1.1.0.exe
pause
