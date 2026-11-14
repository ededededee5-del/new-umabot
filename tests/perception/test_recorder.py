from pathlib import Path

import numpy as np

from umabot.core.geometry import Rect, Viewport
from umabot.device.fake import FakeDevice
from umabot.device.port import Frame, GameUnavailable
from umabot.perception.classify.screens import Screen, ScreenGuess
from umabot.perception.dataset import Dataset
from umabot.perception.recorder import Recorder

VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))


def img(v: int) -> np.ndarray:
    a = np.full((108, 192, 3), v, np.uint8)
    a[:10, :10] = 255 - v  # not blank
    return a


def guess(screen: Screen, conf: float):  # type: ignore[no-untyped-def]
    return lambda f: ScreenGuess(screen, conf)


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def make(tmp_path: Path, frames: list[np.ndarray], g=None):  # type: ignore[no-untyped-def]
    clock = Clock()
    rec = Recorder(
        FakeDevice(frames, VP),
        Dataset(tmp_path),
        session="dev-a",
        split="dev",
        classify_fn=g or guess(Screen.CAREER_TURN, 0.8),
        clock=clock,
        sleep=lambda s: None,
    )
    return rec, clock


def test_identical_frames_saved_once(tmp_path: Path) -> None:
    rec, clock = make(tmp_path, [img(50), img(50), img(50)])
    saved = []
    for _ in range(3):
        clock.now += 1.0
        saved.append(rec.step())
    assert sum(r is not None for r in saved) == 1


def test_changed_frame_saved(tmp_path: Path) -> None:
    rec, clock = make(tmp_path, [img(50), img(150)])
    clock.now = 1.0
    assert rec.step() is not None
    clock.now = 2.0
    assert rec.step() is not None


def test_change_too_soon_waits(tmp_path: Path) -> None:
    rec, clock = make(tmp_path, [img(50), img(150), img(150)])
    clock.now = 1.0
    rec.step()
    clock.now = 1.1  # inside min_interval_s
    assert rec.step() is None
    clock.now = 2.0
    assert rec.step() is not None


def test_prediction_is_stored(tmp_path: Path) -> None:
    rec, clock = make(tmp_path, [img(50)], guess(Screen.HOME, 0.7))
    clock.now = 1.0
    r = rec.step()
    assert r is not None and r.screen_pred == "home" and r.confidence == 0.7 and not r.queue


def test_low_confidence_or_unknown_is_queued(tmp_path: Path) -> None:
    rec, clock = make(tmp_path, [img(50)], guess(Screen.HOME, 0.1))
    clock.now = 1.0
    r = rec.step()
    assert r is not None and r.queue
    rec2, clock2 = make(tmp_path / "b", [img(60)], guess(Screen.UNKNOWN, 0.0))
    clock2.now = 1.0
    r2 = rec2.step()
    assert r2 is not None and r2.queue


def test_run_stops_when_asked(tmp_path: Path) -> None:
    rec, clock = make(tmp_path, [img(i * 20) for i in range(10)])
    calls = {"n": 0}

    def stop() -> bool:
        calls["n"] += 1
        clock.now += 1.0
        return calls["n"] > 4

    assert rec.run(minutes=10, stop=stop) == 4


def test_frame_type_is_passed_to_classifier(tmp_path: Path) -> None:
    seen = []

    def g(f: Frame) -> ScreenGuess:
        seen.append(f)
        return ScreenGuess(Screen.HOME, 0.9)

    rec, clock = make(tmp_path, [img(50)], g)
    clock.now = 1.0
    rec.step()
    assert isinstance(seen[0], Frame)


class GoneThenBack:
    """A device whose game closed: frames raise until `reconnect` is called (a relaunched game is a new window)."""

    def __init__(self, frames: list[np.ndarray]) -> None:
        self.inner = FakeDevice(frames, VP)
        self.connected = False
        self.reconnects = 0

    def frame(self) -> Frame:
        if not self.connected:
            raise GameUnavailable("the game window is gone")
        return self.inner.frame()

    def reconnect(self) -> None:
        self.reconnects += 1
        if self.reconnects >= 2:  # the first try: no window yet
            self.connected = True
        else:
            raise GameUnavailable("no game window yet")


def test_recording_carries_on_after_the_game_restarts(tmp_path: Path) -> None:
    # Live 2026-11-13: after a game restart the recorder sat "waiting for the game" for the rest of the session: its
    # capture was bound to the old window. It now reconnects, as the bot does.
    dev = GoneThenBack([img(i * 40) for i in range(4)])
    clock = Clock()
    rec = Recorder(
        dev,  # type: ignore[arg-type]
        Dataset(tmp_path),
        session="dev-a",
        split="dev",
        classify_fn=guess(Screen.CAREER_TURN, 0.8),
        clock=clock,
        sleep=lambda s: None,
        reconnect=dev.reconnect,
    )
    n = {"i": 0}

    def stop() -> bool:
        n["i"] += 1
        clock.now += 1.0
        return n["i"] > 8

    assert rec.run(minutes=10, stop=stop) >= 1 and dev.reconnects == 2
