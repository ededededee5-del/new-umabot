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


def _fixture_cases():  # type: ignore[no-untyped-def]
    folders = sorted(p for p in FIXTURES.iterdir() if p.is_dir())
    for name, where in EXPECTED.items():
        for folder in folders:
            for img in sorted(folder.glob("*.png")):
                yield pytest.param(name, img, folder.name in where, id=f"{name}-{folder.name}-{img.stem}")


@pytest.mark.parametrize("name,img,should_find", list(_fixture_cases()))
def test_templates_on_fixtures(name: str, img: Path, should_find: bool) -> None:
    m = TemplateLibrary(LIB).find(cv2.imread(str(img)), name)
    assert (m is not None) == should_find, f"score={None if m is None else round(m.score, 3)}"
