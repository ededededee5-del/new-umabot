"""The only way the bot acts on the game (ADR 0008).

- tap(): plain taps (advance dialogue, open a menu). Refused when a carat icon is on screen.
- confirm(): any click that could commit something (Use, Confirm, OK, Buy, Train, Race). Refused when a carat icon
  or the word "carat" is on screen.
Both look at a fresh frame taken right before the click, so a dialog that opened since the caller's last look is seen.
"""

from __future__ import annotations

from collections.abc import Callable

from umabot.core.geometry import NormPoint
from umabot.device.port import Device
from umabot.navigation.carat_guard import CaratBlocked, TextReader, carat_dialog, carat_visible
from umabot.perception.match.templates import TemplateLibrary


class Actor:
    def __init__(
        self, device: Device, lib: TemplateLibrary, ocr: TextReader, log: Callable[[str], None] = print
    ) -> None:
        self.device = device
        self.lib = lib
        self.ocr = ocr
        self.log = log

    def _refuse(self, label: str) -> CaratBlocked:
        self.log(f"carat guard: refused '{label}' on a screen with carats; stopping")
        return CaratBlocked(f"carat cost on screen while trying to {label}")

    def tap(self, p: NormPoint, label: str) -> None:
        if carat_visible(self.device.frame(), self.lib):
            raise self._refuse(label)
        self.device.click(p, label)

    def confirm(self, p: NormPoint, label: str) -> None:
        if carat_dialog(self.device.frame(), self.lib, self.ocr):
            raise self._refuse(label)
        self.device.click(p, label)
