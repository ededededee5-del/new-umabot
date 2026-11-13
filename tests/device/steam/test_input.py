# Mouse tests ported from the first build (tests/platform/test_input_capture_hotkeys.py), plus owner activity.
import pytest

from umabot.core.config import InputConfig, SafetyConfig
from umabot.device.port import OwnerActivity, StopRequested
from umabot.device.steam.input import DryRunMouse, SendInputMouse

SAFETY = SafetyConfig()
NO_DELAY = InputConfig(jitter_px=0, min_delay_s=0.0, max_delay_s=0.0, focus_settle_s=0.0)


class FakeWindow:
    def __init__(self, can_focus: bool = True, covered: bool = False) -> None:
        self.focused = 0
        self.can_focus = can_focus
        self.covered = covered

    def focus(self, settle_s: float = 0.0) -> bool:
        self.focused += 1
        return self.can_focus

    def owns_point(self, x: int, y: int) -> bool:
        return not self.covered

    def is_foreground(self) -> bool:
        return self.can_focus


class FakeSender:
    def __init__(self, cursor: tuple[int, int] = (900, 500)) -> None:
        self.cursor = cursor
        self.clicks: list[tuple[int, int]] = []

    def cursor_pos(self) -> tuple[int, int]:
        return self.cursor

    def screen_size(self) -> tuple[int, int]:
        return (1920, 1080)

    def click(self, x: int, y: int) -> None:
        self.clicks.append((x, y))
        self.cursor = (x, y)


class NoKeys:
    def check(self) -> None:
        pass


def mouse(sender: FakeSender, win: FakeWindow | None = None, lines: list[str] | None = None) -> SendInputMouse:
    log = lines.append if lines is not None else (lambda s: None)
    return SendInputMouse(win or FakeWindow(), SAFETY, NO_DELAY, NoKeys(), sender=sender, sleep=lambda s: None, log=log)


def test_click_sends_at_the_screen_point() -> None:
    sender = FakeSender()
    win = FakeWindow()
    mouse(sender, win).click((555, 840), "training")
    assert sender.clicks == [(555, 840)] and win.focused == 1


def test_corner_failsafe_stops() -> None:
    sender = FakeSender(cursor=(0, 0))
    with pytest.raises(StopRequested):
        mouse(sender).click((960, 540), "x")
    assert sender.clicks == []


def test_bottom_right_corner_also_stops() -> None:
    with pytest.raises(StopRequested):
        mouse(FakeSender(cursor=(1919, 1079))).click((10, 10), "x")


def test_click_refused_when_game_cannot_be_focused() -> None:
    sender = FakeSender()
    with pytest.raises(StopRequested, match="front"):
        mouse(sender, FakeWindow(can_focus=False)).click((960, 540), "x")
    assert sender.clicks == []


def test_click_refused_when_another_window_covers_the_point() -> None:
    sender = FakeSender()
    with pytest.raises(StopRequested, match="covered"):
        mouse(sender, FakeWindow(covered=True)).click((960, 540), "x")
    assert sender.clicks == []


def test_click_is_logged_with_label() -> None:
    lines: list[str] = []
    mouse(FakeSender(), lines=lines).click((960, 540), "advance dialogue")
    assert any("advance dialogue" in ln for ln in lines)


def test_owner_moved_mouse_pauses() -> None:  # Review Focus 3
    sender = FakeSender()
    m = mouse(sender)
    m.click((500, 500), "first")
    sender.cursor = (700, 520)  # moved by someone else
    with pytest.raises(OwnerActivity):
        m.click((600, 600), "second")
    assert sender.clicks == [(500, 500)]


def test_small_cursor_drift_is_ignored() -> None:
    sender = FakeSender()
    m = mouse(sender)
    m.click((500, 500), "first")
    sender.cursor = (503, 500)
    m.click((600, 600), "second")
    assert sender.clicks[-1] == (600, 600)


def test_owner_reference_reset_after_resume() -> None:
    sender = FakeSender()
    m = mouse(sender)
    m.click((500, 500), "first")
    sender.cursor = (900, 900)
    m.reset_owner_reference()
    m.click((600, 600), "after resume")
    assert sender.clicks[-1] == (600, 600)


def test_gate_drops_the_click() -> None:
    sender = FakeSender()
    m = mouse(sender)
    m.gate = lambda: False
    m.click((600, 600), "x")
    assert sender.clicks == []


def test_dry_mouse_records_and_never_sends() -> None:
    m = DryRunMouse()
    m.click((1, 2), "ok")
    assert m.clicks == [((1, 2), "ok")]


class FocusWindow(FakeWindow):
    def __init__(self) -> None:
        super().__init__()
        self.front = True

    def is_foreground(self) -> bool:
        return self.front


def test_lost_focus_mid_run_pauses_instead_of_stealing_it() -> None:
    sender = FakeSender()
    win = FocusWindow()
    m = mouse(sender, win)
    m.click((500, 500), "first")
    win.front = False  # the owner alt-tabbed away without touching the mouse
    with pytest.raises(OwnerActivity, match="front"):
        m.click((500, 500), "second")
    assert win.focused == 1 and sender.clicks == [(500, 500)]
