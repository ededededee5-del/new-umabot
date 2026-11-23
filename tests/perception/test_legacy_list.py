"""The Set up build picker's readers on the laptop's Legacy Select frames (2026-11-22). Expected values come from the
packets: the owner's veterans by (create_time, card id) are ids 2, 4, 1, 3 (row 0 after Remove), then 5 (Haru Urara,
badged Trainee), 6, 7, 14, 18."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.core.geometry import Rect, Viewport
from umabot.device.port import Frame
from umabot.perception.ocr.rapid import Ocr
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.legacy_list import (
    CellLabel,
    ListBar,
    at_top,
    bar,
    cell_label,
    list_tab,
    selected_col,
    slot_filled,
)

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "screens"
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))
TOP = "legacy_list/laptop-20261122-211905-top-asc.png"
ROW1 = "legacy_list/laptop-20261122-211736-row1.png"
ROW1_SEL = "legacy_list/laptop-20261122-211801-row1-selected.png"
TOP_SEL = "legacy_list/laptop-20261122-211911-top-selected.png"
DESC = "legacy_list/laptop-20261122-211807-desc.png"
GUESTS = "legacy_list/laptop-20261122-210344-guests.png"
GUEST_SEL = "legacy_list/laptop-20261122-210355-guest-selected-redacted.png"  # the lender's name blacked out
FILLED = "legacy_select/laptop-20261122-211917-slot1-filled.png"
EMPTY = "legacy_select/laptop-20261122-211839-empty.png"


def fx(rel: str) -> Frame:
    img = cv2.imread(str(FIX / rel))
    assert img is not None, rel
    return Frame(image=img, t=1.0, viewport=VP)


@pytest.fixture(scope="module")
def ocr() -> Ocr:
    return Ocr()


def test_cell_labels_row_zero_at_the_top(ocr: Ocr) -> None:
    f = fx(TOP)
    assert [cell_label(f, c, ocr) for c in (1, 2, 3, 4)] == [
        CellLabel(("stamina", 1), ("long", 1), False),  # id 2 Gold Ship
        CellLabel(("power", 1), ("mile", 1), False),  # id 4
        CellLabel(("wit", 1), ("pace", 1), False),  # id 1
        CellLabel(("speed", 1), ("sprint", 1), False),  # id 3
    ]


def test_cell_labels_after_one_drag(ocr: Ocr) -> None:
    f = fx(ROW1)
    assert cell_label(f, 0, ocr).marked  # id 5, Haru Urara: the trainee's own character
    assert cell_label(f, 1, ocr) == CellLabel(("speed", 1), ("medium", 1), False)  # id 6
    assert cell_label(f, 2, ocr) == CellLabel(("speed", 1), ("turf", 1), False)  # id 7
    assert cell_label(f, 3, ocr) == CellLabel(("speed", 1), ("turf", 2), False)  # id 14
    assert cell_label(f, 4, ocr) == CellLabel(("guts", 1), ("long", 2), False)  # id 18


def test_guest_cell_labels(ocr: Ocr) -> None:
    # guests by create_time: PWR3 LATE1 (2025-10-11), STA2 LATE3, WIT2 END3, PWR2 FRNT3
    f = fx(GUESTS)
    assert cell_label(f, 1, ocr) == CellLabel(("power", 3), ("late", 1), False)
    assert cell_label(f, 2, ocr) == CellLabel(("stamina", 2), ("late", 3), False)
    assert cell_label(f, 3, ocr) == CellLabel(("wit", 2), ("end", 3), False)
    assert cell_label(f, 4, ocr) == CellLabel(("power", 2), ("front", 3), False)


def test_selected_col() -> None:
    assert selected_col(fx(TOP)) is None
    assert selected_col(fx(TOP_SEL)) == 1
    assert selected_col(fx(ROW1)) is None
    assert selected_col(fx(ROW1_SEL)) == 1


def test_list_tab() -> None:
    assert list_tab(fx(TOP)) == "veteran"
    assert list_tab(fx(GUESTS)) == "guests"


def test_at_top(ocr: Ocr) -> None:
    assert at_top(fx(TOP), ocr) and at_top(fx(DESC), ocr)
    assert not at_top(fx(ROW1), ocr)


def test_bar_reads_off_date_asc(ocr: Ocr) -> None:
    assert bar(fx(TOP), ocr) == ListBar(filters_on=False, sort="date acquired", ascending=True)
    assert bar(fx(DESC), ocr).ascending is False


def test_slot_filled() -> None:
    assert slot_filled(fx(FILLED), 1) and not slot_filled(fx(FILLED), 2)
    assert not slot_filled(fx(EMPTY), 1) and not slot_filled(fx(EMPTY), 2)


def test_unreadable_cell_is_unsure(ocr: Ocr) -> None:
    blank = Frame(image=np.full((1080, 1920, 3), 255, np.uint8), t=1.0, viewport=VP)
    with pytest.raises(Unsure):
        cell_label(blank, 1, ocr)


def test_a_selected_guest_cell() -> None:
    # live 2026-11-22 22:5x: a guest's three badges (with UNIQ) cover the selection's lower-left arc, so the picker
    # saw no selection and fell back
    assert selected_col(fx(GUEST_SEL)) == 1
