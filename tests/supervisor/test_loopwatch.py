"""Loop detection by pattern (roadmap S8)."""

from __future__ import annotations

import pytest

from umabot.supervisor.loopwatch import LoopWatch


def test_a_three_step_cycle_over_three_screens_is_a_loop_on_its_third_round() -> None:
    w = LoopWatch(repeats=3)
    cycle = [("home", "go career_turn"), ("career_turn", "do open_races"), ("race_list", "do back_races")]
    got = [w.add(k) for k in cycle * 3]
    assert got[:-1] == [None] * 8 and got[-1] == tuple(cycle)


def test_one_screen_repeating_is_never_a_loop() -> None:
    w = LoopWatch()
    assert all(w.add(("event_dialogue", "do event_next")) is None for _ in range(30))


def test_reset_forgets_the_rounds_so_far() -> None:
    w = LoopWatch(repeats=2)
    w.add(("a", "x"))
    w.add(("b", "y"))
    w.reset()
    w.add(("a", "x"))
    assert w.add(("b", "y")) is None


def test_bad_settings_are_refused() -> None:
    with pytest.raises(ValueError):
        LoopWatch(repeats=1)
