"""The final result readers (M4 Task 12): the Career Rank screen (E4) and the concert result banner (R10b)."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.core.geometry import Rect, Viewport
from umabot.core.state import CareerRank
from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.ocr.rapid import Ocr
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.career_rank import badge_matches, read_career_rank
from umabot.perception.readers.concert import read_concert_result

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures"
LIB = TemplateLibrary(ROOT / "assets" / "templates")
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))
RANK_FRAME = "readers/career_rank/dev-d-494168f9d1fc.png"  # Maruzensky: A, 11,416
SUCCESS_FRAMES = [
    "screens/result/golden-c-2c571e23b288.png",
    "screens/result/golden-d-856fac7df25a.png",
]
RACE_RESULT = "screens/result/dev-a-1e9eef219428.png"


def fx(rel: str) -> Frame:
    img = cv2.imread(str(FIX / rel))
    assert img is not None, rel
    return Frame(image=img, t=1.0, viewport=VP)


@pytest.mark.slow
def test_reads_the_maruzensky_rank() -> None:  # dev-d 494168f9d1fc: A, 11,416
    assert read_career_rank(fx(RANK_FRAME), Ocr(), LIB) == CareerRank(rank="A", rating=11416)


@pytest.mark.slow
def test_other_result_screens_are_not_the_career_rank() -> None:
    with pytest.raises(Unsure, match="career_rank"):
        read_career_rank(fx(RACE_RESULT), Ocr(), LIB)


class FakeOcr:
    """Answers the rating box and the badge box with the given texts (the real header template still has to match)."""

    def __init__(self, rating: str, badge: str, score: float = 0.99) -> None:
        self.texts = [(rating, score), (badge, score)]

    def read_texts_scored(self, img: np.ndarray, boxes: Sequence[tuple[int, int, int, int]]) -> list[tuple[str, float]]:
        assert len(boxes) == len(self.texts)
        return self.texts


def read_with(rating: str, badge: str, score: float = 0.99) -> CareerRank:
    return read_career_rank(fx(RANK_FRAME), FakeOcr(rating, badge, score), LIB)  # type: ignore[arg-type]


def test_rank_badge_disagrees_is_unsure() -> None:
    """The badge says A; a rating of 9,990 is B+ (A starts at 10,000): the two disagree, so nothing is returned."""
    assert read_with("11,416", "A") == CareerRank(rank="A", rating=11416)
    with pytest.raises(Unsure, match="rank"):
        read_with("9,990", "A")


def test_unreadable_rating_or_badge_is_unsure() -> None:
    with pytest.raises(Unsure, match="rating"):
        read_with("11,4l6", "A")
    with pytest.raises(Unsure, match="rating"):
        read_with("11,416", "A", score=0.5)
    with pytest.raises(Unsure, match="rank"):
        read_with("11,416", "")


@pytest.mark.parametrize(
    ("read", "expected", "ok"),
    [
        ("A", "A", True),
        ("A+", "A+", True),
        ("A", "A+", False),
        ("B+", "A", False),
        ("UG", "UG5", True),  # the badge shows a grade's number small: OCR may drop it
        ("UG5", "UG5", True),
        ("UF", "UG5", False),
        ("", "A", False),
        ("S", "SS", False),
    ],
)
def test_badge_matches(read: str, expected: str, ok: bool) -> None:
    assert badge_matches(read, expected) is ok


@pytest.mark.parametrize("rel", SUCCESS_FRAMES)
def test_reads_a_success_banner(rel: str) -> None:  # golden-c 2c571e23b288, golden-d 856fac7df25a
    assert read_concert_result(fx(rel), LIB) == "success"


def test_reads_a_great_success_banner() -> None:  # dev-m4a 78a7eb045195: the Grand Concert finale, live 2026-11-14
    assert read_concert_result(fx("screens/result/dev-m4a-78a7eb045195.png"), LIB) == "great_success"


def test_a_race_result_is_no_concert_result() -> None:
    with pytest.raises(Unsure, match="concert_result"):
        read_concert_result(fx(RACE_RESULT), LIB)


def test_a_blank_frame_is_no_concert_result() -> None:
    blank = Frame(image=np.zeros((1080, 1920, 3), np.uint8), t=1.0, viewport=VP)
    with pytest.raises(Unsure, match="concert_result"):
        read_concert_result(blank, LIB)


class SplitOcr:
    """The rating and the badge with their own scores."""

    def __init__(self, rating: tuple[str, float], badge: tuple[str, float]) -> None:
        self.texts = [rating, badge]

    def read_texts_scored(self, img: np.ndarray, boxes: Sequence[tuple[int, int, int, int]]) -> list[tuple[str, float]]:
        return self.texts


def test_a_weak_badge_with_a_stray_glyph_counts_when_its_letters_are_the_ratings_rank() -> None:
    # live 2026-11-16 (Mihono Bourbon, S 15,360): the gold S on its gold laurel read '新S' at 0.63
    def read(rating: tuple[str, float], badge: tuple[str, float]) -> CareerRank:
        return read_career_rank(fx(RANK_FRAME), SplitOcr(rating, badge), LIB)  # type: ignore[arg-type]

    assert read(("15,360", 0.99), ("新S", 0.63)) == CareerRank(rank="S", rating=15360)
    with pytest.raises(Unsure, match="rank"):
        read(("15,360", 0.99), ("新A", 0.63))  # its letters say another rank
    with pytest.raises(Unsure, match="rank"):
        read(("15,360", 0.99), ("新", 0.63))  # no letters left
    with pytest.raises(Unsure, match="rank"):
        read(("15,360", 0.99), ("S", 0.30))  # too weak to be anything


@pytest.mark.slow
def test_reads_the_live_s_rank() -> None:
    frame = fx("readers/career_rank/live-20261116-230639-s-laurel.png")
    assert read_career_rank(frame, Ocr(), LIB) == CareerRank(rank="S", rating=15360)
