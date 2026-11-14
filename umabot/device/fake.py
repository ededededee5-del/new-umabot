"""Scripted stand-ins for tests: a device that serves given frames and records inputs, and a game lifecycle."""

from __future__ import annotations

import itertools

import numpy as np

from umabot.core.geometry import NormPoint, Viewport
from umabot.device.port import Frame, GameUnavailable, Key


class FakeDevice:
    def __init__(self, frames: list[np.ndarray], viewport: Viewport) -> None:
        self.frames = list(frames)
        self.viewport = viewport
        self.clicks: list[tuple[NormPoint, str]] = []
        self.keys: list[tuple[str, str]] = []
        self.drags: list[tuple[NormPoint, NormPoint, str]] = []
        self.foreground = True
        self.last_click_t: float | None = None
        self._last_t = 0.0
        self._i = 0
        self._clock = itertools.count(1)

    def frame(self) -> Frame:
        if not self.frames:
            raise GameUnavailable("fake device has no frames")
        img = self.frames[min(self._i, len(self.frames) - 1)]
        self._i += 1
        self._last_t = float(next(self._clock))
        return Frame(image=img, t=self._last_t, viewport=self.viewport)

    def click(self, p: NormPoint, label: str) -> None:
        self.clicks.append((p, label))
        self.last_click_t = self._last_t + 0.5  # after the frame the caller saw, before the next one

    def drag(self, start: NormPoint, end: NormPoint, label: str) -> None:
        self.drags.append((start, end, label))
        self.last_click_t = self._last_t + 0.5

    def key(self, key: Key, label: str) -> None:
        self.keys.append((key, label))
        self.last_click_t = self._last_t + 0.5

    def is_foreground(self) -> bool:
        return self.foreground


class FakeLifecycle:
    """A game that closes when asked and comes back on launch (unless `launch_ok` is False)."""

    def __init__(self, running: bool = True, launch_ok: bool = True) -> None:
        self._running = running
        self.launch_ok = launch_ok
        self.launches = 0
        self.closes = 0

    def running(self) -> bool:
        return self._running

    def close(self) -> bool:
        self.closes += 1
        self._running = False
        return True

    def launch(self) -> None:
        self.launches += 1
        if self.launch_ok:
            self._running = True

    def wait_window(self, timeout_s: float) -> bool:
        return self._running
