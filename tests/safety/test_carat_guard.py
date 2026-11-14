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
    return [cv2.imread(str(p)) for p in sorted(x for x in (FIX / folder).glob("*.png") if not x.name.startswith("dev-a-"))]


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


LESSON_CONFIRMS = [
    ROOT / "tests" / "fixtures" / "dialogs" / "lesson_confirm" / "dev-a-c9006a449de8.png",  # a technique
    ROOT / "tests" / "fixtures" / "readers" / "lesson_confirm" / "dev-a-4aa9a49f7f93.png",  # a song
    ROOT / "tests" / "fixtures" / "readers" / "lesson_confirm" / "golden-b-ca5197fb0567.png",  # an energy lesson
]


@pytest.mark.slow
@pytest.mark.parametrize("path", LESSON_CONFIRMS, ids=lambda p: p.name)
def test_lesson_confirms_pass_the_real_guard(path):
    # M4.2 (GC-LESSON-06): a Learn confirm shows performance-point icons, never carats; the guard must let it through
    from umabot.vision.ocr import Ocr

    assert is_carat_dialog(cv2.imread(str(path)), LIB, Ocr()) is False


@pytest.mark.parametrize("text", ["PurchaseCarats", "Use50Carats?", "CARAT", "Spend 1carat"])
def test_carat_word_without_spaces_blocks(text):
    plain = np.full((1080, 1920, 3), 240, np.uint8)
    assert is_carat_dialog(plain, LIB, FakeOcr(text)) is True


def test_actor_confirm_on_carat_dialog_pauses_and_never_clicks():
    from umabot.actor import Actor, CaratBlocked
    from umabot.platform.input import DryRunMouse

    mouse = DryRunMouse()
    actor = Actor(mouse, LIB, FakeOcr(""))
    with pytest.raises(CaratBlocked):
        actor.confirm(_frames("carat_dialog")[0], (760, 152), "use")
    assert mouse.clicks == []


def test_actor_confirm_on_normal_screen_clicks():
    from umabot.actor import Actor
    from umabot.platform.input import DryRunMouse

    mouse = DryRunMouse()
    Actor(mouse, LIB, FakeOcr("")).confirm(_frames("career_turn")[0], (550, 850), "train")
    assert mouse.clicks == [((550, 850), "train")]
