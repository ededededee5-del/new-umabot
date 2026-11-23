import pytest

from umabot.legacy.order import cell_rc, list_position
from umabot.legacy.store import Legacy

T0, T1 = "2026-03-13 03:01:20", "2026-03-13 03:10:31"


def own(tid: int, card: int, created: str) -> Legacy:
    return Legacy(f"own:{tid}", True, card, 0, created=created)


def guest(tid: int, created: str) -> Legacy:
    return Legacy(f"guest:{tid}:1", False, 100101, 0, created=created)


OWN = [own(1, 100901, T0), own(2, 100701, T0), own(3, 104101, T0), own(4, 100801, T0), own(5, 105201, T0),
       own(6, 100901, T1)]


def test_list_position_ties_by_card() -> None:
    # the laptop's 2026-11-22 veteran list: ids 2, 4, 1, 3, 5 (same second, by card), then 6
    got = {leg.key: list_position(OWN, leg.key) for leg in OWN}
    assert got == {"own:2": 1, "own:4": 2, "own:1": 3, "own:3": 4, "own:5": 5, "own:6": 6}


def test_list_position_guests_apart() -> None:
    legs = OWN + [guest(700, "2026-06-16 01:53:32"), guest(650, "2025-10-11 12:51:50")]
    assert list_position(legs, "guest:650:1") == 1
    assert list_position(legs, "guest:700:1") == 2


def test_list_position_missing_created_raises() -> None:
    with pytest.raises(ValueError):
        list_position(OWN + [own(7, 100101, "")], "own:6")


def test_list_position_absent_raises() -> None:
    with pytest.raises(KeyError):
        list_position(OWN, "own:99")


def test_cell_rc() -> None:
    assert cell_rc(1) == (0, 1)
    assert cell_rc(5) == (1, 0)
    assert cell_rc(12) == (2, 2)
