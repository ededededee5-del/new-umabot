import random

import numpy as np

from umabot.core.config import InputConfig
from umabot.core.geometry import NormPoint, Rect, Viewport, ref_to_norm
from umabot.device.port import Frame
from umabot.device.steam.device import SteamDevice

FULL = Rect(left=0, top=0, width=1920, height=1080)
WINDOWED = Rect(left=250, top=137, width=1291, height=726)


class Win:
    def __init__(self) -> None:
        self.rect = FULL
        self.fg = True

    def client_rect(self) -> Rect:
        return self.rect

    def is_foreground(self) -> bool:
        return self.fg


class Cap:
    """Recalibrates like the real Capturer: the viewport follows the client rect on the next frame."""

    def __init__(self, win: Win) -> None:
        self.win = win
        self.viewport: Viewport | None = None
        self.frames = 0

    def frame(self) -> Frame:
        self.frames += 1
        r = self.win.rect
        self.viewport = Viewport(client=r, game=Rect(left=0, top=0, width=r.width, height=r.height))
        return Frame(image=np.zeros((r.height, r.width, 3), np.uint8), t=float(self.frames), viewport=self.viewport)


class Rec:
    def __init__(self) -> None:
        self.clicks: list[tuple[tuple[int, int], str]] = []
        self.presses: list[tuple[str, str]] = []

    def click(self, xy: tuple[int, int], label: str) -> None:
        self.clicks.append((xy, label))

    def press(self, key: str, label: str) -> None:
        self.presses.append((key, label))


def make(jitter: int = 0) -> tuple[SteamDevice, Win, Cap, Rec]:
    win = Win()
    cap = Cap(win)
    rec = Rec()
    return SteamDevice(win, cap, rec, InputConfig(jitter_px=jitter), rng=random.Random(1)), win, cap, rec


def test_click_maps_reference_point_full_screen() -> None:
    dev, _, _, rec = make()
    dev.frame()
    dev.click(ref_to_norm(555, 840), "training")
    assert rec.clicks == [((555, 840), "training")]


def test_click_maps_through_current_viewport() -> None:  # Review Focus 1
    dev, win, _, rec = make()
    dev.frame()
    dev.click(ref_to_norm(1000, 0), "a")
    win.rect = WINDOWED  # switched to windowed between clicks
    dev.click(ref_to_norm(1000, 0), "b")
    (x, y), _ = rec.clicks[-1]
    assert abs(x - 922) <= 1 and y == 137


def test_click_without_a_frame_yet_captures_one() -> None:
    dev, _, cap, rec = make()
    dev.click(NormPoint(x=0.5, y=0.5), "x")
    assert cap.frames == 1 and len(rec.clicks) == 1


def test_jitter_scales_with_the_viewport() -> None:
    dev, win, _, rec = make(jitter=4)
    win.rect = WINDOWED
    for _ in range(50):
        dev.click(ref_to_norm(1000, 540), "x")
    base_x = 250 + int(1000 / 1920 * 1291)
    assert all(abs(x - base_x) <= 3 for (x, _y), _ in rec.clicks)  # 4 ref px x 1291/1920 = 2.7 px
    assert len({xy for xy, _ in rec.clicks}) > 1


def test_is_foreground_comes_from_the_window() -> None:
    dev, win, _, _ = make()
    win.fg = False
    assert dev.is_foreground() is False


def test_key_goes_through_the_mouse_and_counts_as_an_input() -> None:
    dev, _, _, rec = make()
    assert dev.last_click_t is None
    dev.key("escape", "back")
    assert rec.presses == [("escape", "back")] and rec.clicks == [] and dev.last_click_t is not None
