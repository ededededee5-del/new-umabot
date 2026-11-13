from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.core.geometry import NormPoint, Rect, Viewport, ref_to_norm
from umabot.device.fake import FakeDevice
from umabot.navigation.actor import Actor
from umabot.navigation.carat_guard import CaratBlocked
from umabot.perception.match.templates import TemplateLibrary

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "screens"
LIB = TemplateLibrary(ROOT / "assets" / "templates")
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))
CARAT = cv2.imread(str(sorted((FIX / "carat_dialog").glob("*.png"))[0]))
TURN = cv2.imread(str(sorted((FIX / "career_turn").glob("*.png"))[0]))


class FakeOcr:
    def __init__(self, text: str = "") -> None:
        self.text = text

    def read_text(self, img: np.ndarray, box: tuple[int, int, int, int] | None = None, multiline: bool = False) -> str:
        return self.text


def actor(dev: FakeDevice, text: str = "") -> Actor:
    return Actor(dev, LIB, FakeOcr(text), log=lambda s: None)


def test_tap_refused_on_carat_dialog() -> None:  # Review Focus 4
    dev = FakeDevice([CARAT], VP)
    with pytest.raises(CaratBlocked):
        actor(dev).tap(ref_to_norm(553, 642), "advance")
    assert dev.clicks == []


def test_confirm_refused_on_carat_word() -> None:
    dev = FakeDevice([np.full((1080, 1920, 3), 240, np.uint8)], VP)
    with pytest.raises(CaratBlocked):
        actor(dev, "Use 50 Carats").confirm(ref_to_norm(760, 152), "use")
    assert dev.clicks == []


def test_actor_uses_a_fresh_frame() -> None:
    dev = FakeDevice([TURN, CARAT], VP)
    dev.frame()  # the caller looked at the turn screen; a carat dialog has opened since
    with pytest.raises(CaratBlocked):
        actor(dev).tap(NormPoint(x=0.5, y=0.5), "x")
    assert dev.clicks == []


def test_tap_clicks_normal_screen() -> None:
    dev = FakeDevice([TURN], VP)
    p = ref_to_norm(555, 840)
    actor(dev).tap(p, "training")
    assert dev.clicks == [(p, "training")]


def test_confirm_clicks_normal_screen() -> None:
    dev = FakeDevice([TURN], VP)
    p = ref_to_norm(350, 840)
    actor(dev).confirm(p, "rest")
    assert dev.clicks == [(p, "rest")]
