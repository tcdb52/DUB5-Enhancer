"""Color / contrast / gamma cleanup for washed-out low-preset game visuals."""
from __future__ import annotations

import cv2
import numpy as np


def color_grade(frame: np.ndarray, *,
                brightness: float = 0.0,     # -50..50
                contrast: float = 1.0,       # 0.5..1.8
                saturation: float = 1.0,     # 0.0..2.0
                gamma: float = 1.0,          # 0.5..2.0
                vibrance: float = 0.0) -> np.ndarray:
    """Apply a fast LUT-free-ish grade. All ops are vectorized OpenCV."""
    out = frame.astype(np.float32)

    if contrast != 1.0 or brightness != 0.0:
        # contrast around mid-gray + brightness offset
        f = contrast
        out = (out - 128.0) * f + 128.0 + brightness * 2.55

    if gamma != 1.0:
        out = _apply_gamma(out, gamma)

    out = np.clip(out, 0, 255).astype(np.uint8)

    if saturation != 1.0 or vibrance != 0.0:
        hsv = cv2.cvtColor(out, cv2.COLOR_BGR2HSV).astype(np.float32)
        hsv[..., 1] = np.clip(hsv[..., 1] * saturation + vibrance * 40.0, 0, 255)
        out = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)

    return out


def _apply_gamma(img_f: np.ndarray, gamma: float) -> np.ndarray:
    """Gamma on float image without LUT quantization loss at the ends."""
    x = np.clip(img_f / 255.0, 0.0, 1.0)
    return (np.power(x, 1.0 / gamma) * 255.0)
