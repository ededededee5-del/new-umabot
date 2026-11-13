from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.core.geometry import Rect
from umabot.device.calibrate import CalibrationError, detect_viewport

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "screens"


def textured(h: int, w: int) -> np.ndarray:
    rng = np.random.default_rng(0)
    return rng.integers(40, 255, size=(h, w, 3), dtype=np.uint8)


def test_detects_full_frame() -> None:
    vp = detect_viewport(textured(1080, 1920), Rect(left=0, top=0, width=1920, height=1080))
    assert vp.game == Rect(left=0, top=0, width=1920, height=1080)


def test_detects_letterbox() -> None:
    f = np.zeros((1200, 1920, 3), np.uint8)
    f[60:1140] = textured(1080, 1920)
    vp = detect_viewport(f, Rect(left=0, top=0, width=1920, height=1200))
    assert vp.game == Rect(left=0, top=60, width=1920, height=1080)


def test_detects_pillarbox() -> None:
    f = np.zeros((1080, 2560, 3), np.uint8)
    f[:, 320:2240] = textured(1080, 1920)
    vp = detect_viewport(f, Rect(left=0, top=0, width=2560, height=1080))
    assert vp.game == Rect(left=320, top=0, width=1920, height=1080)


def test_black_frame_raises() -> None:
    with pytest.raises(CalibrationError):
        detect_viewport(np.zeros((1080, 1920, 3), np.uint8), Rect(left=0, top=0, width=1920, height=1080))


def test_wrong_aspect_content_raises() -> None:
    f = np.zeros((1080, 1920, 3), np.uint8)
    f[40:1040, 460:1460] = textured(1000, 1000)
    with pytest.raises(CalibrationError):
        detect_viewport(f, Rect(left=0, top=0, width=1920, height=1080))


def test_frame_size_must_match_client() -> None:
    with pytest.raises(CalibrationError):
        detect_viewport(textured(720, 1280), Rect(left=0, top=0, width=1920, height=1080))


@pytest.mark.parametrize("path", sorted((FIX).glob("*/fs-*.png")), ids=lambda p: p.name)
def test_real_fullscreen_fixtures(path: Path) -> None:
    img = cv2.imread(str(path))
    vp = detect_viewport(img, Rect(left=0, top=0, width=img.shape[1], height=img.shape[0]))
    assert vp.game == Rect(left=0, top=0, width=1920, height=1080)
