#!/usr/bin/env bash
# ============================================================
#  DUB5 Enhancer - one-click launcher for Linux
#  chmod +x run.sh && ./run.sh
# ============================================================
set -e
cd "$(dirname "$0")"

echo "DUB5 Enhancer"

# --- find python ---
PY=python3
command -v "$PY" >/dev/null 2>&1 || PY=python
if ! command -v "$PY" >/dev/null 2>&1; then
    echo "[ERROR] Python 3 was not found. Install it, e.g.:"
    echo "  Debian/Ubuntu: sudo apt install python3 python3-tk python3-pip"
    echo "  Fedora:        sudo dnf install python3 tkinter"
    echo "  Arch:          sudo pacman -S python tk"
    exit 1
fi

# --- venv (keeps deps off the system python) ---
if [ ! -d .venv ]; then
    echo "[setup] Creating virtual environment..."
    "$PY" -m venv .venv || {
        echo "[ERROR] venv module missing - install python3-venv / python3-full."
        exit 1
    }
fi
# shellcheck disable=SC1091
source .venv/bin/activate

# --- deps (first run only needs internet; afterwards fully offline) ---
if ! python -c "import cv2, mss, numpy" >/dev/null 2>&1; then
    echo "[setup] Installing dependencies (needs internet, one time only)..."
    python -m pip install --upgrade pip
    python -m pip install -r requirements.txt
fi

# extra args pass through, e.g.:  ./run.sh --region 0,0,1280,720
python app.py "$@"
