"""The daily race's Runner Selection: the selected veteran's name (M7 dailies, live 2026-11-21)."""

from pathlib import Path

import cv2
import pytest

from umabot.core.geometry import Rect, Viewport
from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.ocr.rapid import Ocr
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.runner import read_runner_name

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "screens"
LIB = TemplateLibrary(ROOT / "assets" / "templates")
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))


def frame(path: Path) -> Frame:
    return Frame(image=cv2.imread(str(path)), t=1.0, viewport=VP)


@pytest.fixture(scope="module")
def ocr() -> Ocr:
    return Ocr()


@pytest.mark.slow
def test_runner_name_reads_kitasan_black(ocr: Ocr) -> None:
    # the owner's pick (8,923-rated Kitasan Black) on datasets/dailies-20261121 550c0cf9b93c
    assert (
        read_runner_name(frame(FIX / "runner_select" / "live-20261121-550c0cf9b93c.png"), ocr, LIB) == "Kitasan Black"
    )


@pytest.mark.slow
def test_runner_name_reads_the_games_default(ocr: Ocr) -> None:
    # the game's own selection on the first visit: a G-rank Gold Ship ("Make Debut" above the name is left out)
    assert read_runner_name(frame(FIX / "runner_select" / "live-20261121-08bd79ad0826.png"), ocr, LIB) == "Gold Ship"


@pytest.mark.slow
def test_runner_name_is_unsure_off_the_runner_screen(ocr: Ocr) -> None:
    home = sorted((FIX / "home").glob("*.png"))[0]
    with pytest.raises(Unsure):
        read_runner_name(frame(home), ocr, LIB)
