@echo off
setlocal
cd /d "%~dp0"
title Sightware GUI Edition - Install

echo.
echo   SIGHTWARE - GUI EDITION - INSTALLER
echo   =================================
echo   Native desktop app. No web server, no browser.
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo   [!] Python was not found on PATH.
    echo       Install Python 3.12+ from https://www.python.org/downloads/
    echo       and make sure "Add python.exe to PATH" is checked.
    pause
    exit /b 1
)

python -c "import sys; raise SystemExit(0 if sys.version_info >= (3,12) else 1)" >nul 2>nul
if errorlevel 1 (
    echo   [!] Python 3.12 or newer is required.
    echo       Install a current version from https://www.python.org/downloads/
    pause
    exit /b 1
)

for /f "tokens=2 delims= " %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo   [1/3] Using Python %PYVER%

python -c "import tkinter" >nul 2>nul
if errorlevel 1 (
    echo   [!] tkinter is missing - reinstall Python and enable tcl/tk.
    pause
    exit /b 1
)
echo         tkinter OK

echo   [2/3] Installing pinned packages...
python -m pip install --quiet -r requirements.txt
if errorlevel 1 (
    echo   [!] Package install failed. Check your internet connection and retry.
    pause
    exit /b 1
)

echo   [3/3] Verifying install...
python -c "import requests, tzdata, PIL, dotenv" >nul 2>nul
if errorlevel 1 (
    echo   [!] Verification failed.
    pause
    exit /b 1
)

echo.
echo   Done. Start Sightware with start.bat (or: python run.py)
echo.

set /p LAUNCH="Launch Sightware now? [y/N] "
if /i "%LAUNCH%"=="y" start "" pythonw run.py
endlocal
