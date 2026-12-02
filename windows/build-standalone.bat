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
  echo ERROR: Python is required only on the BUILD computer.
  echo Install Python 3.10+ to create the standalone EXE, then run this again.
  pause
  exit /b 1
)

echo [1/3] Installing build tools and HID runtime...
%PY% -m pip install --upgrade pyinstaller hidapi
if errorlevel 1 goto failed

echo [2/3] Creating one-file standalone Windows application...
%PY% -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name "MK1300-Control-Center" ^
  --hidden-import hid ^
  --collect-binaries hid ^
  --add-data "mk1300;mk1300" ^
  "mk1300\windows_gui.py"
if errorlevel 1 goto failed

echo [3/3] Standalone build complete.
echo EXE: dist\MK1300-Control-Center.exe

echo.
set "ISCC="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if defined ISCC (
  "%ISCC%" windows\mk1300-gui-standalone.iss
  if errorlevel 1 goto failed
  echo Installer: installer-output\MK1300-Control-Center-Setup-1.2.0.exe
) else (
  echo Inno Setup 6 not found. The standalone EXE is ready.
  echo Install Inno Setup 6 later and run windows\mk1300-gui-standalone.iss to create an installer.
)
echo.
echo Done. The target PC does NOT need Python.
pause
exit /b 0

:failed
echo.
echo BUILD FAILED. See the error above.
pause
exit /b 1
