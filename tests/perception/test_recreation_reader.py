"""Recreation's partner picker: its rows read from real frames (tests/fixtures/screens/recreation_picker/)."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.core.geometry import Rect, Viewport
from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.recreation import (
    ROW_TAPS,
    PartnerRow,
    RecreationPickerRead,
    read_recreation_picker,
)

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "screens" / "recreation_picker"
LIB = TemplateLibrary(ROOT / "assets" / "templates")
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))


def load(name: str) -> np.ndarray:
    img = cv2.imread(str(FIX / f"{name}.png"))
    assert img is not None, name
    return img


def read(img: np.ndarray) -> RecreationPickerRead:
    return read_recreation_picker(Frame(image=img, t=1.0, viewport=VP), LIB)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        # the owner's Kitasan Black (golden-e, golden-f): Riko Kashimoto, Light Hello, then her own row
        (
            "golden-e-13f4abc196b8",
            RecreationPickerRead(partners=(PartnerRow(1, False), PartnerRow(2, False)), trainee=3),
        ),
        (
            "golden-f-9681b18c5ff2",
            RecreationPickerRead(partners=(PartnerRow(1, False), PartnerRow(2, False)), trainee=3),
        ),
        # AkiraVD/uma-autoplay (MIT): one friend row, then the trainee; a spent chain is greyed, "Event Complete!"
        ("akiravd-panel_riko_step3", RecreationPickerRead(partners=(PartnerRow(1, False),), trainee=2)),
        ("akiravd-panel_light_hello_complete", RecreationPickerRead(partners=(PartnerRow(1, True),), trainee=2)),
    ],
)
def test_rows_are_read(name: str, expected: RecreationPickerRead) -> None:
    assert read(load(name)) == expected


def test_row_taps_land_inside_their_rows() -> None:
    # the old UmaBot tapped (552, 370) for the first row; AkiraVD 30 px above the label's centre: the same point
    assert ROW_TAPS[0] == (552, 370)
    assert [y for _, y in ROW_TAPS] == [370, 492, 614]


def test_no_trainee_row_is_unsure() -> None:
    img = load("golden-e-13f4abc196b8")
    img[600:640, 640:820] = 255
    with pytest.raises(Unsure):
        read(img)


def test_a_spent_pill_off_any_friend_row_is_unsure() -> None:
    img = load("akiravd-panel_light_hello_complete")
    img[385:415, 420:560] = 255  # its "Event Progress" gone: the pink pill belongs to no row
    with pytest.raises(Unsure):
        read(img)


def test_rows_off_the_slots_are_unsure() -> None:
    img = load("akiravd-panel_riko_step3")
    shifted = img.copy()
    shifted[340:700] = img[300:660]  # the list 40 px lower than any recorded frame (scrolled, or another layout)
    with pytest.raises(Unsure):
        read(shifted)
