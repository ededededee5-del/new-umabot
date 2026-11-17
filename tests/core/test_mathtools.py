from umabot.core.mathtools import interpolate

PTS = ((0, 0.0), (10, 100.0), (20, 150.0))


def test_interpolate_clamps_below_and_above() -> None:
    assert interpolate(-5, PTS) == 0.0
    assert interpolate(99, PTS) == 150.0


def test_interpolate_is_piecewise_linear() -> None:
    assert interpolate(5, PTS) == 50.0
    assert interpolate(10, PTS) == 100.0
    assert interpolate(15, PTS) == 125.0
