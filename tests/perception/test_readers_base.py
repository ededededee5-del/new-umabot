import contextlib
from pathlib import Path

import cv2
import numpy as np
import pytest
from pydantic import ValidationError

from umabot.core.state import PERF, STATS, FacilityRead, Mood, TurnState
from umabot.perception.ocr.rapid import Ocr, parse_number
from umabot.perception.readers.base import Read, Unsure, require_range

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "screens"
TURN = FIX / "career_turn" / "fs-20261112-195119-792.png"


def turn_state(**kw: object) -> TurnState:
    base: dict[str, object] = {
        "year": "junior",
        "turn": 8,
        "date_text": "Junior Year Pre-Debut",
        "goal_text": "Run in Junior Make Debut",
        "goal_turns_left": 4,
        "energy": 100,
        "mood": Mood.GOOD,
        "stats": dict.fromkeys(STATS, 100),
        "caps": dict.fromkeys(STATS, 1300),
        "skill_pts": 191,
        "infirmary_active": False,
        "concert_in": 16,
        "performance": dict.fromkeys(PERF, 10),
    }
    base.update(kw)
    return TurnState.model_validate(base)


def test_turn_state_valid() -> None:
    s = turn_state()
    assert s.mood is Mood.GOOD and s.stats["speed"] == 100


def test_turn_state_needs_all_five_stats() -> None:
    with pytest.raises(ValidationError):
        turn_state(stats={"speed": 1})


def test_turn_state_rejects_stat_above_cap() -> None:
    with pytest.raises(ValidationError):
        turn_state(stats=dict.fromkeys(STATS, 1400))


def test_turn_state_is_frozen() -> None:
    with pytest.raises(ValidationError):
        turn_state().energy = 5  # type: ignore[misc]


def test_facility_read_gains_need_every_stat_and_sp() -> None:
    gains = {**dict.fromkeys(STATS, 0), "sp": 5}
    r = FacilityRead(
        facility="speed",
        level=1,
        gains=gains,
        failure=0,
        bonds=("blue",),
        bond_fill=(30,),
        hints=0,
        performance_gain={},
    )
    assert r.gains["sp"] == 5
    with pytest.raises(ValidationError):
        FacilityRead(
            facility="speed",
            level=1,
            gains={"speed": 1},
            failure=0,
            bonds=(),
            bond_fill=(),
            hints=0,
            performance_gain={},
        )


def _facility(**kw: object) -> FacilityRead:
    base: dict[str, object] = {
        "facility": "speed",
        "level": 1,
        "gains": {**dict.fromkeys(STATS, 0), "sp": 0},
        "failure": 0,
        "bonds": ("blue", "green"),
        "bond_fill": (20, 65),
        "hints": 0,
        "performance_gain": {},
    }
    return FacilityRead(**{**base, **kw})  # type: ignore[arg-type]


def test_facility_read_needs_one_fill_per_bond() -> None:
    assert _facility().bond_fill == (20, 65)
    with pytest.raises(ValidationError, match="bond_fill"):
        _facility(bond_fill=(20,))


@pytest.mark.parametrize("fill", [-1, 101])
def test_facility_read_bond_fill_is_a_percent(fill: int) -> None:
    with pytest.raises(ValidationError, match="bond_fill"):
        _facility(bonds=("blue",), bond_fill=(fill,))


def test_facility_read_performance_gain_keys_are_perf_types() -> None:
    assert _facility(performance_gain={"da": 11}).performance_gain == {"da": 11}
    with pytest.raises(ValidationError, match="performance_gain"):
        _facility(performance_gain={"speed": 11})


def test_require_range() -> None:
    assert require_range(5, 0, 10, "x") == 5
    with pytest.raises(Unsure, match="speed"):
        require_range(None, 0, 10, "speed")
    with pytest.raises(Unsure):
        require_range(11, 0, 10, "speed")


def test_read_holds_value_and_confidence() -> None:
    r = Read(value=3, confidence=0.9)
    assert r.value == 3 and r.confidence == 0.9


@pytest.mark.parametrize(
    "text,lo,hi,expected",
    [("233", 0, 2000, 233), ("/1624", 0, 2500, 1624), ("1,485", 0, 9999, 1485), ("+10", 0, 100, 10), ("0%", 0, 99, 0)],
)
def test_parse_number(text: str, lo: int, hi: int, expected: int) -> None:
    assert parse_number(text, lo, hi) == expected


@pytest.mark.parametrize("text", ["", "abc", "12a3", "9999"])
def test_parse_number_rejects(text: str) -> None:
    assert parse_number(text, 0, 2000) is None  # never a guess: letters inside a number are a misread


@pytest.fixture(scope="module")
def ocr() -> Ocr:
    return Ocr()


@pytest.mark.slow
def test_read_number_on_turn_screen(ocr: Ocr) -> None:
    img = cv2.imread(str(TURN))
    assert ocr.read_number(img, (310, 722, 52, 36), 1, 2000, "speed").value == 233
    assert ocr.read_number(img, (762, 724, 66, 36), 0, 9999, "skill_pts").value == 191
    assert ocr.read_number(img, (310, 746, 52, 16), 1000, 2500, "speed_cap").value == 1624


@pytest.mark.slow
def test_read_number_out_of_range_is_unsure(ocr: Ocr) -> None:
    with pytest.raises(Unsure, match="speed"):
        ocr.read_number(cv2.imread(str(TURN)), (310, 722, 52, 36), 1, 100, "speed")


@pytest.mark.slow
def test_read_number_blank_is_unsure(ocr: Ocr) -> None:
    with pytest.raises(Unsure):
        ocr.read_number(np.full((1080, 1920, 3), 255, np.uint8), (310, 722, 52, 36), 1, 2000, "speed")


@pytest.mark.slow
@pytest.mark.parametrize("alpha", [0.3, 0.4, 0.5])  # ambiguous blends; at >= 0.6 the image really shows "238"
def test_damaged_digit_never_reads_as_another_number(ocr: Ocr, alpha: float) -> None:  # Review Focus 3
    img = cv2.imread(str(TURN)).copy()
    eight = np.full((36, 18, 3), 255, np.uint8)
    cv2.putText(eight, "8", (1, 30), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (40, 40, 90), 3)
    region = img[722:758, 344:362].astype(np.float32)
    img[722:758, 344:362] = (region * (1 - alpha) + eight[:, :18] * alpha).astype(np.uint8)
    with contextlib.suppress(Unsure):  # refusing is fine; a different number is not
        assert ocr.read_number(img, (310, 722, 52, 36), 1, 2000, "speed").value == 233
