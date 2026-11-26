from datetime import datetime

from umabot.supervisor.dailies_day import game_day


def local(y: int, mo: int, d: int, h: int, mi: int) -> float:
    return datetime(y, mo, d, h, mi).timestamp()  # naive = local time, as the game's daily reset is


def test_game_day_turns_at_ten() -> None:
    # The daily reset is 10:00 local (soak 2026-11-21: the login bonus came at the reset); before it is still yesterday
    assert game_day(local(2026, 11, 22, 9, 59)) == "2026-11-21"
    assert game_day(local(2026, 11, 22, 10, 0)) == "2026-11-22"
    assert game_day(local(2026, 11, 22, 23, 59)) == "2026-11-22"
    assert game_day(local(2026, 12, 1, 0, 30)) == "2026-11-30"  # across a month
