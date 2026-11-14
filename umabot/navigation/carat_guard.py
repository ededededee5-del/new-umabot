"""Never spend carats (ADR 0002). Ported from the first build (umabot/safety/carat_guard.py).

`carat_visible` is the fast check (template only) used before every tap; `carat_dialog` adds an OCR search for the
word "carat" and is used before every confirm. False positives are preferred: a wrongly refused click only pauses
the bot.
"""

from __future__ import annotations

import re
from typing import Protocol

import numpy as np

from umabot.device.port import Frame, StopRequested
from umabot.perception.match.templates import TemplateLibrary

GAME_VIEW = (150, 0, 810, 1080)  # reference pixels: the portrait game area, where dialogs appear
_CARAT_WORD = re.compile(r"carat", re.IGNORECASE)  # no word boundaries: OCR often drops spaces


class TextReader(Protocol):
    def read_text(
        self, img: np.ndarray, box: tuple[int, int, int, int] | None = None, multiline: bool = False
    ) -> str: ...


class CaratBlocked(StopRequested):
    """A click was asked for while the screen shows a carat cost."""


Box = tuple[int, int, int, int]  # reference pixels x, y, w, h


def carat_visible(frame: Frame, lib: TemplateLibrary, allowed: Box | None = None) -> bool:
    """A carat icon anywhere in the game view. `allowed` is the one area where an icon is shown as a reward, not a
    cost (the TROPHY WON! popup's reward row): an icon wholly inside it doesn't count, one anywhere else (or reaching
    out of it) does. Only `Actor.tap` passes it, for a reward popup the registry named (navigation/dialogs.py)."""
    return lib.find(frame.image, "carat_icon", exclude=allowed) is not None


def inside(x: float, y: float, box: Box) -> bool:
    bx, by, bw, bh = box
    return bx <= x < bx + bw and by <= y < by + bh


def carat_dialog(frame: Frame, lib: TemplateLibrary, ocr: TextReader) -> bool:
    if carat_visible(frame, lib):
        return True
    text = ocr.read_text(frame.image, GAME_VIEW, multiline=True)
    return bool(_CARAT_WORD.search(text or ""))
