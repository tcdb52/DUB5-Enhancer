"""Spatial upscaling + edge-aware sharpening (CAS-style)."""
from __future__ import annotations

import cv2
import numpy as np

INTERP_MAP = {
    "lanczos": cv2.INTER_LANCZOS4,
    "bicubic": cv2.INTER_CUBIC,
    "area": cv2.INTER_AREA,
    "linear": cv2.INTER_LINEAR,
}


def upscale(frame: np.ndarray, out_w: int, out_h: int,
            method: str = "lanczos") -> np.ndarray:
    interp = INTERP_MAP.get(method.lower(), cv2.INTER_LANCZOS4)
    return cv2.resize(frame, (out_w, out_h), interpolation=interp)


def integer_scale(frame: np.ndarray, factor: int) -> np.ndarray:
    """Nearest-neighbor integer scaling for pixel-art / retro content."""
    h, w = frame.shape[:2]
    return cv2.resize(frame, (w * factor, h * factor),
                      interpolation=cv2.INTER_NEAREST)


def cas_sharpen(frame: np.ndarray, amount: float = 0.6) -> np.ndarray:
    """Contrast Adaptive Sharpening approximation.

    CAS (AMD FidelityFX) is implemented as an unsharp-mask variant weighted by
    local contrast so flat areas don't get amplified noise. `amount` 0..1 maps
    to a conservative default suitable for noisy low-res game frames.
    """
    if amount <= 0:
        return frame
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    # local contrast estimate via small blur difference
    blur = cv2.GaussianBlur(gray, (0, 0), 3)
    contrast = np.abs(gray - blur)
    weight = np.clip(contrast * 6.0, 0.0, 1.0)[..., None]  # suppress sharpening in flats

    blur_bgr = cv2.GaussianBlur(frame, (0, 0), 1.2)
    diff = frame.astype(np.float32) - blur_bgr.astype(np.float32)
    sharp = frame.astype(np.float32) + diff * (amount * 2.0) * weight
    return np.clip(sharp, 0, 255).astype(np.uint8)


def unsharp(frame: np.ndarray, amount: float = 0.8, radius: float = 1.5) -> np.ndarray:
    blur = cv2.GaussianBlur(frame, (0, 0), radius)
    return cv2.addWeighted(frame, 1.0 + amount, blur, -amount, 0)
