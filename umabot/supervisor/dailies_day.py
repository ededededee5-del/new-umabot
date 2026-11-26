"""The game's day for the dailies (M7 dailies, plan Task 5): the game resets its daily missions, tickets and gifts at
10:00 local time (soak 2026-11-21: the "date changed" restart came at 10:02, the Login Bonus after it), so a day runs
from 10:00 to 09:59 the next morning and is named by the date it started on."""

from __future__ import annotations

from datetime import datetime, timedelta

RESET_HOUR = 10  # local time


def game_day(ts: float) -> str:
    """The game day `ts` (a Unix time) falls in, as YYYY-MM-DD: before 10:00 local it is still the day before."""
    return (datetime.fromtimestamp(ts) - timedelta(hours=RESET_HOUR)).strftime("%Y-%m-%d")
