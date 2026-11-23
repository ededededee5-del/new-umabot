"""The race list reader (M4.1 Task 11). Frames: tests/fixtures/readers/race_list/ and screens/race_list/ (dev frames
whose labels are in the dataset: fans, race, grade, rows, goal, locked; `settled: 0` frames must be refused)."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.core.geometry import Rect, Viewport
from umabot.core.state import RaceListRead, RaceRow
from umabot.device.port import Frame
from umabot.perception.bench import race_list_fields
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.ocr.rapid import Ocr
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.race_list import RACE_ROW_STEP, read_race_list

ROOT = Path(__file__).resolve().parents[2]
FX = ROOT / "tests" / "fixtures"
LIB = TemplateLibrary(ROOT / "assets" / "templates")
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))

KYOTO = "screens/race_list/golden-b-51f5615aca40.png"
OCR = Ocr()


def fx(name: str) -> Frame:
    img = cv2.imread(str(FX / name))
    assert img is not None, name
    return Frame(image=img, t=1.0, viewport=VP)


def row(**kw: object) -> RaceRow:
    base: dict[str, object] = {
        "grade": "G2",
        "surface": "turf",
        "distance_m": 2200,
        "distance": "medium",
        "fans_reward": 5400,
        "selected": True,
        "y": 660,
    }
    base.update(kw)
    return RaceRow.model_validate(base)


# --- the types ------------------------------------------------------------------------------------------------------


def test_race_list_needs_exactly_one_selected_row() -> None:
    two = (row(), row(y=789))
    none = (row(selected=False), row(selected=False, y=789))
    for rows in (two, none, ()):
        with pytest.raises(ValueError, match="selected"):
            RaceListRead(fans=100, selected_name="", rows=rows)
    ok = RaceListRead(fans=100, selected_name="", rows=(row(), row(selected=False, y=789)))
    assert ok.selected_row == ok.rows[0]


def test_race_row_checks_its_course_against_the_metres() -> None:
    with pytest.raises(ValueError, match="distance"):
        row(distance_m=2200, distance="sprint")
    with pytest.raises(ValueError, match="distance"):
        row(distance_m=900, distance="sprint")
    with pytest.raises(ValueError, match="distance"):
        row(distance_m=3700, distance="long")
    assert row(distance_m=2400, distance="medium").distance == "medium"
    assert row(distance_m=2500, distance="long").distance == "long"


def test_fans_range() -> None:
    with pytest.raises(ValueError, match="fans"):
        RaceListRead(fans=2_000_001, selected_name="", rows=(row(),))


def test_race_list_fields_spell_the_dataset_labels() -> None:  # no OCR
    r = RaceListRead(
        fans=33639,
        selected_name="",
        rows=(row(), row(grade="G1", distance_m=1600, distance="mile", fans_reward=10500, selected=False, y=789)),
        locked_rows=0,
    )
    assert race_list_fields(r) == {
        "fans": 33639,
        "grade": "G2",
        "rows": "G2:turf:2200:5400*|G1:turf:1600:10500",
        "goal": 0,
        "locked": 0,
    }


# --- the reader on real frames (the OCR model loads: slow) ------------------------------------------------------------


@pytest.mark.slow
def test_reads_the_kyoto_list() -> None:  # golden-b 51f5615aca40
    r = read_race_list(fx(KYOTO), OCR, LIB, read_name=True)
    assert r.fans == 33639 and r.selected_name == "Kyoto Shimbun Hai"
    assert [(x.grade, x.distance_m, x.fans_reward, x.selected) for x in r.rows] == [
        ("G2", 2200, 5400, True),
        ("G1", 1600, 10500, False),
    ]
    assert r.rows[1].y - r.rows[0].y == RACE_ROW_STEP
    assert r.locked_rows == 0 and not r.selected_row.goal


# frame -> its labels (the dataset's `fans`, `grade`, `rows`, `goal`, `locked` as bench.race_list_fields spells them)
LABELLED = {
    "screens/race_list/dev-a-864c3dbbe5eb.png": (1, "Debut", "Debut:turf:1200:700*", 1, 0),  # Make Debut, Goal ribbon
    "screens/race_list/dev-a-cc43e16e06dd.png": (1128, "OP", "OP:turf:1600:1600*|G3:turf:1200:3100", 0, 0),
    "readers/race_list/dev-a-bb57f3f73eda.png": (1128, "G1", "G1:turf:1600:7000*", 1, 1),  # other row locked
    "readers/race_list/dev-d-e2fdcafbbcfb.png": (153567, "EX", "EX:turf:1600:7000*", 1, 0),  # URA Finale
    "readers/race_list/golden-b-b1ffadf7ae36.png": (6006, "OP", "OP:dirt:1600:1900*|OP:turf:2200:2000", 0, 0),
    "readers/race_list/golden-b-b45269ab2cf3.png": (6006, "G2", "G2:turf:1800:5400*", 1, 1),
    "readers/race_list/golden-b-fcf52b611d7a.png": (73986, "G2", "G2:turf:3600:6200*|G1:dirt:1800:10000", 0, 0),
    "readers/race_list/golden-d-3782439cfc25.png": (4066, "G3", "OP:turf:1800:1600|G3:turf:1800:3100*", 0, 0),
    "readers/race_list/golden-e-d74e19560c31.png": (9846, "OP", "OP:turf:2600:2400*|G2:turf:1200:5900", 0, 0),
    "readers/race_list/golden-f-c576e909788d.png": (169285, "G1", "G1:turf:2400:30000*", 1, 1),
    "readers/race_list/golden-f-7e19e770a6d9.png": (294656, "EX", "EX:turf:2200:10000*", 1, 0),
    KYOTO: (33639, "G2", "G2:turf:2200:5400*|G1:turf:1600:10500", 0, 0),
    # live 2026-11-22: Tosen Jordan's checkered outfit behind the fans bar; the plain read lost the "1" ('Fans', 0.87)
    "readers/race_list/laptop-20261122-094133-tosen-jordan.png": (1, "Debut", "Debut:turf:2000:700*", 1, 0),
    # live 2026-11-22: a Pre-OP race (orange badge, "Pre-OP"); the reader knew only OP and EX for that colour
    "readers/race_list/laptop-20261122-182418-pre-op.png": (
        1375,
        "Pre-OP",
        "Pre-OP:turf:2000:1000*|G2:turf:1400:3800",
        0,
        0,
    ),
}


@pytest.mark.slow
@pytest.mark.parametrize("name", sorted(LABELLED))
def test_reads_the_labelled_frames(name: str) -> None:
    fans, grade, rows, goal, locked = LABELLED[name]
    got = race_list_fields(read_race_list(fx(name), OCR, LIB))
    assert got == {"fans": fans, "grade": grade, "rows": rows, "goal": goal, "locked": locked}


@pytest.mark.slow
@pytest.mark.parametrize(
    "name",
    [
        "readers/race_list/golden-b-b9a1debc061d.png",  # the Enter race? dialog fading in over the list
        "readers/race_list/golden-c-ff17396b50dc.png",  # the list fading in
        "readers/race_list/golden-b-560c30ef610b.png",  # confetti over row 2's fans ("+10,500" reads as 40,500)
    ],
)
def test_moving_frames_are_refused(name: str) -> None:
    with pytest.raises(Unsure):
        read_race_list(fx(name), OCR, LIB)


@pytest.mark.slow
def test_two_selected_rows_are_refused() -> None:  # validator: exactly one selected row, otherwise Unsure
    f = fx(KYOTO)
    img = f.image.copy()
    donor = img[594:614, 268:292].copy()  # the green corner bracket of the selected row
    img[594 + RACE_ROW_STEP : 614 + RACE_ROW_STEP, 268:292] = donor
    with pytest.raises(Unsure, match="selected"):
        read_race_list(Frame(image=img, t=1.0, viewport=VP), OCR, LIB)


@pytest.mark.slow
def test_a_list_without_its_race_button_is_refused() -> None:
    img = np.full((1080, 1920, 3), 255, np.uint8)
    with pytest.raises(Unsure):
        read_race_list(Frame(image=img, t=1.0, viewport=VP), OCR, LIB)


def test_race_row_template_finds_each_row() -> None:  # no OCR: the graph taps the n-th match from the top
    hits = sorted(LIB.find_all(fx(KYOTO).image, "race_row"), key=lambda m: m.box[1])
    assert [m.box[1] for m in hits] == [660, 660 + RACE_ROW_STEP]
