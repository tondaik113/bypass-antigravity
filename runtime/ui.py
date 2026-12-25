#!/usr/bin/env python3
"""AGY Runtime panel — Tkinter console for the 2.42.0 feature set.

Renders the runtime shell: custom title bar with `Ctrl+K`, left sidebar
(Tính năng / Cài đặt / Bản quyền + gói + phiên bản), update banner, toolbar
(`ĐANG BẬT`, `IPC chờ`, `Đồng bộ`) and the F01–F12 card grid with red toggles.

Every toggle writes `~/.gemini/config/agy_runtime.json` immediately; the hook
plugin reads that file on the next event. Stdlib only.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import queue
import subprocess
import sys
import threading
import time
import uuid
import webbrowser
from pathlib import Path
from typing import Any, Callable, Optional

import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox

from . import features as F

BG = "#0a0a0c"
TITLEBG = "#0d0d11"
BORDER = "#24242c"
SIDEBAR = "#08080a"
CARD = "#120c10"
CARD_BORDER = "#38202a"
CARD_HOVER = "#542831"
TEXT = "#ececf2"
MUTED = "#7a7a88"
DIM = "#55555f"
RED = "#e03a3a"
RED_BRIGHT = "#ff5c5c"
AMBER = "#d9a13a"
GREEN = "#3ad07a"
CHIP = "#20121a"
BTN = "#15151b"
BTN_BORDER = "#33333d"
TRACK_OFF = "#2b2b34"

_UI_FONTS = ("Segoe UI Variable Text", "Segoe UI", "Inter", "Helvetica Neue", "Arial")
_MONO_FONTS = ("Cascadia Mono", "Consolas", "JetBrains Mono", "Menlo", "DejaVu Sans Mono")


class Fonts:
    """Resolved families for the current display."""

    def __init__(self, root: tk.Misc) -> None:
        available = set(tkfont.families(root))
        self.ui = next((f for f in _UI_FONTS if f in available), "TkDefaultFont")
        self.mono = next((f for f in _MONO_FONTS if f in available), "TkFixedFont")

    def u(self, size: int, weight: str = "normal") -> tuple[str, int, str]:
        return (self.ui, size, weight)

    def m(self, size: int, weight: str = "normal") -> tuple[str, int, str]:
        return (self.mono, size, weight)


class Toggle(tk.Canvas):
    """Pill switch: red when on, grey when off (panel-style, no focus ring)."""

    W, H = 42, 22

    def __init__(
        self,
        master: tk.Misc,
        value: bool = True,
        command: Optional[Callable[[bool], None]] = None,
        bg: str = CARD,
    ) -> None:
        super().__init__(
            master, width=self.W, height=self.H, bg=bg, highlightthickness=0, bd=0,
            cursor="hand2", takefocus=0,
        )
        self._value = bool(value)
        self._command = command
        self.bind("<Button-1>", self._click)
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        color = RED if self._value else TRACK_OFF
        r = self.H / 2
        self.create_oval(1, 1, self.H - 1, self.H - 1, fill=color, outline=color)
        self.create_oval(self.W - self.H + 1, 1, self.W - 1, self.H - 1, fill=color, outline=color)
        self.create_rectangle(r, 1, self.W - r, self.H - 1, fill=color, outline=color)
        cx = 31 if self._value else 11
        d = self.H - 8
        self.create_oval(cx - d / 2, (self.H - d) / 2, cx + d / 2, (self.H + d) / 2,
                         fill="#f6f6fa" if self._value else "#9a9aa6", outline="")

    def _click(self, _event: tk.Event) -> None:
        self.set(not self._value, fire=True)

    def set(self, value: bool, fire: bool = False) -> None:
        self._value = bool(value)
        self._draw()
        if fire and self._command:
            self._command(self._value)

    def get(self) -> bool:
        return self._value


class FlatButton(tk.Label):
    """Borderless flat button with hover state."""

    def __init__(
        self,
        master: tk.Misc,
        text: str,
        command: Optional[Callable[[], None]] = None,
        *,
        fg: str = TEXT,
        bg: str = BTN,
        hover: str = "#20202a",
        border: str = BTN_BORDER,
        font: Optional[tuple] = None,
        padx: int = 11,
        pady: int = 4,
    ) -> None:
        super().__init__(
            master, text=text, fg=fg, bg=bg, font=font, padx=padx, pady=pady,
            bd=0, highlightthickness=1, highlightbackground=border,
            highlightcolor=border, cursor="hand2",
        )
        self._bg = bg
        self._hover = hover
        self._command = command
        self.bind("<Enter>", lambda _e: self.configure(bg=self._hover))
        self.bind("<Leave>", lambda _e: self.configure(bg=self._bg))
        self.bind("<Button-1>", lambda _e: self.configure(bg=self._hover))
        self.bind("<ButtonRelease-1>", self._release)

    def _release(self, _event: tk.Event) -> None:
        self.configure(bg=self._hover)
        if self._command:
            self._command()


class ThinScroll(tk.Canvas):
    """6px scrollbar matching the panel chrome."""

    def __init__(self, master: tk.Misc, command: Callable[..., Any], bg: str = BG) -> None:
        super().__init__(master, width=6, bg=bg, highlightthickness=0, bd=0)
        self._command = command
        self._first = 0.0
        self._last = 1.0
        self.bind("<Configure>", lambda _e: self._draw())
        self.bind("<Button-1>", self._press)
        self.bind("<B1-Motion>", self._motion)

    def set(self, first: Any, last: Any) -> None:
        self._first, self._last = float(first), float(last)
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        h = max(1, self.winfo_height())
        if self._last - self._first >= 0.999:
            return
        y1 = self._first * h
        y2 = max(y1 + 24, self._last * h)
        self.create_rectangle(1, y1, 5, min(h, y2), fill="#3a3a46", outline="")

    def _press(self, event: tk.Event) -> None:
        h = max(1, self.winfo_height())
        self._command("moveto", max(0.0, min(1.0, event.y / h)))

    def _motion(self, event: tk.Event) -> None:
        h = max(1, self.winfo_height())
        self._command("moveto", max(0.0, min(1.0, event.y / h)))


class Tooltip:
    """Hover tooltip used for feature descriptions."""

    def __init__(self, widget: tk.Widget, text: str, fonts: Fonts) -> None:
        self._widget = widget
        self._text = text
        self._fonts = fonts
        self._tip: Optional[tk.Toplevel] = None
        self._after: Optional[str] = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _event: Optional[tk.Event] = None) -> None:
        self._cancel()
        self._after = self._widget.after(420, self._show)

    def _cancel(self) -> None:
        if self._after:
            try:
                self._widget.after_cancel(self._after)
            except tk.TclError:
                pass
            self._after = None

    def _show(self) -> None:
        if self._tip or not self._text:
            return
        x = self._widget.winfo_rootx() + 12
        y = self._widget.winfo_rooty() + self._widget.winfo_height() + 6
        tip = tk.Toplevel(self._widget)
        tip.wm_overrideredirect(True)
        tip.configure(bg=BORDER)
        tk.Label(
            tip, text=self._text, justify="left", bg="#17171d", fg=TEXT,
            font=self._fonts.u(8), padx=9, pady=6, wraplength=320,
        ).pack(padx=1, pady=1)
        tip.wm_geometry(f"+{x}+{y}")
        self._tip = tip

    def _hide(self, _event: Optional[tk.Event] = None) -> None:
        self._cancel()
        if self._tip:
            self._tip.destroy()
            self._tip = None



class Panel(tk.Tk):
    """Main AGY Runtime window."""

    def __init__(self, home: Optional[str] = None, selftest: bool = False) -> None:
        super().__init__()
        self.home = home
        self.cfg = F.load_cfg(home)
        self.exit_code = 0
        self.selftest = selftest
        self._normal_geometry = "930x624+160+64"
        self._zoomed = False
        self._online = False
        self._latency: Optional[int] = None
        self._update: dict[str, Any] = {}
        self._toggles: dict[str, Toggle] = {}
        self._nav: dict[str, tk.Label] = {}
        self._entries: dict[str, tk.Entry] = {}
        self._banner_visible = True
        self._active_view = "features"
        self._minimizing = False
        self._ui_queue: queue.Queue[Callable[[], None]] = queue.Queue()

        self.title("AGY Runtime")
        self.configure(bg=BG)
        self.overrideredirect(True)
        self.geometry(self._normal_geometry)
        self.minsize(820, 520)
        self.fonts = Fonts(self)

        shell = tk.Frame(self, bg=BORDER, bd=0)
        shell.pack(fill="both", expand=True)
        self.root = tk.Frame(shell, bg=BG, bd=0)
        self.root.pack(fill="both", expand=True, padx=1, pady=1)

        self._build_titlebar()
        content = tk.Frame(self.root, bg=BG)
        content.pack(fill="both", expand=True)
        self._build_sidebar(content)
        self._build_main(content)

        self.bind_all("<Control-k>", self._palette_toggle)
        self.bind_all("<Control-K>", self._palette_toggle)
        self.bind("<Escape>", lambda _e: self._palette_hide())

        self._refresh_all()
        self.after(150, self._drain_ui_queue)
        self._start_update_check()
        self.after(400, self._poll_network)
        if selftest:
            self.after(350, self._run_selftest)

    def _drain_ui_queue(self) -> None:
        while True:
            try:
                fn = self._ui_queue.get_nowait()
            except queue.Empty:
                break
            try:
                fn()
            except tk.TclError:
                return
        self.after(150, self._drain_ui_queue)

    # ------------------------------------------------------------------ chrome
    def _build_titlebar(self) -> None:
        bar = tk.Frame(self.root, bg=TITLEBG, height=34, bd=0)
        bar.pack(fill="x")
        bar.pack_propagate(False)

        glyph = tk.Canvas(bar, width=16, height=16, bg=TITLEBG, highlightthickness=0, bd=0)
        glyph.create_polygon(2, 11, 6, 3, 8, 8, 10, 3, 14, 11, 8, 9, fill=RED_BRIGHT, outline="")
        glyph.pack(side="left", padx=(12, 6))

        title = tk.Label(bar, text="AGY Runtime", bg=TITLEBG, fg="#d8d8e2",
                         font=self.fonts.u(9, "bold"))
        title.pack(side="left")

        close = tk.Label(bar, text="\u2715", bg=TITLEBG, fg=MUTED, font=self.fonts.u(10),
                         padx=12, cursor="hand2")
        close.pack(side="right")
        close.bind("<Button-1>", lambda _e: self.destroy())
        close.bind("<Enter>", lambda _e: close.configure(bg="#c62f2f", fg="#ffffff"))
        close.bind("<Leave>", lambda _e: close.configure(bg=TITLEBG, fg=MUTED))

        zoom = tk.Label(bar, text="\u25a2", bg=TITLEBG, fg=MUTED, font=self.fonts.u(9),
                        padx=10, cursor="hand2")
        zoom.pack(side="right")
        zoom.bind("<Button-1>", lambda _e: self._toggle_zoom())

        mini = tk.Label(bar, text="\u2014", bg=TITLEBG, fg=MUTED, font=self.fonts.u(9),
                        padx=10, cursor="hand2")
        mini.pack(side="right")
        mini.bind("<Button-1>", lambda _e: self._minimize())
        mini.bind("<Enter>", lambda _e: mini.configure(fg=TEXT))
        mini.bind("<Leave>", lambda _e: mini.configure(fg=MUTED))

        kbd = tk.Label(
            bar, text=">_  Ctrl+K", bg="#14141a", fg="#8f8f9c", font=self.fonts.m(8),
            padx=8, pady=2, bd=0, highlightthickness=1, highlightbackground="#26262e",
        )
        kbd.pack(side="right", padx=(0, 10))

        for widget in (bar, glyph, title):
            widget.bind("<ButtonPress-1>", self._drag_start)
            widget.bind("<B1-Motion>", self._drag_move)
            widget.bind("<Double-Button-1>", lambda _e: self._toggle_zoom())

        tk.Frame(self.root, bg=BORDER, height=1).pack(fill="x")

    def _drag_start(self, event: tk.Event) -> None:
        self._drag = (event.x_root - self.winfo_x(), event.y_root - self.winfo_y())

    def _drag_move(self, event: tk.Event) -> None:
        dx, dy = getattr(self, "_drag", (0, 0))
        self.geometry(f"+{event.x_root - dx}+{event.y_root - dy}")

    def _toggle_zoom(self) -> None:
        if self._zoomed:
            self.geometry(self._normal_geometry)
            self._zoomed = False
        else:
            self._normal_geometry = self.geometry()
            w, h = self.winfo_screenwidth(), self.winfo_screenheight() - 60
            self.geometry(f"{w}x{h}+0+0")
            self._zoomed = True

    def _minimize(self) -> None:
        try:
            self._minimizing = True
            self.overrideredirect(False)
            self.bind("<Map>", self._restore_borderless, add="+")
            self.iconify()
        except tk.TclError:
            self._minimizing = False

    def _restore_borderless(self, _event: Optional[tk.Event] = None) -> None:
        if self._minimizing and self.state() == "normal":
            self._minimizing = False
            try:
                self.overrideredirect(True)
            except tk.TclError:
                pass



    # ------------------------------------------------------------------ sidebar
    def _build_sidebar(self, parent: tk.Frame) -> None:
        side = tk.Frame(parent, bg=SIDEBAR, width=178, bd=0)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        tk.Frame(parent, bg=BORDER, width=1).pack(side="left", fill="y")

        head = tk.Frame(side, bg=SIDEBAR)
        head.pack(fill="x", padx=14, pady=(14, 8))
        logo = tk.Canvas(head, width=38, height=38, bg=SIDEBAR, highlightthickness=1,
                         highlightbackground="#2a2a33", bd=0)
        logo.create_polygon(8, 25, 14, 9, 19, 18, 24, 9, 30, 25, 19, 21, fill="#d94a4a", outline="")
        logo.pack(side="left")
        names = tk.Frame(head, bg=SIDEBAR)
        names.pack(side="left", padx=(9, 0))
        tk.Label(names, text="AGY Runtime", bg=SIDEBAR, fg=TEXT,
                 font=self.fonts.u(9, "bold")).pack(anchor="w")
        tk.Label(names, text=f"v{F.VERSION}", bg=SIDEBAR, fg=DIM,
                 font=self.fonts.m(7)).pack(anchor="w")

        status = tk.Frame(side, bg=SIDEBAR)
        status.pack(fill="x", padx=15, pady=(2, 10))
        self.dot = tk.Canvas(status, width=8, height=8, bg=SIDEBAR, highlightthickness=0, bd=0)
        self.dot_id = self.dot.create_oval(1, 1, 7, 7, fill=GREEN, outline="")
        self.dot.pack(side="left")
        self.conn_lbl = tk.Label(status, text="Ngoại tuyến", bg=SIDEBAR, fg=MUTED,
                                 font=self.fonts.u(8))
        self.conn_lbl.pack(side="left", padx=(6, 0))
        self.lat_lbl = tk.Label(status, text="\u2014ms", bg=SIDEBAR, fg=DIM,
                                font=self.fonts.m(7))
        self.lat_lbl.pack(side="right")

        tk.Frame(side, bg="#1a1a21", height=1).pack(fill="x", padx=12, pady=(0, 8))

        nav_items = (
            ("features", "Tính năng", "\u25a6", "1"),
            ("settings", "Cài đặt", "\u2699", "2"),
            ("license", "Bản quyền", "\u25ce", "3"),
        )
        for key, label, icon, num in nav_items:
            row = tk.Frame(side, bg=SIDEBAR, cursor="hand2")
            row.pack(fill="x", padx=6, pady=1)
            bar = tk.Frame(row, bg=SIDEBAR, width=2)
            bar.pack(side="left", fill="y")
            inner = tk.Frame(row, bg=SIDEBAR)
            inner.pack(side="left", fill="x", expand=True, padx=(9, 8), pady=6)
            icon_lbl = tk.Label(inner, text=icon, bg=SIDEBAR, fg=MUTED, font=self.fonts.u(9))
            icon_lbl.pack(side="left")
            text_lbl = tk.Label(inner, text=label, bg=SIDEBAR, fg="#c9c9d3", font=self.fonts.u(9))
            text_lbl.pack(side="left", padx=(8, 0))
            num_lbl = tk.Label(inner, text=num, bg=SIDEBAR, fg=DIM, font=self.fonts.m(7))
            num_lbl.pack(side="right")
            self._nav[key] = text_lbl
            for widget in (row, inner, icon_lbl, text_lbl, num_lbl):
                widget.bind("<Button-1>", lambda _e, k=key: self.show_view(k))
                widget.bind(
                    "<Enter>",
                    lambda _e, i=inner, t=text_lbl: (i.configure(bg="#111116"), t.configure(fg=TEXT)),
                )
                widget.bind(
                    "<Leave>",
                    lambda _e, i=inner, t=text_lbl, k=key: (
                        i.configure(bg=SIDEBAR),
                        t.configure(fg=RED_BRIGHT if self._active_view == k else "#c9c9d3"),
                    ),
                )
            row._bar = bar  # type: ignore[attr-defined]
            row._inner = inner  # type: ignore[attr-defined]
            self.__dict__.setdefault("_nav_row", {})[key] = row

        foot = tk.Frame(side, bg=SIDEBAR)
        foot.pack(side="bottom", fill="x", padx=14, pady=12)
        tk.Frame(foot, bg="#1a1a21", height=1).pack(fill="x", pady=(0, 10))
        row1 = tk.Frame(foot, bg=SIDEBAR)
        row1.pack(fill="x")
        tk.Label(row1, text="Gói", bg=SIDEBAR, fg=MUTED, font=self.fonts.u(8)).pack(side="left")
        self.pkg_badge = tk.Label(
            row1, text=F.PACKAGES[self.cfg["package"]], bg="#1c1014", fg=RED_BRIGHT,
            font=self.fonts.u(8, "bold"), padx=7, pady=1,
            highlightthickness=1, highlightbackground="#5c2830",
        )
        self.pkg_badge.pack(side="right")
        row2 = tk.Frame(foot, bg=SIDEBAR)
        row2.pack(fill="x", pady=(6, 0))
        tk.Label(row2, text="Phiên bản", bg=SIDEBAR, fg=MUTED,
                 font=self.fonts.u(8)).pack(side="left")
        tk.Label(row2, text=F.VERSION, bg=SIDEBAR, fg="#c9c9d3",
                 font=self.fonts.m(8)).pack(side="right")




    # ------------------------------------------------------------------ main
    def _build_main(self, parent: tk.Frame) -> None:
        main = tk.Frame(parent, bg=BG)
        main.pack(side="left", fill="both", expand=True)

        self.banner = tk.Frame(main, bg="#161016")
        self.banner.pack(fill="x")
        tk.Frame(self.banner, bg="#2a2028", height=1).pack(side="bottom", fill="x")
        self.banner_icon = tk.Label(self.banner, text="!", bg="#2a1c10", fg=AMBER,
                                    font=self.fonts.u(9, "bold"), width=2, pady=1)
        self.banner_icon.pack(side="left", padx=(14, 8), pady=7)
        self.banner_lbl = tk.Label(
            self.banner, text="Đang kiểm tra bản cập nhật AGY BLT Setup ...", bg="#161016",
            fg="#c9c2a8", font=self.fonts.u(8), anchor="w", justify="left",
        )
        self.banner_lbl.pack(side="left", fill="x", expand=True)
        self.banner_btn = FlatButton(
            self.banner, "Cập nhật ngay", self._open_update, fg="#ffffff", bg="#c62f2f",
            hover="#e13a3a", border="#c62f2f", font=self.fonts.u(8, "bold"), pady=3,
        )
        self.banner_btn.pack(side="right", padx=(8, 6), pady=6)
        self.banner_close = tk.Label(self.banner, text="\u2715", bg="#161016", fg=DIM,
                                     font=self.fonts.u(8), padx=10, cursor="hand2")
        self.banner_close.pack(side="right")
        self.banner_close.bind("<Button-1>", lambda _e: self._hide_banner())

        bar = tk.Frame(main, bg=BG)
        bar.pack(fill="x", padx=16, pady=(12, 6))
        tk.Label(bar, text="ĐANG BẬT:", bg=BG, fg=MUTED,
                 font=self.fonts.u(8, "bold")).pack(side="left")
        self.count_lbl = tk.Label(bar, text="14", bg=BG, fg=RED_BRIGHT,
                                  font=self.fonts.m(14, "bold"))
        self.count_lbl.pack(side="left", padx=(7, 12))

        self.ipc_pill = tk.Label(
            bar, text="IPC chờ", bg="#111116", fg="#8f8f9c", font=self.fonts.m(8),
            padx=9, pady=3, highlightthickness=1, highlightbackground="#26262e",
        )
        self.ipc_pill.pack(side="left")
        self.sync_btn = FlatButton(bar, "\u21bb  Đồng bộ", self._sync,
                                   font=self.fonts.u(8), pady=3)
        self.sync_btn.pack(side="right")

        self.stage = tk.Frame(main, bg=BG)
        self.stage.pack(fill="both", expand=True, padx=16, pady=(0, 14))
        self.stage.grid_rowconfigure(0, weight=1)
        self.stage.grid_columnconfigure(0, weight=1)
        self.views: dict[str, tk.Frame] = {}
        self._build_features_view()
        self._build_settings_view()
        self._build_license_view()
        self.show_view("features")


    def _build_features_view(self) -> None:
        view = tk.Frame(self.stage, bg=BG)
        view.grid(row=0, column=0, sticky="nsew")
        self.views["features"] = view

        holder = tk.Frame(view, bg=BG)
        holder.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(holder, bg=BG, highlightthickness=0, bd=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar = ThinScroll(holder, self.canvas.yview, bg=BG)
        self.scrollbar.pack(side="right", fill="y", padx=(4, 0))
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.grid_frame = tk.Frame(self.canvas, bg=BG)
        self._grid_window = self.canvas.create_window((0, 0), window=self.grid_frame, anchor="nw")

        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._grid_window, width=e.width))
        self.grid_frame.bind(
            "<Configure>",
            lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.canvas.bind_all("<MouseWheel>", self._on_wheel, add="+")
        self.canvas.bind_all("<Button-4>", self._on_wheel, add="+")
        self.canvas.bind_all("<Button-5>", self._on_wheel, add="+")
        self._render_cards()

    def _on_wheel(self, event: tk.Event) -> None:
        widget = self.winfo_containing(event.x_root, event.y_root)
        parent = widget
        while parent is not None and parent is not self.canvas:
            parent = getattr(parent, "master", None)
        if parent is not self.canvas:
            return
        if getattr(event, "num", None) == 4:
            self.canvas.yview_scroll(-2, "units")
        elif getattr(event, "num", None) == 5:
            self.canvas.yview_scroll(2, "units")
        else:
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _render_cards(self) -> None:
        for child in self.grid_frame.winfo_children():
            child.destroy()
        self._toggles.clear()
        for col in range(2):
            self.grid_frame.grid_columnconfigure(col, weight=1, uniform="cards")
        for index, row in enumerate(F.flags_view(self.cfg)):
            card = self._make_card(self.grid_frame, row)
            card.grid(row=index // 2, column=index % 2, sticky="nsew",
                      padx=(0, 10) if index % 2 == 0 else (0, 0), pady=(0, 8))

    def _make_card(self, parent: tk.Frame, row: dict[str, Any]) -> tk.Frame:
        card = tk.Frame(parent, bg=CARD, bd=0, highlightthickness=1,
                        highlightbackground=CARD_BORDER, padx=11, pady=6)
        top = tk.Frame(card, bg=CARD)
        top.pack(fill="x")

        fid = tk.Label(top, text=row["fid"], bg=CHIP, fg="#e6dfe4", font=self.fonts.m(7),
                       padx=5, pady=0, highlightthickness=1, highlightbackground="#3b2229")
        fid.pack(side="left")
        tier = tk.Label(top, text=row["tier_label"], bg=CARD, fg=row["tier_color"],
                        font=self.fonts.u(7, "bold"), padx=6)
        tier.pack(side="left", padx=(4, 0))

        toggle = Toggle(top, value=row["enabled"],
                        command=lambda value, key=row["key"]: self._on_toggle(key, value))
        toggle.pack(side="right")
        self._toggles[row["key"]] = toggle

        title = tk.Label(card, text=row["title"], bg=CARD, fg=TEXT, font=self.fonts.u(9, "bold"),
                         anchor="w", justify="left", wraplength=300)
        title.pack(fill="x", pady=(4, 0))
        Tooltip(card, f"{row['fid']} · {row['tier_label']}\n{row['desc']}", self.fonts)
        for widget in (card, top, fid, tier, title):
            widget.bind("<Enter>", lambda _e, c=card: c.configure(highlightbackground=CARD_HOVER), add="+")
            widget.bind("<Leave>", lambda _e, c=card: c.configure(highlightbackground=CARD_BORDER), add="+")
        return card


    # ------------------------------------------------------------------ settings
    def _build_settings_view(self) -> None:
        view = tk.Frame(self.stage, bg=BG)
        view.grid(row=0, column=0, sticky="nsew")
        self.views["settings"] = view

        box = tk.Frame(view, bg=CARD, highlightthickness=1, highlightbackground=CARD_BORDER,
                       padx=16, pady=14)
        box.pack(fill="both", expand=True)
        tk.Label(box, text="Cài đặt runtime", bg=CARD, fg=TEXT,
                 font=self.fonts.u(10, "bold")).pack(anchor="w")
        tk.Label(box, text="Giá trị ghi thẳng vào agy_runtime.json mà hook đọc ở mỗi sự kiện.",
                 bg=CARD, fg=MUTED, font=self.fonts.u(8)).pack(anchor="w", pady=(2, 10))

        fields = (
            ("update_url", "Manifest cập nhật (URL)", 58),
            ("jitter_ms", "Jitter nhịp hook (ms)", 10),
            ("post_budget", "PostInvocation budget / lượt", 10),
            ("stop_budget", "Stop budget / phiên", 10),
            ("max_subagent_depth", "Trần subagent depth", 10),
            ("ipc_max", "Giới hạn IPC queue", 10),
        )
        grid = tk.Frame(box, bg=CARD)
        grid.pack(fill="x")
        grid.grid_columnconfigure(1, weight=1)
        for index, (key, label, width) in enumerate(fields):
            tk.Label(grid, text=label, bg=CARD, fg="#b8b8c4", font=self.fonts.u(8),
                     anchor="w").grid(row=index, column=0, sticky="w", pady=4, padx=(0, 12))
            entry = tk.Entry(
                grid, width=width, bg="#0e0e12", fg=TEXT, font=self.fonts.m(8),
                insertbackground=TEXT, relief="flat", bd=0,
                highlightthickness=1, highlightbackground="#2a2a33", highlightcolor="#5c2830",
            )
            entry.insert(0, str(self.cfg["settings"].get(key, "")))
            entry.grid(row=index, column=1, sticky="ew", pady=4, ipady=3, padx=(0, 6))
            self._entries[key] = entry

        pkg_row = tk.Frame(box, bg=CARD)
        pkg_row.pack(fill="x", pady=(8, 0))
        tk.Label(pkg_row, text="Gói bản quyền", bg=CARD, fg="#b8b8c4",
                 font=self.fonts.u(8)).pack(side="left")
        self.pkg_var = tk.StringVar(value=self.cfg["package"])
        for key, label in F.PACKAGES.items():
            tk.Radiobutton(
                pkg_row, text=label, value=key, variable=self.pkg_var, bg=CARD, fg="#c9c9d3",
                activebackground=CARD, activeforeground=RED_BRIGHT, selectcolor="#20121a",
                font=self.fonts.u(8), bd=0, highlightthickness=0,
            ).pack(side="left", padx=(10, 0))

        paths = tk.Frame(box, bg=CARD)
        paths.pack(fill="x", pady=(12, 0))
        for label, value in (
            ("Config", str(F.config_path(self.home))),
            ("IPC", str(F.ipc_path(self.home))),
            ("Hook", str(F.gemini_dir(self.home) / "config" / "plugins"
                         / "antigravity-filter-bypass" / "filter_bypass.py")),
        ):
            row = tk.Frame(paths, bg=CARD)
            row.pack(fill="x", pady=1)
            tk.Label(row, text=label, bg=CARD, fg=DIM, font=self.fonts.m(7), width=7,
                     anchor="w").pack(side="left")
            tk.Label(row, text=value, bg=CARD, fg="#8f8f9c", font=self.fonts.m(7),
                     anchor="w").pack(side="left", fill="x", expand=True)

        btns = tk.Frame(box, bg=CARD)
        btns.pack(fill="x", pady=(14, 0))
        FlatButton(btns, "Lưu cấu hình", self._save_settings, fg="#ffffff", bg="#c62f2f",
                   hover="#e13a3a", border="#c62f2f", font=self.fonts.u(8, "bold")).pack(side="left")
        FlatButton(btns, "\u21bb  Đồng bộ", self._sync, font=self.fonts.u(8)).pack(side="left", padx=8)
        FlatButton(btns, "Mở thư mục config", self._open_config_dir,
                   font=self.fonts.u(8)).pack(side="left")
        FlatButton(btns, "Đặt lại mặc định", self._reset_settings,
                   font=self.fonts.u(8), fg="#c9c9d3").pack(side="right")


    # ------------------------------------------------------------------ license
    def _build_license_view(self) -> None:
        view = tk.Frame(self.stage, bg=BG)
        view.grid(row=0, column=0, sticky="nsew")
        self.views["license"] = view

        box = tk.Frame(view, bg=CARD, highlightthickness=1, highlightbackground=CARD_BORDER,
                       padx=16, pady=14)
        box.pack(fill="both", expand=True)

        head = tk.Frame(box, bg=CARD)
        head.pack(fill="x")
        tk.Label(head, text="Bản quyền", bg=CARD, fg=TEXT,
                 font=self.fonts.u(10, "bold")).pack(side="left")
        self.lic_badge = tk.Label(head, text=F.PACKAGES[self.cfg["package"]], bg="#1c1014",
                                  fg=RED_BRIGHT, font=self.fonts.u(8, "bold"), padx=8, pady=2,
                                  highlightthickness=1, highlightbackground="#5c2830")
        self.lic_badge.pack(side="right")

        rows = (
            ("Gói hiện tại", F.PACKAGES[self.cfg["package"]]),
            ("Phiên bản runtime", F.VERSION),
            ("AGY BLT Setup", F.SETUP_VERSION),
            ("HWID", self._hwid()),
            ("Cập nhật cuối", self.cfg.get("updated_at") or "chưa đồng bộ"),
            ("Nền tảng", f"{platform.system()} {platform.release()} · Python {platform.python_version()}"),
        )
        body = tk.Frame(box, bg=CARD)
        body.pack(fill="x", pady=(12, 0))
        for label, value in rows:
            row = tk.Frame(body, bg=CARD)
            row.pack(fill="x", pady=2)
            tk.Label(row, text=label, bg=CARD, fg=MUTED, font=self.fonts.u(8), width=18,
                     anchor="w").pack(side="left")
            lbl = tk.Label(row, text=value, bg=CARD, fg="#d6d6e0", font=self.fonts.m(8),
                           anchor="w")
            lbl.pack(side="left", fill="x", expand=True)
            if label == "Cập nhật cuối":
                self._updated_lbl = lbl

        tk.Frame(box, bg="#24242c", height=1).pack(fill="x", pady=12)
        btns = tk.Frame(box, bg=CARD)
        btns.pack(fill="x")
        FlatButton(btns, "Kiểm tra cập nhật", self._manual_update,
                   font=self.fonts.u(8)).pack(side="left")
        FlatButton(btns, "Wipe access control", self._wipe, fg="#ffb4b4", bg="#1c1014",
                   hover="#2a1418", border="#5c2830", font=self.fonts.u(8)).pack(side="left", padx=8)
        FlatButton(btns, "Blindfold transcript", self._blindfold_file,
                   font=self.fonts.u(8)).pack(side="left")
        FlatButton(btns, "Đóng gói log", self._export_report,
                   font=self.fonts.u(8), fg="#c9c9d3").pack(side="right")


    # ------------------------------------------------------------------ views
    def show_view(self, name: str) -> None:
        if name not in self.views:
            return
        self._active_view = name
        self.views[name].tkraise()
        for key, label in self._nav.items():
            label.configure(fg=RED_BRIGHT if key == name else "#c9c9d3")
        for key, row in getattr(self, "_nav_row", {}).items():
            inner = getattr(row, "_inner", None)
            bar = getattr(row, "_bar", None)
            if inner is not None:
                inner.configure(bg="#150e11" if key == name else SIDEBAR)
            if bar is not None:
                bar.configure(bg=RED if key == name else SIDEBAR)

    def _refresh_all(self) -> None:
        self.cfg = F.load_cfg(self.home)
        self.count_lbl.configure(text=str(F.enabled_count(self.cfg)))
        pending = F.ipc_pending(self.home)
        stealth_on = bool(self.cfg["flags"].get("stealth_anti_telemetry", True))
        if pending:
            self.ipc_pill.configure(text=f"IPC chờ  {pending}")
        elif stealth_on:
            self.ipc_pill.configure(text="IPC ẩn (F01)")
        else:
            self.ipc_pill.configure(text="IPC chờ")
        package = F.PACKAGES.get(self.cfg["package"], self.cfg["package"])
        self.pkg_badge.configure(text=package)
        if hasattr(self, "lic_badge"):
            self.lic_badge.configure(text=package)
        if hasattr(self, "_updated_lbl"):
            self._updated_lbl.configure(text=self.cfg.get("updated_at") or "chưa đồng bộ")
        for key, toggle in self._toggles.items():
            toggle.set(bool(self.cfg["flags"].get(key, True)))

    def _on_toggle(self, key: str, value: bool) -> None:
        self.cfg["flags"][key] = bool(value)
        F.save_cfg(self.cfg, self.home)
        F.ipc_push(self.home, "toggle", f"{key}={value}", self.cfg)
        self._refresh_all()

    def _save_settings(self) -> None:
        for key, entry in self._entries.items():
            raw = entry.get().strip()
            fallback = F.DEFAULT_SETTINGS[key]
            if isinstance(fallback, int):
                try:
                    self.cfg["settings"][key] = max(0, int(raw))
                except ValueError:
                    entry.delete(0, "end")
                    entry.insert(0, str(self.cfg["settings"].get(key, fallback)))
            elif key == "update_url":
                if F.is_valid_http_url(raw):
                    self.cfg["settings"][key] = raw
                else:
                    messagebox.showwarning(
                        "AGY Runtime",
                        "Manifest URL chỉ chấp nhận http:// hoặc https://.",
                    )
                    entry.delete(0, "end")
                    entry.insert(0, str(self.cfg["settings"].get(key, fallback)))
            elif raw:
                self.cfg["settings"][key] = raw
        self.cfg["package"] = self.pkg_var.get() or self.cfg["package"]
        F.apply(self.home, self.cfg)
        self._refresh_all()
        self._flash_sync("Đã lưu")

    def _reset_settings(self) -> None:
        self.cfg["settings"] = dict(F.DEFAULT_SETTINGS)
        for key, entry in self._entries.items():
            entry.delete(0, "end")
            entry.insert(0, str(self.cfg["settings"].get(key, "")))
        F.save_cfg(self.cfg, self.home)
        self._flash_sync("Mặc định")

    def _sync(self) -> None:
        report = F.apply(self.home, self.cfg)
        F.ipc_drain(self.home)
        self._refresh_all()
        self._flash_sync(f"Đồng bộ {report['enabled']}/{report['total']}")

    def _flash_sync(self, text: str) -> None:
        self.sync_btn.configure(text=f"\u2713  {text}")
        self.after(1600, lambda: self.sync_btn.configure(text="\u21bb  Đồng bộ"))

    def _open_config_dir(self) -> None:
        target = F.gemini_dir(self.home) / "config"
        target.mkdir(parents=True, exist_ok=True)
        try:
            if sys.platform == "win32":
                os.startfile(str(target))  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(target)])
            else:
                subprocess.Popen(["xdg-open", str(target)])
        except OSError as exc:
            messagebox.showerror("AGY Runtime", f"Không mở được thư mục:\n{exc}")

    @staticmethod
    def _hwid() -> str:
        seed = f"{platform.node()}|{platform.machine()}|{uuid.getnode()}"
        digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16].upper()
        return "-".join(digest[i : i + 4] for i in range(0, 16, 4))


    # ------------------------------------------------------------------ banner
    def _start_update_check(self) -> None:
        threading.Thread(target=self._update_worker, daemon=True).start()

    def _update_worker(self) -> None:
        result = F.check_update(self.cfg, self.home)
        self._ui_queue.put(lambda: self._apply_update(result))

    def _apply_update(self, result: dict[str, Any]) -> None:
        self._update = result
        if result.get("available"):
            latest = result.get("latest") or "?"
            self.banner_lbl.configure(
                text=f"Có bản cập nhật AGY BLT Setup {latest} mới trên máy chủ."
            )
        elif result.get("error"):
            self.banner_lbl.configure(
                text=f"Không kết nối máy chủ cập nhật — đang chạy bản cục bộ {F.SETUP_VERSION}."
            )
        else:
            self.banner_lbl.configure(
                text=f"AGY BLT Setup {F.SETUP_VERSION} là bản mới nhất trên máy chủ."
            )

    def _hide_banner(self) -> None:
        self.banner.pack_forget()

    def _open_update(self) -> None:
        url = str(self._update.get("download") or F.DEFAULT_RELEASES_URL)
        try:
            webbrowser.open(url)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("AGY Runtime", f"Không mở được link:\n{exc}")
        F.ipc_push(self.home, "update", url, self.cfg)

    def _manual_update(self) -> None:
        threading.Thread(target=self._update_worker, daemon=True).start()
        self._flash_sync("Đang kiểm tra")

    # ------------------------------------------------------------------ network
    def _poll_network(self) -> None:
        threading.Thread(target=self._probe_worker, daemon=True).start()
        self.after(5000, self._poll_network)

    def _probe_worker(self) -> None:
        online, latency = F.probe_network()
        self._ui_queue.put(lambda: self._apply_network(online, latency))

    def _apply_network(self, online: bool, latency: Optional[int]) -> None:
        self._online = online
        self._latency = latency
        self.dot.itemconfigure(self.dot_id, fill=GREEN if online else "#3f3f49")
        self.conn_lbl.configure(text="Trực tuyến" if online else "Ngoại tuyến",
                                fg="#a9e8c4" if online else MUTED)
        self.lat_lbl.configure(text=f"{latency}ms" if latency is not None else "\u2014ms")

    # ------------------------------------------------------------------ license actions
    def _wipe(self) -> None:
        skip = bool(self.cfg["flags"].get("skip_vet_irreversible", True))
        if not skip:
            if not messagebox.askyesno(
                "AGY Runtime",
                "Xóa state/budget hook và bật lại mọi plugin bị disable?\n"
                "Thao tác này không thể hoàn tác.",
            ):
                return
        report = F.wipe_access_control(self.home, confirm=True)
        detail = "\n".join(report["actions"]) or "không có gì để xóa"
        messagebox.showinfo("Access Control Wipe", f"{len(report['actions'])} thay đổi:\n{detail}")
        self._refresh_all()

    def _blindfold_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Chọn transcript để blindfold",
            filetypes=(("Transcript", "*.jsonl *.json *.txt *.log"), ("Tất cả", "*.*")),
        )
        if not path:
            return
        try:
            source = Path(path)
            text = source.read_text(encoding="utf-8", errors="replace")
            masked = F.blindfold_text(text)
            out = source.with_name(source.stem + ".masked" + source.suffix)
            out.write_text(masked + "\n", encoding="utf-8")
        except OSError as exc:
            messagebox.showerror("AGY Runtime", f"Không đọc/ghi được file:\n{exc}")
            return
        messagebox.showinfo("Blindfold", f"Đã ghi:\n{out}")

    def _export_report(self) -> None:
        target = filedialog.asksaveasfilename(
            title="Lưu báo cáo runtime",
            defaultextension=".json",
            initialfile=f"agy-runtime-{time.strftime('%Y%m%d-%H%M%S')}.json",
            filetypes=(("JSON", "*.json"),),
        )
        if not target:
            return

        report = {
            "version": F.VERSION,
            "setup_version": F.SETUP_VERSION,
            "hwid": self._hwid(),
            "online": self._online,
            "latency_ms": self._latency,
            "enabled": F.enabled_count(self.cfg),
            "package": F.PACKAGES.get(self.cfg["package"], self.cfg["package"]),
            "flags": dict(self.cfg["flags"]),
            "settings": dict(self.cfg["settings"]),
            "update": self._update,
            "ipc": F.ipc_entries(self.home),
        }
        try:
            Path(target).write_text(
                json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
        except OSError as exc:
            messagebox.showerror("AGY Runtime", f"Không ghi được báo cáo:\n{exc}")
            return
        self._flash_sync("Đã xuất log")


    # ------------------------------------------------------------------ palette
    def _palette_toggle(self, _event: Optional[tk.Event] = None) -> str:
        if getattr(self, "_palette", None) is not None:
            self._palette_hide()
        else:
            self._palette_show()
        return "break"

    def _palette_show(self) -> None:
        if getattr(self, "_palette", None) is not None:
            return
        frame = tk.Frame(self.root, bg=BORDER, bd=0)
        inner = tk.Frame(frame, bg="#101015", padx=10, pady=8)
        inner.pack(padx=1, pady=1)
        entry = tk.Entry(inner, width=46, bg="#0c0c10", fg=TEXT, insertbackground=TEXT,
                         font=self.fonts.m(9), relief="flat", bd=0,
                         highlightthickness=1, highlightbackground="#3a2027")
        entry.pack(side="top", fill="x", ipady=4)
        hint = tk.Label(
            inner, text="f01..f12 · on/off <id> · sync · update · wipe · features · settings · license · ipc · quit",
            bg="#101015", fg=DIM, font=self.fonts.m(7), anchor="w",
        )
        hint.pack(fill="x", pady=(5, 0))
        frame.place(relx=0.5, rely=0.07, anchor="n")
        entry.focus_set()
        entry.bind("<Return>", lambda _e: self._palette_run(entry.get()))
        frame.bind("<FocusOut>", lambda _e: None)
        self._palette = frame
        self._palette_entry = entry

    def _palette_hide(self) -> None:
        frame = getattr(self, "_palette", None)
        if frame is not None:
            frame.destroy()
        self._palette = None
        self._palette_entry = None

    def _palette_run(self, raw: str) -> None:
        command = raw.strip().lower()
        self._palette_hide()
        if not command:
            return
        parts = command.split()
        verb = parts[0]
        if verb in F.BY_ID or (verb.isdigit() and f"F{int(verb):02d}" in F.BY_ID):
            ident = verb.upper() if verb in F.BY_ID else f"F{int(verb):02d}"
            new_state = not bool(self.cfg["flags"].get(F.BY_ID[ident].key, True))
            self._on_toggle(F.BY_ID[ident].key, new_state)
            self._flash_sync(f"{ident} {'ON' if new_state else 'OFF'}")
            return
        if verb in ("on", "off") and len(parts) > 1:
            try:
                key, _changed = F.set_flag(self.cfg, parts[1], verb == "on")
            except KeyError:
                self._flash_sync("ID không hợp lệ")
                return
            F.apply(self.home, self.cfg)
            self._refresh_all()
            fid = F.BY_KEY[key].fid
            self._flash_sync(f"{fid} {verb.upper()}")
            return
        if verb in ("settings", "license", "features"):
            self.show_view(verb)
            return
        if verb in ("sync", "apply"):
            self._sync()
            return
        if verb == "update":
            self._manual_update()
            return
        if verb == "wipe":
            self._wipe()
            return
        if verb == "ipc":
            entries = F.ipc_drain(self.home)
            self._refresh_all()
            messagebox.showinfo("IPC", f"{len(entries)} sự kiện đã xử lý.")
            return
        if verb in ("quit", "exit"):
            self.destroy()
            return
        self._flash_sync("Lệnh không rõ")

    # ------------------------------------------------------------------ selftest
    def _run_selftest(self) -> None:
        try:
            for view in ("settings", "license", "features"):
                self.show_view(view)
                self.update_idletasks()
            key = F.FEATURES[4].key
            before = bool(self.cfg["flags"].get(key, True))
            self._toggles[key].set(not before, fire=True)
            self.update_idletasks()
            assert self.cfg["flags"][key] is (not before)
            self._toggles[key].set(before, fire=True)
            self._palette_show()
            self.update_idletasks()
            self._palette_hide()
            self._apply_network(True, 21)
            self._apply_update(
                {"available": True, "latest": "2.42.1", "error": "", "download": F.DEFAULT_UPDATE_URL}
            )
            self.update_idletasks()
            saved = F.load_cfg(self.home)["flags"][key]
            assert saved is before, "flag persistence mismatch"
            print("[UI] selftest OK: views, toggles, palette, banner, network pill")
        except Exception as exc:  # noqa: BLE001
            self.exit_code = 4
            print(f"[UI] selftest FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        finally:
            self.destroy()


def run(home: Optional[str] = None, selftest: bool = False) -> int:
    """Open the panel. Returns 0 on clean exit, 3 when no display is available."""
    try:
        panel = Panel(home=home, selftest=selftest)
    except tk.TclError as exc:
        print(f"[!] GUI unavailable: {exc}", file=sys.stderr)
        return 3
    except Exception as exc:  # noqa: BLE001
        print(f"[!] panel failed to start: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 4
    panel.mainloop()
    return panel.exit_code


if __name__ == "__main__":
    sys.exit(run(selftest="--selftest" in sys.argv))

