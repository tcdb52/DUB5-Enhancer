"""Output presenter: shows the processed frame in a resizable OpenCV window
with an optional OSD stats overlay and split-view (raw | processed)."""
from __future__ import annotations

import time

import cv2
import numpy as np


class Presenter:
    def __init__(self, window_name: str = "DUB5 Enhancer", split_view: bool = False):
        self.window_name = window_name
        self.split_view = split_view
        cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)

    def _osd(self, img: np.ndarray, src_fps: float, out_fps: float,
             proc_ms: float, mode: str) -> np.ndarray:
        h, w = img.shape[:2]
        bar = np.zeros((28, w, 3), dtype=np.uint8)
        bar[:] = (30, 30, 30)
        text = (f"src {src_fps:5.1f} fps | out {out_fps:5.1f} fps | "
                f"proc {proc_ms:5.1f} ms | temporal:{mode} | [SPACE] toggle [S] split [Q] quit")
        cv2.putText(bar, text, (8, 19), cv2.FONT_HERSHEY_SIMPLEX,
                    0.5, (0, 255, 255), 1, cv2.LINE_AA)
        return np.vstack([bar, img])

    def show(self, processed: np.ndarray, raw: np.ndarray | None,
             src_fps: float, out_fps: float, proc_ms: float, mode: str) -> int:
        """Display frame; returns the cv2.waitKey code."""
        if self.split_view and raw is not None:
            # raw scaled to match processed height for a side-by-side compare
            ph = processed.shape[0]
            scale = ph / raw.shape[0]
            raw_r = cv2.resize(raw, (int(raw.shape[1] * scale), ph),
                               interpolation=cv2.INTER_AREA)
            img = np.hstack([raw_r, processed])
        else:
            img = processed

        img = self._osd(img, src_fps, out_fps, proc_ms, mode)
        cv2.imshow(self.window_name, img)
        return cv2.waitKey(1)

    def close(self) -> None:
        cv2.destroyWindow(self.window_name)
