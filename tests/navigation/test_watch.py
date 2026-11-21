"""Frame watching for the navigator (plan M3 Task 7): thumbnails, stillness, frozen and black frames."""

from pathlib import Path

import numpy as np
import pytest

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


# --- ambient motion (live 2026-11-13: Kitasan's idle animation on the training preview) ----------------------------

STILLNESS_FIX = Path(__file__).resolve().parents[1] / "fixtures" / "stillness"


def feed(s: Stillness, thumbs: list[np.ndarray], screen: Screen, dt: float = 0.1, t0: float = 0.0) -> list[bool]:
    return [s.update(frame(grey(0), t0 + i * dt), screen, th) for i, th in enumerate(thumbs)]


@pytest.mark.parametrize(
    ("name", "dt"), [("kitasan-training-preview-thumbs.npy", 0.25), ("kitasan-training-preview-thumbs-016s.npy", 0.16)]
)
def test_a_character_idling_on_an_otherwise_still_screen_settles(name: str, dt: float) -> None:
    # The whole-frame difference stayed at 1.5-7.0 on Kitasan's training preview; the buttons, stats and header were
    # still. Cells that move in most frames are ambient and left out once learnt.
    thumbs = list(np.load(STILLNESS_FIX / name))
    s = Stillness(still_diff=1.5, still_s=0.4)
    got = feed(s, thumbs, Screen.TRAINING_PREVIEW, dt=dt)
    assert any(got), "never still"
    # the steady rule (idle motion under STEADY_DIFF) settles it after STEADY_S, not before
    from umabot.navigation.watch import STEADY_S

    assert not any(g for i, g in enumerate(got) if i * dt < STEADY_S - 1e-9)


def bumpy(n: int, block: tuple[slice, slice], every: int = 1) -> list[np.ndarray]:
    """A still 64x36 thumbnail where `block` changes on every `every`-th frame."""
    out = []
    for i in range(n):
        th = np.full((36, 64), 100, np.int16)
        if i % every == 0:
            th[block] = 100 + (60 if (i // every) % 2 else -60)
        out.append(th)
    return out


def test_ambient_motion_in_a_small_area_is_ignored() -> None:
    s = Stillness(still_diff=1.5, still_s=0.4)
    got = feed(s, bumpy(40, (slice(8, 30), slice(20, 34))), Screen.CAREER_TURN)
    assert any(got) and not any(got[:10])


def test_a_one_off_change_still_resets_stillness() -> None:
    # An element sliding in once (event choices) is not ambient: the screen counts as still only still_s after it.
    s = Stillness(still_diff=1.5, still_s=0.4)
    thumbs = [np.full((36, 64), 100, np.int16) for _ in range(30)]
    for th in thumbs[15:]:
        th[10:20, 10:40] = 160  # appears at frame 15 and stays
    got = feed(s, thumbs, Screen.EVENT_CHOICE)
    assert not got[15] and not got[16] and not got[18]  # 0.3 s after the change: not yet
    assert got[20]  # 0.5 s after it


def test_a_screen_that_mostly_moves_is_never_still() -> None:
    # A video or a transition: if most of the frame keeps moving nothing is masked (at most 40 % may be ambient).
    s = Stillness(still_diff=1.5, still_s=0.4)
    assert not any(feed(s, bumpy(60, (slice(0, 30), slice(0, 50))), Screen.CAREER_TURN))


def test_steady_idle_motion_counts_as_still_after_steady_s() -> None:
    # the owner's old UmaBot (core/engine.py settle_rule, "steady"): the Training screen never goes still (its trainee
    # idles at 4-6.7 per pair), so motion under STEADY_DIFF for STEADY_S counts as settled
    from umabot.navigation.watch import STEADY_S

    s = Stillness(still_diff=1.5, still_s=0.4)
    t, v, out = 0.0, 100, []
    while t <= STEADY_S + 0.25:
        out.append((round(t, 2), s.update(frame(grey(v), t), Screen.TRAINING_PREVIEW)))
        t, v = t + 0.1, (104 if v == 100 else 100)  # diff 4 every frame: never still by still_diff
    assert all(not ok for tt, ok in out if tt < STEADY_S - 1e-9)
    assert out[-1][1]


def test_motion_over_steady_diff_never_settles() -> None:
    s = Stillness(still_diff=1.5, still_s=0.4)
    v = 100
    for i in range(30):
        assert not s.update(frame(grey(v), i * 0.1), Screen.TRAINING_PREVIEW)
        v = 110 if v == 100 else 100  # diff 10: a real change every frame


def test_the_career_end_rank_screen_counts_as_still_while_confetti_falls() -> None:
    # Soak 2026-11-21 (run 5a72c43d): confetti and the trainee's idle kept the rank screen moving for over 70 s, so
    # `result` never settled, Next was never tapped and recovery restarted the game. Its only edges tap a template
    # button (next_button, next_chibi) that stays put, so a `result` held for still_s is enough.
    thumbs = np.load(Path(__file__).parents[1] / "fixtures" / "stillness" / "career-end-rank-confetti-thumbs.npy")
    s = Stillness(still_diff=1.5, still_s=0.4)
    times = (0.0, 0.2, 0.3, 0.45)  # still_s is 0.4: settled on the last frame, not before
    got = [s.update(frame(grey(0), t), Screen.RESULT, th=thumbs[i % 2]) for i, t in enumerate(times)]
    assert got == [False, False, False, True]
