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


def carat_visible(frame: Frame, lib: TemplateLibrary) -> bool:
    return lib.find(frame.image, "carat_icon") is not None


def carat_dialog(frame: Frame, lib: TemplateLibrary, ocr: TextReader) -> bool:
    if carat_visible(frame, lib):
        return True
    text = ocr.read_text(frame.image, GAME_VIEW, multiline=True)
    return bool(_CARAT_WORD.search(text or ""))
