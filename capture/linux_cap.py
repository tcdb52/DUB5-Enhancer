"""Linux capture backend.

Uses mss, which works on X11 directly and on Wayland via the XWayland root
window (full desktop only). True Wayland per-window capture needs PipeWire
(e.g. via `wf-recorder`-style portals) — kept as a documented TODO.
"""
from __future__ import annotations

import sys

import numpy as np

from .base import CaptureSource

if sys.platform.startswith("linux"):
    import mss
else:  # pragma: no cover
    mss = None


class LinuxCapture(CaptureSource):
    def __init__(self, monitor: int = 1, region: tuple[int, int, int, int] | None = None):
        super().__init__()
        if mss is None:
            raise RuntimeError("mss is not available (install with: pip install mss)")
        self._monitor = monitor
        self._region = region
        self._sct = mss.mss()

    @property
    def name(self) -> str:
        return f"linux/mss/mon{self._monitor}"

    def _box(self) -> dict:
        if self._region is not None:
            l, t, w, h = self._region
            return {"left": l, "top": t, "width": w, "height": h}
        mon = self._sct.monitors[self._monitor]
        return {"left": mon["left"], "top": mon["top"],
                "width": mon["width"], "height": mon["height"]}

    def grab(self) -> np.ndarray | None:
        shot = self._sct.grab(self._box())
        arr = np.asarray(shot)
        self.fps_meter.tick()
        return np.ascontiguousarray(arr[:, :, :3])

    def close(self) -> None:
        try:
            self._sct.close()
        except Exception:
            pass
