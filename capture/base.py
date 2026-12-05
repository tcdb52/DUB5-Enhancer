"""Common capture interface and FPS tracking."""
from __future__ import annotations

import time
from abc import ABC, abstractmethod
from collections import deque

import numpy as np


class FPSMeter:
    """Rolling FPS + frame-time stats over a short window."""

    def __init__(self, window: int = 60):
        self._times: deque[float] = deque(maxlen=window)

    def tick(self) -> None:
        self._times.append(time.perf_counter())

    @property
    def fps(self) -> float:
        if len(self._times) < 2:
            return 0.0
        span = self._times[-1] - self._times[0]
        return (len(self._times) - 1) / span if span > 0 else 0.0

    @property
    def frame_ms(self) -> float:
        return 1000.0 / self.fps if self.fps > 0 else 0.0


class CaptureSource(ABC):
    """Produces BGR uint8 frames (H, W, 3) at whatever rate the OS allows."""

    def __init__(self):
        self.fps_meter = FPSMeter()

    @abstractmethod
    def grab(self) -> np.ndarray | None:
        """Return the latest frame, or None if nothing changed / capture failed."""

    @abstractmethod
    def close(self) -> None: ...

    @property
    @abstractmethod
    def name(self) -> str: ...


def frame_hash_changed(frame: np.ndarray, prev_hash: int) -> bool:
    """Cheap change detector: sample a strided subset instead of hashing all pixels."""
    h = int(frame[::16, ::16].sum(dtype=np.uint64))
    return h != prev_hash
