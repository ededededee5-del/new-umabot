from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.safety.carat_guard import guard_click, is_carat_dialog
from umabot.vision.templates import TemplateLibrary

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "screens"
LIB = TemplateLibrary(ROOT / "assets" / "templates")


class FakeOcr:
    def __init__(self, text=""):
        self.text = text
        self.calls = 0

    def read_text(self, img, box=None, multiline=False):
        self.calls += 1
        return self.text


def _frames(folder):
    return [cv2.imread(str(p)) for p in sorted((FIX / folder).glob("*.png"))]


@pytest.mark.parametrize("frame", _frames("carat_dialog"))
def test_guard_overrides_confirm_on_carat_dialog(frame):
    assert guard_click(frame, "confirm", LIB, FakeOcr()) == "cancel"


NON_CARAT = [p for p in sorted(FIX.iterdir()) if p.is_dir() and p.name != "carat_dialog"]


@pytest.mark.parametrize("folder", NON_CARAT, ids=lambda p: p.name)
def test_guard_passes_normal_screens(folder):
    for frame in _frames(folder.name):
        assert guard_click(frame, "confirm", LIB, FakeOcr("")) == "confirm"


def test_carat_word_in_dialog_text_blocks():
    plain = np.full((1080, 1920, 3), 240, np.uint8)
    assert is_carat_dialog(plain, LIB, FakeOcr("Spend 50 Carats to continue?")) is True
    assert guard_click(plain, "ok", LIB, FakeOcr("Use 1 carat")) == "cancel"


def test_rival_named_jewel_is_not_a_carat():
    plain = np.full((1080, 1920, 3), 240, np.uint8)
    assert is_carat_dialog(plain, LIB, FakeOcr("Jewel Princess finished 2nd")) is False


def test_icon_match_skips_ocr():
    ocr = FakeOcr("")
    assert is_carat_dialog(_frames("carat_dialog")[0], LIB, ocr) is True
    assert ocr.calls == 0


@pytest.mark.slow
def test_real_ocr_catches_carats_word_when_icon_hidden():
    from umabot.vision.ocr import Ocr

    frame = _frames("carat_dialog")[0].copy()
    frame[110:200, 280:370] = 255  # paint over the carat icon
    assert LIB.find(frame, "carat_icon") is None
    assert is_carat_dialog(frame, LIB, Ocr()) is True
