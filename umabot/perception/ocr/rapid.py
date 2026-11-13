"""OCR on reference-frame crops (RapidOCR: PaddleOCR models on ONNX Runtime, ADR 0007).
Ported from the first build (umabot/vision/ocr.py).

- single line (default): recognition only, ~40 ms per crop. For numbers and labels in known boxes.
- multiline: text detection + recognition, seconds per crop. For panels with several lines.

Numbers are checked against a range; anything unreadable or out of range is None, never a guess.
"""

from __future__ import annotations

import logging
import re
from typing import Any

import cv2
import numpy as np

from umabot.perception.match.templates import to_reference

Box = tuple[int, int, int, int]

# Single-line crops are upscaled by this factor before recognition (small UI digits read better).
SINGLE_LINE_UPSCALE = 2


def digits_in_range(text: str, lo: int, hi: int) -> int | None:
    digits = re.sub(r"[^0-9]", "", text or "")
    if not digits:
        return None
    value = int(digits)
    return value if lo <= value <= hi else None


def _crop(img: np.ndarray, box: Box | None) -> np.ndarray:
    if box is None:
        return img
    x, y, w, h = box
    return to_reference(img)[y : y + h, x : x + w]


class Ocr:
    def __init__(self) -> None:
        self._engine: Any = None

    def _eng(self) -> Any:
        if self._engine is None:
            from rapidocr import RapidOCR

            logging.getLogger("RapidOCR").setLevel(logging.WARNING)
            self._engine = RapidOCR()
        return self._engine

    def read_text(self, img: np.ndarray, box: Box | None = None, multiline: bool = False) -> str:
        crop = _crop(img, box)
        if crop.size == 0:
            return ""
        if multiline:
            # Flags must be explicit: RapidOCR keeps use_det/use_cls from the previous call.
            result = self._eng()(crop, use_det=True, use_cls=True, use_rec=True)
        else:
            k = SINGLE_LINE_UPSCALE
            big = cv2.resize(crop, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
            gray = cv2.cvtColor(big, cv2.COLOR_BGR2GRAY) if big.ndim == 3 else big
            result = self._eng()(cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR), use_det=False, use_cls=False)
        txts = getattr(result, "txts", None) or ()
        return " ".join(t.strip() for t in txts if t and t.strip())

    def read_int(self, img: np.ndarray, box: Box | None, lo: int, hi: int) -> int | None:
        return digits_in_range(self.read_text(img, box), lo, hi)
