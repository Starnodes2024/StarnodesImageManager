@echo off
REM  SIM v2 launcher - starts the app and opens your browser.
cd /d "%~dp0"
REM Use the library DB in the project folder (not ~/.sim2)
set "SIM_HOME=%~dp0..\.sim2"
if not exist ".venv\Scripts\python.exe" (
  echo  Not installed yet - run install.bat first.
  pause
  exit /b 1
)
.venv\Scripts\python.exe run.py
pause
