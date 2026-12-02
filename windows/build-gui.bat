@echo off
setlocal
cd /d "%~dp0\.."
py -3 -m pip install --upgrade pip
py -3 -m pip install hidapi pyinstaller
py -3 -m PyInstaller --noconfirm --clean --windowed --name MK1300-Control-Center --add-data "mk1300;mk1300" mk1300\windows_gui.py
if errorlevel 1 exit /b 1
echo.
echo Build complete: dist\MK1300-Control-Center\MK1300-Control-Center.exe
echo Copy the entire dist\MK1300-Control-Center folder to distribute the app.
pause
