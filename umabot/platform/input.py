"""Mouse input. Every click in the bot goes through Mouse.click (or DryRunMouse)."""
from __future__ import annotations

import ctypes
import random
import time
from ctypes import wintypes
from typing import Callable, Protocol

from umabot.config import Settings
from umabot.platform.geometry import ref_to_screen


class StopRequested(Exception):
    """Raised when the owner stops the bot (stop key or mouse in a screen corner)."""


class _Controls(Protocol):
    def check(self) -> None: ...


# --- SendInput ---------------------------------------------------------------

_INPUT_MOUSE = 0
_MOVE, _LEFTDOWN, _LEFTUP, _ABSOLUTE, _VIRTUALDESK = 0x0001, 0x0002, 0x0004, 0x8000, 0x4000


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _INPUT(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("mi", _MOUSEINPUT), ("_pad", ctypes.c_byte * 32)]

    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


class SendInputSender:
    """Real mouse via Win32 SendInput (moves the actual cursor)."""

    def __init__(self) -> None:
        self.user32 = ctypes.windll.user32

    def cursor_pos(self) -> tuple[int, int]:
        pt = wintypes.POINT()
        self.user32.GetCursorPos(ctypes.byref(pt))
        return pt.x, pt.y

    def screen_size(self) -> tuple[int, int]:
        return self.user32.GetSystemMetrics(0), self.user32.GetSystemMetrics(1)

    def _send(self, x: int, y: int, flags: int) -> None:
        vx, vy = self.user32.GetSystemMetrics(76), self.user32.GetSystemMetrics(77)
        vw, vh = self.user32.GetSystemMetrics(78), self.user32.GetSystemMetrics(79)
        nx = round((x - vx) * 65535 / max(vw - 1, 1))
        ny = round((y - vy) * 65535 / max(vh - 1, 1))
        inp = _INPUT(type=_INPUT_MOUSE)
        inp.mi = _MOUSEINPUT(nx, ny, 0, flags | _ABSOLUTE | _VIRTUALDESK, 0, 0)
        self.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT))

    def click(self, x: int, y: int) -> None:
        self._send(x, y, _MOVE)
        time.sleep(0.03)
        self._send(x, y, _MOVE | _LEFTDOWN)
        time.sleep(0.05)
        self._send(x, y, _MOVE | _LEFTUP)


# --- Mouse -------------------------------------------------------------------

class Mouse:
    def __init__(self, window, settings: Settings, controls: _Controls, sender=None,
                 rng: random.Random | None = None, sleep=time.sleep, log=print):
        self.window = window
        self.settings = settings
        self.controls = controls
        self.sender = sender or SendInputSender()
        self.rng = rng or random.Random()
        self.sleep = sleep
        self.log = log
        self.gate: Callable[[], bool] | None = None  # set by SwitchableMouse; False = drop the click

    def _check_failsafe(self) -> None:
        x, y = self.sender.cursor_pos()
        w, h = self.sender.screen_size()
        m = self.settings.failsafe_corner_px
        near_x = x <= m or x >= w - 1 - m
        near_y = y <= m or y >= h - 1 - m
        if near_x and near_y:
            raise StopRequested("failsafe corner")

    def click(self, ref_pt: tuple[int, int], label: str) -> None:
        self.controls.check()
        self._check_failsafe()
        if not self.window.focus(settle_s=0.2):
            raise StopRequested("game window could not be brought to the front")
        j = self.settings.click_jitter_px
        x = ref_pt[0] + (self.rng.randint(-j, j) if j else 0)
        y = ref_pt[1] + (self.rng.randint(-j, j) if j else 0)
        sx, sy = ref_to_screen((x, y), self.window.client_rect())
        if not self.window.owns_point(sx, sy):
            raise StopRequested(f"game covered by another window at {sx},{sy}")
        if self.gate is not None and not self.gate():
            self.log(f"click {label} dropped: switched to dry run")
            return
        self.log(f"click {label} at ref {ref_pt}")
        self.sender.click(sx, sy)
        self.sleep(self.rng.uniform(self.settings.min_delay_s, self.settings.max_delay_s))


class DryRunMouse:
    """Records what would be clicked; never sends input."""

    def __init__(self) -> None:
        self.clicks: list[tuple[tuple[int, int], str]] = []

    def click(self, ref_pt: tuple[int, int], label: str) -> None:
        self.clicks.append((ref_pt, label))


class SwitchableMouse:
    """Routes clicks to the live mouse only while live is on; switching to dry applies before the next click."""

    def __init__(self, live_mouse, dry_mouse: DryRunMouse):
        self._live_mouse = live_mouse
        self.dry = dry_mouse
        self.live = False
        if live_mouse is not None and hasattr(live_mouse, "gate"):
            live_mouse.gate = lambda: self.live  # re-checked right before the OS click

    def set_live(self, value: bool) -> None:
        self.live = bool(value) and self._live_mouse is not None

    def click(self, ref_pt: tuple[int, int], label: str) -> None:
        (self._live_mouse if self.live else self.dry).click(ref_pt, label)


def make_mouse(settings: Settings, live: bool, window, controls: _Controls, sender=None,
               log=print) -> Mouse | DryRunMouse:
    """Real input only when started with --live AND settings.dry_run is false."""
    if live and not settings.dry_run:
        return Mouse(window, settings, controls, sender=sender, log=log)
    return DryRunMouse()
