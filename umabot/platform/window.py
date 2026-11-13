"""Find and focus the Umamusume game window (Steam client)."""
from __future__ import annotations

import ctypes
import os
import time

from umabot.platform.geometry import Rect

SW_MINIMIZE = 6
SW_RESTORE = 9


def _set_dpi_awareness() -> None:
    """Use physical pixels so client rects match screen pixels under Windows scaling."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # per-monitor DPI aware
    except Exception:  # noqa: BLE001 - already set, or not Windows 8.1+
        pass


_set_dpi_awareness()


class Win32Api:
    """Thin wrapper over the Win32 calls GameWindow needs (swapped for a fake in tests)."""

    def enum_windows(self) -> list[int]:
        import win32gui

        out: list[int] = []
        win32gui.EnumWindows(lambda h, acc: acc.append(h), out)
        return out

    def window_text(self, hwnd: int) -> str:
        import win32gui

        return win32gui.GetWindowText(hwnd)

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

    def root_window_at(self, x: int, y: int) -> int:
        import win32gui

        hwnd = win32gui.WindowFromPoint((x, y))
        return ctypes.windll.user32.GetAncestor(hwnd, 2) if hwnd else 0  # GA_ROOT

    def is_visible(self, hwnd: int) -> bool:
        import win32gui

        return bool(win32gui.IsWindowVisible(hwnd))

    def client_size(self, hwnd: int) -> tuple[int, int]:
        import win32gui

        _, _, w, h = win32gui.GetClientRect(hwnd)
        return w, h

    def client_origin(self, hwnd: int) -> tuple[int, int]:
        import win32gui

        return win32gui.ClientToScreen(hwnd, (0, 0))

    def is_iconic(self, hwnd: int) -> bool:
        import win32gui

        return bool(win32gui.IsIconic(hwnd))

    def show_window(self, hwnd: int, cmd: int) -> None:
        import win32gui

        win32gui.ShowWindow(hwnd, cmd)

    def set_foreground(self, hwnd: int) -> None:
        import win32gui

        try:
            win32gui.SetForegroundWindow(hwnd)
        except Exception:  # noqa: BLE001 - Windows refuses focus changes from background processes
            pass

    def get_foreground(self) -> int:
        import win32gui

        return win32gui.GetForegroundWindow()


class GameWindow:
    def __init__(self, hwnd: int, api: Win32Api):
        self.hwnd = hwnd
        self.api = api

    @classmethod
    def find(
        cls,
        title: str = "Umamusume",
        exe: str = "UmamusumePrettyDerby.exe",
        api: Win32Api | None = None,
    ) -> GameWindow | None:
        api = api or Win32Api()
        for hwnd in api.enum_windows():
            if not api.is_visible(hwnd) or api.window_text(hwnd) != title:
                continue
            if api.process_exe(hwnd).lower() == exe.lower():
                return cls(hwnd, api)
        return None

    def client_rect(self) -> Rect:
        w, h = self.api.client_size(self.hwnd)
        x, y = self.api.client_origin(self.hwnd)
        return Rect(x, y, w, h)

    def is_minimised(self) -> bool:
        return self.api.is_iconic(self.hwnd)

    def is_foreground(self) -> bool:
        return self.api.get_foreground() == self.hwnd

    def owns_point(self, x: int, y: int) -> bool:
        """True if the topmost window at screen point (x, y) is the game."""
        return self.api.root_window_at(x, y) == self.hwnd

    def focus(self, settle_s: float = 0.0) -> bool:
        """Bring the game to the front. Falls back to minimise+restore once
        (Adapted idea from Magody/Umaplay core/controllers/steam.py and
        AkiraVD/uma-autoplay utils/window.py)."""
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
