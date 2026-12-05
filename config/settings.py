"""Preset loading / saving / per-game profile matching."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    # PyInstaller bundle: data files live in sys._MEIPASS
    DEFAULT_PATH = Path(sys._MEIPASS) / "config" / "presets.json"
else:
    DEFAULT_PATH = Path(__file__).with_name("presets.json")
USER_PATH = Path.home() / ".dub5_enhancer" / "presets.json"


def _load(path: Path) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def load_config() -> dict:
    """User config overrides defaults; missing keys merge from defaults."""
    base = json.loads(DEFAULT_PATH.read_text(encoding="utf-8"))
    user = _load(USER_PATH)
    if not user:
        return base
    merged = dict(base)
    merged.update({k: v for k, v in user.items() if k != "presets"})
    presets = dict(base.get("presets", {}))
    presets.update(user.get("presets", {}))
    merged["presets"] = presets
    return merged


def save_user_config(config: dict) -> None:
    USER_PATH.parent.mkdir(parents=True, exist_ok=True)
    USER_PATH.write_text(json.dumps(config, indent=2), encoding="utf-8")


def get_preset(config: dict, name: str | None = None) -> dict:
    name = name or config.get("active_preset", "balanced")
    p = dict(config["presets"].get(name, config["presets"]["balanced"]))
    p["preset_name"] = name
    return p


def preset_choices(config: dict) -> list[str]:
    return list(config.get("presets", {}).keys())
