"""A scripted device for tests: serves given frames, records clicks."""

from __future__ import annotations

import itertools

import numpy as np

from umabot.core.geometry import NormPoint, Viewport
from umabot.device.port import Frame, GameUnavailable


class FakeDevice:
    def __init__(self, frames: list[np.ndarray], viewport: Viewport) -> None:
        self.frames = list(frames)
        self.viewport = viewport
        self.clicks: list[tuple[NormPoint, str]] = []
        self.foreground = True
        self._i = 0
        self._clock = itertools.count(1)

    def frame(self) -> Frame:
        if not self.frames:
            raise GameUnavailable("fake device has no frames")
        img = self.frames[min(self._i, len(self.frames) - 1)]
        self._i += 1
        return Frame(image=img, t=float(next(self._clock)), viewport=self.viewport)

    def click(self, p: NormPoint, label: str) -> None:
        self.clicks.append((p, label))

    def is_foreground(self) -> bool:
        return self.foreground
