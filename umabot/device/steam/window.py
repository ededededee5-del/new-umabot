"""Find and focus the Umamusume game window. Ported from the first build (umabot/platform/window.py)."""

from __future__ import annotations

import contextlib
import ctypes
import os
import time
from ctypes import wintypes
from typing import Protocol

from umabot.core.config import GameConfig
from umabot.core.geometry import Rect
from umabot.device.port import GameUnavailable

SW_MINIMIZE = 6
SW_RESTORE = 9
_DWMWA_EXTENDED_FRAME_BOUNDS = 9


def _set_dpi_awareness() -> None:
    """Use physical pixels so client rects match screen pixels under Windows scaling."""
    with contextlib.suppress(Exception):  # already set, or not Windows 8.1+
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # per-monitor DPI aware


_set_dpi_awareness()


class Win32(Protocol):
    def enum_windows(self) -> list[int]: ...
    def window_text(self, hwnd: int) -> str: ...
    def process_exe(self, hwnd: int) -> str: ...
    def is_visible(self, hwnd: int) -> bool: ...
    def client_size(self, hwnd: int) -> tuple[int, int]: ...
    def client_origin(self, hwnd: int) -> tuple[int, int]: ...
    def frame_bounds(self, hwnd: int) -> tuple[int, int, int, int]: ...
    def root_window_at(self, x: int, y: int) -> int: ...
    def is_iconic(self, hwnd: int) -> bool: ...
    def is_hung(self, hwnd: int) -> bool: ...
    def show_window(self, hwnd: int, cmd: int) -> None: ...
    def set_foreground(self, hwnd: int) -> None: ...
    def get_foreground(self) -> int: ...
    def post_close(self, hwnd: int) -> None: ...
    def pid(self, hwnd: int) -> int: ...


class Win32Api:
    """The real Win32 calls (a fake replaces this in tests)."""

    def enum_windows(self) -> list[int]:
        import win32gui

        out: list[int] = []
        win32gui.EnumWindows(lambda h, acc: acc.append(h), out)
        return out

    def window_text(self, hwnd: int) -> str:
        import win32gui

        return str(win32gui.GetWindowText(hwnd))

    def process_exe(self, hwnd: int) -> str:
        """Exe name via QueryFullProcessImageNameW with limited-query rights only.
        (GetModuleFileNameEx reads the target's memory; we never do that to the game.)"""
        import win32process

        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return ""
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = ctypes.c_ulong(len(buf))
            if not k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                return ""
            return os.path.basename(buf.value)
        finally:
            k32.CloseHandle(h)

    def is_visible(self, hwnd: int) -> bool:
        import win32gui

        return bool(win32gui.IsWindowVisible(hwnd))

    def client_size(self, hwnd: int) -> tuple[int, int]:
        import win32gui

        _, _, w, h = win32gui.GetClientRect(hwnd)
        return int(w), int(h)

    def client_origin(self, hwnd: int) -> tuple[int, int]:
        import win32gui

        x, y = win32gui.ClientToScreen(hwnd, (0, 0))
        return int(x), int(y)

    def frame_bounds(self, hwnd: int) -> tuple[int, int, int, int]:
        """The visible window bounds (what Windows Graphics Capture records), as left, top, right, bottom."""
        r = wintypes.RECT()
        ctypes.windll.dwmapi.DwmGetWindowAttribute(
            wintypes.HWND(hwnd), _DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(r), ctypes.sizeof(r)
        )
        return r.left, r.top, r.right, r.bottom

    def root_window_at(self, x: int, y: int) -> int:
        import win32gui

        hwnd = win32gui.WindowFromPoint((x, y))
        return int(ctypes.windll.user32.GetAncestor(hwnd, 2)) if hwnd else 0  # GA_ROOT

    def is_iconic(self, hwnd: int) -> bool:
        import win32gui

        return bool(win32gui.IsIconic(hwnd))

    def is_hung(self, hwnd: int) -> bool:
        """Windows' own "(Not Responding)" test: no message handled for about 5 s (IsHungAppWindow). It never sends
        the window anything, so it can't block on a hung game."""
        return bool(ctypes.windll.user32.IsHungAppWindow(hwnd))

    def show_window(self, hwnd: int, cmd: int) -> None:
        import win32gui

        win32gui.ShowWindow(hwnd, cmd)

    def set_foreground(self, hwnd: int) -> None:
        import win32gui

        with contextlib.suppress(Exception):  # Windows refuses focus changes from background processes
            win32gui.SetForegroundWindow(hwnd)

    def get_foreground(self) -> int:
        import win32gui

        return int(win32gui.GetForegroundWindow())

    def post_close(self, hwnd: int) -> None:
        """Ask the window to close (what its X button does); the game may ignore it when hung."""
        import win32con
        import win32gui

        win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)

    def pid(self, hwnd: int) -> int:
        import win32process

        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        return int(pid)


class GameWindow:
    def __init__(self, hwnd: int, api: Win32) -> None:
        self.hwnd = hwnd
        self.api = api

    @classmethod
    def find(cls, cfg: GameConfig, api: Win32 | None = None) -> GameWindow | None:
        api = api or Win32Api()
        for hwnd in api.enum_windows():
            if not api.is_visible(hwnd) or api.window_text(hwnd).casefold() != cfg.window_title.casefold():
                continue
            if api.process_exe(hwnd).lower() == cfg.exe_name.lower():
                return cls(hwnd, api)
        return None

    def client_rect(self) -> Rect:
        try:
            w, h = self.api.client_size(self.hwnd)
            x, y = self.api.client_origin(self.hwnd)
        except Exception as e:  # pywintypes.error on a closed window
            raise GameUnavailable(f"the game window is gone ({e})") from e
        return Rect(left=x, top=y, width=max(w, 1), height=max(h, 1))

    def client_offset_in_frame(self) -> tuple[int, int]:
        """Where the client area starts inside a whole-window capture."""
        try:
            left, top, _, _ = self.api.frame_bounds(self.hwnd)
            x, y = self.api.client_origin(self.hwnd)
        except Exception as e:
            raise GameUnavailable(f"the game window is gone ({e})") from e
        return x - left, y - top

    def is_minimised(self) -> bool:
        return self.api.is_iconic(self.hwnd)

    def is_hung(self) -> bool:
        return self.api.is_hung(self.hwnd)

    def is_foreground(self) -> bool:
        return self.api.get_foreground() == self.hwnd

    def foreground_owner(self) -> str:
        """The window in front, as "'title' (exe)", for logs when the game lost the foreground."""
        hwnd = self.api.get_foreground()
        if not hwnd:
            return "no window"
        try:
            return f"{self.api.window_text(hwnd)!r} ({self.api.process_exe(hwnd)})"
        except Exception:  # gone already, or a process we may not query (elevated)
            return f"window {hwnd} (unreadable)"

    def owns_point(self, x: int, y: int) -> bool:
        """True if the topmost window at screen point (x, y) is the game."""
        return self.api.root_window_at(x, y) == self.hwnd

    def focus(self, settle_s: float = 0.0) -> bool:
        """Bring the game to the front; falls back to minimise + restore once
        (idea from Magody/Umaplay core/controllers/steam.py and AkiraVD/uma-autoplay utils/window.py)."""
        if self.is_minimised():
            self.api.show_window(self.hwnd, SW_RESTORE)
        if self.is_foreground():
            return True
        self.api.set_foreground(self.hwnd)
        if settle_s:
            time.sleep(settle_s)
        if self.is_foreground():
            return True
        self.api.show_window(self.hwnd, SW_MINIMIZE)
        self.api.show_window(self.hwnd, SW_RESTORE)
        self.api.set_foreground(self.hwnd)
        if settle_s:
            time.sleep(settle_s)
        return self.is_foreground()
