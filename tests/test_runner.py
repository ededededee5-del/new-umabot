from pathlib import Path

import cv2
import numpy as np

from umabot.config import Settings
from umabot.platform.input import DryRunMouse, StopRequested
from umabot.runner import Runner
from umabot.screens.ids import ScreenId
from umabot.vision.templates import TemplateLibrary

ROOT = Path(__file__).resolve().parents[1]
LIB = TemplateLibrary(ROOT / "assets" / "templates")
CAREER = cv2.imread(str(sorted((ROOT / "tests/fixtures/screens/career_turn").glob("*.png"))[0]))


class FakeCapturer:
    def __init__(self, frames):
        self.frames = frames
        self.i = 0

    def frame(self):
        f = self.frames[min(self.i, len(self.frames) - 1)] if isinstance(self.frames, list) else self.frames()
        self.i += 1
        return f


class FakeClock:
    def __init__(self, step=1.0):
        self.t = 0.0
        self.step = step

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += self.step


class Keys:
    def __init__(self, stop_after=None):
        self.n = 0
        self.stop_after = stop_after

    def check(self):
        self.n += 1
        if self.stop_after is not None and self.n > self.stop_after:
            raise StopRequested("stop key")


def make(capturer, tmp_path, controls=None, clock=None, mouse=None, lines=None):
    clock = clock or FakeClock()
    return Runner(capturer, LIB, ocr=None, mouse=mouse or DryRunMouse(), controls=controls or Keys(),
                  settings=Settings(stall_seconds=60.0, captures_dir=str(tmp_path)),
                  clock=clock, sleep=clock.sleep, log=(lines.append if lines is not None else lambda s: None))


def test_step_detects_and_logs(tmp_path):
    lines = []
    r = make(FakeCapturer([CAREER]), tmp_path, lines=lines)
    assert r.step() is ScreenId.CAREER_TURN
    assert "career_turn" in lines[0]


def test_stall_pauses_and_saves(tmp_path):
    r = make(FakeCapturer([CAREER]), tmp_path, clock=FakeClock(step=1.0))
    assert r.run(max_steps=200) == "stall"
    saved = list((tmp_path / "stall").glob("*.png"))
    assert len(saved) == 1


def test_changing_frames_do_not_stall(tmp_path):
    rng = np.random.default_rng(0)
    frames = lambda: rng.integers(0, 255, (1080, 1920, 3), dtype=np.uint8)  # noqa: E731
    r = make(FakeCapturer(frames), tmp_path)
    r.unknown_seconds = 1e9
    assert r.run(max_steps=30) == "max_steps"


def test_unknown_streak_stops(tmp_path):
    rng = np.random.default_rng(1)
    frames = lambda: rng.integers(0, 255, (1080, 1920, 3), dtype=np.uint8)  # noqa: E731
    clock = FakeClock(step=5.0)
    r = make(FakeCapturer(frames), tmp_path, clock=clock)
    assert r.run(max_steps=50) == "unknown_screen"
    assert len(list((tmp_path / "unknown").glob("*.png"))) == 1
    assert 30.0 <= clock.t <= 40.0  # stops after ~30 s of unknown screens, not after N frames


def test_short_unknown_stretch_is_tolerated(tmp_path):
    rng = np.random.default_rng(3)
    noise = [rng.integers(0, 255, (1080, 1920, 3), dtype=np.uint8) for _ in range(5)]
    frames = noise + [CAREER] + noise  # a 5 s loading screen, a known screen, another loading screen
    r = make(FakeCapturer(frames), tmp_path, clock=FakeClock(step=1.0))
    assert r.run(max_steps=11) == "max_steps"


def test_stop_key_ends_run(tmp_path):
    r = make(FakeCapturer([CAREER]), tmp_path, controls=Keys(stop_after=3))
    assert r.run(max_steps=50) == "stopped"


def test_runner_never_clicks(tmp_path):
    mouse = DryRunMouse()
    rng = np.random.default_rng(2)
    frames = [CAREER] + [rng.integers(0, 255, (1080, 1920, 3), dtype=np.uint8) for _ in range(3)]
    r = make(FakeCapturer(frames * 5), tmp_path, mouse=mouse)
    r.run(max_steps=20)
    assert mouse.clicks == []


def test_game_unavailable_ends_run_cleanly(tmp_path):
    from umabot.platform.capture import GameUnavailable

    class Gone:
        n = 0

        def frame(self):
            self.n += 1
            if self.n > 2:
                raise GameUnavailable("minimised")
            return CAREER

    r = make(Gone(), tmp_path)
    assert r.run(max_steps=10) == "game_unavailable"
    assert len(list((tmp_path / "error").glob("*.png"))) == 1


def test_unexpected_error_ends_run_and_saves_frame(tmp_path):
    class Boom:
        n = 0

        def frame(self):
            self.n += 1
            if self.n > 1:
                raise ValueError("bad")
            return CAREER

    r = make(Boom(), tmp_path)
    assert r.run(max_steps=10) == "error"
    assert len(list((tmp_path / "error").glob("*.png"))) == 1
