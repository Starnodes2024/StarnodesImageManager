@echo off
setlocal EnableDelayedExpansion
REM ============================================================
REM  SIM v2 - Starnodes Image Manager :: one-click installer
REM  Usage:  install.bat            (interactive)
REM          install.bat --core     (no AI captioning)
REM          install.bat --gpu      (full, NVIDIA cu128)
REM ============================================================
cd /d "%~dp0"

echo.
echo  SIM v2 installer
 echo  ---------------

REM --- find a Python 3.10+ -------------------------------------
set "PY="
where py >nul 2>nul && (
  for /f "delims=" %%V in ('py -3 -c "import sys;print(sys.version_info[:2]>=(3,10))" 2^>nul') do set "PY=py -3"
)
if not defined PY (
  where python >nul 2>nul && (
    for /f "delims=" %%V in ('python -c "import sys;print(sys.version_info[:2]>=(3,10))" 2^>nul') do set "PY=python"
  )
)
if not defined PY (
  echo  [X] No Python 3.10+ found. Install it from https://python.org
  echo      and check "Add python.exe to PATH" during setup.
  pause
  exit /b 1
)
for /f "delims=" %%V in ('!PY! --version') do echo  Using: %%V

REM --- decide mode ----------------------------------------------
set "MODE=ask"
echo %* | find /i "--core" >nul && set "MODE=core"
echo %* | find /i "--gpu"  >nul && set "MODE=gpu"
if "%MODE%"=="ask" (
  echo.
  echo  [1] Full install  - AI captioning on NVIDIA GPU  (~7 GB download)
  echo  [2] Core only     - browse, search, dedupe, trash, export
  set /p "MODE=  Choose 1 or 2 [default 2]: "
  if "!MODE!"=="1" set "MODE=gpu"
  if "!MODE!"=="2" set "MODE=core"
)

REM --- virtualenv -------------------------------------------------
if not exist ".venv\Scripts\python.exe" (
  echo  Creating virtual environment ...
  !PY! -m venv .venv || (echo  [X] venv creation failed & pause & exit /b 1)
)
set "PIP=.venv\Scripts\python.exe -m pip"

%PIP% install --upgrade pip >nul 2>nul
echo  Installing core dependencies ...
%PIP% install -r requirements.txt || (echo  [X] core install failed & pause & exit /b 1)

if /i "%MODE%"=="gpu" (
  echo.
  echo  Installing GPU captioning stack (torch cu128 + transformers) ...
  echo  This is ~7 GB and may take 15-30 minutes. Grab a coffee.
  %PIP% install torch --index-url https://download.pytorch.org/whl/cu128 || (echo  [!] torch CUDA install failed & pause)
  %PIP% install transformers accelerate || (echo  [!] GPU stack failed - app still works without captions & pause)
)

echo.
echo  [OK] Installed. Start the app with run.bat
 pause
