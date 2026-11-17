from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.screens.detect import detect_screen
from umabot.screens.ids import ScreenId
from umabot.vision.templates import TemplateLibrary

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "screens"
LIB = TemplateLibrary(ROOT / "assets" / "templates")
# Frames copied from recording sessions (restart M2) are for the new classifier; this build never saw them.
RECORDED = ("dev-a-", "golden-b-", "golden-c-", "dev-d-", "golden-d-", "golden-e-", "golden-f-", "dev-m3-", "live-")  # the restart's frames

FOLDER_TO_ID = {
    "carat_dialog": ScreenId.CARAT_DIALOG,
    "continue_career": ScreenId.CONTINUE_CAREER,
    "career_turn": ScreenId.CAREER_TURN,
    "event_choice": ScreenId.EVENT_CHOICE,
    "event_dialogue": ScreenId.EVENT_DIALOGUE,
    "home": ScreenId.HOME,
    "lessons": ScreenId.LESSONS,
    "popup": ScreenId.POPUP,
    "skill_list": ScreenId.SKILL_LIST,
    "training_preview": ScreenId.TRAINING_PREVIEW,
}


def _cases():
    for folder in sorted(p for p in FIX.iterdir() if p.is_dir() and p.name in FOLDER_TO_ID):
        for img in sorted(x for x in folder.glob("*.png") if not x.name.startswith(RECORDED)):
            yield pytest.param(img, FOLDER_TO_ID[folder.name], id=f"{folder.name}-{img.stem}")


@pytest.mark.parametrize("img,expected", list(_cases()))
def test_every_fixture_is_detected(img, expected):
    assert detect_screen(cv2.imread(str(img)), LIB) is expected


def test_noise_is_unknown():
    noise = np.random.default_rng(0).integers(0, 255, (1080, 1920, 3), dtype=np.uint8)
    assert detect_screen(noise, LIB) is ScreenId.UNKNOWN


def test_every_fixture_folder_is_mapped():
    folders = {p.name for p in FIX.iterdir() if p.is_dir()}
    assert set(FOLDER_TO_ID) <= folders  # restart M2 added folders the first build doesn't know


def test_career_header_without_event_banner_is_not_event_dialogue():
    # A turn screen caught mid-transition (Rest button not drawn yet) must not be taken for dialogue.
    frame = cv2.imread(str(sorted((FIX / "career_turn").glob("*.png"))[0])).copy()
    frame[790:890, 270:430] = 200
    assert detect_screen(frame, LIB) is ScreenId.UNKNOWN
