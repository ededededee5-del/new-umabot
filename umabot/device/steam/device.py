"""The Steam implementation of the Device port (ADR 0001)."""

from __future__ import annotations

import random
import time
from typing import Protocol

from umabot.core.config import InputConfig
from umabot.core.geometry import REF_W, NormPoint, Rect, Viewport
from umabot.device.port import Frame, Key


class DeviceWindow(Protocol):
    def client_rect(self) -> Rect: ...
    def is_foreground(self) -> bool: ...


class FrameCapturer(Protocol):
    viewport: Viewport | None

    def frame(self) -> Frame: ...


class ScreenMouse(Protocol):
    def click(self, screen_xy: tuple[int, int], label: str) -> None: ...
    def drag(self, start_xy: tuple[int, int], end_xy: tuple[int, int], label: str) -> None: ...
    def press(self, key: str, label: str) -> None: ...


class SteamDevice:
    def __init__(
        self,
        window: DeviceWindow,
        capturer: FrameCapturer,
        mouse: ScreenMouse,
        input_cfg: InputConfig,
        rng: random.Random | None = None,
        ref_width: int = REF_W,
    ) -> None:
        self.window = window
        self.capturer = capturer
        self.mouse = mouse
        self.input_cfg = input_cfg
        self.rng = rng or random.Random()
        self.ref_width = ref_width
        self.last_click_t: float | None = None

    def frame(self) -> Frame:
        return self.capturer.frame()

    def _current_viewport(self) -> Viewport:
        client = self.window.client_rect()
        vp = self.capturer.viewport
        if vp is None or vp.client != client:
            vp = self.capturer.frame().viewport  # the window changed: recalibrate before clicking
        return vp

    def click(self, p: NormPoint, label: str) -> None:
        vp = self._current_viewport()
        x, y = vp.to_screen(p)
        j = round(self.input_cfg.jitter_px * vp.game.width / self.ref_width)  # reference px -> screen px
        if j:
            x += self.rng.randint(-j, j)
            y += self.rng.randint(-j, j)
        g, c = vp.game, vp.client
        x = min(max(x, c.left + g.left), c.left + g.left + g.width - 1)
        y = min(max(y, c.top + g.top), c.top + g.top + g.height - 1)
        self.mouse.click((x, y), label)
        self.last_click_t = time.monotonic()

    def drag(self, start: NormPoint, end: NormPoint, label: str) -> None:
        """No jitter: both ends are where the graph put them, inside the list."""
        vp = self._current_viewport()
        g, c = vp.game, vp.client

        def inside(p: NormPoint) -> tuple[int, int]:
            x, y = vp.to_screen(p)
            x = min(max(x, c.left + g.left), c.left + g.left + g.width - 1)
            return x, min(max(y, c.top + g.top), c.top + g.top + g.height - 1)

        self.mouse.drag(inside(start), inside(end), label)
        self.last_click_t = time.monotonic()

    def key(self, key: Key, label: str) -> None:
        self.mouse.press(key, label)
        self.last_click_t = time.monotonic()  # a key is an input too: the next action waits for a newer frame

    def is_foreground(self) -> bool:
        return self.window.is_foreground()
