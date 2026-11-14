"""Frame watching for the navigator (plan M3 Task 7): thumbnails, stillness, frozen and black frames."""

import numpy as np

from umabot.core.geometry import Rect, Viewport
from umabot.device.port import Frame
from umabot.navigation.watch import Frozen, Stillness, diff, is_black, thumb
from umabot.perception.classify.screens import Screen

VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))


def grey(v: int, size: tuple[int, int] = (108, 192)) -> np.ndarray:
    return np.full((*size, 3), v, np.uint8)


def frame(img: np.ndarray, t: float) -> Frame:
    return Frame(image=img, t=t, viewport=VP)


def test_thumb_is_a_small_grey_int16_image() -> None:
    th = thumb(grey(100, (1080, 1920)))
    assert th.shape == (36, 64) and th.dtype == np.int16 and int(th[0, 0]) == 100


def test_thumb_of_a_grey_image() -> None:
    assert thumb(np.full((1080, 1920), 50, np.uint8)).shape == (36, 64)


def test_diff_is_mean_absolute() -> None:
    assert diff(thumb(grey(100)), thumb(grey(103))) == 3.0
    assert diff(thumb(grey(103)), thumb(grey(100))) == 3.0


def test_is_black() -> None:
    assert is_black(grey(0)) and is_black(grey(8))
    assert not is_black(grey(9))
    assert is_black(grey(20), max_mean=25.0)


def test_stillness_needs_same_screen_and_time() -> None:
    s = Stillness(still_diff=1.5, still_s=0.4)
    img = grey(100)
    assert not s.update(frame(img, 0.0), Screen.CAREER_TURN)
    assert not s.update(frame(img, 0.3), Screen.CAREER_TURN)
    assert not s.update(frame(img, 0.5), Screen.SKILL_LIST)  # another screen: starts over
    assert not s.update(frame(img, 0.8), Screen.SKILL_LIST)
    assert s.update(frame(img, 0.9), Screen.SKILL_LIST)


def test_stillness_starts_over_when_the_frame_changes() -> None:
    s = Stillness(still_diff=1.5, still_s=0.4)
    assert not s.update(frame(grey(100), 0.0), Screen.CAREER_TURN)
    assert not s.update(frame(grey(101), 0.2), Screen.CAREER_TURN)  # within still_diff
    assert not s.update(frame(grey(110), 0.4), Screen.CAREER_TURN)  # changed: starts over at 0.4
    assert not s.update(frame(grey(110), 0.7), Screen.CAREER_TURN)
    assert s.update(frame(grey(110), 0.8), Screen.CAREER_TURN)


def test_stillness_reset() -> None:
    s = Stillness(still_diff=1.5, still_s=0.4)
    s.update(frame(grey(100), 0.0), Screen.CAREER_TURN)
    s.reset()
    assert not s.update(frame(grey(100), 0.5), Screen.CAREER_TURN)
    assert s.update(frame(grey(100), 0.9), Screen.CAREER_TURN)


def test_title_counts_as_still_while_its_background_video_plays() -> None:
    # Live session 2026-11-13: the title screen's background is a video, so whole-frame stillness never came and
    # `nav` timed out there. A tap anywhere starts the game, so a confidently classified title held for still_s is
    # still even though its pixels move.
    s = Stillness(still_diff=1.5, still_s=0.4)
    assert not s.update(frame(grey(60), 0.0), Screen.TITLE)
    assert not s.update(frame(grey(140), 0.2), Screen.TITLE)
    assert s.update(frame(grey(20), 0.45), Screen.TITLE)


def test_other_screens_still_need_unchanged_pixels() -> None:
    s = Stillness(still_diff=1.5, still_s=0.4)
    assert not s.update(frame(grey(60), 0.0), Screen.HOME)
    assert not s.update(frame(grey(140), 0.2), Screen.HOME)
    assert not s.update(frame(grey(20), 0.45), Screen.HOME)


def test_frozen_after_unchanged_time() -> None:
    fz = Frozen(after_s=20.0, max_diff=0.5)
    img = grey(100)
    assert not fz.update(frame(img, 0.0))
    assert not fz.update(frame(img, 19.9))
    assert fz.update(frame(img, 20.0))


def test_frozen_starts_over_when_pixels_move() -> None:
    fz = Frozen(after_s=20.0, max_diff=0.5)
    assert not fz.update(frame(grey(100), 0.0))
    assert not fz.update(frame(grey(102), 15.0))  # moved: the reference is now this frame
    assert not fz.update(frame(grey(102), 34.0))
    assert fz.update(frame(grey(102), 35.0))


def test_frozen_compares_with_its_reference_not_the_last_frame() -> None:  # a slow drift is still movement
    fz = Frozen(after_s=20.0, max_diff=0.5)
    fz.update(frame(grey(100), 0.0))
    fz.update(frame(grey(100), 10.0))
    assert not fz.update(frame(grey(101), 20.0))  # 1.0 from the reference at t=0: moved


def test_frozen_reset() -> None:
    fz = Frozen(after_s=20.0, max_diff=0.5)
    fz.update(frame(grey(100), 0.0))
    fz.reset()
    assert not fz.update(frame(grey(100), 20.0))
    assert fz.update(frame(grey(100), 40.0))
