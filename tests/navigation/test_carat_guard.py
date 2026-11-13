# Ported from the first build (tests/safety/test_carat_guard.py) onto Frame + the new guard.
from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.core.geometry import Rect, Viewport
from umabot.device.port import Frame
from umabot.navigation.carat_guard import carat_dialog, carat_visible
from umabot.perception.match.templates import TemplateLibrary

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "screens"
LIB = TemplateLibrary(ROOT / "assets" / "templates")
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))


class FakeOcr:
    def __init__(self, text: str = "") -> None:
        self.text = text
        self.calls = 0

    def read_text(self, img: np.ndarray, box: tuple[int, int, int, int] | None = None, multiline: bool = False) -> str:
        self.calls += 1
        return self.text


def frame(img: np.ndarray) -> Frame:
    return Frame(image=img, t=1.0, viewport=VP)


def frames(folder: str) -> list[np.ndarray]:
    return [cv2.imread(str(p)) for p in sorted((FIX / folder).glob("*.png"))]


PLAIN = np.full((1080, 1920, 3), 240, np.uint8)


@pytest.mark.parametrize("img", frames("carat_dialog"))
def test_carat_dialog_fixtures_are_caught(img: np.ndarray) -> None:
    assert carat_visible(frame(img), LIB) and carat_dialog(frame(img), LIB, FakeOcr())


NON_CARAT = [p.name for p in sorted(FIX.iterdir()) if p.is_dir() and p.name != "carat_dialog"]


@pytest.mark.parametrize("folder", NON_CARAT)
def test_normal_screens_pass(folder: str) -> None:
    for img in frames(folder):
        assert not carat_dialog(frame(img), LIB, FakeOcr(""))


@pytest.mark.parametrize("text", ["Spend 50 Carats to continue?", "PurchaseCarats", "Use50Carats?", "CARAT"])
def test_carat_word_blocks(text: str) -> None:
    assert carat_dialog(frame(PLAIN), LIB, FakeOcr(text)) is True


def test_rival_named_jewel_is_not_a_carat() -> None:
    assert carat_dialog(frame(PLAIN), LIB, FakeOcr("Jewel Princess finished 2nd")) is False


def test_icon_match_skips_ocr() -> None:
    ocr = FakeOcr("")
    assert carat_dialog(frame(frames("carat_dialog")[0]), LIB, ocr) is True
    assert ocr.calls == 0


def test_smaller_frames_are_scaled_before_matching() -> None:
    small = cv2.resize(frames("carat_dialog")[0], (1291, 726), interpolation=cv2.INTER_AREA)
    assert carat_visible(frame(small), LIB)


@pytest.mark.slow
def test_real_ocr_catches_carats_word_when_icon_hidden() -> None:
    from umabot.perception.ocr.rapid import Ocr

    img = frames("carat_dialog")[0].copy()
    img[110:200, 280:370] = 255  # paint over the carat icon
    assert not carat_visible(frame(img), LIB)
    assert carat_dialog(frame(img), LIB, Ocr()) is True
