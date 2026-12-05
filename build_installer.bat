@echo off
REM ============================================================
REM  DUB5 Enhancer - build the installer (setup .exe)
REM  Requires: temp\dist\DUB5 Enhancer.exe (run build_exe.bat first)
REM             7-Zip installed (https://7-zip.org)
REM  Output:   temp\dist\DUB5 Enhancer Setup.exe
REM  All temp files live in temp\ (not part of the source, gitignored).
REM ============================================================
cd /d "%~dp0"
title DUB5 Enhancer - Build Installer
python tools\build_installer.py
if errorlevel 1 (
    echo.
    echo [ERROR] Installer build failed - see message above.
    pause
    exit /b 1
)
pause
