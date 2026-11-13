"""The only way the bot acts on the game (ADR 0008).

- tap(): plain taps (advance dialogue, open a menu). Refused when a carat icon is on screen.
- confirm(): any click that could commit something (Use, Confirm, OK, Buy, Train, Race). Refused when a carat icon
  or the word "carat" is on screen.
Both look at a frame captured at least `settle_s` after the bot's previous click, so a dialog that the previous click
opened is seen before the next click. No such frame within `max_wait_s` means no click.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from umabot.core.geometry import NormPoint
from umabot.device.port import Device, Frame, GameUnavailable
from umabot.navigation.carat_guard import CaratBlocked, TextReader, carat_dialog, carat_visible
from umabot.perception.match.templates import TemplateLibrary


class Actor:
    def __init__(
        self,
        device: Device,
        lib: TemplateLibrary,
        ocr: TextReader,
        log: Callable[[str], None] = print,
        settle_s: float = 0.3,
        max_wait_s: float = 3.0,
    ) -> None:
        self.device = device
        self.lib = lib
        self.ocr = ocr
        self.log = log
        self.settle_s = settle_s
        self.max_wait_s = max_wait_s

    def _fresh_frame(self) -> Frame:
        deadline = time.monotonic() + self.max_wait_s
        while True:
            f = self.device.frame()
            last = self.device.last_click_t
            if last is None or f.t >= last + self.settle_s:
                return f
            if time.monotonic() >= deadline:
                raise GameUnavailable("no frame newer than the last click; not clicking blind")
            time.sleep(0.03)

    def _refuse(self, label: str) -> CaratBlocked:
        self.log(f"carat guard: refused '{label}' on a screen with carats; stopping")
        return CaratBlocked(f"carat cost on screen while trying to {label}")

    def tap(self, p: NormPoint, label: str) -> None:
        if carat_visible(self._fresh_frame(), self.lib):
            raise self._refuse(label)
        self.device.click(p, label)

    def confirm(self, p: NormPoint, label: str) -> None:
        if carat_dialog(self._fresh_frame(), self.lib, self.ocr):
            raise self._refuse(label)
        self.device.click(p, label)
