"""Build 'DUB5 Enhancer Setup.exe' — a 7-Zip SFX installer.

Everything generated lands in installer-temp/ (gitignored) and dist/.
Requires: dist/DUB5 Enhancer.exe (build_exe.bat) and 7-Zip installed.

Usage:  python tools/build_installer.py

All output goes to temp/ (gitignored): temp/installer/ staging,
temp/dist/ final binaries for GitHub Releases.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STAGE = ROOT / "temp" / "installer"
DIST = ROOT / "temp" / "dist"
EXE_NAME = "DUB5 Enhancer.exe"
SETUP_NAME = "DUB5 Enhancer Setup.exe"

INSTALL_BAT = r"""@echo off
REM DUB5 Enhancer installer payload - runs from the self-extracting setup.
setlocal
set "DEST=%LOCALAPPDATA%\Programs\DUB5 Enhancer"

if not exist "%DEST%" mkdir "%DEST%"
copy /y "%~dp0DUB5 Enhancer.exe" "%DEST%\DUB5 Enhancer.exe" >nul
copy /y "%~dp0README.txt" "%DEST%\README.txt" >nul 2>&1

REM Start Menu shortcut
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
 "$ws = New-Object -ComObject WScript.Shell;" ^
 "$s = $ws.CreateShortcut(\"$env:APPDATA\Microsoft\Windows\Start Menu\Programs\DUB5 Enhancer.lnk\");" ^
 "$s.TargetPath = \"$env:LOCALAPPDATA\Programs\DUB5 Enhancer\DUB5 Enhancer.exe\";" ^
 "$s.WorkingDirectory = \"$env:LOCALAPPDATA\Programs\DUB5 Enhancer\";" ^
 "$s.IconLocation = \"$env:LOCALAPPDATA\Programs\DUB5 Enhancer\DUB5 Enhancer.exe,0\";" ^
 "$s.Save()"

REM Desktop shortcut
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
 "$ws = New-Object -ComObject WScript.Shell;" ^
 "$s = $ws.CreateShortcut(\"$env:USERPROFILE\Desktop\DUB5 Enhancer.lnk\");" ^
 "$s.TargetPath = \"$env:LOCALAPPDATA\Programs\DUB5 Enhancer\DUB5 Enhancer.exe\";" ^
 "$s.WorkingDirectory = \"$env:LOCALAPPDATA\Programs\DUB5 Enhancer\";" ^
 "$s.IconLocation = \"$env:LOCALAPPDATA\Programs\DUB5 Enhancer\DUB5 Enhancer.exe,0\";" ^
 "$s.Save()"

echo.
echo DUB5 Enhancer installed to: %DEST%
echo Shortcuts created on Desktop and in the Start Menu.
endlocal
"""

README_TXT = """DUB5 Enhancer
==============

A 100% local, zero-cloud post-processing app for Windows.
Captures a window or screen region and applies spatial upscaling,
sharpening and color grading in real time.

No internet required. No account. No telemetry.

Controls:
  Ctrl+Alt+U  - toggle processing on/off (global hotkey)
  SPACE       - toggle processing (preview window)
  S           - split view raw | enhanced
  Q / Esc     - quit
"""

SFX_CONFIG = """;!@Install@!UTF-8!
Title="DUB5 Enhancer Setup"
BeginPrompt="This will install DUB5 Enhancer on your PC. Continue?"
RunProgram="install.bat"
;!@Install@!UTF-8!
"""


def find_7z() -> str:
    for p in (r"C:\Program Files\7-Zip\7z.exe",
              r"C:\Program Files (x86)\7-Zip\7z.exe"):
        if Path(p).exists():
            return p
    exe = shutil.which("7z")
    if exe:
        return exe
    sys.exit("[ERROR] 7-Zip not found - install it from https://7-zip.org")


def main() -> int:
    app_exe = DIST / EXE_NAME
    if not app_exe.exists():
        sys.exit(f"[ERROR] {app_exe} not found - run build_exe.bat first")

    STAGE.mkdir(exist_ok=True)
    shutil.copy2(app_exe, STAGE / EXE_NAME)
    (STAGE / "install.bat").write_text(INSTALL_BAT, encoding="utf-8")
    (STAGE / "README.txt").write_text(README_TXT, encoding="utf-8")
    (STAGE / "sfx_config.txt").write_text(SFX_CONFIG, encoding="utf-8")

    sz = find_7z()
    sfx = Path(sz).parent / "7z.sfx"
    if not sfx.exists():
        sys.exit(f"[ERROR] 7z.sfx not found next to {sz}")

    payload = STAGE / "payload.7z"
    if payload.exists():
        payload.unlink()
    subprocess.run([sz, "a", "-t7z", str(payload), EXE_NAME,
                    "install.bat", "README.txt"],
                   cwd=STAGE, check=True)

    out = DIST / SETUP_NAME
    with open(sfx, "rb") as f_sfx, \
         open(STAGE / "sfx_config.txt", "rb") as f_cfg, \
         open(payload, "rb") as f_pl, \
         open(out, "wb") as f_out:
        shutil.copyfileobj(f_sfx, f_out)
        shutil.copyfileobj(f_cfg, f_out)
        shutil.copyfileobj(f_pl, f_out)

    print(f"[done] {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
