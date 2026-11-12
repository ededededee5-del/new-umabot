"""Never spend carats.

Before any confirm-type click, the runner asks guard_click(). If the screen shows a carat
dialog, the answer is always "cancel", whatever the brain wanted.
"""
from __future__ import annotations

import re

import numpy as np

from umabot.vision.templates import TemplateLibrary

GAME_VIEW = (150, 0, 810, 1080)  # the portrait game area, where dialogs appear
_CARAT_WORD = re.compile(r"carat", re.IGNORECASE)  # no word boundaries: OCR often drops spaces


def is_carat_dialog(frame: np.ndarray, lib: TemplateLibrary, ocr) -> bool:
    if lib.find(frame, "carat_icon") is not None:
        return True
    text = ocr.read_text(frame, GAME_VIEW, multiline=True)
    return bool(_CARAT_WORD.search(text or ""))


def guard_click(frame: np.ndarray, wanted_label: str, lib: TemplateLibrary, ocr) -> str:
    return "cancel" if is_carat_dialog(frame, lib, ocr) else wanted_label
