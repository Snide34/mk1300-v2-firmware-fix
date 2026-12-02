@echo off
setlocal EnableExtensions
cd /d "%~dp0\.."

set "PY="
where py >nul 2>&1
if not errorlevel 1 set "PY=py -3"
if not defined PY (
  where python >nul 2>&1
  if not errorlevel 1 set "PY=python"
)
if not defined PY (
  echo ERROR: Python is required on the build computer.
  exit /b 1
)

%PY% -m pip install --upgrade pyinstaller hidapi
if errorlevel 1 exit /b 1

%PY% -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name "MK1300-Control-Center-CapsSnapshot" ^
  --hidden-import hid --collect-binaries hid ^
  --add-data "mk1300;mk1300" "mk1300\windows_gui.py"
if errorlevel 1 exit /b 1

%PY% -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name "MK1300-Caps-Lock-Monitor" ^
  --hidden-import hid --collect-binaries hid ^
  --add-data "mk1300;mk1300" "mk1300\caps_lock_monitor.py"
if errorlevel 1 exit /b 1

copy /y "windows\Start-MK1300-Caps-Lock-Monitor.bat" "dist\Start-MK1300-Caps-Lock-Monitor.bat" >nul
echo Build complete. Files are in dist\.
