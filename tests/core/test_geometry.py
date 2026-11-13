import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import ValidationError

from umabot.core.geometry import NormPoint, Rect, Viewport, ref_to_norm


def test_fullscreen_maps_reference_points() -> None:
    vp = Viewport(
        client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080)
    )
    assert vp.to_screen(ref_to_norm(555, 840)) == (555, 840)


def test_windowed_client_scales() -> None:
    vp = Viewport(
        client=Rect(left=250, top=137, width=1291, height=726), game=Rect(left=0, top=0, width=1291, height=726)
    )
    x, y = vp.to_screen(ref_to_norm(1000, 0))
    assert abs(x - 922) <= 1 and y == 137


def test_letterboxed_game_is_offset() -> None:
    vp = Viewport(
        client=Rect(left=0, top=0, width=1920, height=1200), game=Rect(left=0, top=60, width=1920, height=1080)
    )
    assert vp.to_screen(ref_to_norm(0, 0)) == (0, 60)


def test_edge_stays_inside_the_game() -> None:
    vp = Viewport(
        client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080)
    )
    assert vp.to_screen(NormPoint(x=1.0, y=1.0)) == (1919, 1079)


@given(
    x=st.floats(0, 1),
    y=st.floats(0, 1),
    w=st.integers(320, 3840),
    h=st.integers(180, 2160),
    left=st.integers(-1920, 1920),
    top=st.integers(0, 1080),
)
def test_round_trip_property(x: float, y: float, w: int, h: int, left: int, top: int) -> None:
    vp = Viewport(client=Rect(left=left, top=top, width=w, height=h), game=Rect(left=0, top=0, width=w, height=h))
    sx, sy = vp.to_screen(NormPoint(x=x, y=y))
    back = vp.from_screen(sx, sy)
    assert abs(back.x - x) * w <= 1.0 and abs(back.y - y) * h <= 1.0


@pytest.mark.parametrize("x,y", [(-0.01, 0.5), (0.5, 1.01), (float("nan"), 0.5)])
def test_norm_point_rejects_out_of_range(x: float, y: float) -> None:
    with pytest.raises(ValidationError):
        NormPoint(x=x, y=y)


def test_types_are_frozen() -> None:
    r = Rect(left=0, top=0, width=10, height=10)
    with pytest.raises(ValidationError):
        r.left = 5  # type: ignore[misc]
