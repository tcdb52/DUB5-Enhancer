@echo off
REM ============================================================
REM  DUB5 Enhancer - build a standalone .exe with PyInstaller
REM  Output: temp\dist\DUB5 Enhancer.exe  (single file, no console)
REM ============================================================
cd /d "%~dp0"
title DUB5 Enhancer - Build EXE

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python was not found on PATH.
    pause
    exit /b 1
)

echo [setup] Checking PyInstaller...
python -m pip show pyinstaller >nul 2>&1
if errorlevel 1 (
    echo [setup] Installing PyInstaller...
    python -m pip install pyinstaller
    if errorlevel 1 (
        echo [ERROR] PyInstaller install failed.
        pause
        exit /b 1
    )
)

echo [build] Building DUB5 Enhancer.exe (this takes a few minutes)...
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --name "DUB5 Enhancer" ^
    --distpath "%CD%\temp\dist" ^
    --workpath "%CD%\temp\build" ^
    --specpath "%CD%\temp" ^
    --add-data "config\presets.json;config" ^
    app.py

if errorlevel 1 (
    echo.
    echo [ERROR] Build failed - see messages above.
    pause
    exit /b 1
)

echo.
echo [done] Built: %CD%\temp\dist\DUB5 Enhancer.exe
echo You can move that single .exe anywhere - no Python needed to run it.
pause
