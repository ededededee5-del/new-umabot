"""OCR on reference-frame crops (RapidOCR, ONNX Runtime, models bundled with the package).

Two modes:
- single line (default): recognition only, ~40 ms per crop. Use for numbers and labels in known boxes.
- multiline: text detection + recognition, seconds per crop. Use for panels with several lines.

Numbers are checked against a range; anything unreadable or out of range is None, never a guess.
"""
from __future__ import annotations

import logging
import re

import cv2
import numpy as np

Box = tuple[int, int, int, int]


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
    return img[y:y + h, x:x + w]


class Ocr:
    def __init__(self) -> None:
        self._engine = None

    def _eng(self):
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
            big = cv2.resize(crop, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
            gray = cv2.cvtColor(big, cv2.COLOR_BGR2GRAY) if big.ndim == 3 else big
            result = self._eng()(cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR), use_det=False, use_cls=False)
        txts = getattr(result, "txts", None) or ()
        return " ".join(t.strip() for t in txts if t and t.strip())

    def read_int(self, img: np.ndarray, box: Box | None, lo: int, hi: int) -> int | None:
        return digits_in_range(self.read_text(img, box), lo, hi)
