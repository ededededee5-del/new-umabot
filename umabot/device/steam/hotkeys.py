"""Pause/stop hotkeys, polled so they work while the game has focus. Ported from the first build."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

from umabot.device.port import StopRequested

_VK = {f"F{i}": 0x6F + i for i in range(1, 13)}  # F1 = 0x70


def win32_key_down(key: str) -> bool:
    import win32api

    return bool(win32api.GetAsyncKeyState(_VK[key]) & 0x8000)


class Controls:
    def __init__(
        self,
        pause_key: str = "F8",
        stop_key: str = "F9",
        key_state: Callable[[str], bool] = win32_key_down,
        sleep: Callable[[float], None] = time.sleep,
        log: Callable[[str], None] = print,
    ) -> None:
        self.pause_key = pause_key
        self.stop_key = stop_key
        self.key_state = key_state
        self.sleep = sleep
        self.log = log
        self.paused = False
        self.stopped = False
        self._pause_was_down = False
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._listening = False

    def start_listener(self, interval: float = 0.02) -> None:
        """Poll the keys in the background so a quick tap is never missed."""
        self._listening = True

        def loop() -> None:
            while self._listening:
                self.poll()
                time.sleep(interval)

        self._thread = threading.Thread(target=loop, name="umabot-hotkeys", daemon=True)
        self._thread.start()

    def stop_listener(self) -> None:
        self._listening = False
        if self._thread is not None:
            self._thread.join(timeout=1.0)

    def poll(self) -> None:
        with self._lock:
            down = self.key_state(self.pause_key)
            if down and not self._pause_was_down:
                self.paused = not self.paused
                self.log(f"paused (press {self.pause_key} to resume)" if self.paused else "resumed")
            self._pause_was_down = down
            if self.key_state(self.stop_key):
                self.stopped = True

    def check(self) -> bool:
        """Raise StopRequested if stopped; block while paused. True when it had to wait for a resume: an input decided
        before the pause must then be dropped, not sent on whatever screen is up now (overnight review 2026-11-26)."""
        self.poll()
        waited = False
        while self.paused and not self.stopped:
            waited = True
            self.sleep(0.1)
            self.poll()
        if self.stopped:
            raise StopRequested("stop key")
        return waited
