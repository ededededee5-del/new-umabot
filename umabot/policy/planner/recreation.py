"""Which row of Recreation's partner picker to take (pure).

The owner's old UmaBot (uma_ref/own/umabot @ 68f5fb9) took the first row: "a support card's outing when there is one"
(uma_bot/game/reader.py RECREATION_FIRST, line 60; tests/test_gc_home_lessons.py). AkiraVD/uma-autoplay (MIT,
core/execute.py career_lobby) adds the two guards kept here: a spent friend row ("Event Complete!") takes no taps, so
it is passed over (a career tapped one for three minutes, 2026-09-24); and a row that doesn't answer two taps in a turn
is given up for the trainee's own row (plain recreation). A friend outing gives what plain recreation does and moves the
card's event chain on as well, so it is never the worse pick.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from umabot.perception.readers.recreation import RecreationPickerRead

PARTNER_RULE = "M4-RECREATION-PARTNER"  # the topmost friend row whose chain isn't spent
TRAINEE_RULE = "M4-RECREATION-TRAINEE"  # no friend row to take: the trainee's row
MAX_ROW_TAPS = 2  # taps on one row in a turn that left the picker up before that row is given up


@dataclass(frozen=True)
class RowPick:
    row: int  # 1-based: the graph's `recreation_row_<row>`
    rule: str
    reason: str


def pick_row(read: RecreationPickerRead, taps: Mapping[int, int]) -> RowPick | None:
    """The row to tap, or None when every row was tried MAX_ROW_TAPS times (the caller pauses)."""
    skipped: list[str] = []
    for p in read.partners:
        if p.spent:
            skipped.append(f"row {p.row} spent")
        elif taps.get(p.row, 0) >= MAX_ROW_TAPS:
            skipped.append(f"row {p.row} ignored {MAX_ROW_TAPS} taps")
        else:
            return RowPick(p.row, PARTNER_RULE, "friend outing" + (f" ({', '.join(skipped)})" if skipped else ""))
    if taps.get(read.trainee, 0) >= MAX_ROW_TAPS:
        return None
    why = ", ".join(skipped) if skipped else "no friend row"
    return RowPick(read.trainee, TRAINEE_RULE, f"plain recreation ({why})")
