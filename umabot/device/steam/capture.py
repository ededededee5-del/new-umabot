"""Capture the game window (ADR 0005): Windows Graphics Capture first, PrintWindow as the fallback.

A frame is only handed out when it is fresh (younger than `capture.stale_after_ms`), non-blank and the size of the
current client area. Otherwise the fallback is tried, and if that fails too the game is unavailable: an old frame is
never passed off as new.
"""

from __future__ import annotations

import ctypes
import threading
import time
from collections.abc import Callable
from typing import Any, Protocol

import numpy as np

from umabot.core.config import CaptureConfig
from umabot.core.geometry import Rect, Viewport
from umabot.device.calibrate import detect_viewport
from umabot.device.port import Frame, GameHung, GameUnavailable

_PW_CLIENTONLY_RENDERFULLCONTENT = 0x1 | 0x2


class FrameSource(Protocol):
    def grab(self) -> tuple[np.ndarray, float]:
        """The newest BGR image of the client area and the monotonic time it was captured."""
        ...


class CaptureWindow(Protocol):
    def is_minimised(self) -> bool: ...
    def is_hung(self) -> bool: ...
    def client_rect(self) -> Rect: ...


def crop_client(img: np.ndarray, offset: tuple[int, int], width: int, height: int) -> np.ndarray:
    x, y = offset
    return img[y : y + height, x : x + width]


class WgcSource:
    """Windows Graphics Capture of the game window on its own thread; keeps only the newest frame."""

    def __init__(self, window: Any, clock: Callable[[], float] = time.monotonic) -> None:
        from windows_capture import WindowsCapture

        self.window = window
        self.clock = clock
        self._lock = threading.Lock()
        self._latest: tuple[np.ndarray, float] | None = None
        self._error: str | None = None
        cap = WindowsCapture(cursor_capture=False, draw_border=False, window_hwnd=window.hwnd)

        @cap.event  # type: ignore[untyped-decorator]
        def on_frame_arrived(frame: Any, control: Any) -> None:
            buf = np.asarray(frame.frame_buffer)
            with self._lock:
                self._latest = (buf, self.clock())

        @cap.event  # type: ignore[untyped-decorator]
        def on_closed() -> None:
            self._error = "capture closed"

        self._control = cap.start_free_threaded()

    def grab(self) -> tuple[np.ndarray, float]:
        with self._lock:
            latest = self._latest
        if latest is None:
            raise RuntimeError(self._error or "no frame yet")
        buf, t = latest
        r = self.window.client_rect()
        img = crop_client(buf, self.window.client_offset_in_frame(), r.width, r.height)
        return np.ascontiguousarray(img[:, :, :3]), t

    def close(self) -> None:
        self._control.stop()


class PrintWindowSource:
    """PrintWindow(PW_RENDERFULLCONTENT): slower, but works when the game is covered or minimised.
    Ported from the first build (umabot/platform/capture.py)."""

    def __init__(self, window: Any, clock: Callable[[], float] = time.monotonic) -> None:
        self.window = window
        self.clock = clock

    def grab(self) -> tuple[np.ndarray, float]:
        import win32gui
        import win32ui

        hwnd = self.window.hwnd
        w, h = self.window.api.client_size(hwnd)
        hdc = win32gui.GetDC(hwnd)
        mfc = win32ui.CreateDCFromHandle(hdc)
        sdc = mfc.CreateCompatibleDC()
        bmp = win32ui.CreateBitmap()
        try:
            bmp.CreateCompatibleBitmap(mfc, w, h)
            sdc.SelectObject(bmp)
            ctypes.windll.user32.PrintWindow(hwnd, sdc.GetSafeHdc(), _PW_CLIENTONLY_RENDERFULLCONTENT)
            arr = np.frombuffer(bmp.GetBitmapBits(True), np.uint8).reshape(h, w, 4)
            return np.ascontiguousarray(arr[:, :, :3]), self.clock()
        finally:
            win32gui.DeleteObject(bmp.GetHandle())
            sdc.DeleteDC()
            mfc.DeleteDC()
            win32gui.ReleaseDC(hwnd, hdc)


class Capturer:
    def __init__(
        self,
        window: CaptureWindow,
        primary: FrameSource,
        fallback: FrameSource,
        cfg: CaptureConfig,
        clock: Callable[[], float] = time.monotonic,
        log: Callable[[str], None] = print,
    ) -> None:
        self.window = window
        self.primary = primary
        self.fallback = fallback
        self.cfg = cfg
        self.clock = clock
        self.log = log
        self.viewport: Viewport | None = None  # where the last frame sat on screen

    def _usable(self, src: FrameSource, client: Rect, name: str) -> tuple[np.ndarray, float] | None:
        try:
            img, t = src.grab()
        except Exception as e:
            self.log(f"capture {name}: {e}")
            return None
        if img.shape[:2] != (client.height, client.width):
            return None
        if (self.clock() - t) * 1000 > self.cfg.stale_after_ms or img.size == 0 or int(img.max()) == 0:
            return None
        return img, t

    def frame(self) -> Frame:
        if self.window.is_minimised():
            raise GameUnavailable("game window is minimised")
        client = self.window.client_rect()
        got = self._usable(self.primary, client, "primary")
        if got is None and self.window.is_hung():
            # PrintWindow sends the window a paint message: a hung game never answers and the bot blocked for minutes
            # (live 2026-11-17 18:53). Unavailable instead, so recovery restarts the game.
            raise GameHung("the game is not responding (Windows: hung window); no PrintWindow fallback")
        if got is None:
            self.log("capture fallback: the primary frame was stale, blank or the wrong size")
            got = self._usable(self.fallback, client, "fallback")
        if got is None:
            raise GameUnavailable("no fresh frame from either capture method")
        img, t = got
        if self.viewport is None or self.viewport.client != client:
            self.viewport = detect_viewport(img, client)
        g = self.viewport.game
        return Frame(image=img[g.top : g.top + g.height, g.left : g.left + g.width], t=t, viewport=self.viewport)
