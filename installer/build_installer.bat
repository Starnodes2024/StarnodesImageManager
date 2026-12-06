@echo off
setlocal EnableDelayedExpansion
REM ============================================================
REM  Build SIM-v2-Setup.exe  (Inno Setup required - auto-installed
REM  for the current user if missing, no admin rights needed)
REM ============================================================
cd /d "%~dp0"

set "ISCC="
where iscc >nul 2>nul && set "ISCC=iscc"
if not defined ISCC if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" set "ISCC=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"

if not defined ISCC (
  echo  Inno Setup not found - downloading ...
  powershell -NoProfile -Command "$ProgressPreference='SilentlyContinue'; Invoke-WebRequest -Uri 'https://github.com/jrsoftware/issrc/releases/download/is-6_7_4/innosetup-6.7.4.exe' -OutFile '%TEMP%\innosetup.exe' -UseBasicParsing" || (echo  [X] download failed & pause & exit /b 1)
  echo  Installing Inno Setup for the current user ...
  "%TEMP%\innosetup.exe" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CURRENTUSER || (echo  [X] Inno Setup install failed & pause & exit /b 1)
  del "%TEMP%\innosetup.exe" >nul 2>nul
  set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
)

if not exist "%ISCC%" if not defined ISCC (echo  [X] ISCC.exe not found & pause & exit /b 1)

echo  Compiling installer ...
"%ISCC%" setup.iss || (echo  [X] compile failed & pause & exit /b 1)

echo.
echo  [OK] Done:  dist\ folder contains the setup .exe
explorer "%~dp0..\dist"
pause
