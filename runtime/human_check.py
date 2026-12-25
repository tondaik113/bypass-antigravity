#!/usr/bin/env python3
"""Human-check (Turnstile / checkbox widget) input planner + executor.

Backs feature F05 (`Turnstile / Human-Check Pass`). The planner is pure data so
it can be dry-run, unit-tested and reviewed before any input is emitted; the
executor only fires on Windows via `SendInput` (POSIX falls back to `xdotool`
when present).

A plan is a list of steps::

    {"kind": "move", "x": 640, "y": 418, "delay_ms": 11}
    {"kind": "down", "delay_ms": 40}
    {"kind": "up",   "delay_ms": 0}
    {"kind": "wait", "delay_ms": 90}

Coordinates are absolute screen pixels (primary monitor space).
"""
from __future__ import annotations

import math
import os
import random
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from typing import Optional

STEPS = 22
CLICK_HOLD_MS = 55


@dataclass(frozen=True)
class Plan:
    target: tuple[int, int]
    start: tuple[int, int]
    steps: tuple[dict, ...]
    duration_ms: int

    def as_dict(self) -> dict:
        return {
            "target": list(self.target),
            "start": list(self.start),
            "duration_ms": self.duration_ms,
            "steps": [dict(s) for s in self.steps],
        }


def _ease(t: float) -> float:
    """Ease-in-out cubic; keeps the pointer cadence non-linear like a hand."""
    return 4.0 * t * t * t if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def _cursor_pos() -> tuple[int, int]:
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            pt = wintypes.POINT()
            ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
            return int(pt.x), int(pt.y)
        except Exception:  # noqa: BLE001
            return 0, 0
    return 0, 0


def build_plan(
    x: int,
    y: int,
    *,
    dwell_ms: int = 90,
    path_ms: int = 260,
    jitter: int = 3,
    seed: Optional[int] = None,
) -> Plan:
    """Build a curved pointer path + click + dwell plan for a challenge widget."""
    rng = random.Random(seed)
    sx, sy = _cursor_pos()
    dx, dy = x - sx, y - sy
    dist = math.hypot(dx, dy)
    # Perpendicular bow so the path is not a straight teleport line.
    bow = max(-26.0, min(26.0, dist * 0.08))
    nx, ny = (-dy / dist, dx / dist) if dist > 1e-6 else (0.0, 0.0)
    steps: list[dict] = []
    step_delay = max(4, int(path_ms / STEPS))
    for i in range(1, STEPS + 1):
        t = i / STEPS
        e = _ease(t)
        wobble = math.sin(math.pi * t) * bow
        px = int(round(sx + dx * e + nx * wobble + rng.uniform(-jitter, jitter)))
        py = int(round(sy + dy * e + ny * wobble + rng.uniform(-jitter, jitter)))
        steps.append({"kind": "move", "x": px, "y": py, "delay_ms": step_delay})
    steps.append({"kind": "wait", "delay_ms": max(0, min(400, dwell_ms // 2))})
    steps.append({"kind": "down", "delay_ms": CLICK_HOLD_MS})
    steps.append({"kind": "up", "delay_ms": max(0, min(400, dwell_ms // 2))})
    total = sum(int(s["delay_ms"]) for s in steps)
    return Plan((int(x), int(y)), (sx, sy), tuple(steps), total)


def _enable_dpi_awareness() -> None:
    try:
        import ctypes

        user32 = ctypes.windll.user32
        try:
            user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
            return
        except Exception:  # noqa: BLE001
            pass
        user32.SetProcessDPIAware()
    except Exception:  # noqa: BLE001
        pass


def _win_send(steps: tuple[dict, ...]) -> int:
    import ctypes
    from ctypes import wintypes

    _enable_dpi_awareness()
    user32 = ctypes.windll.user32

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG),
            ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.POINTER(wintypes.ULONG)),
        ]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("mi", MOUSEINPUT)]

    user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
    user32.SendInput.restype = wintypes.UINT

    MOUSEEVENTF_MOVE = 0x0001
    MOUSEEVENTF_VIRTUALDESK = 0x4000
    MOUSEEVENTF_ABSOLUTE = 0x8000
    MOUSEEVENTF_LEFTDOWN = 0x0002
    MOUSEEVENTF_LEFTUP = 0x0004
    SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN = 76, 77
    SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN = 78, 79
    vx = int(user32.GetSystemMetrics(SM_XVIRTUALSCREEN))
    vy = int(user32.GetSystemMetrics(SM_YVIRTUALSCREEN))
    vw = max(1, int(user32.GetSystemMetrics(SM_CXVIRTUALSCREEN)))
    vh = max(1, int(user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)))
    failures = 0

    def emit(flags: int, ax: int = 0, ay: int = 0, hold_ms: int = 0) -> None:
        nonlocal failures
        inp = INPUT()
        inp.type = 0  # INPUT_MOUSE
        inp.mi = MOUSEINPUT(ax, ay, 0, flags, 0, None)
        sent = int(user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT)))
        if sent != 1:
            failures += 1
        if hold_ms:
            time.sleep(hold_ms / 1000.0)

    for step in steps:
        kind = step["kind"]
        if kind == "move":
            ax = int((step["x"] - vx) * 65535 / (vw - 1)) if vw > 1 else step["x"]
            ay = int((step["y"] - vy) * 65535 / (vh - 1)) if vh > 1 else step["y"]
            ax = max(0, min(65535, ax))
            ay = max(0, min(65535, ay))
            emit(
                MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK,
                ax, ay, int(step["delay_ms"]),
            )
        elif kind == "down":
            emit(MOUSEEVENTF_LEFTDOWN, hold_ms=int(step["delay_ms"]))
        elif kind == "up":
            emit(MOUSEEVENTF_LEFTUP, hold_ms=int(step["delay_ms"]))
        else:
            time.sleep(int(step["delay_ms"]) / 1000.0)
    return 1 if failures else 0


def _posix_send(plan: Plan) -> int:
    xdotool = shutil.which("xdotool")
    if not xdotool:
        raise SystemExit(
            "[!] no input backend on this platform (need Windows SendInput or xdotool)"
        )
    subprocess.run([xdotool, "mousemove", str(plan.target[0]), str(plan.target[1])], check=True)
    time.sleep(max(0.05, plan.duration_ms / 2000.0))
    subprocess.run([xdotool, "click", "1"], check=True)
    return 0


def execute(plan: Plan) -> int:
    """Emit the planned input. Windows: SendInput, POSIX: xdotool."""
    if os.environ.get("AGY_HUMAN_CHECK_DRYRUN") == "1":
        return 0
    if sys.platform == "win32":
        return _win_send(plan.steps)
    return _posix_send(plan)
