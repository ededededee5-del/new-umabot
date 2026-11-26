"""The gift box and mission lists: the selected tab and Collect All live or greyed.

M7 dailies Task 3, live 2026-11-21.
"""

from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.core.geometry import Rect, Viewport
from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.missions import (
    MISSION_COLLECT,
    collect_all_enabled,
    green_share,
    mission_tab,
)

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "screens"
LIB = TemplateLibrary(ROOT / "assets" / "templates")
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))


def frame(folder: str, fid: str) -> Frame:
    return Frame(image=cv2.imread(str(FIX / folder / f"live-20261121-{fid}.png")), t=1.0, viewport=VP)


@pytest.mark.parametrize(
    "folder,fid,tab",
    [
        ("missions", "e80636248919", "daily"),
        ("missions", "28357a4fb9ba", "daily"),
        ("missions", "606bfea3b98e", "main"),
        ("missions", "866d25622e2f", "titles"),
        ("missions", "0498d0f535ec", "special"),
        ("event_missions", "2766f8def1b0", "daily"),
        ("event_missions", "281bbaff98e5", "limited"),
    ],
)
def test_mission_tab(folder: str, fid: str, tab: str) -> None:
    assert mission_tab(frame(folder, fid), LIB) == tab


@pytest.mark.parametrize(
    "folder,fid,live",
    [
        ("gift_box", "168d066e04ee", True),
        ("gift_box", "cc6950007216", False),  # "None": the box is empty, Collect All greyed
        ("missions", "e80636248919", True),
        ("missions", "28357a4fb9ba", False),  # Daily after its Collect All
        ("missions", "36d9a792a10f", False),  # Special: nothing to collect
        ("event_missions", "2766f8def1b0", True),
        ("event_missions", "2699ee512826", False),
    ],
)
def test_collect_all_enabled(folder: str, fid: str, live: bool) -> None:
    assert collect_all_enabled(frame(folder, fid), LIB) is live


def test_collect_all_greyed_on_the_empty_gift_box() -> None:  # plan Task 3
    assert collect_all_enabled(frame("gift_box", "cc6950007216"), LIB) is False


def test_mission_tab_is_unsure_off_the_mission_lists() -> None:
    home = Frame(image=cv2.imread(str(sorted((FIX / "home").glob("*.png"))[0])), t=1.0, viewport=VP)
    with pytest.raises(Unsure):
        mission_tab(home, LIB)
    with pytest.raises(Unsure):
        collect_all_enabled(home, LIB)


def test_a_half_green_button_is_unsure() -> None:
    # mid-animation: half the face green, half olive -> neither live nor greyed
    f = frame("missions", "e80636248919")
    img = f.image.copy()
    x, y, w, h = MISSION_COLLECT
    img[y : y + h, x + w // 2 : x + w] = (40, 90, 80)
    assert 0.1 <= green_share(img, MISSION_COLLECT) <= 0.5
    with pytest.raises(Unsure):
        collect_all_enabled(Frame(image=img, t=1.0, viewport=VP), LIB)


def test_green_share_bounds() -> None:
    assert green_share(np.zeros((50, 50, 3), np.uint8), (0, 0, 50, 50)) == 0.0
