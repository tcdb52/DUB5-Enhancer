"""Entry point: capture -> [temporal] -> spatial pipeline -> presenter.

Usage:
    python app.py [--monitor N] [--region L,T,W,H] [--preset NAME]
                  [--no-ui] [--headless-test]

Hotkeys:
    Global: Ctrl+Alt+U toggles processing on/off.
    Preview window: SPACE toggle, S split view, Q quit.
"""
from __future__ import annotations

import argparse
import sys
import threading
import time

import cv2
import numpy as np

from capture import create_capture, list_monitors
from config import settings
from output.presenter import Presenter
from processing import pipeline, temporal
from ui import AppState, ControlPanel
import wininfo


def parse_region(s: str) -> tuple[int, int, int, int]:
    parts = [int(x) for x in s.split(",")]
    if len(parts) != 4:
        raise argparse.ArgumentTypeError("region must be L,T,W,H")
    return tuple(parts)


def start_global_hotkey(state: AppState) -> None:
    """Ctrl+Alt+U toggles processing. Runs on a daemon thread; failures are
    non-fatal (preview-window keys still work)."""
    try:
        from pynput import keyboard
    except Exception:
        print("[warn] pynput unavailable — global hotkey disabled")
        return

    pressed: set = set()

    def on_press(key):
        try:
            pressed.add(key.char.lower() if hasattr(key, "char") and key.char else key)
        except Exception:
            pass
        mods = {getattr(k, "char", k) for k in pressed}
        if (keyboard.Key.ctrl_l in pressed or keyboard.Key.ctrl_r in pressed) and \
           (keyboard.Key.alt_l in pressed or keyboard.Key.alt_r in pressed) and \
           "u" in {getattr(k, "char", None) for k in pressed}:
            st = state.snapshot()
            state.update(enabled=not st["enabled"])
            print(f"[hotkey] processing {'ON' if not st['enabled'] else 'OFF'}")

    def on_release(key):
        pressed.discard(key)

    listener = keyboard.Listener(on_press=on_press, on_release=on_release)
    listener.daemon = True
    listener.start()


def main() -> int:
    ap = argparse.ArgumentParser(description="DUB5 Enhancer — local spatial enhancer")
    ap.add_argument("--monitor", type=int, default=1)
    ap.add_argument("--region", type=parse_region, default=None,
                    help="L,T,W,H capture region in pixels")
    ap.add_argument("--window", default=None,
                    help="substring of a visible window title to capture")
    ap.add_argument("--follow-window", action="store_true",
                    help="keep retargeting if the window moves/resizes")
    ap.add_argument("--preset", default=None)
    ap.add_argument("--no-ui", action="store_true", help="skip tkinter panel")
    ap.add_argument("--headless-test", action="store_true",
                    help="run 30 frames without showing a window")
    ap.add_argument("--list-monitors", action="store_true")
    args = ap.parse_args()

    if args.list_monitors:
        for m in list_monitors():
            print(m)
        return 0

    config = settings.load_config()
    preset = settings.get_preset(config, args.preset or config.get("active_preset"))

    state = AppState()
    state.update(preset_name=preset.get("preset_name", "balanced"),
                 status="init")
    if args.window:
        state.update(window_title=args.window,
                     follow_window=args.follow_window)

    # resolve --window/--region into a capture rect before creating capture
    initial_region = args.region
    if args.window:
        win = wininfo.find_window(args.window)
        if win is None:
            print(f"[warn] no visible window matching '{args.window}' — "
                  "falling back to monitor")
        else:
            initial_region = win["rect"]
            print(f"[window] capturing '{win['title']}' {win['rect']}")

    try:
        cap = create_capture(monitor=args.monitor, region=initial_region)
    except Exception as e:
        print(f"[error] capture init failed: {e}")
        return 1
    print(f"[capture] backend: {cap.name}")

    presenter = None if args.headless_test else Presenter()
    panel = None if args.no_ui else ControlPanel(
        state, settings.preset_choices(config),
        get_preset=lambda n=None: settings.get_preset(
            config, n or state.snapshot()["preset_name"]),
        list_windows=wininfo.list_windows)
    if panel:
        panel.start()
    start_global_hotkey(state)

    out_fps_meter = _FpsMeter()
    prev_frame = None
    last_preset_name = state.preset_name
    frames = 0
    ema_proc_ms = 0.0
    quality_factor = 1.0  # persistent auto-fallback multiplier
    last_window_check = 0.0
    last_window_rect = None

    try:
        while not state.quit:
            t0 = time.perf_counter()
            frame = cap.grab()
            if frame is None:
                time.sleep(0.001)
                continue

            # live preset reload if changed via UI
            if state.preset_name != last_preset_name:
                preset = settings.get_preset(config, state.preset_name)
                last_preset_name = state.preset_name
                print(f"[preset] -> {last_preset_name}")

            st = state.snapshot()

            # window-follow: re-resolve the target window rect ~2x/sec
            now = time.perf_counter()
            if hasattr(cap, "set_region") and st["window_title"] \
                    and now - last_window_check > 0.5:
                last_window_check = now
                win = wininfo.find_window(st["window_title"])
                if win is not None and win["rect"] != last_window_rect:
                    last_window_rect = win["rect"]
                    cap.set_region(win["rect"])
                elif win is None:
                    state.update(status=f"window '{st['window_title']}' not found")

            src_fps = cap.fps_meter.fps

            # merge preset + live slider/dropdown overrides, then apply
            # persistent auto-fallback quality factor
            eff = {**preset, **st["overrides"]}
            eff["sharpen_amount"] = float(eff.get("sharpen_amount", 0.0)) * quality_factor

            # temporal gating — honest tiering
            tmode = eff.get("temporal_mode", "off")
            allowed, reason = temporal.mode_allowed(tmode, src_fps)
            if not allowed and tmode != "off":
                print(f"[temporal] {reason}")
                tmode = "pace"

            proc_frame = frame
            if st["enabled"]:
                if tmode == "blend" and prev_frame is not None \
                        and prev_frame.shape == frame.shape:
                    proc_frame = temporal.blend(prev_frame, frame, alpha=0.5)
                elif tmode == "flow" and prev_frame is not None \
                        and prev_frame.shape == frame.shape:
                    interp = temporal.flow_interpolate(prev_frame, frame, 0.5)
                    if interp is not None:
                        proc_frame = interp
                proc_frame = pipeline.process_frame(proc_frame, eff)
                prev_frame = frame
            else:
                # disabled: still show raw, but at native size
                pass

            proc_ms = (time.perf_counter() - t0) * 1000.0
            out_fps_meter.tick()
            frames += 1

            # Auto-fallback: if processing blows the frame budget, degrade
            # sharpening (biggest CPU cost) via a persistent quality factor.
            ema_proc_ms = 0.7 * ema_proc_ms + 0.3 * proc_ms if ema_proc_ms else proc_ms
            if st["enabled"] and ema_proc_ms > 45.0 and quality_factor > 0.3:
                quality_factor = max(0.3, quality_factor * 0.8)
                print(f"[auto-fallback] proc {ema_proc_ms:.0f} ms > budget — "
                      f"quality x{quality_factor:.2f}")
            elif ema_proc_ms < 15.0 and quality_factor < 1.0:
                quality_factor = min(1.0, quality_factor * 1.05)
            state.update(status=(
                f"src {src_fps:.1f} fps | out {out_fps_meter.fps:.1f} fps | "
                f"proc {proc_ms:.1f} ms | preset {last_preset_name} | "
                f"{'ON' if st['enabled'] else 'OFF'}"))

            if args.headless_test:
                if frames >= 30:
                    break
                continue

            key = presenter.show(proc_frame, frame, src_fps,
                                 out_fps_meter.fps, proc_ms, tmode)
            if key == ord("q") or key == 27:
                break
            if key == ord(" "):
                state.update(enabled=not state.snapshot()["enabled"])
            if key == ord("s"):
                state.update(split_view=not state.snapshot()["split_view"])
                presenter.split_view = state.snapshot()["split_view"]
    except KeyboardInterrupt:
        pass
    finally:
        state.update(quit=True)
        cap.close()
        if presenter:
            presenter.close()
        if panel:
            panel.stop()
    return 0


class _FpsMeter:
    def __init__(self, window: int = 60):
        from collections import deque
        self._t: deque[float] = deque(maxlen=window)

    def tick(self) -> None:
        self._t.append(time.perf_counter())

    @property
    def fps(self) -> float:
        if len(self._t) < 2:
            return 0.0
        span = self._t[-1] - self._t[0]
        return (len(self._t) - 1) / span if span > 0 else 0.0


if __name__ == "__main__":
    sys.exit(main())
