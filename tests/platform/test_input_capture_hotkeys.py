import numpy as np
import pytest

from umabot.config import Settings
from umabot.platform.capture import Capturer
from umabot.platform.geometry import Rect, ref_to_screen
from umabot.platform.hotkeys import Controls
from umabot.platform.input import DryRunMouse, Mouse, StopRequested, make_mouse

CLIENT = Rect(242, 141, 1307, 735)


class FakeWindow:
    def __init__(self, rect=CLIENT, can_focus=True, foreground=True, covered=False, minimised=False):
        self.rect = rect
        self.focused = 0
        self.can_focus = can_focus
        self.foreground = foreground
        self.covered = covered
        self.minimised = minimised

    def client_rect(self):
        return self.rect

    def focus(self, settle_s=0.0):
        self.focused += 1
        return self.can_focus

    def is_foreground(self):
        return self.foreground

    def is_minimised(self):
        return self.minimised

    def owns_point(self, x, y):
        return not self.covered


class FakeSender:
    def __init__(self, cursor=(900, 500), screen=(1920, 1080)):
        self.cursor = cursor
        self.screen = screen
        self.clicks = []

    def cursor_pos(self):
        return self.cursor

    def screen_size(self):
        return self.screen

    def click(self, x, y):
        self.clicks.append((x, y))


class NoKeys:
    def check(self):
        pass


def settings(**kw):
    base = dict(click_jitter_px=0, min_delay_s=0.0, max_delay_s=0.0)
    base.update(kw)
    return Settings(**base)


# --- capture ---------------------------------------------------------------

def test_frame_is_reference_size():
    grabbed = []

    def grab(window):
        rect = window.client_rect()
        grabbed.append(rect)
        return np.full((rect.height, rect.width, 3), 100, np.uint8)

    frame = Capturer(FakeWindow(), grab=grab, fallback=None).frame()
    assert frame.shape == (1080, 1920, 3)
    assert frame.dtype == np.uint8
    assert grabbed == [CLIENT]


def test_black_window_capture_falls_back_to_screen_grab():
    def black(window):
        return np.zeros((735, 1307, 3), np.uint8)

    def screen(window):
        return np.full((735, 1307, 3), 120, np.uint8)

    frame = Capturer(FakeWindow(), grab=black, fallback=screen).frame()
    assert frame.mean() == pytest.approx(120, abs=1)


def test_black_capture_without_fallback_is_returned_as_is():
    frame = Capturer(FakeWindow(), grab=lambda w: np.zeros((735, 1307, 3), np.uint8), fallback=None).frame()
    assert frame.max() == 0


# --- mouse -----------------------------------------------------------------

def test_click_maps_and_sends():
    sender = FakeSender()
    win = FakeWindow()
    m = Mouse(win, settings(), NoKeys(), sender=sender, sleep=lambda s: None)
    m.click((960, 540), "center")
    assert sender.clicks == [ref_to_screen((960, 540), CLIENT)]
    assert win.focused == 1


def test_corner_failsafe_stops():
    sender = FakeSender(cursor=(0, 0))
    m = Mouse(FakeWindow(), settings(), NoKeys(), sender=sender, sleep=lambda s: None)
    with pytest.raises(StopRequested):
        m.click((960, 540), "center")
    assert sender.clicks == []


def test_bottom_right_corner_also_stops():
    sender = FakeSender(cursor=(1919, 1079))
    m = Mouse(FakeWindow(), settings(), NoKeys(), sender=sender, sleep=lambda s: None)
    with pytest.raises(StopRequested):
        m.click((10, 10), "x")


def test_jitter_stays_within_limit():
    sender = FakeSender()
    m = Mouse(FakeWindow(Rect(0, 0, 1920, 1080)), settings(click_jitter_px=4), NoKeys(), sender=sender,
              sleep=lambda s: None)
    for _ in range(50):
        m.click((500, 500), "x")
    assert all(abs(x - 500) <= 4 and abs(y - 500) <= 4 for x, y in sender.clicks)


def test_dry_run_never_sends():
    assert isinstance(make_mouse(settings(dry_run=True), live=True, window=FakeWindow(), controls=NoKeys()),
                      DryRunMouse)
    assert isinstance(make_mouse(settings(dry_run=False), live=False, window=FakeWindow(), controls=NoKeys()),
                      DryRunMouse)
    m = make_mouse(settings(dry_run=False), live=True, window=FakeWindow(), controls=NoKeys(),
                   sender=FakeSender())
    assert isinstance(m, Mouse)


def test_dry_run_mouse_records():
    m = DryRunMouse()
    m.click((1, 2), "ok")
    assert m.clicks == [((1, 2), "ok")]


# --- hotkeys ---------------------------------------------------------------

def test_pause_toggle_and_stop():
    state = {"F8": False, "F9": False}
    c = Controls(key_state=lambda k: state[k], sleep=lambda s: None)
    state["F8"] = True
    c.poll()
    state["F8"] = False
    c.poll()
    assert c.paused
    state["F8"] = True
    c.poll()
    state["F8"] = False
    c.poll()
    assert not c.paused
    state["F9"] = True
    with pytest.raises(StopRequested):
        c.check()
    assert c.stopped


def test_check_blocks_while_paused_until_resumed():
    seq = iter([True, False, False, False, True, False])  # F8 presses: pause, then resume while waiting
    state = {"F9": False}
    c = Controls(key_state=lambda k: next(seq, False) if k == "F8" else state[k], sleep=lambda s: None)
    c.poll()
    c.poll()
    assert c.paused
    c.check()  # returns once F8 is pressed again
    assert not c.paused


@pytest.mark.live
def test_capture_real_window_not_black():
    from umabot.platform.window import GameWindow

    w = GameWindow.find()
    assert w is not None and w.focus(settle_s=0.5)
    frame = Capturer(w).frame()
    assert frame.shape == (1080, 1920, 3)
    assert frame.mean() > 10


# --- review fixes -------------------------------------------------------------

def test_click_refused_when_game_cannot_be_focused():
    sender = FakeSender()
    m = Mouse(FakeWindow(can_focus=False), settings(), NoKeys(), sender=sender, sleep=lambda s: None)
    with pytest.raises(StopRequested, match="front"):
        m.click((960, 540), "x")
    assert sender.clicks == []


def test_click_refused_when_another_window_covers_the_point():
    sender = FakeSender()
    m = Mouse(FakeWindow(covered=True), settings(), NoKeys(), sender=sender, sleep=lambda s: None)
    with pytest.raises(StopRequested, match="covered"):
        m.click((960, 540), "x")
    assert sender.clicks == []


def test_click_is_logged_with_label():
    lines = []
    m = Mouse(FakeWindow(), settings(), NoKeys(), sender=FakeSender(), sleep=lambda s: None, log=lines.append)
    m.click((960, 540), "advance dialogue")
    assert any("advance dialogue" in line for line in lines)


def test_black_frame_not_replaced_by_screen_grab_when_game_is_covered():
    frame = Capturer(FakeWindow(covered=True), grab=lambda w: np.zeros((735, 1307, 3), np.uint8),
                     fallback=lambda w: np.full((735, 1307, 3), 120, np.uint8)).frame()
    assert frame.max() == 0


def test_black_frame_not_replaced_when_game_not_in_front():
    frame = Capturer(FakeWindow(foreground=False), grab=lambda w: np.zeros((735, 1307, 3), np.uint8),
                     fallback=lambda w: np.full((735, 1307, 3), 120, np.uint8)).frame()
    assert frame.max() == 0


def test_minimised_game_raises_game_unavailable():
    from umabot.platform.capture import GameUnavailable

    cap = Capturer(FakeWindow(minimised=True), grab=lambda w: np.zeros((0, 0, 3), np.uint8), fallback=None)
    with pytest.raises(GameUnavailable):
        cap.frame()


def test_zero_size_grab_raises_game_unavailable():
    from umabot.platform.capture import GameUnavailable

    cap = Capturer(FakeWindow(), grab=lambda w: np.zeros((0, 0, 3), np.uint8), fallback=None)
    with pytest.raises(GameUnavailable):
        cap.frame()


def test_non_16_9_window_logs_a_warning_once():
    lines = []
    win = FakeWindow(Rect(0, 0, 1307, 765))
    cap = Capturer(win, grab=lambda w: np.full((765, 1307, 3), 90, np.uint8), fallback=None, log=lines.append)
    cap.frame()
    cap.frame()
    warnings = [line for line in lines if "16:9" in line]
    assert len(warnings) == 1


def test_short_stop_tap_is_caught_by_listener():
    import time as _t

    down_until = _t.monotonic() + 0.15  # F9 held for 150 ms, well under the bot's 1 s loop
    c = Controls(key_state=lambda k: k == "F9" and _t.monotonic() < down_until)
    c.start_listener(interval=0.02)
    try:
        _t.sleep(0.4)
        with pytest.raises(StopRequested):
            c.check()
    finally:
        c.stop_listener()
