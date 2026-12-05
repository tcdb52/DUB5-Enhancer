"""Spatial pipeline: upscale -> sharpen -> color grade."""
from __future__ import annotations

import numpy as np

from .spatial import upscale, integer_scale, cas_sharpen, unsharp
from .color import color_grade


def process_frame(frame: np.ndarray, cfg: dict) -> np.ndarray:
    """cfg keys: scale_method, out_size (w,h), integer_factor, sharpen
    ('cas'|'unsharp'|'none'), sharpen_amount, sharpen_radius,
    brightness, contrast, saturation, gamma, vibrance."""
    out = frame

    method = cfg.get("scale_method", "lanczos")
    if method == "integer":
        out = integer_scale(out, int(cfg.get("integer_factor", 2)))
    else:
        ow, oh = cfg.get("out_size") or (out.shape[1] * 2, out.shape[0] * 2)
        if (ow, oh) != (out.shape[1], out.shape[0]):
            out = upscale(out, ow, oh, method)

    sharp = cfg.get("sharpen", "cas")
    amt = float(cfg.get("sharpen_amount", 0.6))
    if sharp == "cas":
        out = cas_sharpen(out, amt)
    elif sharp == "unsharp":
        out = unsharp(out, amt, float(cfg.get("sharpen_radius", 1.5)))

    out = color_grade(
        out,
        brightness=float(cfg.get("brightness", 0.0)),
        contrast=float(cfg.get("contrast", 1.0)),
        saturation=float(cfg.get("saturation", 1.0)),
        gamma=float(cfg.get("gamma", 1.0)),
        vibrance=float(cfg.get("vibrance", 0.0)),
    )
    return out
