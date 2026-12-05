@echo off
REM ============================================================
REM  DUB5 Enhancer - one-click launcher
REM  Double-click this file to start the app.
REM ============================================================
cd /d "%~dp0"
title DUB5 Enhancer

where python >nul 2>&1
if errorlevel 1 (
    echo Python not found - trying to install it via winget...
    where winget >nul 2>&1
    if errorlevel 1 (
        echo [ERROR] Python is not installed and winget was not found.
        echo Please install Python 3.10+ from https://python.org
        echo ^(tick "Add python.exe to PATH" during setup^), then run this again.
        pause
        exit /b 1
    )
    winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
    if errorlevel 1 (
        echo [ERROR] Automatic Python install failed.
        echo Install Python 3.10+ from https://python.org manually, then run this again.
        pause
        exit /b 1
    )
    REM Refresh PATH for this session
    for /f "usebackq tokens=*" %%i in (`"%LocalAppData%\Microsoft\WindowsApps\python.exe" --version 2^>nul`) do set PYTHON=%%i
    set "PATH=%LocalAppData%\Programs\Python\Python312;%LocalAppData%\Programs\Python\Python312\Scripts;%PATH%"
)

REM Install dependencies on first run (skipped once present)
python -c "import cv2, mss, numpy, pynput" >nul 2>&1
if errorlevel 1 (
    echo [setup] Installing dependencies, please wait...
    python -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Dependency install failed.
        pause
        exit /b 1
    )
)

REM Extra args can be passed, e.g.:  run.bat --window "Game" --follow-window
python app.py %*

echo.
echo DUB5 Enhancer closed.
pause
