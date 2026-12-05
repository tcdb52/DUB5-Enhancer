"""Windows window enumeration via Win32 API (no extra deps)."""
from __future__ import annotations

import sys

if sys.platform != "win32":  # pragma: no cover
    def list_windows() -> list[dict]:
        return []

    def find_window(title_sub: str) -> dict | None:
        return None
else:
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32

    _WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def list_windows() -> list[dict]:
        """Visible, non-minimized windows with a title and reasonable size.

        Returns dicts: {hwnd, title, rect=(left, top, w, h)} in virtual
        screen coordinates (same space mss/dxcam use)."""
        results: list[dict] = []

        def _cb(hwnd, _lparam):
            try:
                if not user32.IsWindowVisible(hwnd):
                    return True
                if user32.IsIconic(hwnd):  # minimized
                    return True
                length = user32.GetWindowTextLengthW(hwnd)
                if length <= 0:
                    return True
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                title = buf.value.strip()
                if not title:
                    return True
                rect = wintypes.RECT()
                user32.GetWindowRect(hwnd, ctypes.byref(rect))
                w = rect.right - rect.left
                h = rect.bottom - rect.top
                # skip tiny/tool windows
                if w < 80 or h < 60:
                    return True
                results.append({
                    "hwnd": int(hwnd),
                    "title": title,
                    "rect": (rect.left, rect.top, w, h),
                })
            except Exception:
                pass
            return True

        user32.EnumWindows(_WNDENUMPROC(_cb), 0)
        # largest windows first — games/browsers tend to be biggest
        results.sort(key=lambda w: w["rect"][2] * w["rect"][3], reverse=True)
        return results

    def find_window(title_sub: str) -> dict | None:
        sub = title_sub.lower()
        for w in list_windows():
            if sub in w["title"].lower():
                return w
        return None
