from collections.abc import Callable

import numpy as np
import pytest

from umabot.core.config import CaptureConfig
from umabot.core.geometry import Rect
from umabot.device.port import GameHung, GameUnavailable
from umabot.device.steam.capture import Capturer, crop_client

CFG = CaptureConfig()  # stale_after_ms = 1500


def textured(h: int, w: int, seed: int = 0) -> np.ndarray:
    return np.random.default_rng(seed).integers(40, 255, size=(h, w, 3), dtype=np.uint8)


class FakeWin:
    def __init__(self, rect: Rect, minimised: bool = False, hung: bool = False) -> None:
        self.rect = rect
        self.minimised = minimised
        self.hung = hung

    def is_minimised(self) -> bool:
        return self.minimised

    def is_hung(self) -> bool:
        return self.hung

    def client_rect(self) -> Rect:
        return self.rect


class Src:
    def __init__(self, img: np.ndarray | None, t: float, fail: bool = False) -> None:
        self.img, self.t, self.fail, self.calls = img, t, fail, 0

    def grab(self) -> tuple[np.ndarray, float]:
        self.calls += 1
        if self.fail or self.img is None:
            raise RuntimeError("source broke")
        return self.img, self.t


FULL = Rect(left=0, top=0, width=1920, height=1080)


def make(
    primary: Src,
    fallback: Src,
    rect: Rect = FULL,
    now: float = 10.0,
    minimised: bool = False,
    hung: bool = False,
) -> tuple[Capturer, list[str], Callable[[float], None]]:
    lines: list[str] = []
    clock = {"now": now}

    def set_now(v: float) -> None:
        clock["now"] = v

    win = FakeWin(rect, minimised, hung)
    cap = Capturer(win, primary, fallback, CFG, clock=lambda: clock["now"], log=lines.append)
    return cap, lines, set_now


def test_a_hung_game_is_unavailable_without_printwindow() -> None:
    # live 2026-11-17 18:53: the game stopped responding; PrintWindow sends it a paint message and blocked the bot for
    # minutes. A hung window raises GameUnavailable instead, so recovery restarts the game.
    a, b = textured(1080, 1920, 1), textured(1080, 1920, 2)
    fallback = Src(b, 10.0)
    cap, _, _ = make(Src(a, 8.0), fallback, hung=True)  # the primary is stale (a hung game draws nothing new)
    with pytest.raises(GameHung, match="not responding"):
        cap.frame()
    assert fallback.calls == 0


def test_uses_primary_when_fresh() -> None:
    a, b = textured(1080, 1920, 1), textured(1080, 1920, 2)
    cap, _, _ = make(Src(a, 9.9), Src(b, 10.0))
    f = cap.frame()
    assert np.array_equal(f.image, a) and f.t == 9.9 and f.viewport.game == FULL


def test_stale_primary_falls_back() -> None:
    a, b = textured(1080, 1920, 1), textured(1080, 1920, 2)
    cap, lines, _ = make(Src(a, 8.0), Src(b, 10.0))  # 2.0 s old > 1.5 s
    f = cap.frame()
    assert np.array_equal(f.image, b)
    assert any("capture fallback" in ln for ln in lines)


def test_both_stale_raises_game_unavailable() -> None:
    a = textured(1080, 1920)
    cap, _, _ = make(Src(a, 5.0), Src(a, 5.0))
    with pytest.raises(GameUnavailable):
        cap.frame()


def test_blank_frame_falls_back() -> None:
    b = textured(1080, 1920, 2)
    cap, _, _ = make(Src(np.zeros((1080, 1920, 3), np.uint8), 10.0), Src(b, 10.0))
    assert np.array_equal(cap.frame().image, b)


def test_broken_primary_falls_back() -> None:
    b = textured(1080, 1920, 2)
    cap, _, _ = make(Src(None, 0.0, fail=True), Src(b, 10.0))
    assert np.array_equal(cap.frame().image, b)


def test_wrong_size_frame_falls_back() -> None:  # WGC can lag one frame behind a resize
    b = textured(1080, 1920, 2)
    cap, _, _ = make(Src(textured(726, 1291), 10.0), Src(b, 10.0))
    assert np.array_equal(cap.frame().image, b)


def test_minimised_raises() -> None:
    a = textured(1080, 1920)
    cap, _, _ = make(Src(a, 10.0), Src(a, 10.0), minimised=True)
    with pytest.raises(GameUnavailable):
        cap.frame()


def test_client_resize_recalibrates() -> None:
    win = FakeWin(FULL)
    src = Src(textured(1080, 1920), 10.0)
    cap = Capturer(win, src, Src(None, 0.0, fail=True), CFG, clock=lambda: 10.0, log=lambda s: None)
    assert cap.frame().viewport.game.width == 1920
    win.rect = Rect(left=250, top=137, width=1291, height=726)
    src.img = textured(726, 1291)
    vp = cap.frame().viewport
    assert vp.client == win.rect and vp.game == Rect(left=0, top=0, width=1291, height=726)


def test_frame_is_cropped_to_the_game() -> None:
    img = np.zeros((1200, 1920, 3), np.uint8)
    img[60:1140] = textured(1080, 1920)
    rect = Rect(left=0, top=0, width=1920, height=1200)
    cap, _, _ = make(Src(img, 10.0), Src(None, 0.0, fail=True), rect=rect)
    assert cap.frame().image.shape == (1080, 1920, 3)


def test_crop_client_removes_window_frame() -> None:
    img = np.zeros((800, 1000, 3), np.uint8)
    img[31 : 31 + 600, 8 : 8 + 900] = 7
    out = crop_client(img, (8, 31), 900, 600)
    assert out.shape == (600, 900, 3) and int(out.min()) == 7
