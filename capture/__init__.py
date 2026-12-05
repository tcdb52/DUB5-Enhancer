"""Platform-agnostic capture factory."""
from __future__ import annotations

import sys

from .base import CaptureSource


def create_capture(monitor: int = 1,
                   region: tuple[int, int, int, int] | None = None) -> CaptureSource:
    if sys.platform == "win32":
        from .windows_cap import WindowsCapture
        return WindowsCapture(monitor=monitor, region=region)
    if sys.platform.startswith("linux"):
        from .linux_cap import LinuxCapture
        return LinuxCapture(monitor=monitor, region=region)
    raise RuntimeError(f"Unsupported platform: {sys.platform}")


def list_monitors() -> list[dict]:
    """Return [{'index', 'left', 'top', 'width', 'height'}] for all monitors."""
    if sys.platform == "win32":
        import mss
        with mss.mss() as sct:
            return [{"index": i, **{k: m[k] for k in ("left", "top", "width", "height")}}
                    for i, m in enumerate(sct.monitors) if i > 0]
    import mss
    with mss.mss() as sct:
        return [{"index": i, **{k: m[k] for k in ("left", "top", "width", "height")}}
                for i, m in enumerate(sct.monitors) if i > 0]
