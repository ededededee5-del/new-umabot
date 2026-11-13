from collections.abc import Callable

import numpy as np
import pytest

from umabot.core.geometry import NormPoint, Rect, Viewport
from umabot.device.fake import FakeDevice
from umabot.device.handle import DeviceHandle
from umabot.device.port import Device, GameUnavailable

FULL = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))
WINDOWED = Viewport(
    client=Rect(left=250, top=137, width=1291, height=726), game=Rect(left=0, top=0, width=1291, height=726)
)


def img(w: int, h: int) -> np.ndarray:
    return np.full((h, w, 3), 100, np.uint8)


def opener(devices: list[FakeDevice], closed: list[int]) -> Callable[[], tuple[Device, Callable[[], None]]]:
    it = iter(enumerate(devices))

    def open_device() -> tuple[Device, Callable[[], None]]:
        i, d = next(it)
        return d, lambda: closed.append(i)

    return open_device


def test_handle_reconnect_recalibrates() -> None:  # a relaunched game may come back windowed, or full-screen
    closed: list[int] = []
    first, second = FakeDevice([img(1291, 726)], WINDOWED), FakeDevice([img(1920, 1080)], FULL)
    h = DeviceHandle(opener([first, second], closed))
    assert h.frame().viewport == WINDOWED
    h.reconnect()
    assert h.frame().viewport == FULL and closed == [0]


def test_handle_delegates_inputs_to_the_current_device() -> None:
    closed: list[int] = []
    first, second = FakeDevice([img(1920, 1080)], FULL), FakeDevice([img(1920, 1080)], FULL)
    h = DeviceHandle(opener([first, second], closed))
    h.frame()
    h.click(NormPoint(x=0.5, y=0.5), "a")
    h.key("escape", "b")
    assert first.clicks == [(NormPoint(x=0.5, y=0.5), "a")] and first.keys == [("escape", "b")]
    assert h.last_click_t == first.last_click_t is not None
    h.reconnect()
    h.key("escape", "c")
    assert second.keys == [("escape", "c")] and first.keys == [("escape", "b")]
    assert h.is_foreground() is True


def test_handle_reconnect_failure_propagates_and_leaves_no_device() -> None:
    closed: list[int] = []
    calls = 0

    def open_device() -> tuple[Device, Callable[[], None]]:
        nonlocal calls
        calls += 1
        if calls > 1:
            raise GameUnavailable("no game window yet")
        return FakeDevice([img(1920, 1080)], FULL), lambda: closed.append(1)

    h = DeviceHandle(open_device)
    with pytest.raises(GameUnavailable):
        h.reconnect()
    assert closed == [1]  # the old device was closed before the new one was tried
    with pytest.raises(GameUnavailable):
        h.frame()
    with pytest.raises(GameUnavailable):
        h.click(NormPoint(x=0.5, y=0.5), "x")
    with pytest.raises(GameUnavailable):
        h.key("escape", "x")
    assert h.is_foreground() is False and h.last_click_t is None
    h.close()
    assert closed == [1]  # nothing left to close


def test_handle_close_runs_once() -> None:
    closed: list[int] = []
    h = DeviceHandle(opener([FakeDevice([img(1920, 1080)], FULL)], closed))
    h.close()
    h.close()
    assert closed == [0]


def test_handle_satisfies_the_port() -> None:
    closed: list[int] = []
    d: Device = DeviceHandle(opener([FakeDevice([img(1920, 1080)], FULL)], closed))
    assert d.frame().viewport == FULL
