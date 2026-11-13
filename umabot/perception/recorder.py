"""Save game frames to the dataset whenever the screen changes (prompt §6 data pipeline). Never clicks."""

from __future__ import annotations

import time
from collections.abc import Callable

import cv2
import numpy as np

from umabot.device.port import Device, Frame, GameUnavailable
from umabot.perception.classify.screens import Screen, ScreenGuess
from umabot.perception.dataset import Dataset, FrameRecord

# A guess below this confidence (0..1) goes to the review queue.
QUEUE_BELOW = 0.3
THUMB = (64, 36)


def _thumb(img: np.ndarray) -> np.ndarray:
    grey = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    return cv2.resize(grey, THUMB, interpolation=cv2.INTER_AREA).astype(np.int16)


class Recorder:
    def __init__(
        self,
        device: Device,
        dataset: Dataset,
        session: str,
        split: str,
        classify_fn: Callable[[Frame], ScreenGuess],
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        min_change: float = 2.0,  # mean absolute thumbnail difference (0..255) that counts as a new screen
        min_interval_s: float = 0.4,  # seconds between saved frames
        log: Callable[[str], None] = lambda s: None,
    ) -> None:
        self.device = device
        self.dataset = dataset
        self.session = session
        self.split = split
        self.classify_fn = classify_fn
        self.clock = clock
        self.sleep = sleep
        self.min_change = min_change
        self.min_interval_s = min_interval_s
        self.log = log
        self._last_thumb: np.ndarray | None = None
        self._last_saved = float("-inf")

    def step(self) -> FrameRecord | None:
        now = self.clock()
        if now - self._last_saved < self.min_interval_s:
            return None
        f = self.device.frame()
        thumb = _thumb(f.image)
        if self._last_thumb is not None and float(np.abs(thumb - self._last_thumb).mean()) <= self.min_change:
            return None
        g = self.classify_fn(f)
        queue = g.screen in (Screen.UNKNOWN, Screen.TRANSITION) or g.confidence < QUEUE_BELOW
        rec = self.dataset.add(
            f.image,
            session=self.session,
            split=self.split,
            t=now,
            screen_pred=g.screen.value,
            confidence=round(g.confidence, 3),
            queue=queue,
        )
        self._last_thumb = thumb
        self._last_saved = now
        if rec is not None:
            self.log(f"saved {rec.id} {g.screen.value} ({g.confidence:.2f}){' queued' if queue else ''}")
        return rec

    def run(self, minutes: float, stop: Callable[[], bool]) -> int:
        end = self.clock() + minutes * 60
        saved = 0
        while self.clock() < end and not stop():
            try:
                if self.step() is not None:
                    saved += 1
            except GameUnavailable as e:
                self.log(f"waiting for the game: {e}")
                self.sleep(1.0)
            self.sleep(0.05)
        return saved
