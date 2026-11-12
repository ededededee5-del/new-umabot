"""Main loop. Milestone 1: capture -> detect -> log, with stop conditions. It never clicks yet."""
from __future__ import annotations

import time
import traceback
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

from umabot.config import Settings
from umabot.platform.capture import GameUnavailable
from umabot.platform.input import StopRequested
from umabot.screens.detect import detect_screen
from umabot.screens.ids import ScreenId
from umabot.tools.capture_tool import save_frame


def _thumb(frame: np.ndarray) -> np.ndarray:
    return cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (64, 36), interpolation=cv2.INTER_AREA).astype(np.int16)


class Runner:
    def __init__(self, capturer, lib, ocr, mouse, controls, settings: Settings,
                 clock=time.monotonic, sleep=time.sleep, log=print, step_interval: float = 1.0):
        self.capturer = capturer
        self.lib = lib
        self.ocr = ocr
        self.mouse = mouse
        self.controls = controls
        self.settings = settings
        self.clock = clock
        self.sleep = sleep
        self.log = log
        self.step_interval = step_interval
        self.unknown_seconds = settings.unknown_seconds
        self._last_thumb: np.ndarray | None = None
        self._last_change = clock()
        self._unknown_since: float | None = None
        self._frame: np.ndarray | None = None

    def step(self) -> ScreenId:
        frame = self.capturer.frame()
        self._frame = frame
        thumb = _thumb(frame)
        if self._last_thumb is None or np.abs(thumb - self._last_thumb).mean() > 1.0:
            self._last_change = self.clock()
        self._last_thumb = thumb
        screen = detect_screen(frame, self.lib)
        if screen is ScreenId.UNKNOWN:
            if self._unknown_since is None:
                self._unknown_since = self.clock()
        else:
            self._unknown_since = None
        self.log(f"{datetime.now():%H:%M:%S} {screen.value}")
        return screen

    def _save(self, kind: str) -> Path:
        p = save_frame(self._frame, kind, Path(self.settings.captures_dir))
        self.log(f"saved {kind} frame: {p}")
        return p

    def run(self, max_steps: int | None = None) -> str:
        steps = 0
        try:
            while max_steps is None or steps < max_steps:
                self.controls.check()
                self.step()
                steps += 1
                if self.clock() - self._last_change >= self.settings.stall_seconds:
                    self._save("stall")
                    return "stall"
                if self._unknown_since is not None and self.clock() - self._unknown_since >= self.unknown_seconds:
                    self._save("unknown")
                    return "unknown_screen"
                self.sleep(self.step_interval)
        except StopRequested as e:
            self.log(f"stopped: {e}")
            return "stopped"
        except GameUnavailable as e:
            self.log(f"game unavailable: {e}")
            self._save_last("error")
            return "game_unavailable"
        except Exception as e:  # noqa: BLE001 - never die without leaving evidence
            self.log(f"error: {e!r}\n{traceback.format_exc()}")
            self._save_last("error")
            return "error"
        return "max_steps"

    def _save_last(self, kind: str) -> None:
        if self._frame is not None:
            self._save(kind)
