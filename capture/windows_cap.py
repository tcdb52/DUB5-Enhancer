"""Windows capture backend.

Primary: dxcam (DXGI Desktop Duplication) — fastest, lowest CPU.
Fallback: mss (GDI) — works everywhere including some remote/VNC sessions.
"""
from __future__ import annotations

import sys

import numpy as np

from .base import CaptureSource

if sys.platform == "win32":
    try:
        import dxcam
        _HAS_DXCAM = True
    except Exception:
        dxcam = None
        _HAS_DXCAM = False
    import mss
else:  # pragma: no cover
    _HAS_DXCAM = False
    mss = None


class WindowsCapture(CaptureSource):
    def __init__(self, monitor: int = 1, region: tuple[int, int, int, int] | None = None):
        super().__init__()
        self._monitor = monitor
        self._region = region  # (left, top, width, height) in virtual screen px
        self._dxcam = None
        self._mss = None
        self._backend = "none"
        self._origin = (0, 0)  # virtual-desktop top-left, for dxcam cropping

        if _HAS_DXCAM:
            try:
                # Always grab the full virtual desktop so set_region() can
                # retarget dynamically (e.g. following a moving window).
                self._dxcam = dxcam.create(output_idx=None,
                                           output_color="BGRA")
                if self._dxcam is not None:
                    self._backend = "dxcam"
                    with mss.mss() as sct:
                        mons = sct.monitors[1:]
                        if mons:
                            self._origin = (min(m["left"] for m in mons),
                                            min(m["top"] for m in mons))
            except Exception:
                self._dxcam = None

        if self._dxcam is None:
            if mss is None:
                raise RuntimeError("Neither dxcam nor mss is available on this system")
            self._mss = mss.mss()
            self._backend = "mss"

    @property
    def name(self) -> str:
        return f"windows/{self._backend}/mon{self._monitor}"

    def set_region(self, region: tuple[int, int, int, int] | None) -> None:
        """Retarget capture to (left, top, w, h) in virtual screen coords,
        or None to capture the configured monitor."""
        self._region = region

    def _virtual_box(self) -> tuple[int, int, int, int]:
        """Current capture rect in virtual screen coords."""
        if self._region is not None:
            return self._region
        with mss.mss() as sct:
            mon = sct.monitors[self._monitor]
        return (mon["left"], mon["top"], mon["width"], mon["height"])

    def _crop_box(self) -> dict:
        """Return an mss-style box for the requested monitor/region."""
        if self._region is not None:
            left, top, w, h = self._region
            return {"left": left, "top": top, "width": w, "height": h}
        with mss.mss() as sct:
            mon = sct.monitors[self._monitor]
        return {"left": mon["left"], "top": mon["top"],
                "width": mon["width"], "height": mon["height"]}

    def grab(self) -> np.ndarray | None:
        if self._backend == "dxcam":
            frame = self._dxcam.grab()
            if frame is None:
                return None
            # dxcam frame covers the whole virtual desktop starting at
            # self._origin; crop to the current region/monitor.
            l, t, w, h = self._virtual_box()
            ox, oy = self._origin
            x0, y0 = l - ox, t - oy
            crop = frame[y0:y0 + h, x0:x0 + w]
            if crop.size == 0:
                return None
            self.fps_meter.tick()
            return np.ascontiguousarray(crop[:, :, :3])  # BGRA -> BGR

        # mss path
        box = self._crop_box()
        shot = self._mss.grab(box)
        arr = np.asarray(shot)  # BGRA
        self.fps_meter.tick()
        return np.ascontiguousarray(arr[:, :, :3])

    def close(self) -> None:
        if self._dxcam is not None:
            try:
                self._dxcam.stop()
            except Exception:
                pass
        if self._mss is not None:
            try:
                self._mss.close()
            except Exception:
                pass
