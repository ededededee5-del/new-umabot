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


class _CountingEngine:
    """Stands in for RapidOCR: records each recognition call and echoes the crop widths as text."""

    def __init__(self) -> None:
        self.rec_calls: list[int] = []
        self.calls = 0

    def preprocess_img(self, img: np.ndarray) -> tuple[np.ndarray, dict[str, object]]:
        return img, {}

    def recognize_txt(self, imgs: list[np.ndarray]) -> object:
        from types import SimpleNamespace

        self.rec_calls.append(len(imgs))
        return SimpleNamespace(txts=tuple(str(i.shape[1]) for i in imgs), scores=tuple(0.99 for _ in imgs))

    def __call__(self, *a: object, **k: object) -> object:
        self.calls += 1
        raise AssertionError("a batch read must not make single calls")


def test_batch_is_one_recognition_call() -> None:
    o = Ocr()
    eng = _CountingEngine()
    o._engine = eng
    img = np.full((1080, 1920, 3), 200, np.uint8)
    boxes = [(10, 10, 50, 20), (100, 10, 30, 20), (200, 10, 70, 30)]
    out = o.read_texts_scored(img, boxes)
    assert eng.rec_calls == [3] and eng.calls == 0
    assert [t for t, _ in out] == ["100", "60", "140"]  # crops upscaled x2, in box order
    assert o.read_texts(img, boxes) == ["100", "60", "140"]


def test_a_wider_line_gets_its_own_call() -> None:  # batched with narrow crops, it would change their padding
    o = Ocr()
    eng = _CountingEngine()
    o._engine = eng
    img = np.full((1080, 1920, 3), 200, np.uint8)
    out = o.read_texts_scored(img, [(10, 10, 50, 20), (10, 40, 300, 20), (100, 10, 30, 20)])
    assert sorted(eng.rec_calls) == [1, 2]
    assert [t for t, _ in out] == ["100", "600", "60"]


@pytest.mark.slow
def test_padding_constants_match_the_engine(ocr: Ocr) -> None:
    from umabot.perception.ocr.rapid import REC_HEIGHT, REC_MIN_WIDTH

    assert list(ocr._eng().cfg.Rec.rec_img_shape) == [3, REC_HEIGHT, REC_MIN_WIDTH]


def test_batch_of_nothing_makes_no_call() -> None:
    o = Ocr()
    eng = _CountingEngine()
    o._engine = eng
    assert o.read_texts_scored(np.zeros((1080, 1920, 3), np.uint8), []) == []
    assert eng.rec_calls == []


def test_empty_box_in_a_batch_reads_nothing() -> None:
    o = Ocr()
    eng = _CountingEngine()
    o._engine = eng
    out = o.read_texts_scored(np.zeros((1080, 1920, 3), np.uint8), [(10, 10, 0, 20), (10, 10, 40, 20)])
    assert out == [("", 0.0), ("80", 0.99)] and eng.rec_calls == [1]


@pytest.mark.slow
@pytest.mark.parametrize(
    "fixture,boxes",
    [
        ("turn", "TURN_BOXES"),
        ("training", "TRAINING_BOXES"),
    ],
)
def test_batch_matches_single(ocr: Ocr, fixture: str, boxes: str) -> None:
    from umabot.perception.readers.turn import TURN_BOXES

    if fixture == "turn":
        frame = cv2.imread(str(FIX / "career_turn" / "fs-20261112-195119-792.png"))
        bs = list(TURN_BOXES.values())
    else:
        frame = cv2.imread(str(FIX / "training_preview" / "fs-20261112-195143-760.png"))
        # banner, failure, and gain boxes of several widths from each column's '+'
        bs = [(225, 168, 200, 28), (339, 789, 90, 28)] + [
            (x + 15, 672, w, 32) for x in (275, 370, 465, 560, 655, 750) for w in (70, 60, 80)
        ]
    singles = [ocr.read_scored(frame, b) for b in bs]
    batch = ocr.read_texts_scored(frame, bs)
    assert [t for t, _ in batch] == [t for t, _ in singles]
    assert [s for _, s in batch] == pytest.approx([s for _, s in singles], abs=2e-3)
    assert ocr.read_texts(frame, bs) == [t for t, _ in singles]


def test_the_recogniser_does_not_spin() -> None:
    """ONNX Runtime's intra-op threads spin between runs by default. With the game holding the cores that stole the CPU
    from everything else: the turn screen's text boxes took p50/p95 255/693 and 271/547 ms spinning, 193/259 and
    227/277 ms not (ADR 0007). The recogniser runs with spinning off; same model, same strings."""
    rec = Ocr()._eng()._load_rec_model().session.session
    assert rec.get_session_options().get_session_config_entry("session.intra_op.allow_spinning") == "0"
    assert rec.get_providers() == ["CPUExecutionProvider"]
