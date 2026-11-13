import numpy as np
import pytest

from umabot.core.geometry import NormPoint, Rect, Viewport
from umabot.device.fake import FakeDevice
from umabot.device.port import Device, GameUnavailable, OwnerActivity, StopRequested

VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))


def img(v: int) -> np.ndarray:
    return np.full((1080, 1920, 3), v, np.uint8)


def test_frames_in_order_then_repeat_last() -> None:
    d = FakeDevice([img(1), img(2)], VP)
    vals = [int(d.frame().image[0, 0, 0]) for _ in range(4)]
    assert vals == [1, 2, 2, 2]


def test_frame_carries_time_and_viewport() -> None:
    d = FakeDevice([img(1)], VP)
    a, b = d.frame(), d.frame()
    assert b.t > a.t and a.viewport == VP


def test_records_clicks() -> None:
    d = FakeDevice([img(1)], VP)
    d.click(NormPoint(x=0.5, y=0.5), "middle")
    assert d.clicks == [(NormPoint(x=0.5, y=0.5), "middle")]


def test_empty_device_is_unavailable() -> None:
    with pytest.raises(GameUnavailable):
        FakeDevice([], VP).frame()


def test_fake_satisfies_the_port() -> None:
    d: Device = FakeDevice([img(1)], VP)
    assert d.is_foreground() is True


def test_owner_activity_is_a_stop() -> None:
    assert issubclass(OwnerActivity, StopRequested)
