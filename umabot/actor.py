"""The only way the bot acts on the game.

- tap(): plain taps (advance dialogue, open a menu). No spending is possible from these.
- confirm(): any click that could commit something (Use, Confirm, OK, Yes, Buy, Train, Race).
  It always runs the carat guard first; a carat dialog stops the bot (CaratBlocked) without clicking.
"""
from __future__ import annotations

import numpy as np

from umabot.platform.input import StopRequested
from umabot.safety.carat_guard import is_carat_dialog


class CaratBlocked(StopRequested):
    """A confirm click was asked for on a screen that would spend carats."""


class Actor:
    def __init__(self, mouse, lib, ocr, log=print):
        self.mouse = mouse
        self.lib = lib
        self.ocr = ocr
        self.log = log

    def tap(self, ref_pt: tuple[int, int], label: str) -> None:
        self.mouse.click(ref_pt, label)

    def confirm(self, frame: np.ndarray, ref_pt: tuple[int, int], label: str) -> None:
        if is_carat_dialog(frame, self.lib, self.ocr):
            self.log(f"carat guard: refused '{label}' on a carat dialog; stopping")
            raise CaratBlocked(f"carat dialog while trying to {label}")
        self.mouse.click(ref_pt, label)
