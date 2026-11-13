"""The digit-glyph matcher on the training screen's "+N" gains (ADR 0007, plan Review Focus 3 and 5)."""

import functools
import itertools
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from umabot.perception.dataset import Dataset
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.ocr.glyph_build import dev_image
from umabot.perception.ocr.glyphs import (
    DIGITS,
    PREFIX,
    Font,
    char_at,
    ink_parts,
    light_region,
    light_text,
    load_font,
    read_plus_number,
    read_solid_number,
    shipped_font,
    slot_scores,
)
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.training import GAIN_SEARCH_Y, GAIN_X, PERF_SEARCH_X, PERF_Y
from umabot.perception.readers.turn import TURN_BOXES

ROOT = Path(__file__).resolve().parents[2]
GLYPHS = ROOT / "assets" / "glyphs"
READERS = ROOT / "tests" / "fixtures" / "readers" / "training"
SCREENS = ROOT / "tests" / "fixtures" / "screens" / "training_preview"
LIB = TemplateLibrary(ROOT / "assets" / "templates")


@pytest.fixture(scope="module")
def gain() -> Font:
    return load_font(GLYPHS / "gain")


@pytest.fixture(scope="module")
def small() -> Font:
    return load_font(GLYPHS / "gain_small")


def plus_in(img: np.ndarray, column: str) -> tuple[int, int]:
    sy, sh = GAIN_SEARCH_Y
    hit = LIB.find(img, "gain_plus", search=(GAIN_X[column] - 4, sy, 68, sh))
    assert hit is not None, column
    return hit.box[0], hit.box[1]


def perf_plus(img: np.ndarray, row: str) -> tuple[int, int]:
    px, pw = PERF_SEARCH_X
    hit = LIB.find(img, "gain_plus", search=(px, PERF_Y[row] - 8, pw, 44))
    assert hit is not None, row
    return hit.box[0], hit.box[1]


@functools.cache
def _golden(fid: str) -> np.ndarray:  # "c:<id>" is a golden-c frame, "d:<id>" golden-d (both now dev), else golden-b
    session, _, stem = fid.rpartition(":")
    img = cv2.imread(str(READERS / f"golden-{session or 'b'}-{stem}.png"))
    assert img is not None, fid
    img.flags.writeable = False
    return img


def golden(fid: str) -> np.ndarray:
    return _golden(fid).copy()


# The gains RapidOCR could not read cleanly in golden round 1 (r-m2-golden.md), labels set by eye.
REFUSED = [
    ("c559afe7dce2", "speed", 2),
    ("4bb52550a90f", "sp", 7),
    ("1091252c87f5", "sp", 7),
    ("bfd3f389c8dd", "sp", 6),
    ("52704ab50d39", "guts", 9),
]


@pytest.mark.parametrize("fid,column,value", REFUSED)
def test_reads_the_gains_ocr_refused(gain: Font, fid: str, column: str, value: int) -> None:
    img = golden(fid)
    r = read_plus_number(img, gain, plus_in(img, column), column)
    assert (r.value, r.text) == (value, f"+{value}")


def test_reads_the_performance_thirty(small: Font) -> None:  # golden round 2: 3 0.90 vs 8 0.77 on the old cut
    img = golden("c:b88ebe3b26d3")
    assert {p: read_plus_number(img, small, perf_plus(img, p), p).value for p in ("da", "vi")} == {"da": 30, "vi": 30}


def test_reads_the_performance_six(small: Font) -> None:  # golden round 3: 6 0.87 vs 3 0.75 on the old cut
    img = golden("d:08816e825c0b")  # Wit Lvl 1, Composure +6 (golden-d, now dev)
    r = read_plus_number(img, small, perf_plus(img, "co"), "co")
    assert (r.value, r.text) == (6, "+6")


def test_reads_every_gain_on_a_frame(gain: Font, small: Font) -> None:
    img = golden("1091252c87f5")  # speed +24, power +7, sp +7; performance da +18, vo +18
    got = {c: read_plus_number(img, gain, plus_in(img, c), c).value for c in ("speed", "power", "sp")}
    assert got == {"speed": 24, "power": 7, "sp": 7}
    assert {p: read_plus_number(img, small, perf_plus(img, p), p).value for p in ("da", "vo")} == {"da": 18, "vo": 18}


def test_two_digit_gain_on_a_dev_a_frame(gain: Font) -> None:
    img = cv2.imread(str(SCREENS / "dev-a-187ace.png"))
    assert read_plus_number(img, gain, plus_in(img, "speed"), "speed").value == 16


BOOSTED = "c:410abaea0fbd"  # golden-c: a boosted speed gain, "︽+37" in gold


def test_a_boosted_gain_reads_with_its_chevron(gain: Font) -> None:
    img = golden(BOOSTED)
    r = read_plus_number(img, gain, plus_in(img, "speed"), "speed")
    assert (r.value, r.prefix) == (37, True)
    assert r.left < r.plus[0] - 15  # the number starts at the chevron, well left of the '+'
    assert min(r.score, 1.0) >= 0.95  # gold digits read by gold variants, not barely by the orange ones


def test_a_plain_gain_has_no_chevron(gain: Font) -> None:
    img = golden("4bb52550a90f")  # speed +22
    r = read_plus_number(img, gain, plus_in(img, "speed"), "speed")
    assert (r.value, r.prefix, r.left) == (22, False, r.plus[0])


def _chevron_box(img: np.ndarray, gain: Font) -> tuple[int, int, int, int]:
    r = read_plus_number(img, gain, plus_in(img, "speed"), "probe")
    return r.left, r.plus[1] - 4, r.plus[0] - r.left, 30


def test_a_faded_chevron_is_unsure(gain: Font) -> None:  # neither clearly there nor clearly absent
    img = golden(BOOSTED)
    x, y, w, h = _chevron_box(img, gain)
    img[y : y + h, x : x + w] = (0.45 * img[y : y + h, x : x + w] + 0.55 * 255).astype(np.uint8)
    with pytest.raises(Unsure, match="chevron"):
        read_plus_number(img, gain, plus_in(img, "speed"), "speed")


def test_a_chevron_painted_out_reads_without_it(gain: Font) -> None:  # the reader's centre check then refuses it
    img = golden(BOOSTED)
    x, y, w, h = _chevron_box(img, gain)
    img[y : y + h, x - 6 : x + w - 4] = img[y : y + h, x - 7 : x - 6]
    r = read_plus_number(img, gain, plus_in(img, "speed"), "speed")
    assert (r.value, r.prefix) == (37, False)


def _box_of_digit(img: np.ndarray, font: Font, near: tuple[int, int], slot: int) -> tuple[int, int, int, int]:
    r = read_plus_number(img, font, near, "probe")
    best = slot_scores(img, font, r.plus, slot)[0]
    h, w = best.glyph.mask.shape
    return best.x, best.y, w, h


def test_blended_digit_is_unsure(gain: Font) -> None:  # a digit half way between two numbers (a cross-fade)
    img = golden("4bb52550a90f").copy()  # speed +22
    near = plus_in(img, "speed")
    x, y, w, h = _box_of_digit(img, gain, near, 1)
    five = gain.glyphs["5"][0]
    region = img[y : y + h, x : x + w]
    on = five.mask[:h, :w].astype(bool)
    region[on] = (0.5 * region[on] + 0.5 * five.image[:h, :w][on]).astype(np.uint8)
    with pytest.raises(Unsure, match="speed"):
        read_plus_number(img, gain, near, "speed")


def test_faded_digit_is_unsure(gain: Font) -> None:  # the same shape, but washed out: correlation alone can't tell
    img = golden("4bb52550a90f").copy()
    near = plus_in(img, "speed")
    x, y, w, h = _box_of_digit(img, gain, near, 0)
    img[y : y + h, x : x + w] = (0.45 * img[y : y + h, x : x + w] + 0.55 * 255).astype(np.uint8)
    with pytest.raises(Unsure, match="speed"):
        read_plus_number(img, gain, near, "speed")


def test_painted_digit_is_unsure(gain: Font) -> None:  # half of the only digit painted over
    img = golden("52704ab50d39").copy()  # guts +9
    near = plus_in(img, "guts")
    x, y, w, h = _box_of_digit(img, gain, near, 0)
    img[y + h // 2 : y + h, x : x + w] = img[y + h // 2 : y + h, x - 1 : x]
    with pytest.raises(Unsure, match="guts"):
        read_plus_number(img, gain, near, "guts")


def test_no_digit_after_the_plus_is_unsure(gain: Font) -> None:
    img = golden("52704ab50d39").copy()
    near = plus_in(img, "guts")
    x, y, w, h = _box_of_digit(img, gain, near, 0)
    img[y - 2 : y + h + 2, x : x + w + 4] = img[y - 2 : y + h + 2, x - 1 : x]
    with pytest.raises(Unsure, match="no digit"):
        read_plus_number(img, gain, near, "guts")


def test_missing_plus_is_unsure(gain: Font) -> None:
    img = golden("52704ab50d39").copy()
    x, y = plus_in(img, "guts")
    img[y - 4 : y + 24, x - 8 : x + 18] = 128
    with pytest.raises(Unsure, match="'\\+'"):
        read_plus_number(img, gain, (x, y), "guts")


_SWAP_CASES = [  # (frame, column, value): one- and two-digit gains in several columns
    ("4bb52550a90f", "speed", 22),
    ("1091252c87f5", "speed", 24),
    ("bfd3f389c8dd", "speed", 20),
    ("c559afe7dce2", "guts", 8),
    ("52704ab50d39", "sp", 5),
    ("4bb52550a90f", "power", 7),
    (BOOSTED, "speed", 37),  # gold digits behind a chevron
]


def _swap(case: tuple[str, str, int], slot: int, new: str, variant: int, dx: int, dy: int, alpha: float) -> None:
    """Paste digit `new` over digit `slot` of the gain in `case`; the read must be Unsure or another number."""
    fid, column, value = case
    text = str(value)
    if slot >= len(text) or new == text[slot]:
        return
    gain = _gain_font()
    img = golden(fid)
    near = plus_in(img, column)
    x, y, _, _ = _box_of_digit(img, gain, near, slot)
    g = gain.glyphs[new][variant % len(gain.glyphs[new])]
    h, w = g.mask.shape
    region = img[y + dy : y + dy + h, x + dx : x + dx + w]
    on = g.mask.astype(bool)
    region[on] = (alpha * g.image[on] + (1 - alpha) * region[on]).astype(np.uint8)
    try:
        r = read_plus_number(img, gain, near, column)
    except Unsure:
        return
    assert r.value != value, (case, slot, new, variant, dx, dy, alpha)


@functools.cache
def _gain_font() -> Font:
    return load_font(GLYPHS / "gain")


@settings(max_examples=300, deadline=None, derandomize=True)
@given(
    case=st.sampled_from(_SWAP_CASES),
    slot=st.integers(0, 1),
    new=st.sampled_from(DIGITS),
    variant=st.integers(0, 3),
    dx=st.integers(-1, 1),
    dy=st.integers(-1, 1),
    alpha=st.one_of(st.sampled_from([0.5, 0.6, 0.75, 1.0]), st.floats(0.5, 1.0)),
)
def test_a_swapped_digit_never_reads_as_the_original(
    case: tuple[str, str, int], slot: int, new: str, variant: int, dx: int, dy: int, alpha: float
) -> None:
    """Review Focus 3: "233 read as 238" must come out Unsure. Any digit pasted over one of the gain's digits (any
    variant, shifted a pixel, fully or half opaque) gives Unsure or another number, never the original value."""
    _swap(case, slot, new, variant, dx, dy, alpha)


def test_a_swapped_performance_six_never_reads_six(small: Font) -> None:
    """The re-cut performance font (golden round 3) on the "+6" it now reads: every other digit, every variant, pasted
    over the 6 (shifted up to 1 px, half or fully opaque) gives Unsure or another number, never 6."""
    base = golden("d:08816e825c0b")
    near = perf_plus(base, "co")
    x, y, _, _ = _box_of_digit(base, small, near, 0)
    for new in "012345789":
        for g in small.glyphs[new]:
            h, w = g.mask.shape
            on = g.mask.astype(bool)
            for dx, dy, alpha in itertools.product((-1, 0, 1), (-1, 0, 1), (0.5, 0.75, 1.0)):
                img = base.copy()
                region = img[y + dy : y + dy + h, x + dx : x + dx + w]
                region[on] = (alpha * g.image[on] + (1 - alpha) * region[on]).astype(np.uint8)
                try:
                    r = read_plus_number(img, small, near, "co")
                except Unsure:
                    continue
                assert r.value != 6, (new, g.sources[0], dx, dy, alpha)


@pytest.mark.slow
def test_every_swap_on_the_grid_never_reads_as_the_original() -> None:  # the property above, exhaustively
    variants = {c: len(v) for c, v in _gain_font().glyphs.items()}
    for case, slot, new, variant, dx, dy, alpha in itertools.product(
        _SWAP_CASES, (0, 1), DIGITS, range(4), (-1, 0, 1), (-1, 0, 1), (0.5, 0.75, 1.0)
    ):
        if variant < variants[new]:
            _swap(case, slot, new, variant, dx, dy, alpha)


FONTS = sorted(d.name for d in GLYPHS.iterdir() if (d / "font.toml").exists())


def test_every_font_is_shipped() -> None:
    assert FONTS == [
        "banner_level",
        "banner_word",
        "concert_digit",
        "concert_mark",
        "concert_word",
        "failure",
        "gain",
        "gain_small",
        "turn_cap",
        "turn_date",
        "turn_goal",
        "turn_mood",
        "turn_perf",
        "turn_sp",
        "turn_stat",
    ]


def test_turn_goal_has_a_residual_check() -> None:  # lavender digits on flat white: a '1' blended over a '4' read 4
    assert shipped_font("turn_goal").residual < 255


@pytest.mark.parametrize("name", FONTS)
def test_font_records_its_sources(name: str) -> None:  # every variant names the dev frames it was cut from
    font = load_font(GLYPHS / name)
    if font.kind == "plus":
        assert set(font.glyphs) - {PREFIX} == {"+", *DIGITS}  # a chevron when dev showed boosted gains
    if PREFIX in font.glyphs:
        assert font.prefix_absent < font.accept[PREFIX]
    for variants in font.glyphs.values():
        for g in variants:
            assert g.sources and all(len(s) == 12 for s in g.sources)
            assert g.image.shape[:2] == g.mask.shape


@pytest.mark.parametrize("name", FONTS)
def test_font_sources_are_dev_frames(name: str) -> None:
    if not (ROOT / "datasets" / "sessions.json").exists():
        pytest.skip("no datasets/")
    split = {r.id: r.split for r in Dataset(ROOT / "datasets").frames()}
    for variants in load_font(GLYPHS / name).glyphs.values():
        for g in variants:
            assert {split.get(s) for s in g.sources} == {"dev"}, (name, g.char)


@pytest.mark.parametrize("preset,want", [(None, "1"), ("4", "4")])
def test_the_bot_runs_blas_single_threaded(preset: str | None, want: str) -> None:
    """The glyph matcher's numpy products are small; OpenBLAS's thread team made them 10-100x slower while the game
    and ONNX Runtime held the cores (ADR 0007). Importing umabot (the CLI's first import) sets one thread before numpy
    loads; an explicit setting wins."""
    import os
    import subprocess
    import sys

    env = {k: v for k, v in os.environ.items() if k != "OPENBLAS_NUM_THREADS"}
    if preset is not None:
        env["OPENBLAS_NUM_THREADS"] = preset
    code = "import umabot, os, sys; assert 'numpy' not in sys.modules; print(os.environ['OPENBLAS_NUM_THREADS'])"
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True, cwd=ROOT)
    assert out.stdout.strip() == want


def test_glyphs_are_never_cut_from_a_golden_frame(tmp_path: Path) -> None:  # Review Focus 5
    ds = Dataset(tmp_path)
    img = np.zeros((1080, 1920, 3), np.uint8)
    gold = ds.add(img, "golden-x", "golden", 1.0)
    dev = ds.add(img + 1, "dev-x", "dev", 1.0)
    assert gold is not None and dev is not None
    assert dev_image(ds, dev.id).shape == (1080, 1920, 3)
    with pytest.raises(ValueError, match="golden"):
        dev_image(ds, gold.id)


# --- solid fonts: the turn screen's numbers on white panels -----------------------------------------------------------

TURN = ROOT / "tests" / "fixtures" / "screens" / "career_turn" / "fs-20261112-195119-792.png"


@functools.cache
def _turn() -> np.ndarray:
    img = cv2.imread(str(TURN))
    assert img is not None
    img.flags.writeable = False
    return img


@pytest.mark.parametrize(
    "font,box,text",
    [
        ("turn_stat", TURN_BOXES["speed"], "233"),
        ("turn_stat", TURN_BOXES["stamina"], "74"),
        ("turn_cap", TURN_BOXES["speed_cap"], "/1624"),
        ("turn_sp", TURN_BOXES["sp"], "191"),
        ("turn_perf", TURN_BOXES["vo"], "23"),
    ],
)
def test_solid_fonts_read_the_turn_numbers(font: str, box: tuple[int, int, int, int], text: str) -> None:
    assert read_solid_number(_turn(), shipped_font(font), box, font).text == text


def test_two_glyphs_merged_into_one_blob_are_unsure() -> None:  # read "23" off the 2 alone, before the blob check
    img = _turn().copy()
    img[730:742, 330:342] = img[730:742, 329:330]  # the 2 and the middle 3 of "233" smeared into one blob
    with pytest.raises(Unsure, match="blob"):
        read_solid_number(img, shipped_font("turn_stat"), TURN_BOXES["speed"], "speed")


def test_a_glyph_cut_by_the_box_is_unsure() -> None:
    x, y, w, h = TURN_BOXES["speed"]
    with pytest.raises(Unsure, match="edge"):
        read_solid_number(_turn(), shipped_font("turn_stat"), (x + 14, y, w - 14, h), "speed")


@settings(max_examples=200, deadline=None, derandomize=True)
@given(
    field=st.sampled_from(["speed", "power", "guts", "wit"]),  # 233, 126, 132, 173
    slot=st.integers(0, 2),
    new=st.sampled_from(DIGITS),
    variant=st.integers(0, 3),
    dx=st.integers(-1, 1),
    dy=st.integers(-1, 1),
    alpha=st.one_of(st.sampled_from([0.5, 0.75, 1.0]), st.floats(0.5, 1.0)),
)
def test_a_swapped_stat_digit_never_reads_as_the_original(
    field: str, slot: int, new: str, variant: int, dx: int, dy: int, alpha: float
) -> None:
    """Review Focus 3 on the turn screen: a digit pasted over one of a stat's digits gives Unsure or another number."""
    font = shipped_font("turn_stat")
    box = TURN_BOXES[field]
    img = _turn().copy()
    original = read_solid_number(img, font, box, field).text
    if new == original[slot]:
        return
    x, y, _, _ = ink_parts(img, box, font.ink)[slot]
    g = font.glyphs[new][variant % len(font.glyphs[new])]
    h, w = g.mask.shape
    region = img[y + g.dy + dy : y + g.dy + dy + h, x + g.dx + dx : x + g.dx + dx + w]
    on = g.mask.astype(bool)
    region[on] = (alpha * g.image[on] + (1 - alpha) * region[on]).astype(np.uint8)
    try:
        got = read_solid_number(img, font, box, field).text
    except Unsure:
        return
    assert got != original, (field, slot, new, variant, dx, dy, alpha)


# --- light fonts: white text on a flat colour (the failure bubble, the facility banner) ------------------------------


def _white_on(colour: tuple[int, int, int], alpha: float = 1.0) -> np.ndarray:
    img = np.zeros((30, 60, 3), np.float32)
    img[:] = colour
    text = np.zeros((30, 60), np.uint8)
    cv2.putText(text, "30", (5, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.8, 255, 2)
    a = alpha * text[..., None].astype(np.float32) / 255.0
    return (a * 255 + (1 - a) * img).astype(np.uint8)


def test_light_text_drops_the_colour_behind_the_text() -> None:  # a blue and an orange failure bubble read alike
    blue, orange = light_text(_white_on((240, 140, 30)), "t"), light_text(_white_on((0, 150, 255)), "t")
    assert np.abs(blue.astype(int) - orange.astype(int)).max() <= 3
    assert blue[0, 0].tolist() == [255, 255, 255] and blue.min() == 0  # background white, text black


def test_light_text_keeps_a_faded_glyph_faded() -> None:  # so the pixel-difference check still refuses it
    assert 100 < light_text(_white_on((240, 140, 30), alpha=0.5), "t").min() < 160


def test_light_text_on_a_light_background_is_unsure() -> None:  # no colour to read white text on
    with pytest.raises(Unsure, match="failure"):
        light_text(np.full((30, 60, 3), 235, np.uint8), "failure")


LIGHT = ("failure", "banner_word", "banner_level", "turn_mood", "concert_digit", "concert_word")


@pytest.mark.parametrize("name", LIGHT)
def test_light_fonts_say_so(name: str) -> None:  # read on light_text, as they were cut
    font = shipped_font(name)
    assert font.kind == "solid" and font.light
    assert min(font.accept.values()) >= 0.9 and font.margin > 0


@functools.cache
def _orange() -> tuple[np.ndarray, tuple[int, int, int, int]]:  # golden-b ad47d1: "30%" in an orange bubble
    from umabot.perception.readers.training import _percent_box, failure_glyph_box

    img = golden("ad47d1adddd2")
    lt, box = light_region(img, failure_glyph_box(_percent_box(img, "speed")), "failure")
    lt.flags.writeable = False
    return lt, box


def test_failure_font_reads_an_orange_bubble() -> None:
    lt, box = _orange()
    assert read_solid_number(lt, replace(shipped_font("failure"), light=False), box, "failure").text == "30%"


@settings(max_examples=200, deadline=None, derandomize=True)
@given(
    slot=st.integers(0, 1),
    new=st.sampled_from(DIGITS),
    variant=st.integers(0, 7),
    dx=st.integers(-1, 1),
    dy=st.integers(-1, 1),
    alpha=st.one_of(st.sampled_from([0.5, 0.75, 1.0]), st.floats(0.5, 1.0)),
)
def test_a_swapped_failure_digit_never_reads_as_the_original(
    slot: int, new: str, variant: int, dx: int, dy: int, alpha: float
) -> None:
    """Review Focus 3 on the failure percent: a digit pasted over "30%" gives Unsure or another number."""
    font = replace(shipped_font("failure"), light=False)
    lt, box = _orange()
    img = lt.copy()
    if new == "30"[slot] or new not in font.glyphs:
        return
    x, y, _, _ = ink_parts(img, box, font.ink)[slot]
    g = font.glyphs[new][variant % len(font.glyphs[new])]
    h, w = g.mask.shape
    region = img[y + g.dy + dy : y + g.dy + dy + h, x + g.dx + dx : x + g.dx + dx + w]
    on = g.mask[: region.shape[0], : region.shape[1]].astype(bool)
    region[on] = (alpha * g.image[: region.shape[0], : region.shape[1]][on] + (1 - alpha) * region[on]).astype(np.uint8)
    try:
        got = read_solid_number(img, font, box, "failure").text
    except Unsure:
        return
    assert got != "30%", (slot, new, variant, dx, dy, alpha)


def _swap_failure(slot: int, new: str, variant: int, dx: int, dy: int, alpha: float) -> None:
    test_a_swapped_failure_digit_never_reads_as_the_original.hypothesis.inner_test(  # type: ignore[attr-defined]
        slot, new, variant, dx, dy, alpha
    )


@pytest.mark.slow
def test_every_failure_swap_on_the_grid_never_reads_as_the_original() -> None:  # the property above, exhaustively
    for slot, new, variant, dx, dy, alpha in itertools.product(
        (0, 1), DIGITS, range(8), (-1, 0, 1), (-1, 0, 1), (0.5, 0.6, 0.75, 1.0)
    ):
        _swap_failure(slot, new, variant, dx, dy, alpha)


@settings(max_examples=150, deadline=None, derandomize=True)
@given(
    stem=st.sampled_from(["ad47d1adddd2", "c559afe7dce2", "8946399c8453"]),  # Speed Lvl 3, Guts Lvl 1, Guts Lvl 1
    new=st.sampled_from("12345"),
    variant=st.integers(0, 2),
    dx=st.integers(-1, 1),
    dy=st.integers(-1, 1),
    alpha=st.one_of(st.sampled_from([0.5, 0.75, 1.0]), st.floats(0.5, 1.0)),
)
def test_a_swapped_level_digit_never_reads_as_the_original(
    stem: str, new: str, variant: int, dx: int, dy: int, alpha: float
) -> None:
    """The banner's level: another level digit pasted over it gives Unsure or another level."""
    from umabot.perception.readers.training import banner_glyphs, banner_words, number_fonts

    fonts = number_fonts()
    img = golden(stem)
    original = banner_glyphs(img, fonts)
    if new == str(original[1]):
        return
    lt, words = banner_words(img, fonts.word.ink)
    x, y, _, _ = words[2][0]
    g = fonts.level.glyphs[new][variant % len(fonts.level.glyphs[new])]
    h, w = g.mask.shape
    lt = lt.copy()
    region = lt[y + g.dy + dy : y + g.dy + dy + h, x + g.dx + dx : x + g.dx + dx + w]
    on = g.mask[: region.shape[0], : region.shape[1]].astype(bool)
    region[on] = (alpha * g.image[: region.shape[0], : region.shape[1]][on] + (1 - alpha) * region[on]).astype(np.uint8)
    parts = ink_parts(lt, (x - 4, y - 4, g.mask.shape[1] + 8, g.mask.shape[0] + 8), fonts.level.ink)
    try:
        got = [char_at(lt, replace(fonts.level, light=False), p, "level", "level")[0].char for p in parts]
    except Unsure:
        return
    assert got != [str(original[1])], (stem, new, variant, dx, dy, alpha)
