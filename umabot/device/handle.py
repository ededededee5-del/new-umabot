"""A Device that can be re-opened after the game restarts (M3 recovery).

A relaunched game is a new window, maybe windowed instead of full-screen, so the capture session and the calibration
must start over: `reconnect()` closes the old device and opens a new one. Until that succeeds the handle has no
device and every frame or input raises `GameUnavailable`.
"""

from __future__ import annotations

from collections.abc import Callable

from umabot.core.geometry import NormPoint
from umabot.device.port import Device, Frame, GameUnavailable, Key

OpenDevice = Callable[[], tuple[Device, Callable[[], None]]]  # returns the device and how to close it


class DeviceHandle:
    def __init__(self, open_device: OpenDevice) -> None:
        self._open = open_device
        self._dev: Device | None = None
        self._close: Callable[[], None] | None = None
        self._dev, self._close = open_device()

    def _current(self) -> Device:
        if self._dev is None:
            raise GameUnavailable("no game device (the reconnect after a restart has not succeeded)")
        return self._dev

    @property
    def last_click_t(self) -> float | None:
        return self._dev.last_click_t if self._dev is not None else None

    @last_click_t.setter
    def last_click_t(self, t: float | None) -> None:
        self._current().last_click_t = t

    def frame(self) -> Frame:
        return self._current().frame()

    def click(self, p: NormPoint, label: str) -> None:
        self._current().click(p, label)

    def drag(self, start: NormPoint, end: NormPoint, label: str) -> None:
        self._current().drag(start, end, label)

    def key(self, key: Key, label: str) -> None:
        self._current().key(key, label)

    def is_foreground(self) -> bool:
        return self._dev is not None and self._dev.is_foreground()

    def close(self) -> None:
        close, self._dev, self._close = self._close, None, None
        if close is not None:
            close()

    def reconnect(self) -> None:
        """Close the old device, then open a new one. `GameUnavailable` from the opener propagates."""
        self.close()
        self._dev, self._close = self._open()
