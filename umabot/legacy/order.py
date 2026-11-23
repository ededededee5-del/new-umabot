"""Where a legacy sits in Legacy Select's lists (laptop frames, 2026-11-22): each tab (Veteran Umamusume, Guests)
sorted by Date Acquired ascending is the packets' `create_time`, ties by card id; cell 0 is Remove, five cells a
row. Checked against the packets: veterans 2, 4, 1, 3 (one second, cards 100701..104101) fill row 1."""

from __future__ import annotations

from collections.abc import Sequence

from umabot.legacy.store import Legacy

COLUMNS = 5


def list_position(legs: Sequence[Legacy], key: str) -> int:
    """The 1-based cell of `key` among its side's legacies (own or guest); KeyError if absent, ValueError if that
    side has a legacy without an acquire time (an old snapshot can't be ordered)."""
    me = next((leg for leg in legs if leg.key == key), None)
    if me is None:
        raise KeyError(key)
    side = [leg for leg in legs if leg.own == me.own]
    if any(not leg.created for leg in side):
        raise ValueError("a legacy without its acquire time: the store predates ordering, refresh it from the game")
    side.sort(key=lambda leg: (leg.created, leg.card_id))
    return 1 + next(i for i, leg in enumerate(side) if leg.key == key)


def cell_rc(position: int) -> tuple[int, int]:
    """(row, column) of a list cell."""
    return divmod(position, COLUMNS)
