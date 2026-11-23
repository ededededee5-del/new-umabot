from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.tools.capture_tool import cut_template
from umabot.vision.templates import Match, TemplateLibrary

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures" / "screens"
LIB = ROOT / "assets" / "templates"
# Frames copied from recording sessions (restart M2) are for the new classifier; this build never saw them.
# laptop-: the restart's live frames from the laptop (2026-11-22), like live-; a Team Rank A Home has no lower-rank badge
RECORDED = ("dev-a-", "golden-b-", "golden-c-", "dev-d-", "golden-d-", "golden-e-", "golden-f-", "dev-m3-", "live-", "laptop-")

# template name -> the fixture folders it must be found in (and nowhere else)
EXPECTED = {
    "hdr_career": {"career_turn", "event_choice", "event_dialogue"},
    "hdr_training": {"training_preview"},
    "hdr_learn": {"skill_list"},
    "hdr_lessons": {"lessons"},
    "rest_button": {"career_turn"},
    "effects_button": {"event_choice"},
    "close_button": {"carat_dialog", "popup"},
    "carat_icon": {"carat_dialog"},
    "continue_career_title": {"continue_career"},
    "event_banner": {"event_choice", "event_dialogue"},
    "home_team_rank": {"home"},
}


def _noise(seed=0):
    return np.random.default_rng(seed).integers(0, 255, (1080, 1920, 3), dtype=np.uint8)


@pytest.fixture
def synthetic_lib(tmp_path):
    frame = _noise(1)
    patch = _noise(2)[:30, :40]
    frame[300:330, 500:540] = patch
    src = tmp_path / "src.png"
    cv2.imwrite(str(src), frame)
    cut_template(src, "patch", (500, 300, 40, 30), tmp_path / "lib")
    return TemplateLibrary(tmp_path / "lib"), patch


def test_find_locates_pasted_patch(synthetic_lib):
    lib, patch = synthetic_lib
    frame = _noise(3)
    frame[310:340, 520:560] = patch  # moved 20 px, still inside the search area
    m = lib.find(frame, "patch")
    assert isinstance(m, Match)
    assert abs(m.center[0] - 540) <= 1 and abs(m.center[1] - 325) <= 1
    assert m.score > 0.95


def test_find_returns_none_when_absent(synthetic_lib):
    lib, _ = synthetic_lib
    assert lib.find(_noise(4), "patch") is None


def test_find_all_returns_each_copy(tmp_path):
    frame = _noise(5)
    patch = _noise(6)[:30, :40]
    src = tmp_path / "s.png"
    f0 = frame.copy()
    f0[100:130, 100:140] = patch
    cv2.imwrite(str(src), f0)
    cut_template(src, "p", (100, 100, 40, 30), tmp_path / "lib", search_pad=1000)
    lib = TemplateLibrary(tmp_path / "lib")
    for x, y in [(200, 200), (600, 400), (900, 800)]:
        frame[y:y + 30, x:x + 40] = patch
    assert len(lib.find_all(frame, "p")) == 3


def test_unknown_template_raises(synthetic_lib):
    lib, _ = synthetic_lib
    with pytest.raises(KeyError):
        lib.find(_noise(), "nope")


def _fixture_cases():
    folders = sorted(p for p in FIXTURES.iterdir() if p.is_dir() and p.name in {"carat_dialog", "continue_career", "career_turn", "event_choice", "event_dialogue", "home", "lessons", "popup", "skill_list", "training_preview"})
    for name, where in EXPECTED.items():
        for folder in folders:
            for img in sorted(x for x in folder.glob("*.png") if not x.name.startswith(RECORDED)):
                yield pytest.param(name, img, folder.name in where, id=f"{name}-{folder.name}-{img.stem}")


@pytest.mark.parametrize("name,img,should_find", list(_fixture_cases()))
def test_templates_on_fixtures(name, img, should_find):
    lib = TemplateLibrary(LIB)
    m = lib.find(cv2.imread(str(img)), name)
    assert (m is not None) == should_find, f"score={None if m is None else round(m.score, 3)}"
