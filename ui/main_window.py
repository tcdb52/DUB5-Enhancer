"""Lightweight tkinter control panel.

Runs in its own thread alongside the capture/process/present loop.
Communicates with the app through a shared `AppState` object.
"""
from __future__ import annotations

import threading
import tkinter as tk
from tkinter import ttk


class AppState:
    """Shared state between UI, hotkey, and pipeline."""

    def __init__(self):
        self.lock = threading.Lock()
        self.enabled = True
        self.split_view = False
        self.preset_name = "balanced"
        self.quit = False
        self.status = "starting"
        self.window_title: str | None = None   # substring match for capture target
        self.follow_window = False              # re-resolve window rect periodically
        self.overrides: dict = {}               # live slider/dropdown overrides

    def snapshot(self) -> dict:
        with self.lock:
            return {k: getattr(self, k) for k in
                    ("enabled", "split_view", "preset_name", "status",
                     "window_title", "follow_window", "overrides")}

    def update(self, **kw) -> None:
        with self.lock:
            for k, v in kw.items():
                setattr(self, k, v)


# (label, overrides_key, min, max, resolution, default, format)
_SLIDERS = [
    ("Brightness", "brightness", -50, 50, 1, 0.0, "{:+.0f}"),
    ("Contrast",   "contrast",   0.5, 1.8, 0.01, 1.0, "{:.2f}"),
    ("Saturation", "saturation", 0.0, 2.0, 0.01, 1.0, "{:.2f}"),
    ("Gamma",      "gamma",      0.5, 2.0, 0.01, 1.0, "{:.2f}"),
    ("Vibrance",   "vibrance",   -100, 100, 1, 0.0, "{:+.0f}"),
    ("Sharpen",    "sharpen_amount", 0.0, 1.0, 0.01, 0.6, "{:.2f}"),
]

_DROPDOWNS = [
    ("Scale method", "scale_method",
     ["lanczos", "bicubic", "area", "linear", "integer"]),
    ("Sharpen mode", "sharpen", ["cas", "unsharp", "none"]),
    ("Temporal", "temporal_mode", ["off", "pace", "blend", "flow"]),
]


class ControlPanel:
    def __init__(self, state: AppState, preset_names: list[str],
                 get_preset=None, list_windows=None):
        self.state = state
        self.preset_names = preset_names
        self.get_preset = get_preset or (lambda name=None: {})
        self.list_windows = list_windows or (lambda: [])
        self.on_preset_change = None
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._root: tk.Tk | None = None
        self._sliders: dict[str, tk.Scale] = {}
        self._dropdowns: dict[str, ttk.Combobox] = {}
        self._win_combo: ttk.Combobox | None = None
        self._windows: list[dict] = []

    def start(self) -> None:
        self._thread.start()

    # ---- widget helpers -------------------------------------------------

    def _sync_overrides(self) -> None:
        ov = {}
        for key, w in self._sliders.items():
            ov[key] = round(float(w.get()), 3)
        for key, w in self._dropdowns.items():
            ov[key] = w.get()
        self.state.update(overrides=ov)

    def _load_preset_into_widgets(self, name: str) -> None:
        p = self.get_preset(name)
        for key, w in self._sliders.items():
            w.set(float(p.get(key, w.get())))
        for key, w in self._dropdowns.items():
            w.set(str(p.get(key, w.get())))
        self._sync_overrides()

    # ---- UI construction -------------------------------------------------

    def _run(self) -> None:
        self._root = tk.Tk()
        self._root.title("DUB5 Enhancer")
        self._root.attributes("-topmost", True)
        self._root.geometry("360x640")

        outer = ttk.Frame(self._root, padding=8)
        outer.pack(fill="both", expand=True)
        canvas = tk.Canvas(outer, highlightthickness=0)
        sb = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        inner = ttk.Frame(canvas, padding=4)
        inner.bind("<Configure>",
                   lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        canvas.bind_all("<MouseWheel>",
                        lambda e: canvas.yview_scroll(-1 * (e.delta // 120), "units"))

        self._build_capture_section(inner)
        self._build_process_section(inner)
        self._build_adjust_section(inner)

        self._status_lbl = ttk.Label(inner, text="", foreground="#666")
        self._status_lbl.pack(anchor="w", pady=(10, 0))
        ttk.Label(inner,
                  text="Hotkey: Ctrl+Alt+U toggles processing\n"
                       "Preview: SPACE toggle, S split, Q quit",
                  foreground="#888").pack(anchor="w", pady=(6, 0))

        self._load_preset_into_widgets(self.state.preset_name)
        self._refresh_windows()
        self._poll_status()
        self._root.mainloop()

    def _build_capture_section(self, parent) -> None:
        lf = ttk.LabelFrame(parent, text="Capture target", padding=6)
        lf.pack(fill="x", pady=(0, 8))

        row = ttk.Frame(lf)
        row.pack(fill="x")
        self._win_var = tk.StringVar()
        self._win_combo = ttk.Combobox(row, textvariable=self._win_var,
                                       state="readonly")
        self._win_combo.pack(side="left", fill="x", expand=True)
        self._win_combo.bind("<<ComboboxSelected>>", self._window_selected)
        ttk.Button(row, text="Refresh", width=8,
                   command=self._refresh_windows).pack(side="left", padx=(4, 0))

        self._follow_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(lf, text="Follow window if it moves",
                        variable=self._follow_var,
                        command=self._follow_toggled).pack(anchor="w", pady=(4, 0))
        ttk.Button(lf, text="Use full monitor instead",
                   command=self._use_monitor).pack(anchor="w", pady=(4, 0))

    def _build_process_section(self, parent) -> None:
        lf = ttk.LabelFrame(parent, text="Processing", padding=6)
        lf.pack(fill="x", pady=(0, 8))

        self._enabled_var = tk.BooleanVar(value=self.state.enabled)
        ttk.Checkbutton(lf, text="Enabled", variable=self._enabled_var,
                        command=lambda: self.state.update(
                            enabled=bool(self._enabled_var.get()))
                        ).pack(anchor="w")

        row = ttk.Frame(lf)
        row.pack(fill="x", pady=(6, 0))
        ttk.Label(row, text="Preset").pack(side="left")
        self._preset_var = tk.StringVar(value=self.state.preset_name)
        cb = ttk.Combobox(row, textvariable=self._preset_var, state="readonly",
                          values=self.preset_names, width=16)
        cb.pack(side="left", padx=(6, 0))
        cb.bind("<<ComboboxSelected>>", self._preset_selected)

        self._split_var = tk.BooleanVar(value=self.state.split_view)
        ttk.Checkbutton(lf, text="Split view (raw | enhanced)",
                        variable=self._split_var,
                        command=lambda: self.state.update(
                            split_view=bool(self._split_var.get()))
                        ).pack(anchor="w", pady=(6, 0))

    def _build_adjust_section(self, parent) -> None:
        lf = ttk.LabelFrame(parent, text="Adjust (overrides preset)", padding=6)
        lf.pack(fill="x", pady=(0, 8))

        for label, key, lo, hi, res, _d, fmt in _SLIDERS:
            row = ttk.Frame(lf)
            row.pack(fill="x", pady=1)
            ttk.Label(row, text=label, width=11).pack(side="left")
            var_lbl = ttk.Label(row, text=fmt.format(_d), width=7)
            var_lbl.pack(side="right")
            w = tk.Scale(row, from_=lo, to=hi, resolution=res,
                         orient="horizontal", showvalue=False,
                         command=lambda _v, k=key, f=fmt, l=var_lbl:
                             (l.config(text=f.format(float(_v))),
                              self._sync_overrides()))
            w.set(_d)
            w.pack(side="left", fill="x", expand=True, padx=(4, 4))
            self._sliders[key] = w

        for label, key, values in _DROPDOWNS:
            row = ttk.Frame(lf)
            row.pack(fill="x", pady=1)
            ttk.Label(row, text=label, width=11).pack(side="left")
            w = ttk.Combobox(row, values=values, state="readonly", width=12)
            w.current(0)
            w.pack(side="left", padx=(4, 0))
            w.bind("<<ComboboxSelected>>", lambda _e: self._sync_overrides())
            self._dropdowns[key] = w

        ttk.Button(lf, text="Reset adjustments to preset",
                   command=self._reset_adjust).pack(anchor="w", pady=(6, 0))

    # ---- callbacks --------------------------------------------------------

    def _refresh_windows(self) -> None:
        try:
            self._windows = self.list_windows()
        except Exception:
            self._windows = []
        titles = [f"{w['rect'][2]}x{w['rect'][3]}  {w['title'][:48]}"
                  for w in self._windows]
        if self._win_combo is not None:
            self._win_combo["values"] = titles
            if not titles:
                self._win_combo.set("(no windows found)")

    def _window_selected(self, _evt=None) -> None:
        idx = self._win_combo.current()
        if 0 <= idx < len(self._windows):
            w = self._windows[idx]
            self.state.update(window_title=w["title"], follow_window=False)
            self._follow_var.set(False)

    def _follow_toggled(self) -> None:
        self.state.update(follow_window=bool(self._follow_var.get()))

    def _use_monitor(self) -> None:
        self.state.update(window_title=None, follow_window=False)
        self._win_var.set("")
        self._follow_var.set(False)

    def _preset_selected(self, _evt=None) -> None:
        name = self._preset_var.get()
        self.state.update(preset_name=name)
        if self._root is not None:
            self._root.after(0, lambda: self._load_preset_into_widgets(name))
        if self.on_preset_change:
            self.on_preset_change(name)

    def _reset_adjust(self) -> None:
        self._load_preset_into_widgets(self.state.preset_name)

    def _poll_status(self) -> None:
        if self._root is None:
            return
        s = self.state.snapshot()
        tgt = s["window_title"] or "full monitor"
        follow = " (follow)" if s["follow_window"] else ""
        self._status_lbl.config(
            text=f"Status: {s['status']}\nTarget: {tgt}{follow}")
        self._root.after(500, self._poll_status)

    def stop(self) -> None:
        self.state.update(quit=True)
        if self._root is not None:
            try:
                self._root.after(0, self._root.destroy)
            except Exception:
                pass
