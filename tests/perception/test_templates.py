# Ported from the first build (tests/vision/test_templates.py).
import tomllib
from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.perception.match.templates import Match, TemplateLibrary, to_reference

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures" / "screens"
LIB = ROOT / "assets" / "templates"

# template name -> the fixture folders it may match (it must match at least one frame of each, and nothing elsewhere).
# The `transition` folder holds frames caught mid-animation: any anchor may show there half-drawn, so a match in it is
# never a failure; list `transition` only for an anchor that exists to recognise one (a splash used as a forbid).
EXPECTED = {
    "back_button": {"lessons", "race_list", "skill_list", "training_preview"},
    "bond_max": {"training_preview"},  # only frames with a maxed card in the first slot
    "cancel_button": {"continue_career", "dialog"},
    "carat_icon": {"carat_dialog"},
    "choices_title": {"event_choice"},
    "close_button": {"carat_dialog", "popup"},
    "concert_ff": {"concert_live"},
    "concert_in": {"transition"},  # the "Concert in N turns" splash over a turn or race-day screen
    "continue_career_title": {"continue_career"},
    "effects_button": {"event_choice"},
    "event_banner": {"event_choice", "event_dialogue"},  # support-card events only
    "gain_plus": {"training_preview"},
    # The same red '!' marks a facility with a hint and a turn-screen button when something is new (race_day fixture,
    # the summer-camp Training button).
    "hint_badge": {"training_preview", "race_day", "career_turn"},
    "hint_card": {"training_preview"},  # only frames where the selected facility's card has a hint
    "hdr_career": {"career_turn", "event_choice", "event_dialogue", "race_day"},
    "hdr_concert": {"concert"},
    "hdr_learn": {"skill_list"},
    "hdr_lessons": {"lessons"},
    "hdr_race_list": {"race_list"},
    "hdr_training": {"training_preview", "event_dialogue"},  # an event during training keeps the Training header
    "infirmary_off": {"career_turn"},
    "infirmary_off_summer": {"career_turn"},  # summer-camp turn screen only
    "home_team_rank": {"home"},
    "menu_button": {
        "career_turn",
        "concert",
        "event_choice",
        "event_dialogue",
        "lessons",
        "race_day",
        "race_list",
        "skill_list",
        "training_preview",
        "unknown",  # the Race Recommendations dialog
    },
    "next_button": {"result"},
    "now_loading": {"loading"},
    "predictions": {"race_list"},
    "race_day": {"race_day"},
    "rest_button": {"career_turn"},
    "rest_rec_button": {"career_turn"},  # summer camp: "Rest & Recreation" replaces Rest
    "tap_prompt": {"race_placing"},
    "title_criware": {"title"},
    "trainee_event": {"event_choice", "event_dialogue"},
    "view_results": {"paddock"},
    "watch_concert": {"result"},  # Grand Concert race result: Watch Concert beside Next
}
TRANSITION = "transition"


def noise(seed: int = 0) -> np.ndarray:
    return np.random.default_rng(seed).integers(0, 255, (1080, 1920, 3), dtype=np.uint8)


def write_template(lib: Path, name: str, img: np.ndarray, box: tuple[int, int, int, int], pad: int) -> None:
    lib.mkdir(parents=True, exist_ok=True)
    x, y, w, h = box
    cv2.imwrite(str(lib / f"{name}.png"), img[y : y + h, x : x + w])
    sx, sy = max(0, x - pad), max(0, y - pad)
    sw, sh = min(1920 - sx, w + 2 * pad), min(1080 - sy, h + 2 * pad)
    with (lib / "templates.toml").open("a", encoding="utf-8") as f:
        f.write(f"[{name}]\nbox = [{x}, {y}, {w}, {h}]\nthreshold = 0.85\nsearch = [{sx}, {sy}, {sw}, {sh}]\n")


@pytest.fixture
def synthetic(tmp_path: Path) -> tuple[TemplateLibrary, np.ndarray]:
    frame = noise(1)
    patch = noise(2)[:30, :40]
    frame[300:330, 500:540] = patch
    write_template(tmp_path / "lib", "patch", frame, (500, 300, 40, 30), pad=40)
    return TemplateLibrary(tmp_path / "lib"), patch


def test_find_locates_pasted_patch(synthetic: tuple[TemplateLibrary, np.ndarray]) -> None:
    lib, patch = synthetic
    frame = noise(3)
    frame[310:340, 520:560] = patch
    m = lib.find(frame, "patch")
    assert isinstance(m, Match)
    assert abs(m.center[0] - 540) <= 1 and abs(m.center[1] - 325) <= 1 and m.score > 0.95


def test_find_on_a_smaller_frame_scales_to_reference(tmp_path: Path) -> None:
    frame = np.full((1080, 1920, 3), 200, np.uint8)  # a drawn shape survives resizing; noise would not
    cv2.circle(frame, (520, 315), 18, (20, 60, 220), -1)
    cv2.rectangle(frame, (505, 300), (535, 330), (0, 0, 0), 3)
    write_template(tmp_path / "lib", "shape", frame, (495, 290, 50, 50), pad=40)
    lib = TemplateLibrary(tmp_path / "lib")
    small = cv2.resize(frame, (1291, 726), interpolation=cv2.INTER_AREA)
    assert to_reference(small).shape == (1080, 1920, 3)
    m = lib.find(small, "shape")
    assert m is not None and abs(m.center[0] - 520) <= 3 and abs(m.center[1] - 315) <= 3


def test_find_searches_a_given_box_instead_of_the_default(synthetic: tuple[TemplateLibrary, np.ndarray]) -> None:
    lib, patch = synthetic
    frame = noise(3)
    frame[800:830, 1500:1540] = patch  # far outside the template's own search box
    assert lib.find(frame, "patch") is None
    m = lib.find(frame, "patch", search=(1450, 760, 140, 110))
    assert m is not None and m.box[:2] == (1500, 800)
    assert lib.find(frame, "patch", search=(100, 100, 140, 110)) is None


def test_find_returns_none_when_absent(synthetic: tuple[TemplateLibrary, np.ndarray]) -> None:
    lib, _ = synthetic
    assert lib.find(noise(4), "patch") is None


def test_find_all_returns_each_copy(tmp_path: Path) -> None:
    frame = noise(5)
    patch = noise(6)[:30, :40]
    f0 = frame.copy()
    f0[100:130, 100:140] = patch
    write_template(tmp_path / "lib", "p", f0, (100, 100, 40, 30), pad=1000)
    lib = TemplateLibrary(tmp_path / "lib")
    for x, y in [(200, 200), (600, 400), (900, 800)]:
        frame[y : y + 30, x : x + 40] = patch
    assert len(lib.find_all(frame, "p")) == 3


def test_unknown_template_raises(synthetic: tuple[TemplateLibrary, np.ndarray]) -> None:
    lib, _ = synthetic
    with pytest.raises(KeyError):
        lib.find(noise(), "nope")


def test_shipped_library_has_every_expected_template() -> None:
    meta = tomllib.loads((LIB / "templates.toml").read_text(encoding="utf-8"))
    assert set(EXPECTED) <= set(meta)


FOLDERS = {f.name: sorted(f.glob("*.png")) for f in sorted(FIXTURES.iterdir()) if f.is_dir()}


def test_every_template_has_an_expectation() -> None:
    assert set(EXPECTED) == set(TemplateLibrary(LIB).names())


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_template_found_on_its_screens(name: str) -> None:
    lib = TemplateLibrary(LIB)
    for folder in EXPECTED[name]:
        assert any(lib.find(cv2.imread(str(p)), name) for p in FOLDERS[folder]), f"{name} not found in {folder}"


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_template_never_found_elsewhere(name: str) -> None:
    lib = TemplateLibrary(LIB)
    for folder, paths in FOLDERS.items():
        if folder in EXPECTED[name] or folder == TRANSITION:
            continue
        for p in paths:
            m = lib.find(cv2.imread(str(p)), name)
            assert m is None, f"{name} matched {folder}/{p.name} at {m.score:.3f}"
