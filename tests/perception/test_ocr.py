# Ported from the first build (tests/vision/test_ocr.py).
from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.perception.ocr.rapid import Ocr, digits_in_range

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "screens"
CAREER = FIX / "career_turn" / "20261112-163350-423.png"
CHOICE_PANEL = FIX / "event_choice" / "20261112-163305-696.png"


@pytest.mark.parametrize(
    "text,lo,hi,expected",
    [
        ("233", 0, 2000, 233),
        ("/1624", 0, 2000, 1624),
        ("1,485", 0, 9999, 1485),
        ("9999", 0, 2000, None),
        ("", 0, 2000, None),
        ("abc", 0, 2000, None),
        ("12a3", 0, 2000, 123),
    ],
)
def test_digits_in_range(text: str, lo: int, hi: int, expected: int | None) -> None:
    assert digits_in_range(text, lo, hi) == expected


@pytest.fixture(scope="module")
def ocr() -> Ocr:
    return Ocr()


@pytest.mark.slow
def test_read_int_rendered_digits(ocr: Ocr) -> None:
    img = np.full((60, 200, 3), 255, np.uint8)
    cv2.putText(img, "233", (20, 45), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (0, 0, 0), 3)
    assert ocr.read_int(img, None, 0, 2000) == 233


@pytest.mark.slow
def test_read_int_blank_is_none(ocr: Ocr) -> None:
    assert ocr.read_int(np.full((60, 200, 3), 255, np.uint8), None, 0, 2000) is None


@pytest.mark.slow
def test_reads_speed_and_skill_points_from_career_screen(ocr: Ocr) -> None:
    frame = cv2.imread(str(CAREER))
    assert ocr.read_int(frame, (310, 722, 52, 36), 0, 2000) == 233
    assert ocr.read_int(frame, (762, 724, 66, 36), 0, 9999) == 191


@pytest.mark.slow
def test_multiline_after_single_line_still_detects() -> None:
    o = Ocr()  # fresh engine: single-line first, then multiline (RapidOCR keeps use_det between calls)
    frame = cv2.imread(str(CHOICE_PANEL))
    o.read_text(frame, (1100, 300, 300, 40))
    assert "Practice Perfect" in o.read_text(frame, (1060, 290, 580, 340), multiline=True)
