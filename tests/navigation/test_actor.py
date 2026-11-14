from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.core.geometry import NormPoint, Rect, Viewport, ref_to_norm
from umabot.device.fake import FakeDevice
from umabot.navigation.actor import Actor
from umabot.navigation.carat_guard import CaratBlocked
from umabot.perception.match.templates import TemplateLibrary

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "screens"
LIB = TemplateLibrary(ROOT / "assets" / "templates")
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))
CARAT = cv2.imread(str(sorted((FIX / "carat_dialog").glob("*.png"))[0]))
TURN = cv2.imread(str(sorted((FIX / "career_turn").glob("*.png"))[0]))


class FakeOcr:
    def __init__(self, text: str = "") -> None:
        self.text = text

    def read_text(self, img: np.ndarray, box: tuple[int, int, int, int] | None = None, multiline: bool = False) -> str:
        return self.text


def actor(dev: FakeDevice, text: str = "") -> Actor:
    return Actor(dev, LIB, FakeOcr(text), log=lambda s: None)


def test_tap_refused_on_carat_dialog() -> None:  # Review Focus 4
    dev = FakeDevice([CARAT], VP)
    with pytest.raises(CaratBlocked):
        actor(dev).tap(ref_to_norm(553, 642), "advance")
    assert dev.clicks == []


def test_confirm_refused_on_carat_word() -> None:
    dev = FakeDevice([np.full((1080, 1920, 3), 240, np.uint8)], VP)
    with pytest.raises(CaratBlocked):
        actor(dev, "Use 50 Carats").confirm(ref_to_norm(760, 152), "use")
    assert dev.clicks == []


def test_actor_uses_a_fresh_frame() -> None:
    dev = FakeDevice([TURN, CARAT], VP)
    dev.frame()  # the caller looked at the turn screen; a carat dialog has opened since
    with pytest.raises(CaratBlocked):
        actor(dev).tap(NormPoint(x=0.5, y=0.5), "x")
    assert dev.clicks == []


def test_drag_refused_on_carat_dialog() -> None:  # M4.3: the skill list's scroll is guarded like a tap
    dev = FakeDevice([CARAT], VP)
    with pytest.raises(CaratBlocked):
        actor(dev).drag(ref_to_norm(520, 760), ref_to_norm(520, 470), "skill_scroll_down")
    assert dev.drags == [] and dev.clicks == []


def test_drag_on_normal_screen() -> None:
    dev = FakeDevice([TURN], VP)
    a, b = ref_to_norm(520, 760), ref_to_norm(520, 470)
    actor(dev).drag(a, b, "skill_scroll_down")
    assert dev.drags == [(a, b, "skill_scroll_down")] and dev.clicks == []


def test_tap_clicks_normal_screen() -> None:
    dev = FakeDevice([TURN], VP)
    p = ref_to_norm(555, 840)
    actor(dev).tap(p, "training")
    assert dev.clicks == [(p, "training")]


def test_confirm_clicks_normal_screen() -> None:
    dev = FakeDevice([TURN], VP)
    p = ref_to_norm(350, 840)
    actor(dev).confirm(p, "rest")
    assert dev.clicks == [(p, "rest")]


class TimedDevice:
    """Serves frames with chosen capture times; records clicks and when the last one happened."""

    def __init__(self, frames: list[tuple[np.ndarray, float]], last_click_t: float | None) -> None:
        self.frames = frames
        self.i = 0
        self.last_click_t = last_click_t
        self.clicks: list[tuple[NormPoint, str]] = []
        self.keys: list[tuple[str, str]] = []

    def frame(self):  # type: ignore[no-untyped-def]
        from umabot.device.port import Frame

        img, t = self.frames[min(self.i, len(self.frames) - 1)]
        self.i += 1
        return Frame(image=img, t=t, viewport=VP)

    def click(self, p: NormPoint, label: str) -> None:
        self.clicks.append((p, label))

    def key(self, key: str, label: str) -> None:
        self.keys.append((key, label))

    def is_foreground(self) -> bool:
        return True


def test_guard_skips_frames_older_than_the_last_click() -> None:  # reviewer finding 3
    dev = TimedDevice([(TURN, 1.0), (CARAT, 2.0)], last_click_t=1.5)  # the 1.0 frame predates the last click
    a = Actor(dev, LIB, FakeOcr(), log=lambda s: None, settle_s=0.3, max_wait_s=1.0)  # type: ignore[arg-type]
    with pytest.raises(CaratBlocked):
        a.tap(NormPoint(x=0.5, y=0.5), "next")
    assert dev.clicks == []


def test_no_frame_newer_than_the_last_click_means_no_click() -> None:
    from umabot.device.port import GameUnavailable

    dev = TimedDevice([(TURN, 1.0)], last_click_t=1.5)
    a = Actor(dev, LIB, FakeOcr(), log=lambda s: None, settle_s=0.3, max_wait_s=0.2)  # type: ignore[arg-type]
    with pytest.raises(GameUnavailable):
        a.tap(NormPoint(x=0.5, y=0.5), "next")
    assert dev.clicks == []


def test_fake_device_records_its_last_click_time() -> None:
    dev = FakeDevice([TURN], VP)
    f = dev.frame()
    dev.click(NormPoint(x=0.5, y=0.5), "x")
    assert dev.last_click_t is not None and dev.last_click_t > f.t


class FakeClock:
    def __init__(self) -> None:
        self.t = 0.0

    def now(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:
        self.t += s


def test_back_allowed_on_carat_dialog() -> None:  # Escape only cancels or closes (ADR 0002)
    dev = FakeDevice([CARAT], VP)
    actor(dev).back("cancel carat")
    assert dev.keys == [("escape", "cancel carat")] and dev.clicks == []


def test_back_waits_for_a_frame_after_the_last_input() -> None:
    dev = TimedDevice([(TURN, 1.0), (TURN, 1.6), (TURN, 2.0)], last_click_t=1.5)  # 1.6 is too soon after 1.5
    clk = FakeClock()
    a = Actor(dev, LIB, FakeOcr(), log=lambda s: None, settle_s=0.3, clock=clk.now, sleep=clk.sleep)  # type: ignore[arg-type]
    a.back("back")
    assert dev.i == 3 and dev.keys == [("escape", "back")]


def test_back_without_a_fresh_frame_sends_nothing() -> None:
    from umabot.device.port import GameUnavailable

    dev = TimedDevice([(TURN, 1.0)], last_click_t=1.5)
    clk = FakeClock()
    a = Actor(dev, LIB, FakeOcr(), log=lambda s: None, max_wait_s=3.0, clock=clk.now, sleep=clk.sleep)  # type: ignore[arg-type]
    with pytest.raises(GameUnavailable):
        a.back("back")
    assert dev.keys == [] and 3.0 <= clk.now() < 3.1  # waited on the injected clock, not real time


# --- the TROPHY WON! popup: a reward row that shows the carat icon (live 2026-11-14, dev-m4a cbaa83e63e45) ----------

TROPHY = cv2.imread(str(ROOT / "tests" / "fixtures" / "dialogs" / "trophy_won" / "dev-m4a-cbaa83e63e45.png"))
REWARD_ROW = (250, 576, 200, 120)  # the reward icon's area (dialogs.reward_area on this frame)
CLOSE = ref_to_norm(553, 774)


def test_close_on_the_trophy_popup_is_refused_without_its_reward_row() -> None:
    dev = FakeDevice([TROPHY], VP)
    with pytest.raises(CaratBlocked):
        actor(dev).tap(CLOSE, "trophy_won:close_button")
    assert dev.clicks == []


def test_close_on_the_trophy_popup_is_tapped_with_its_reward_row_allowed() -> None:
    dev = FakeDevice([TROPHY], VP)
    actor(dev).tap(CLOSE, "trophy_won:close_button", carats_allowed_in=REWARD_ROW)
    assert dev.clicks == [(CLOSE, "trophy_won:close_button")]


def test_a_tap_inside_the_allowed_area_is_refused() -> None:
    dev = FakeDevice([TROPHY], VP)
    with pytest.raises(CaratBlocked):
        actor(dev).tap(ref_to_norm(327, 640), "on the reward", carats_allowed_in=REWARD_ROW)
    assert dev.clicks == []


def test_a_carat_outside_the_allowed_area_still_refuses() -> None:
    img = TROPHY.copy()
    x, y, w, h = LIB.meta["carat_icon"]["box"]
    img[400 : 400 + h, 600 : 600 + w] = CARAT[y : y + h, x : x + w]
    dev = FakeDevice([img], VP)
    with pytest.raises(CaratBlocked):
        actor(dev).tap(CLOSE, "trophy_won:close_button", carats_allowed_in=REWARD_ROW)
    assert dev.clicks == []


def test_an_allowed_area_on_a_real_carat_dialog_changes_nothing() -> None:  # Recover TP: its icon is elsewhere
    dev = FakeDevice([CARAT], VP)
    with pytest.raises(CaratBlocked):
        actor(dev).tap(ref_to_norm(553, 642), "x", carats_allowed_in=REWARD_ROW)
    assert dev.clicks == []
