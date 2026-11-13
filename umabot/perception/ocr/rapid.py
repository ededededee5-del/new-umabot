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
from umabot.perception.readers.base import Read, Unsure

Box = tuple[int, int, int, int]

# Single-line crops are upscaled by this factor before recognition (small UI digits read better).
SINGLE_LINE_UPSCALE = 2


def digits_in_range(text: str, lo: int, hi: int) -> int | None:
    digits = re.sub(r"[^0-9]", "", text or "")
    if not digits:
        return None
    value = int(digits)
    return value if lo <= value <= hi else None


_NUMBER = re.compile(r"^[+/]?\s*(\d{1,3}(?:,\d{3})+|\d+)\s*%?$")
# A recognition below this score (0..1, RapidOCR's own) is not trusted for a number.
MIN_NUMBER_SCORE = 0.9


def parse_number(text: str, lo: int, hi: int) -> int | None:
    """Strict: only digits with an optional leading + or /, thousands commas and a trailing %. Letters = misread."""
    m = _NUMBER.match((text or "").strip())
    if not m:
        return None
    value = int(m.group(1).replace(",", ""))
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

    def read_scored(self, img: np.ndarray, box: Box | None) -> tuple[str, float]:
        """Single-line recognition: the text and RapidOCR's score (0 when nothing was read)."""
        crop = _crop(img, box)
        if crop.size == 0:
            return "", 0.0
        k = SINGLE_LINE_UPSCALE
        big = cv2.resize(crop, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
        gray = cv2.cvtColor(big, cv2.COLOR_BGR2GRAY) if big.ndim == 3 else big
        result = self._eng()(cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR), use_det=False, use_cls=False)
        txts = getattr(result, "txts", None) or ()
        scores = getattr(result, "scores", None) or ()
        text = " ".join(t.strip() for t in txts if t and t.strip())
        return text, float(min(scores)) if scores and text else 0.0

    def read_number(
        self, img: np.ndarray, box: Box, lo: int, hi: int, field: str, min_score: float = MIN_NUMBER_SCORE
    ) -> Read[int]:
        """A number in a known box, or Unsure(field). Never a guess."""
        text, score = self.read_scored(img, box)
        if score < min_score:
            raise Unsure(field, f"read {text!r} with score {score:.2f}")
        value = parse_number(text, lo, hi)
        if value is None:
            raise Unsure(field, f"{text!r} is not a number in {lo}..{hi}")
        return Read(value, score)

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
