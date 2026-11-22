# Mouse tests ported from the first build (tests/platform/test_input_capture_hotkeys.py), plus owner activity.
import pytest

from umabot.core.config import InputConfig, SafetyConfig
from umabot.device.port import GameUnavailable, OwnerActivity, StopRequested
from umabot.device.steam.input import DryRunMouse, SendInputMouse

SAFETY = SafetyConfig()
NO_DELAY = InputConfig(jitter_px=0, min_delay_s=0.0, max_delay_s=0.0, focus_settle_s=0.0)


class FakeWindow:
    def __init__(self, can_focus: bool = True, covered: bool = False, gone: bool = False) -> None:
        self.focused = 0
        self.can_focus = can_focus
        self.covered = covered
        self.gone = gone

    def client_rect(self) -> object:
        if self.gone:
            raise GameUnavailable("the game window is gone (invalid window handle)")
        return object()

    def focus(self, settle_s: float = 0.0) -> bool:
        self.focused += 1
        return self.can_focus

    def owns_point(self, x: int, y: int) -> bool:
        return not self.covered

    def is_foreground(self) -> bool:
        return self.can_focus

    def foreground_owner(self) -> str:
        return "'Claude' (claude.exe)"


class FakeSender:
    def __init__(self, cursor: tuple[int, int] = (900, 500)) -> None:
        self.cursor = cursor
        self.clicks: list[tuple[int, int]] = []
        self.keys: list[int] = []
        self.now = 1000  # GetTickCount, ms
        self.last_input = 10**9  # GetLastInputInfo: by default a person's input is the latest

    def now_ms(self) -> int:
        return self.now

    def last_input_ms(self) -> int:
        return self.last_input

    def cursor_pos(self) -> tuple[int, int]:
        return self.cursor

    def screen_size(self) -> tuple[int, int]:
        return (1920, 1080)

    def click(self, x: int, y: int) -> None:
        self.clicks.append((x, y))
        self.cursor = (x, y)
        self.last_input = self.now  # the bot's own input is now the last input

    def key(self, vk: int) -> None:
        self.keys.append(vk)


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
    # Live soak 2026-11-14: a failsafe stop with the cursor found at (0, 1079) and no one at the PC; say where it was.
    with pytest.raises(StopRequested, match=r"failsafe corner \(the cursor is at 0,0\)"):
        mouse(sender).click((960, 540), "x")
    assert sender.clicks == []


def test_bottom_right_corner_also_stops() -> None:
    with pytest.raises(StopRequested):
        mouse(FakeSender(cursor=(1919, 1079))).click((10, 10), "x")


def test_click_refused_when_game_cannot_be_focused() -> None:
    sender = FakeSender()
    # Live 2026-11-13: after a relaunch the new game window couldn't be brought to the front; say what was there.
    with pytest.raises(StopRequested, match=r"front \('Claude' \(claude\.exe\) is\)"):
        mouse(sender, FakeWindow(can_focus=False)).click((960, 540), "x")
    assert sender.clicks == []


def test_a_game_that_crashed_is_game_unavailable_not_a_focus_stop() -> None:
    # soak 2026-11-18 17:25: the game crashed (access violation in GameAssembly.dll); the next input couldn't focus its
    # window and stopped the loop as "could not be brought to the front" (exit 5) instead of letting recovery restart it
    sender = FakeSender()
    with pytest.raises(GameUnavailable, match="gone"):
        mouse(sender, FakeWindow(can_focus=False, gone=True)).click((960, 540), "x")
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
    sender.cursor, sender.last_input = (700, 520), sender.now + 300  # moved by someone else (real input)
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
    with pytest.raises(OwnerActivity, match=r"front \('Claude' \(claude\.exe\) is\)"):
        m.click((500, 500), "second")
    assert win.focused == 1 and sender.clicks == [(500, 500)]


def test_press_runs_the_click_checks() -> None:
    sender = FakeSender()  # the owner moved the mouse since the bot's last click
    m = mouse(sender)
    m.click((500, 500), "first")
    sender.cursor, sender.last_input = (700, 520), sender.now + 300
    with pytest.raises(OwnerActivity):
        m.press("escape", "back")
    assert sender.keys == []

    sender = FakeSender()  # mid-run, something else came to the front
    win = FocusWindow()
    m = mouse(sender, win)
    m.click((500, 500), "first")
    win.front = False
    with pytest.raises(OwnerActivity, match="front"):
        m.press("escape", "back")
    assert sender.keys == []

    sender = FakeSender()  # the app switched to dry run
    m = mouse(sender)
    m.gate = lambda: False
    m.press("escape", "back")
    assert sender.keys == []

    sender = FakeSender()
    win = FakeWindow()
    mouse(sender, win).press("escape", "back")
    assert sender.keys == [0x1B] and win.focused == 1 and sender.clicks == []


def test_press_stops_in_the_failsafe_corner() -> None:
    sender = FakeSender(cursor=(0, 0))
    with pytest.raises(StopRequested):
        mouse(sender).press("escape", "back")
    assert sender.keys == []


def test_press_refused_when_game_cannot_be_focused() -> None:
    sender = FakeSender()
    with pytest.raises(StopRequested, match="front"):
        mouse(sender, FakeWindow(can_focus=False)).press("escape", "back")
    assert sender.keys == []


def test_press_does_not_need_the_cursor_over_the_game() -> None:  # a key has no point; owns_point is skipped
    sender = FakeSender()
    mouse(sender, FakeWindow(covered=True)).press("escape", "back")
    assert sender.keys == [0x1B]


def test_press_unknown_key_refused() -> None:
    sender = FakeSender()
    with pytest.raises(ValueError, match="enter"):
        mouse(sender).press("enter", "x")
    assert sender.keys == []


def test_press_is_logged_with_label() -> None:
    lines: list[str] = []
    mouse(FakeSender(), lines=lines).press("escape", "cancel carat")
    assert any("cancel carat" in ln for ln in lines)


def test_dry_run_press_records() -> None:
    m = DryRunMouse()
    m.press("escape", "back")
    assert m.presses == [("escape", "back")] and m.clicks == []


# --- drag (M4.3: scrolling the skill list) ----------------------------------------------------------------------------


class DragSender(FakeSender):
    def __init__(self, cursor: tuple[int, int] = (900, 500)) -> None:
        super().__init__(cursor)
        self.drags: list[tuple[int, int, int, int]] = []

    def drag(self, x0: int, y0: int, x1: int, y1: int) -> None:
        self.drags.append((x0, y0, x1, y1))
        self.cursor = (x1, y1)
        self.last_input = self.now


def test_drag_sends_both_ends_and_leaves_the_owner_reference_at_the_end() -> None:
    sender = DragSender()
    m = mouse(sender)
    m.drag((520, 760), (520, 470), "skill_scroll_down")
    assert sender.drags == [(520, 760, 520, 470)] and sender.clicks == []
    m.click((520, 470), "next")  # the cursor is where the drag left it: no owner activity
    assert sender.clicks == [(520, 470)]


def test_drag_refused_when_the_game_is_covered() -> None:
    sender = DragSender()
    with pytest.raises(StopRequested):
        mouse(sender, FakeWindow(covered=True)).drag((520, 760), (520, 470), "skill_scroll_down")
    assert sender.drags == []


def test_drag_stops_in_the_failsafe_corner() -> None:
    sender = DragSender(cursor=(0, 0))
    with pytest.raises(StopRequested):
        mouse(sender).drag((520, 760), (520, 470), "skill_scroll_down")
    assert sender.drags == []


def test_dry_mouse_records_a_drag_and_never_sends() -> None:
    dry = DryRunMouse()
    dry.drag((520, 760), (520, 470), "skill_scroll_down")
    assert dry.drags == [((520, 760), (520, 470), "skill_scroll_down")] and dry.clicks == []


def test_a_cursor_moved_by_software_is_not_a_stop_or_the_owner() -> None:
    # live 2026-11-14 (twice): a game restart left the cursor at (0, 1079) with no one at the PC. Windows' last-input
    # time (GetLastInputInfo) didn't move past the bot's own last input, so no person moved it.
    sender = FakeSender()
    m = mouse(sender)
    m.click((555, 840), "first")  # the bot's own input, at ms 1000
    sender.cursor = (0, 1079)  # moved by the game, not by a person: last input is still the bot's click
    m.click((552, 699), "tap_title")
    assert sender.clicks == [(555, 840), (552, 699)]


def test_a_cursor_moved_by_software_before_the_bots_first_click_is_not_a_stop() -> None:
    """Live 2026-11-22 (laptop, night run): every tap went through the input plugin, so the mouse had sent nothing when
    the game crashed and left the cursor at (0, 1079); the plugin's mouse fallback then read the corner as the owner's
    stop. No input since the bot started: a program moved it."""
    sender = FakeSender(cursor=(900, 500))
    sender.last_input = sender.now - 60_000  # the last keyboard/mouse input: a minute before the bot started
    m = mouse(sender)
    sender.now += 30_000
    sender.cursor = (0, 1079)  # the crashed game's doing
    m.click((552, 699), "skip_scene")
    assert sender.clicks == [(552, 699)]


def test_a_person_pushing_into_the_corner_before_the_bots_first_click_still_stops() -> None:
    sender = FakeSender(cursor=(900, 500))
    sender.last_input = sender.now - 60_000
    m = mouse(sender)
    sender.now += 30_000
    sender.cursor, sender.last_input = (0, 1079), sender.now - 1_000  # a person's input after the bot started
    with pytest.raises(StopRequested, match="failsafe"):
        m.click((552, 699), "skip_scene")


def test_a_person_pushing_into_the_corner_still_stops() -> None:
    sender = FakeSender()
    m = mouse(sender)
    m.click((555, 840), "first")
    sender.cursor, sender.last_input = (0, 1079), sender.now + 500  # real input after the bot's click
    with pytest.raises(StopRequested, match="failsafe"):
        m.click((552, 699), "tap_title")
