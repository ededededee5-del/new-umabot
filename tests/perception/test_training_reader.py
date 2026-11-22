from collections.abc import Sequence
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pytest

from umabot.core.geometry import Rect, Viewport
from umabot.core.state import STATS
from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.ocr.rapid import Box, Ocr
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.training import (
    FACILITY_PTS,
    banner_glyphs,
    bond_colour,
    facility_fields,
    hinted_facilities,
    number_fonts,
    read_bonds,
    read_facility,
    read_selected,
)

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "screens" / "training_preview"
LIB = TemplateLibrary(ROOT / "assets" / "templates")
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))


def frame(img: np.ndarray) -> Frame:
    return Frame(image=img, t=1.0, viewport=VP)


def load(name: str) -> np.ndarray:
    img = cv2.imread(str(FIX / name))
    assert img is not None, name
    return img


def gains(**kw: int) -> dict[str, int]:
    return {**dict.fromkeys((*STATS, "sp"), 0), **kw}


# Values read by eye off each frame (see docs/milestones/r-m2-data.md).
CASES: dict[str, dict[str, Any]] = {
    "fs-20261112-195143-760.png": {
        "facility": "speed",
        "level": 1,
        "gains": gains(speed=10, power=4, sp=5),
        "failure": 0,
        "performance_gain": {"da": 11},
        "bonds": ("blue",),
        "hints": 0,
        "hinted": frozenset(),
    },
    "dev-a-21cd08.png": {
        "facility": "wit",
        "level": 2,
        "gains": gains(speed=4, wit=10, sp=6),
        "failure": 0,
        "performance_gain": {"da": 7},
        "bonds": ("blue",),
        "hints": 1,
        "hinted": frozenset({"wit"}),
    },
    "dev-a-187ace.png": {
        "facility": "speed",
        "level": 1,
        "gains": gains(speed=16, power=8, sp=8),
        "failure": 0,
        "performance_gain": {"da": 19},
        "bonds": ("blue", "blue", "blue", "blue"),
        "hints": 0,
        "hinted": frozenset({"wit"}),
    },
    "dev-a-7b766b.png": {
        "facility": "stamina",
        "level": 1,
        "gains": gains(stamina=12, guts=9, sp=9),
        "failure": 0,
        "performance_gain": {"pa": 17},
        "bonds": ("green", "blue", "blue"),
        "hints": 0,
        "hinted": frozenset(),
    },
    "dev-a-19694c.png": {  # grass and fence behind the card column: no bars there; failure bubble mid-slide
        "facility": "guts",
        "level": 1,
        "gains": gains(speed=2, power=2, guts=7, sp=4),
        "failure": 0,
        "performance_gain": {"vi": 10},
        "bonds": (),
        "hints": 0,
        "hinted": frozenset(),
    },
}
FS = "fs-20261112-195143-760.png"


@pytest.fixture(scope="module")
def ocr() -> Ocr:
    return Ocr()


def test_facility_points_are_the_five_buttons() -> None:
    assert list(FACILITY_PTS) == ["speed", "stamina", "power", "guts", "wit"]
    xs = [p.x for p in FACILITY_PTS.values()]
    assert xs == sorted(xs)
    assert all(0.8 < p.y < 0.85 for p in FACILITY_PTS.values())


@pytest.mark.parametrize(
    "hue,fill,colour",
    [(99, 0, "blue"), (99, 52, "blue"), (40, 60, "green"), (40, 79, "green"), (15, 80, "orange"), (15, 100, "orange")],
)
def test_bond_colour(hue: int, fill: int, colour: str) -> None:
    assert bond_colour(hue, fill) == colour


@pytest.mark.parametrize("hue,fill", [(150, 50), (99, 75), (40, 20), (15, 30)])
def test_bond_colour_that_disagrees_with_the_fill_is_unsure(hue: int, fill: int) -> None:
    with pytest.raises(Unsure, match="bond"):
        bond_colour(hue, fill)


@pytest.mark.slow
@pytest.mark.parametrize("name", sorted(CASES))
def test_reads_selected_facility(ocr: Ocr, name: str) -> None:
    case = CASES[name]
    assert read_selected(frame(load(name)), ocr) == (case["facility"], case["level"])


MID_SLIDE = "dev-a-19694c.png"


@pytest.mark.parametrize("name", sorted(CASES))
def test_reads_bonds(name: str) -> None:
    bonds, fills = read_bonds(frame(load(name)), LIB)
    assert bonds == CASES[name]["bonds"] and len(fills) == len(bonds)


@pytest.mark.slow
def test_failure_bubble_mid_slide_is_unsure(ocr: Ocr) -> None:
    with pytest.raises(Unsure, match="failure"):
        read_facility(frame(load(MID_SLIDE)), ocr, LIB)


@pytest.mark.slow
@pytest.mark.parametrize("name", sorted(set(CASES) - {MID_SLIDE}))
def test_reads_facility(ocr: Ocr, name: str) -> None:
    case = CASES[name]
    r = read_facility(frame(load(name)), ocr, LIB)
    assert (r.facility, r.level) == (case["facility"], case["level"])
    assert r.gains == case["gains"]
    assert r.failure == case["failure"]
    assert r.performance_gain == case["performance_gain"]
    assert r.bonds == case["bonds"]
    assert r.hints == case["hints"]
    assert len(r.bond_fill) == len(r.bonds)


@pytest.mark.parametrize("name", sorted(CASES))
def test_hinted_facilities(name: str) -> None:
    assert hinted_facilities(frame(load(name)), LIB) == CASES[name]["hinted"]


@pytest.mark.slow
def test_green_bar_fill_is_in_the_green_band(ocr: Ocr) -> None:
    r = read_facility(frame(load("dev-a-7b766b.png")), ocr, LIB)
    assert 60 <= r.bond_fill[0] <= 79
    assert all(f < 60 for f in r.bond_fill[1:])


@pytest.mark.slow
def test_expected_facility_must_match_the_banner(ocr: Ocr) -> None:
    with pytest.raises(Unsure, match="selected"):
        read_facility(frame(load(FS)), ocr, LIB, expect="wit")


@pytest.mark.slow
def test_empty_column_is_zero(ocr: Ocr) -> None:
    img = load(FS).copy()
    img[664:704, 465:560] = img[664:704, 465:466]  # smear the background over the power column's "+4"
    assert read_facility(frame(img), ocr, LIB).gains == gains(speed=10, sp=5)


@pytest.mark.slow
def test_card_hints_must_agree_with_the_button_badge(ocr: Ocr) -> None:
    img = load("dev-a-21cd08.png").copy()
    img[150:192, 900:950] = img[150:192, 899:900]  # hide the card's '!' but keep the Wit button's
    with pytest.raises(Unsure, match="hints"):
        read_facility(frame(img), ocr, LIB)


@pytest.mark.slow
def test_no_gain_at_all_is_unsure(ocr: Ocr) -> None:  # every training raises something
    img = load(FS).copy()
    img[664:700, 270:850] = img[664:700, 269:270]
    with pytest.raises(Unsure, match="gains"):
        read_facility(frame(img), ocr, LIB)


@pytest.mark.slow
def test_two_digit_gain_reads(ocr: Ocr) -> None:
    assert read_facility(frame(load("dev-a-187ace.png")), ocr, LIB).gains["speed"] == 16


@pytest.mark.slow
def test_garbled_gain_is_unsure(ocr: Ocr) -> None:
    img = load(FS).copy()
    rng = np.random.default_rng(7)
    img[672:702, 312:362] = rng.integers(0, 255, (30, 50, 3), dtype=np.uint8)  # keep the '+', scramble "10"
    with pytest.raises(Unsure, match="speed"):
        read_facility(frame(img), ocr, LIB)


@pytest.mark.slow
def test_failure_99_reads(ocr: Ocr) -> None:
    img = load(FS).copy()
    bubble = img[800, 300].copy()  # the bubble's own blue, beside the text
    img[786:812, 304:372] = bubble
    cv2.putText(img, "99%", (310, 808), cv2.FONT_HERSHEY_DUPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
    assert read_facility(frame(img), ocr, LIB).failure == 99


@pytest.mark.slow
def test_stat_panel_still_sliding_in_is_unsure(ocr: Ocr) -> None:
    img = load(FS).copy()
    img[662:800, 250:860] = load(FS)[640:778, 250:860]  # gains row and panel 22 px low, as on dev-a frame 6f7b08
    with pytest.raises(Unsure, match="gains"):
        read_facility(frame(img), ocr, LIB)


@pytest.mark.slow
def test_bubble_that_bounced_lower_still_reads(ocr: Ocr) -> None:
    img = load(FS).copy()
    img[772:838, 250:425] = load(FS)[761:827, 250:425]  # the bubble 11 px lower, as mid-bounce
    assert read_facility(frame(img), ocr, LIB).failure == 0


@pytest.mark.slow
def test_bubble_off_its_button_is_unsure(ocr: Ocr) -> None:
    img = load(FS).copy()
    img[765:830, 270:430] = load(FS)[765:830, 250:410]  # the bubble 20 px right of the speed button, as mid-slide
    with pytest.raises(Unsure, match="failure"):
        read_facility(frame(img), ocr, LIB)


@pytest.mark.slow
def test_missing_failure_bubble_is_unsure(ocr: Ocr) -> None:
    img = load(FS).copy()
    img[760:815, 285:390] = img[760:815, 284:285]  # no bubble above the speed button
    with pytest.raises(Unsure, match="failure"):
        read_facility(frame(img), ocr, LIB)


@pytest.mark.slow
def test_garbled_banner_is_unsure(ocr: Ocr) -> None:
    img = load(FS).copy()
    img[168:196, 225:425] = img[168:196, 224:225]
    with pytest.raises(Unsure, match="selected"):
        read_selected(frame(img), ocr)


@pytest.mark.slow
def test_bar_in_an_unknown_colour_is_unsure(ocr: Ocr) -> None:
    img = load(FS).copy()
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    bar = hsv[230:248, 858:926]
    bar[..., 0] = np.where(bar[..., 1] > 90, 150, bar[..., 0])  # repaint the blue fill purple
    img = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    with pytest.raises(Unsure, match="bond"):
        read_facility(frame(img), ocr, LIB)


@pytest.mark.slow
def test_facility_fields_round_trip(ocr: Ocr) -> None:
    f = facility_fields(read_facility(frame(load("dev-a-7b766b.png")), ocr, LIB))
    assert f == {
        "facility": "stamina",
        "level": 1,
        "g_speed": 0,
        "g_stamina": 12,
        "g_power": 0,
        "g_guts": 9,
        "g_wit": 0,
        "g_sp": 9,
        "failure": 0,
        "perf": "pa+17",
        "bonds": "green,blue,blue",
        "hints": 0,
    }


DATASETS = ROOT / "datasets"
MAX_UNSURE_SETTLED = 0.05  # share of settled frames the reader may refuse (it re-reads the next frame)


def _labelled_facilities():  # type: ignore[no-untyped-def]
    if not (DATASETS / "sessions.json").exists():
        return []
    from umabot.perception.dataset import Dataset

    return [r for r in Dataset(DATASETS).frames(split="dev", screen="training_preview") if "settled" in r.fields]


@pytest.mark.slow
def test_dev_facility_frames_are_read_right_or_refused(ocr: Ocr) -> None:
    """Every labelled dev frame: settled ones read exactly (or Unsure, rarely); moving ones always Unsure."""
    from umabot.perception.dataset import Dataset

    recs = _labelled_facilities()
    if not recs:
        pytest.skip("no labelled training frames in datasets/")
    ds = Dataset(DATASETS)
    wrong, refused, read_moving = [], [], []
    for rec in recs:
        try:
            got = facility_fields(read_facility(frame(ds.image(rec.id)), ocr, LIB))
        except Unsure as e:
            if rec.fields["settled"]:
                refused.append(f"{rec.id[:8]} {e}")
            continue
        if not rec.fields["settled"]:
            read_moving.append(rec.id[:8])
        elif got != {k: rec.fields[k] for k in got}:
            wrong.append(f"{rec.id[:8]} got {got}")
    settled = sum(1 for r in recs if r.fields["settled"])
    assert not wrong, wrong
    assert not read_moving, f"read a frame mid-animation: {read_moving}"
    assert len(refused) <= MAX_UNSURE_SETTLED * settled, refused


def test_dev_hinted_facilities_match_their_labels() -> None:
    from umabot.perception.dataset import Dataset

    recs = [r for r in _labelled_facilities() if "hinted" in r.fields]  # golden-b frames carry no `hinted` label
    if not recs:
        pytest.skip("no labelled training frames in datasets/")
    ds = Dataset(DATASETS)
    bad = [
        r.id[:8] for r in recs if ",".join(sorted(hinted_facilities(frame(ds.image(r.id)), LIB))) != r.fields["hinted"]
    ]
    assert not bad, bad


READERS = ROOT / "tests" / "fixtures" / "readers" / "training"


def load_r(stem: str) -> np.ndarray:
    img = cv2.imread(str(READERS / f"golden-b-{stem}.png"))
    assert img is not None, stem
    return img


@pytest.mark.slow
def test_orange_failure_bubble_reads(ocr: Ocr) -> None:  # failure >= ~21 % turns the bubble orange
    r = read_facility(frame(load_r("ad47d1adddd2")), ocr, LIB)
    assert (r.facility, r.failure, r.gains["speed"]) == ("speed", 30, 19)


def test_full_orange_gauge_is_orange_not_max() -> None:  # a maxed bond shows a gold MAX plate, not a full gauge
    assert read_bonds(frame(load_r("2bd1364e28d2")), LIB)[0] == ("blue", "orange", "green")


def test_hint_badge_over_a_gauge_is_not_fill() -> None:  # the next card's red '!' overlaps this gauge's right end
    bonds, fills = read_bonds(frame(load_r("85b586c1a586")), LIB)
    assert bonds == ("blue", "blue") and fills[0] < 50


# --- numbers: digit glyphs cross-checked by one OCR batch (ADR 0007) ------------------------------------------------

REFUSED_IN_ROUND_1 = {  # golden-b frames whose "+N" RapidOCR couldn't read cleanly; labels set by eye
    "c559afe7dce2": {"gains": gains(speed=2, power=2, guts=8, sp=4), "failure": 20, "perf": {"vi": 13}},
    "4bb52550a90f": {"gains": gains(speed=22, power=7, sp=7), "failure": 0, "perf": {"vi": 22}},
    "1091252c87f5": {"gains": gains(speed=24, power=7, sp=7), "failure": 0, "perf": {"da": 18, "vo": 18}},
    "bfd3f389c8dd": {"gains": gains(speed=20, power=7, sp=6), "failure": 0, "perf": {"vi": 24}},
    "52704ab50d39": {"gains": gains(speed=4, power=4, guts=9, sp=5), "failure": 0, "perf": {"vi": 13}},
}


@pytest.mark.slow
@pytest.mark.parametrize("fid", sorted(REFUSED_IN_ROUND_1))
def test_reads_the_gains_ocr_refused(ocr: Ocr, fid: str) -> None:
    r = read_facility(frame(load_r(fid)), ocr, LIB)
    want = REFUSED_IN_ROUND_1[fid]
    assert (r.gains, r.failure, r.performance_gain) == (want["gains"], want["failure"], want["perf"])


class ScriptedOcr(Ocr):
    """No engine: the banner, the failure percent and the gains line read as given. Records each batch's lines."""

    def __init__(self, banner: str, failure: str, gains: tuple[str, float]) -> None:
        super().__init__()
        self.banner, self.failure, self.gains = banner, failure, gains
        self.batches: list[list[str]] = []

    def read_lines_scored(self, crops: Sequence[np.ndarray]) -> list[tuple[str, float]]:
        from umabot.perception.readers.training import BANNER_BOX, PERCENT_IN_BUBBLE

        kinds = []
        for c in crops:
            h, w = c.shape[:2]
            kinds.append(
                "banner" if (w, h) == BANNER_BOX[2:] else "failure" if (w, h) == PERCENT_IN_BUBBLE[2:] else "gains"
            )
        self.batches.append(kinds)
        answers = {"banner": (self.banner, 0.99), "failure": (self.failure, 0.99), "gains": self.gains}
        return [answers[k] for k in kinds]

    def read_scored(self, img: np.ndarray, box: Box | None) -> tuple[str, float]:
        raise AssertionError("single-box OCR call in the training reader")


def test_confident_glyph_gains_need_no_ocr() -> None:  # every glyph well clear of accept and margin: no OCR line
    o = ScriptedOcr("Speed Lvl 1", "0%", ("+18 +8 +8 +19", 0.99))  # it would disagree, but it is not asked
    r = read_facility(frame(load("dev-a-187ace.png")), o, LIB)
    assert r.gains == gains(speed=16, power=8, sp=8) and r.performance_gain == {"da": 19}
    assert o.batches == []


@pytest.fixture
def cross_check_every_gain(monkeypatch: pytest.MonkeyPatch) -> None:
    """No glyph read counts as confident: every gain goes to the OCR cross-check (the rule for the others)."""
    import umabot.perception.readers.training as training

    monkeypatch.setattr(training, "CONFIDENT_SCORE", 1.01)


@pytest.mark.usefixtures("cross_check_every_gain")
def test_gains_come_from_glyphs_when_ocr_cannot_read_them() -> None:
    o = ScriptedOcr("Speed Lvl 1", "0%", ("", 0.0))
    r = read_facility(frame(load("dev-a-187ace.png")), o, LIB)
    assert r.gains == gains(speed=16, power=8, sp=8) and r.performance_gain == {"da": 19}
    assert o.batches == [["gains"]]  # one OCR batch, one line: banner and failure came from glyphs


@pytest.mark.usefixtures("cross_check_every_gain")
def test_ocr_agreeing_with_the_glyphs_reads() -> None:
    o = ScriptedOcr("Speed Lvl 1", "0%", ("+16 +8 +8 +19", 0.99))
    assert read_facility(frame(load("dev-a-187ace.png")), o, LIB).gains == gains(speed=16, power=8, sp=8)


@pytest.mark.usefixtures("cross_check_every_gain")
def test_ocr_that_disagrees_with_the_glyphs_is_unsure() -> None:  # glyphs +16, a clean OCR line says +18
    with pytest.raises(Unsure, match="speed"):
        read_facility(frame(load("dev-a-187ace.png")), ScriptedOcr("Speed Lvl 1", "0%", ("+18 +8 +8 +19", 0.99)), LIB)


@pytest.mark.usefixtures("cross_check_every_gain")
def test_unclean_ocr_disagreement_leaves_the_glyph_read() -> None:  # below the score floor, or a gain short
    for line in (("+18 +8 +8 +19", 0.6), ("+18 +8 +19", 0.99)):
        r = read_facility(frame(load("dev-a-187ace.png")), ScriptedOcr("Speed Lvl 1", "0%", line), LIB)
        assert r.gains["speed"] == 16


def _faint_eight_over_the_six(img: np.ndarray) -> np.ndarray:
    """dev-a 187ace's speed "+16" with an 8 blended faintly over the 6: still a 6 to the glyphs, but not clearly."""
    from umabot.perception.ocr.glyphs import read_plus_number, shipped_font, slot_scores

    font = shipped_font("gain")
    hit = LIB.find(img, "gain_plus", search=(271, 664, 68, 40))
    assert hit is not None
    r = read_plus_number(img, font, hit.box[:2], "probe")
    six = slot_scores(img, font, r.plus, 1)[0]
    eight = font.glyphs["8"][0]
    h, w = eight.mask.shape
    region = img[six.y : six.y + h, six.x : six.x + w]
    on = eight.mask[: region.shape[0], : region.shape[1]].astype(bool)
    region[on] = (FAINT * eight.image[: region.shape[0], : region.shape[1]][on] + (1 - FAINT) * region[on]).astype(
        np.uint8
    )
    return img


FAINT = 0.25  # share of the 8 blended in: the 6 still reads (0.98), but leads the 8 by 0.128, under CONFIDENT_LEAD


def test_a_gain_read_without_confidence_is_cross_checked() -> None:  # and a clean OCR line that disagrees refuses it
    img = _faint_eight_over_the_six(load("dev-a-187ace.png").copy())
    o = ScriptedOcr("Speed Lvl 1", "0%", ("+18", 0.99))
    with pytest.raises(Unsure, match="speed"):
        read_facility(frame(img), o, LIB)
    assert o.batches == [["gains"]]  # only the unconfident gain goes to OCR
    assert read_facility(frame(img), ScriptedOcr("Speed Lvl 1", "0%", ("+16", 0.99)), LIB).gains["speed"] == 16


def test_lost_second_digit_is_unsure() -> None:  # "+16" with the 6 gone reads "+1" off the column's centre
    img = load("dev-a-187ace.png").copy()
    img[668:700, 330:356] = img[668:700, 329:330]
    with pytest.raises(Unsure, match="speed"):
        read_facility(frame(img), ScriptedOcr("Speed Lvl 1", "0%", ("", 0.0)), LIB)


def test_moving_panel_costs_no_ocr() -> None:  # the banner reads by glyphs; nothing else is needed to refuse it
    img = load(FS).copy()
    img[662:800, 250:860] = load(FS)[640:778, 250:860]  # gains row and panel 22 px low (still sliding in)
    o = ScriptedOcr("Speed Lvl 1", "0%", ("", 0.0))
    with pytest.raises(Unsure, match="gains"):
        read_facility(frame(img), o, LIB)
    assert o.batches == []


@pytest.mark.slow
@pytest.mark.usefixtures("cross_check_every_gain")
def test_training_read_is_one_ocr_batch(ocr: Ocr) -> None:
    calls: list[int] = []

    class Counting(Ocr):
        def read_lines_scored(self, crops: Sequence[np.ndarray]) -> list[tuple[str, float]]:
            calls.append(len(crops))
            return super().read_lines_scored(crops)

        def read_scored(self, img: np.ndarray, box: Box | None) -> tuple[str, float]:
            raise AssertionError("single-box OCR call in the training reader")

    o = Counting()
    o._engine = ocr._eng()
    r = read_facility(frame(load("dev-a-187ace.png")), o, LIB)
    assert r.gains["speed"] == 16 and calls == [1]  # the gains line; banner and failure by glyphs


@pytest.mark.parametrize(
    "stem,bonds",
    [("7266da8e2fc6", ("max", "orange")), ("ff83e5b58d6c", ("blue", "max", "orange", "blue"))],
)
def test_maxed_bond_shows_a_max_plate(stem: str, bonds: tuple[str, ...]) -> None:  # fact C3 (golden-b)
    got, fills = read_bonds(frame(load_r(stem)), LIB)
    assert got == bonds and fills[bonds.index("max")] == 100


@pytest.mark.slow
@pytest.mark.parametrize("stem", ["85b586c1a586", "42c94d3390af"])
def test_card_hint_stands_when_the_bubble_hides_the_button_badge(ocr: Ocr, stem: str) -> None:
    assert read_facility(frame(load_r(stem)), ocr, LIB).hints == 1


@pytest.mark.slow
def test_card_hint_near_the_top_of_the_column_is_found(ocr: Ocr) -> None:  # the column sits higher on this frame
    assert read_facility(frame(load_r("559de9dae0e5")), ocr, LIB).hints == 1


# --- banner and failure percent: glyphs first, OCR for what they refuse (ADR 0007) ---------------------------------


class NoOcr(Ocr):
    def read_lines_scored(self, crops: Sequence[np.ndarray]) -> list[tuple[str, float]]:
        raise AssertionError("OCR call")

    def read_scored(self, img: np.ndarray, box: Box | None) -> tuple[str, float]:
        raise AssertionError("OCR call")


@pytest.mark.parametrize("name", sorted(CASES))
def test_banner_reads_by_glyphs(name: str) -> None:
    assert read_selected(frame(load(name)), NoOcr()) == (CASES[name]["facility"], CASES[name]["level"])


def test_banner_and_failure_need_no_ocr() -> None:  # OCR says nonsense for both; the glyphs read them
    o = ScriptedOcr("Spood Lvl 9", "7%", ("+16 +8 +8 +19", 0.99))
    r = read_facility(frame(load("dev-a-187ace.png")), o, LIB)
    assert (r.facility, r.level, r.failure) == ("speed", 1, 0)


@pytest.mark.parametrize(
    "stem,facility,level,failure",
    [("ad47d1adddd2", "speed", 3, 30), ("c559afe7dce2", "guts", 1, 20), ("8946399c8453", "guts", 1, 0)],
)
def test_failure_reads_by_glyphs_in_blue_and_orange_bubbles(stem: str, facility: str, level: int, failure: int) -> None:
    o = ScriptedOcr("", "", ("", 0.0))
    r = read_facility(frame(load_r(stem)), o, LIB)
    assert (r.facility, r.level, r.failure) == (facility, level, failure)
    assert all(b == ["gains"] for b in o.batches)


WIDE_COLON_READ = "0%" + chr(0xFF1A)  # what RapidOCR read on dev 894639: "0%" and a full-width colon


def test_refused_failure_in_round_1_dev_reads() -> None:  # dev 894639: OCR read '0%' and a wide colon at 0.80
    r = read_facility(frame(load_r("8946399c8453")), ScriptedOcr("", WIDE_COLON_READ, ("", 0.0)), LIB)
    assert r.failure == 0 and r.gains == gains(speed=3, power=3, guts=10, sp=6)


def test_failure_the_glyphs_refuse_falls_back_to_ocr() -> None:
    img = load("dev-a-187ace.png").copy()
    img[800:803, 300:375] = 255  # a white bar through "0%" (a sparkle): one blob, not a glyph
    o = ScriptedOcr("", "0%", ("", 0.0))
    assert read_facility(frame(img), o, LIB).failure == 0
    assert o.batches == [["failure"]]  # the gains are confident glyph reads: no OCR line for them
    with pytest.raises(Unsure, match="failure"):
        read_facility(frame(img), ScriptedOcr("", WIDE_COLON_READ, ("", 0.0)), LIB)  # and OCR must be clean then


def load_c(stem: str) -> np.ndarray:
    img = cv2.imread(str(READERS / f"golden-c-{stem}.png"))
    assert img is not None, stem
    return img


# --- golden round 2 misses (golden-c, now dev): a boosted gain behind a chevron, the performance "+30" -------------

BOOSTED = "410abaea0fbd"  # speed "︽+37" in gold (a boosted gain), power +15, sp +13; performance da +21, vo +21
PERF_THIRTY = "b88ebe3b26d3"  # performance da +30, vi +30; speed +34, power +13, sp +11; failure 9 %


def test_boosted_gain_behind_a_chevron_reads() -> None:  # the chevron is part of the number: the group is centred
    r = read_facility(frame(load_c(BOOSTED)), ScriptedOcr("", "", ("", 0.0)), LIB)
    assert r.gains == gains(speed=37, power=15, sp=13) and r.performance_gain == {"da": 21, "vo": 21}


def test_boosted_gain_that_lost_its_last_digit_is_unsure() -> None:  # "︽+37" with the 7 gone reads "︽+3" off-centre
    img = load_c(BOOSTED).copy()
    img[668:704, 346:372] = img[668:704, 345:346]
    with pytest.raises(Unsure, match="speed"):
        read_facility(frame(img), ScriptedOcr("", "", ("", 0.0)), LIB)


def test_boosted_gain_whose_chevron_is_lost_is_unsure() -> None:  # "+37" alone sits right of the column's centre
    img = load_c(BOOSTED).copy()
    img[666:704, 270:296] = img[666:704, 269:270]  # the chevron painted over with the background beside it
    with pytest.raises(Unsure, match="speed"):
        read_facility(frame(img), ScriptedOcr("", "", ("", 0.0)), LIB)


def test_performance_thirty_reads() -> None:  # round 2: the 3 of "+30" scored 0.90 vs 8 0.77 on the old cut
    r = read_facility(frame(load_c(PERF_THIRTY)), ScriptedOcr("", "9%", ("", 0.0)), LIB)
    assert r.performance_gain == {"da": 30, "vi": 30} and r.gains == gains(speed=34, power=13, sp=11)
    assert r.failure == 9


def test_banner_the_glyphs_refuse_falls_back_to_ocr() -> None:
    img = load("dev-a-187ace.png").copy()
    img[176:194, 318:332] = img[176:194, 350:364]  # the level digit wiped (banner colour pasted over it)

    class BannerOcr(Ocr):
        def read_scored(self, img: np.ndarray, box: Box | None) -> tuple[str, float]:
            return "Speed Lvl 1", 0.99

    with pytest.raises(Unsure, match="selected"):
        banner_glyphs(img, number_fonts())
    assert read_selected(frame(img), BannerOcr()) == ("speed", 1)
    o = ScriptedOcr("Speed Lvl 1", "", ("", 0.0))
    r = read_facility(frame(img), o, LIB)
    assert (r.facility, r.level) == ("speed", 1) and o.batches == [["banner"]]


# --- golden round 4 miss (golden-e, now dev): a card's hint badge bouncing over the bond gauge above it -------------
# The '!' badge on a card's portrait bounces: its hint_card match sits 16-37 px below the slot's hint search top on dev
# (HINT_SLOT_Y0 + 97 k), x 910-912. At the top of the bounce it covers the right end of the gauge above (d02d8c: card
# 1's blue gauge, last segment and divider hidden). The reader read card 1 as absent and returned ("orange",): a missing
# card, a wrong value. A gauge partly covered must be read beside the badge or refused, never dropped or recoloured.

BADGE_OVER_GAUGE = "d02d8ca91956"  # card 2's badge (match at 912, 233) over card 1's gauge; card 2 orange
BADGE_C, BADGE_R = (923, 245), 16  # the badge's disk on that frame: centre 11 px right of, 12 px below its match
BOUNCE_DY = range(16, 38)  # the badge's match, px below its slot's hint search top (dev: 16, 22, 32, 35-37)
BADGE_X = (910, 912)  # the badge's match x on dev


def load_e(stem: str) -> np.ndarray:
    img = cv2.imread(str(READERS / f"golden-e-{stem}.png"))
    assert img is not None, stem
    return img


def _badge() -> tuple[np.ndarray, np.ndarray]:
    img = load_e(BADGE_OVER_GAUGE)
    (cx, cy), r = BADGE_C, BADGE_R
    yy, xx = np.mgrid[-r : r + 1, -r : r + 1]
    return img[cy - r : cy + r + 1, cx - r : cx + r + 1].copy(), (xx**2 + yy**2) <= r * r


BADGE = _badge()


def with_badge(img: np.ndarray, slot: int, dy: int, mx: int = 912) -> np.ndarray:
    """`img` with slot `slot`'s hint badge pasted where its hint_card match would be (mx, slot's search top + dy)."""
    from umabot.perception.readers.training import HINT_SLOT_Y0, SLOT_PITCH

    patch, mask = BADGE
    r = BADGE_R
    cx, cy = mx + BADGE_C[0] - 912, HINT_SLOT_Y0 + SLOT_PITCH * slot + dy + BADGE_C[1] - 233
    out = img.copy()
    out[cy - r : cy + r + 1, cx - r : cx + r + 1][mask] = patch[mask]
    return out


def badge_grid_misses(img: np.ndarray, dys: Sequence[int], xs: Sequence[int]) -> list[str]:
    """Each badge placement (on the slot below every read card) where read_bonds returns something other than what it
    reads without the badge. Unsure is fine there: the badge bounces off again a frame later."""
    want = read_bonds(frame(img), LIB)
    misses = []
    for slot in range(1, min(len(want[0]) + 1, 6)):
        for dy in dys:
            for mx in xs:
                try:
                    got = read_bonds(frame(with_badge(img, slot, dy, mx)), LIB)
                except Unsure:
                    continue
                if got != want:
                    misses.append(f"slot {slot} dy {dy} x {mx}: {got} instead of {want}")
    return misses


def test_gauge_under_a_bouncing_hint_badge_is_read_beside_it() -> None:  # d02d8c: blue ~20 %, the fill well clear
    bonds, fills = read_bonds(frame(load_e(BADGE_OVER_GAUGE)), LIB)
    assert bonds == ("blue", "orange") and fills[0] < 30


def _training_fixtures() -> list[Path]:
    return sorted(FIX.glob("*.png")) + sorted(READERS.glob("*.png"))


@pytest.mark.parametrize("path", _training_fixtures(), ids=lambda p: p.stem)
def test_a_badge_over_a_gauge_never_drops_or_changes_a_card(path: Path) -> None:  # every 3rd px of the bounce
    assert not badge_grid_misses(cv2.imread(str(path)), BOUNCE_DY[::3], BADGE_X[1:])


def test_fill_running_under_the_badge_is_unsure() -> None:  # card 2's full orange gauge, its end under card 3's badge
    img = with_badge(load_r("2bd1364e28d2"), 2, BOUNCE_DY[0])
    with pytest.raises(Unsure, match="bond"):
        read_bonds(frame(img), LIB)


def test_gauge_partly_hidden_by_anything_is_unsure_not_dropped() -> None:  # a white flash over its last two segments
    img = load("dev-a-187ace.png").copy()
    img[232:248, 899:930] = 255
    with pytest.raises(Unsure, match="bond"):
        read_bonds(frame(img), LIB)


def test_max_plate_under_a_badge_is_not_dropped() -> None:  # card 1's MAX plate, card 2's badge over it
    img = load_r("7266da8e2fc6")
    for dy in BOUNCE_DY:
        try:
            got = read_bonds(frame(with_badge(img, 1, dy)), LIB)[0]
        except Unsure:
            continue
        assert got == ("max", "orange"), dy


@pytest.mark.slow
def test_dev_gauges_never_drop_or_change_a_card_under_a_badge() -> None:  # every labelled dev frame, every px
    from umabot.perception.dataset import Dataset

    recs = [r for r in _labelled_facilities() if r.fields["settled"]]
    if not recs:
        pytest.skip("no labelled training frames in datasets/")
    ds = Dataset(DATASETS)
    misses = [f"{r.id[:8]} {m}" for r in recs for m in badge_grid_misses(ds.image(r.id), BOUNCE_DY, BADGE_X)]
    assert not misses, misses[:20]


@pytest.mark.slow
def test_a_gold_boosted_nine_is_read(ocr: Ocr) -> None:
    # live 2026-11-16 turn 67: a gold "+9" behind a chevron (under a "+6" song bonus) scored 0.895 on the orange 9s
    r = read_facility(frame(load("live-20261116-181453-gold-9.png")), ocr, LIB)
    assert (r.facility, r.level) == ("wit", 5)
    assert r.gains == gains(speed=9, wit=23, sp=10)


@pytest.mark.slow
def test_a_gold_boosted_four_is_read(ocr: Ocr) -> None:
    # live 2026-11-16 turn 69: a gold "+4" behind a chevron scored 0.893 on the orange 4s (tools/add_gain_glyph.py)
    r = read_facility(frame(load("live-20261116-190425-gold-4.png")), ocr, LIB)
    assert (r.facility, r.level) == ("wit", 5)
    assert r.gains == gains(speed=4, wit=24, sp=10)


@pytest.mark.slow
def test_a_gold_boosted_three_is_read(ocr: Ocr) -> None:
    # live 2026-11-16 turn 70: a gold "+3" behind a chevron scored 0.891 (tools/add_gain_glyph.py)
    r = read_facility(frame(load("live-20261116-190933-gold-3.png")), ocr, LIB)
    assert (r.facility, r.level) == ("wit", 5)
    assert r.gains == gains(speed=3, wit=15, sp=6)


@pytest.mark.slow
def test_a_gold_boosted_one_is_read(ocr: Ocr) -> None:
    # live 2026-11-16 turn 77: a gold "+11" behind a chevron, its '1' scored 0.886 (tools/add_gain_glyph.py)
    r = read_facility(frame(load("live-20261116-192124-gold-1.png")), ocr, LIB)
    assert (r.facility, r.level) == ("speed", 5)
    assert r.gains == gains(speed=11, power=9, sp=6)


def test_a_pink_stat_panel_is_settled() -> None:
    # live 2026-11-16: Mihono Bourbon's stat panel header is pink (hue ~159), not orange; "still sliding in" x3
    from umabot.perception.readers.training import _panel_settled

    assert _panel_settled(load("live-20261116-214852-pink-panel.png"))
    assert _panel_settled(load(FS))  # the orange one still is
    img = load("live-20261116-214852-pink-panel.png").copy()
    img[662:800, 250:860] = load("live-20261116-214852-pink-panel.png")[640:778, 250:860]  # 22 px low: sliding
    assert not _panel_settled(img)


@pytest.mark.parametrize(
    "name",
    [
        "live-20261117-010042-urara-panel.png",  # rose, hue 168
        "live-20261117-023128-doto-panel.png",  # blue, hue 117 (Meisho Doto, live 2026-11-17)
        "live-20261116-214852-pink-panel.png",  # pink, hue ~159
        "laptop-20261122-090456-tosen-jordan.png",  # teal, hue 88, value 200 (Tosen Jordan, live 2026-11-22)
    ],
)
def test_any_trainees_header_colour_is_settled_and_a_sliding_one_is_not(name: str) -> None:
    # the header strip takes the trainee's own colour: any one strong colour counts, the teal label must be in place
    from umabot.perception.readers.training import _panel_settled

    img = load(name)
    assert _panel_settled(img)
    sliding = img.copy()
    sliding[662:800, 250:860] = img[640:778, 250:860]  # 22 px low
    assert not _panel_settled(sliding)


def test_haru_uraras_rose_stat_panel_is_settled() -> None:
    # live 2026-11-17: Haru Urara's header is hue 168, between Mihono Bourbon's pink and the orange; "sliding in" x3
    from umabot.perception.readers.training import _panel_settled

    urara = load("live-20261117-010042-urara-panel.png")
    assert _panel_settled(urara)
    img = urara.copy()
    img[662:800, 250:860] = urara[640:778, 250:860]  # 22 px low: sliding
    assert not _panel_settled(img)


@pytest.mark.slow
def test_a_gold_boosted_four_in_the_second_slot_is_read(ocr: Ocr) -> None:
    # live 2026-11-17 Kitasan turn 73: a gold "+14" behind a chevron, its '4' scored 0.900 (tools/add_gain_glyph.py)
    r = read_facility(frame(load("live-20261117-200033-gold-4.png")), ocr, LIB)
    assert (r.facility, r.level) == ("speed", 4)
    assert r.gains == gains(speed=14, power=10, sp=8)


@pytest.mark.slow
def test_a_gold_boosted_six_is_read(ocr: Ocr) -> None:
    # live 2026-11-17 Maruzensky turn 69: a gold "+6" behind a chevron scored 0.898 (tools/add_gain_glyph.py)
    r = read_facility(frame(load("live-20261117-223537-gold-6.png")), ocr, LIB)
    assert (r.facility, r.level) == ("wit", 5)
    assert r.gains == gains(speed=6, wit=24, sp=10)


@pytest.mark.slow
def test_a_gold_boosted_five_is_read(ocr: Ocr) -> None:
    # soak 2026-11-18 turn 65 (Maruzensky): a gold "+5" behind a chevron scored 0.893 on the orange 5s, 6 at 0.75
    r = read_facility(frame(load("live-20261118-193045-gold-5.png")), ocr, LIB)
    assert (r.facility, r.level) == ("wit", 5)
    assert r.gains == gains(speed=5, wit=23, sp=10)


@pytest.mark.slow
def test_a_plain_gain_under_a_song_bubble_is_not_a_chevron(ocr: Ocr) -> None:
    """Live 2026-11-22 (laptop, Grass Wonder turn 41, Wit Lvl 4): "+10" Wit under a "+1" song bubble, no chevron. The
    chevron template scored 0.39 before its '+', above the cut prefix_absent 0.379, so the read was refused three times
    and the career loop stopped. Values by eye off the frame."""
    r = read_facility(frame(load("laptop-20261122-070423.png")), ocr, LIB)
    assert (r.facility, r.level) == ("wit", 4)
    assert r.gains == gains(speed=4, wit=10, sp=5)
    assert r.failure == 0
    assert r.performance_gain == {"pa": 9}


@pytest.mark.slow
def test_a_teal_stat_header_counts_as_in_place(ocr: Ocr) -> None:
    """Live 2026-11-22 (laptop, Tosen Jordan turn 1, Speed Lvl 1): her stat header strip is teal (hue 88, value 200),
    darker than the value-220 cut set on orange, pink and blue headers, so a settled panel read as still sliding in
    three times and the career stopped. Values by eye off the frame."""
    r = read_facility(frame(load("laptop-20261122-090456-tosen-jordan.png")), ocr, LIB)
    assert (r.facility, r.level) == ("speed", 1)
    assert r.gains == gains(speed=13, power=5, sp=5)
    assert r.failure == 0


MARUZENSKY_77 = "laptop-20261122-133049-maruzensky.png"


@pytest.mark.slow
def test_an_ambiguous_digit_counts_when_ocr_reads_the_same(ocr: Ocr) -> None:
    """Live 2026-11-22 (laptop, Maruzensky turn 77, Speed Lvl 5): the "8" of a boosted "+18" under a song bubble scored
    0.90 against a "3" at 0.80, a lead under the font's margin 0.112, so the read was refused three times and the
    career stopped. A digit that passes its accept score but not the margin is read as ambiguous and counts only when
    OCR reads the same number. Values by eye off the frame."""
    r = read_facility(frame(load(MARUZENSKY_77)), ocr, LIB)
    assert (r.facility, r.level) == ("speed", 5)
    assert r.gains == gains(speed=18, power=14, sp=9)
    assert r.failure == 0
    assert r.performance_gain == {"da": 23, "vo": 23}


class _OcrSays:
    """The real OCR, but the gains line reads as `line` (a disagreeing OCR)."""

    def __init__(self, real: Ocr, line: str) -> None:
        self.real, self.line = real, line

    def read_lines_scored(self, crops: Sequence[np.ndarray]) -> list[tuple[str, float]]:
        out = self.real.read_lines_scored(crops)
        return [(self.line, 0.99) if t.replace(" ", "").startswith("+") else (t, s) for t, s in out]

    def __getattr__(self, name: str) -> Any:
        return getattr(self.real, name)


@pytest.mark.slow
def test_an_ambiguous_digit_is_refused_when_ocr_reads_another_number(ocr: Ocr) -> None:
    with pytest.raises(Unsure, match="speed"):
        read_facility(frame(load(MARUZENSKY_77)), _OcrSays(ocr, "+13"), LIB)  # type: ignore[arg-type]


@pytest.mark.slow
def test_an_ambiguous_digit_is_refused_when_ocr_reads_nothing_clean(ocr: Ocr) -> None:
    with pytest.raises(Unsure, match="speed"):
        read_facility(frame(load(MARUZENSKY_77)), _OcrSays(ocr, "+1?"), LIB)  # type: ignore[arg-type]
