"""Mouse and key input on Steam (ADR 0005). Ported from the first build (umabot/platform/input.py).

Before every click: stop/pause keys, the corner failsafe, owner activity (the cursor moved since the bot's own last
input), the game in front, and the click point belonging to the game. Any failure clicks nothing. A key press (M3:
Escape only) runs the same checks except the last one, since a key has no point on screen. A drag (M4.3: scrolling
the skill list) runs every click check on both of its ends.
"""

from __future__ import annotations

import ctypes
import math
import random
import time
from collections.abc import Callable
from ctypes import wintypes
from typing import Protocol

from umabot.core.config import InputConfig, SafetyConfig
from umabot.device.port import InputDropped, OwnerActivity, StopRequested

_INPUT_MOUSE, _INPUT_KEYBOARD = 0, 1
_MOVE, _LEFTDOWN, _LEFTUP, _ABSOLUTE, _VIRTUALDESK = 0x0001, 0x0002, 0x0004, 0x8000, 0x4000
_KEYUP = 0x0002
_MAPVK_VK_TO_VSC = 0
VK = {"escape": 0x1B}  # the keys the bot may press: virtual-key codes
SOFTWARE_SLACK_MS = 50  # the bot's SendInput can be stamped a little after GetTickCount was read
DRAG_STEPS, DRAG_STEP_S = 24, 0.015  # a drag's slide: steps and seconds per step (old UmaBot: 24 x 0.015 s)


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _INPUT(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT), ("_pad", ctypes.c_byte * 32)]

    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


class Sender(Protocol):
    def cursor_pos(self) -> tuple[int, int]: ...
    def now_ms(self) -> int: ...  # GetTickCount
    def last_input_ms(self) -> int: ...  # GetLastInputInfo: the last keyboard/mouse input (a person's or SendInput)
    def screen_size(self) -> tuple[int, int]: ...
    def click(self, x: int, y: int) -> None: ...
    def drag(self, x0: int, y0: int, x1: int, y1: int) -> None: ...
    def key(self, vk: int) -> None: ...


class ClickWindow(Protocol):
    def client_rect(self) -> object: ...  # raises GameUnavailable once the window is gone
    def focus(self, settle_s: float = 0.0) -> bool: ...
    def is_foreground(self) -> bool: ...
    def foreground_owner(self) -> str: ...
    def owns_point(self, x: int, y: int) -> bool: ...


class Checks(Protocol):
    def check(self) -> object: ...  # Controls.check returns whether it waited out a pause


class SendInputSender:
    """Real mouse via Win32 SendInput (moves the actual cursor)."""

    def __init__(self) -> None:
        self.user32 = ctypes.windll.user32

    def cursor_pos(self) -> tuple[int, int]:
        pt = wintypes.POINT()
        self.user32.GetCursorPos(ctypes.byref(pt))
        return pt.x, pt.y

    def screen_size(self) -> tuple[int, int]:
        return int(self.user32.GetSystemMetrics(0)), int(self.user32.GetSystemMetrics(1))

    def now_ms(self) -> int:
        return int(ctypes.windll.kernel32.GetTickCount())

    def last_input_ms(self) -> int:
        class _LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]

        info = _LASTINPUTINFO(cbSize=ctypes.sizeof(_LASTINPUTINFO))
        self.user32.GetLastInputInfo(ctypes.byref(info))
        return int(info.dwTime)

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

    def drag(self, x0: int, y0: int, x1: int, y1: int) -> None:
        """Press, slide in small eased steps, hold, release: slow enough that the game scrolls the list without a
        fling (the owner's old UmaBot, uma_ref/own/umabot @ 68f5fb9 uma_bot/core/control.py `drag`: the game ignores
        a drag that jumps straight to its end)."""
        self._send(x0, y0, _MOVE)
        time.sleep(0.05)
        self._send(x0, y0, _MOVE | _LEFTDOWN)
        time.sleep(0.08)
        for i in range(1, DRAG_STEPS + 1):
            t = i / DRAG_STEPS
            t = t * t * (3 - 2 * t)  # ease in and out
            self._send(round(x0 + (x1 - x0) * t), round(y0 + (y1 - y0) * t), _MOVE)
            time.sleep(DRAG_STEP_S)
        time.sleep(0.12)  # still before the release: no fling
        self._send(x1, y1, _MOVE | _LEFTUP)

    def key(self, vk: int) -> None:
        """One key down/up. The scan code goes along: some games read it rather than the virtual key."""
        scan = int(self.user32.MapVirtualKeyW(vk, _MAPVK_VK_TO_VSC))
        for flags in (0, _KEYUP):
            inp = _INPUT(type=_INPUT_KEYBOARD)
            inp.ki = _KEYBDINPUT(vk, scan, flags, 0, 0)
            self.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT))
            if flags == 0:
                time.sleep(0.05)


class SendInputMouse:
    def __init__(
        self,
        window: ClickWindow,
        safety: SafetyConfig,
        input_cfg: InputConfig,
        controls: Checks,
        sender: Sender | None = None,
        rng: random.Random | None = None,
        sleep: Callable[[float], None] = time.sleep,
        log: Callable[[str], None] = print,
    ) -> None:
        self.window = window
        self.safety = safety
        self.input_cfg = input_cfg
        self.controls = controls
        self.sender = sender or SendInputSender()
        self.rng = rng or random.Random()
        self.sleep = sleep
        self.log = log
        self.gate: Callable[[], bool] | None = None  # False = drop the click (e.g. the app switched to dry run)
        self._last_cursor: tuple[int, int] | None = None
        self._sent_ms: int | None = None  # GetTickCount right after the bot's last input
        # GetTickCount when the bot started: before its first click (the input plugin taps without the mouse) the cursor
        # check compares Windows' last input with this instead (live 2026-11-22)
        self._started_ms = self.sender.now_ms()

    def reset_owner_reference(self) -> None:
        """Forget where the bot left the cursor (call after the owner resumes the bot)."""
        self._last_cursor = None

    def _check_failsafe(self, x: int, y: int) -> None:
        w, h = self.sender.screen_size()
        m = self.safety.failsafe_corner_px
        if (x <= m or x >= w - 1 - m) and (y <= m or y >= h - 1 - m):
            raise StopRequested(f"failsafe corner (the cursor is at {x},{y})")

    def _check_owner(self, x: int, y: int) -> None:
        if self._last_cursor is None:
            return
        lx, ly = self._last_cursor
        if math.hypot(x - lx, y - ly) > self.safety.owner_move_px:
            raise OwnerActivity(f"the mouse moved from {lx},{ly} to {x},{y}: you are using it, so the bot paused")

    def _moved_by_software(self) -> bool:
        """No keyboard or mouse input since the bot's own last one (Windows' last-input time): the cursor was moved by
        a program (live 2026-11-14, twice: a game restart left it at (0, 1079) with no one at the PC). A person moving
        the mouse is input, so the failsafe corner and the owner check still stop the bot then. Before the bot's first
        click the reference is its start (live 2026-11-22: a crash left the cursor there in a run of plugin taps)."""
        since = self._sent_ms if self._sent_ms is not None else self._started_ms
        return self.sender.last_input_ms() <= since + SOFTWARE_SLACK_MS

    def _check_before_input(self) -> tuple[int, int]:
        """Every check a click and a key share; returns where the cursor is."""
        if self.controls.check():  # waited out a pause: the screen may have changed since the decision
            raise InputDropped("an input decided before a pause: look again")
        cx, cy = self.sender.cursor_pos()
        if self._moved_by_software():
            if self._last_cursor is not None and (cx, cy) != self._last_cursor:
                self.log(f"the cursor moved to {cx},{cy} with no input since the bot's last: a program moved it")
        else:
            self._check_failsafe(cx, cy)
            self._check_owner(cx, cy)
        if self._last_cursor is not None and not self.window.is_foreground():
            # Mid-run the bot never takes focus back: something else is in front, maybe the owner (ADR 0005).
            raise OwnerActivity(
                f"the game is no longer in front ({self.window.foreground_owner()} is), "
                "so the bot paused instead of taking it back"
            )
        if not self.window.focus(settle_s=self.input_cfg.focus_settle_s):
            # a crashed game can't be focused either (soak 2026-11-18): that is for recovery (a restart), not a stop
            self.window.client_rect()
            raise StopRequested(
                f"the game window could not be brought to the front ({self.window.foreground_owner()} is)"
            )
        return cx, cy

    def click(self, screen_xy: tuple[int, int], label: str) -> None:
        self._check_before_input()
        x, y = screen_xy
        if not self.window.owns_point(x, y):
            raise StopRequested(f"the game is covered by another window at {x},{y}")
        if self.gate is not None and not self.gate():
            self.log(f"click {label} dropped: switched to dry run")
            return
        self.log(f"click {label} at {x},{y}")
        self.sender.click(x, y)
        self._sent_ms = self.sender.now_ms()
        self._last_cursor = (x, y)
        self.sleep(self.rng.uniform(self.input_cfg.min_delay_s, self.input_cfg.max_delay_s))

    def drag(self, start_xy: tuple[int, int], end_xy: tuple[int, int], label: str) -> None:
        self._check_before_input()
        for x, y in (start_xy, end_xy):
            if not self.window.owns_point(x, y):
                raise StopRequested(f"the game is covered by another window at {x},{y}")
        if self.gate is not None and not self.gate():
            self.log(f"drag {label} dropped: switched to dry run")
            return
        (x0, y0), (x1, y1) = start_xy, end_xy
        self.log(f"drag {label} from {x0},{y0} to {x1},{y1}")
        self.sender.drag(x0, y0, x1, y1)
        self._sent_ms = self.sender.now_ms()
        self._last_cursor = (x1, y1)
        self.sleep(self.rng.uniform(self.input_cfg.min_delay_s, self.input_cfg.max_delay_s))

    def press(self, key: str, label: str) -> None:
        vk = VK.get(key)
        if vk is None:
            raise ValueError(f"no such key {key!r}; the bot only presses {sorted(VK)}")
        cx, cy = self._check_before_input()
        if self.gate is not None and not self.gate():
            self.log(f"key {key} ({label}) dropped: switched to dry run")
            return
        self.log(f"key {key} ({label})")
        self.sender.key(vk)
        self._sent_ms = self.sender.now_ms()
        self._last_cursor = (cx, cy)  # unmoved: the owner reference for the next input
        self.sleep(self.rng.uniform(self.input_cfg.min_delay_s, self.input_cfg.max_delay_s))


class DryRunMouse:
    """Records what would be clicked; never sends input."""

    def __init__(self, log: Callable[[str], None] = lambda s: None) -> None:
        self.clicks: list[tuple[tuple[int, int], str]] = []
        self.drags: list[tuple[tuple[int, int], tuple[int, int], str]] = []
        self.presses: list[tuple[str, str]] = []
        self.log = log

    def click(self, screen_xy: tuple[int, int], label: str) -> None:
        self.clicks.append((screen_xy, label))
        self.log(f"dry click {label} at {screen_xy[0]},{screen_xy[1]}")

    def drag(self, start_xy: tuple[int, int], end_xy: tuple[int, int], label: str) -> None:
        self.drags.append((start_xy, end_xy, label))
        self.log(f"dry drag {label} from {start_xy[0]},{start_xy[1]} to {end_xy[0]},{end_xy[1]}")

    def press(self, key: str, label: str) -> None:
        self.presses.append((key, label))
        self.log(f"dry key {key} ({label})")
