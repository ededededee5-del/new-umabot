from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.core.geometry import Rect, Viewport
from umabot.device.port import Frame
from umabot.perception.classify.screens import Screen, classify, load_rules
from umabot.perception.match.templates import TemplateLibrary

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "screens"
LIB = TemplateLibrary(ROOT / "assets" / "templates")
RULES = load_rules(ROOT / "config" / "screens.yaml")
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))


def frame(img: np.ndarray) -> Frame:
    return Frame(image=img, t=1.0, viewport=VP)


def _cases():  # type: ignore[no-untyped-def]
    for folder in sorted(p for p in FIX.iterdir() if p.is_dir()):
        for img in sorted(folder.glob("*.png")):
            yield pytest.param(img, folder.name, id=f"{folder.name}-{img.stem}")


@pytest.mark.parametrize("img,expected", list(_cases()))
def test_every_fixture_is_classified(img: Path, expected: str) -> None:
    g = classify(frame(cv2.imread(str(img))), LIB, RULES)
    assert g.screen == Screen(expected)
    assert 0.0 < g.confidence <= 1.0


def test_every_fixture_folder_is_a_screen() -> None:
    assert {p.name for p in FIX.iterdir() if p.is_dir()} <= {s.value for s in Screen}


def test_noise_is_unknown() -> None:
    noise = np.random.default_rng(0).integers(0, 255, (1080, 1920, 3), dtype=np.uint8)
    g = classify(frame(noise), LIB, RULES)
    assert g.screen is Screen.UNKNOWN and g.confidence == 0.0


def test_black_frame_is_unknown() -> None:
    assert classify(frame(np.zeros((1080, 1920, 3), np.uint8)), LIB, RULES).screen is Screen.UNKNOWN


def test_painted_anchor_is_unknown() -> None:  # a turn screen mid-transition: Rest button not drawn yet
    img = cv2.imread(str(sorted((FIX / "career_turn").glob("*.png"))[0])).copy()
    img[790:890, 270:430] = 200
    assert classify(frame(img), LIB, RULES).screen is Screen.UNKNOWN


def test_popup_over_turn_is_popup() -> None:  # Review Focus 1
    turn = cv2.imread(str(sorted((FIX / "career_turn").glob("fs-*.png"))[0])).astype(np.float32)
    popup = cv2.imread(str(sorted((FIX / "popup").glob("*.png"))[0]))
    img = (turn * 0.6).astype(np.uint8)  # the game dims what is behind a dialog
    img[740:808, 430:676] = popup[740:808, 430:676]  # the dialog's Close button (at y 745 in this fixture)
    assert classify(frame(img), LIB, RULES).screen is Screen.POPUP


def test_carat_dialog_is_confident_despite_close_button() -> None:
    img = cv2.imread(str(sorted((FIX / "carat_dialog").glob("*.png"))[0]))
    g = classify(frame(img), LIB, RULES)
    assert g.screen is Screen.CARAT_DIALOG and g.confidence > 0.3


def test_carat_rule_is_first(tmp_path: Path) -> None:
    p = tmp_path / "s.yaml"
    p.write_text("rules:\n  - {screen: home, need: [home_team_rank]}\n  - {screen: carat_dialog, need: [carat_icon]}\n")
    with pytest.raises(ValueError, match="carat_dialog"):
        load_rules(p)


def test_unknown_screen_name_rejected(tmp_path: Path) -> None:
    p = tmp_path / "s.yaml"
    p.write_text("rules:\n  - {screen: carat_dialog, need: [carat_icon]}\n  - {screen: hoem, need: [x]}\n")
    with pytest.raises(ValueError):
        load_rules(p)
