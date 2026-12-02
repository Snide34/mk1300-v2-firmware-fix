@echo off
setlocal
set "MONITOR_EXE=%~dp0MK1300-Caps-Lock-Monitor.exe"
if not exist "%MONITOR_EXE%" set "MONITOR_EXE=%APPDATA%\mk1300-linux\MK1300-Caps-Lock-Monitor.exe"
if not exist "%MONITOR_EXE%" (
  echo MK1300 Caps Lock Monitor was not found.
  echo Keep it beside this BAT file or copy it to %%APPDATA%%\mk1300-linux.
  exit /b 2
)
start "" /min "%MONITOR_EXE%"
endlocal
