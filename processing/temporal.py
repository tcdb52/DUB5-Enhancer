"""Optional temporal stage — honest tiering.

Mode A ("pace"): frame duplication/pacing — zero extra compute, keeps output
cadence steady. Always safe.

Mode B ("blend"): simple frame blending via cv2.addWeighted. Only sensible at
~20+ FPS sources; produces ghosting at low FPS, so callers must gate it.

Mode C ("flow"): lightweight Farneback optical-flow interpolation. Experimental;
expensive and breaks down under ~15 FPS. Disabled unless explicitly enabled.
"""
from __future__ import annotations

import cv2
import numpy as np

MIN_BLEND_FPS = 18.0
MIN_FLOW_FPS = 24.0


def blend(prev: np.ndarray | None, cur: np.ndarray,
          alpha: float = 0.5) -> np.ndarray:
    """Blend current frame with previous (temporal smoothing)."""
    if prev is None or prev.shape != cur.shape:
        return cur
    return cv2.addWeighted(cur, 1.0 - alpha, prev, alpha, 0)


def flow_interpolate(prev: np.ndarray, cur: np.ndarray,
                     t: float = 0.5) -> np.ndarray | None:
    """One interpolated frame between prev and cur via dense optical flow.

    Returns None if frames differ in size (caller should pass through `cur`).
    Computed on half-resolution grayscale for speed, then warped at full res.
    """
    if prev.shape != cur.shape:
        return None
    h, w = prev.shape[:2]
    small = (max(8, w // 2), max(8, h // 2))
    g0 = cv2.cvtColor(cv2.resize(prev, small), cv2.COLOR_BGR2GRAY)
    g1 = cv2.cvtColor(cv2.resize(cur, small), cv2.COLOR_BGR2GRAY)
    flow = cv2.calcOpticalFlowFarneback(g0, g1, None, 0.5, 3, 15, 3, 5, 1.2, 0)
    flow = cv2.resize(flow, (w, h)) * 2.0  # scale back to full-res pixel units

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    map_x = (xx + flow[..., 0] * t).astype(np.float32)
    map_y = (yy + flow[..., 1] * t).astype(np.float32)
    warped = cv2.remap(cur, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return cv2.addWeighted(warped, 1.0 - t, prev, t, 0)


def mode_allowed(mode: str, source_fps: float) -> tuple[bool, str]:
    """Return (allowed, reason). Enforces the honest-FPS gating."""
    if mode == "off":
        return True, ""
    if mode == "blend":
        if source_fps >= MIN_BLEND_FPS:
            return True, ""
        return False, (f"blend needs ~{MIN_BLEND_FPS:.0f}+ FPS source "
                       f"(got {source_fps:.1f}) — use 'pace' or 'off'")
    if mode == "flow":
        if source_fps >= MIN_FLOW_FPS:
            return True, ""
        return False, (f"flow needs ~{MIN_FLOW_FPS:.0f}+ FPS source "
                       f"(got {source_fps:.1f}) — heavy ghosting below that")
    return False, f"unknown temporal mode: {mode}"
