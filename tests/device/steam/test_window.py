# Ported from the first build (tests/platform/test_window.py).
import pytest

from umabot.core.config import GameConfig
from umabot.core.geometry import Rect
from umabot.device.steam.window import SW_MINIMIZE, SW_RESTORE, GameWindow

CFG = GameConfig()


class FakeWin32Api:
    def __init__(self, windows, foreground=None, stubborn=0):
        # windows: {hwnd: (title, exe, (client_w, client_h), (origin_x, origin_y), iconic)}
        self.windows = windows
        self.foreground = foreground
        self.stubborn = stubborn  # how many SetForegroundWindow calls are ignored
        self.calls = []

    def enum_windows(self):
        return list(self.windows)

    def window_text(self, hwnd):
        return self.windows[hwnd][0]

    def process_exe(self, hwnd):
        return self.windows[hwnd][1]

    def is_visible(self, hwnd):
        return True

    def client_size(self, hwnd):
        return self.windows[hwnd][2]

    def client_origin(self, hwnd):
        return self.windows[hwnd][3]

    def is_iconic(self, hwnd):
        return self.windows[hwnd][4]

    def show_window(self, hwnd, cmd):
        self.calls.append(("show", cmd))
        t, e, s, o, _ = self.windows[hwnd]
        self.windows[hwnd] = (t, e, s, o, cmd == SW_MINIMIZE)

    def set_foreground(self, hwnd):
        self.calls.append(("fg", hwnd))
        if self.stubborn > 0:
            self.stubborn -= 1
            return
        self.foreground = hwnd

    def get_foreground(self):
        return self.foreground


GAME = ("Umamusume", "UmamusumePrettyDerby.exe", (1307, 735), (242, 141), False)


def test_find_matches_title_and_exe():
    api = FakeWin32Api({1: ("Umamusume", "chrome.exe", (100, 100), (0, 0), False), 2: GAME})
    w = GameWindow.find(CFG, api=api)
    assert w is not None and w.hwnd == 2


def test_find_returns_none_without_game():
    api = FakeWin32Api({1: ("Umamusume", "chrome.exe", (100, 100), (0, 0), False)})
    assert GameWindow.find(CFG, api=api) is None


def test_client_rect_uses_client_to_screen():
    api = FakeWin32Api({2: GAME})
    assert GameWindow.find(CFG, api=api).client_rect() == Rect(left=242, top=141, width=1307, height=735)


def test_focus_restores_minimised():
    t, e, s, o, _ = GAME
    api = FakeWin32Api({2: (t, e, s, o, True)}, foreground=99)
    w = GameWindow.find(CFG, api=api)
    assert w.focus() is True
    assert api.calls[0] == ("show", SW_RESTORE)
    assert ("fg", 2) in api.calls
    assert not w.is_minimised()


def test_focus_fallback_minimise_restore():
    api = FakeWin32Api({2: GAME}, foreground=99, stubborn=1)
    w = GameWindow.find(CFG, api=api)
    assert w.focus() is True
    assert ("show", SW_MINIMIZE) in api.calls


def test_focus_gives_up_when_still_not_foreground():
    api = FakeWin32Api({2: GAME}, foreground=99, stubborn=10)
    assert GameWindow.find(CFG, api=api).focus() is False


def test_foreground_owner_names_the_window_in_front():
    # Live 2026-11-13: twice the bot paused because "the game is no longer in front" without saying what was.
    api = FakeWin32Api({2: GAME, 7: ("Claude", "claude.exe", (800, 600), (0, 0), False)}, foreground=7)
    assert GameWindow.find(CFG, api=api).foreground_owner() == "'Claude' (claude.exe)"


def test_foreground_owner_when_nothing_or_an_unreadable_window_is_in_front():
    api = FakeWin32Api({2: GAME}, foreground=0)
    assert GameWindow.find(CFG, api=api).foreground_owner() == "no window"
    api = FakeWin32Api({2: GAME}, foreground=55)  # a window that vanished, or one we may not query
    assert GameWindow.find(CFG, api=api).foreground_owner() == "window 55 (unreadable)"


@pytest.mark.live
def test_finds_real_game_window():
    w = GameWindow.find(CFG)
    assert w is not None
    assert w.client_rect().width > 600


def test_owns_point_compares_root_window():
    api = FakeWin32Api({2: GAME})
    api.root_window_at = lambda x, y: 2 if x < 1000 else 7
    w = GameWindow.find(CFG, api=api)
    assert w.owns_point(500, 500) is True
    assert w.owns_point(1500, 500) is False


def test_capture_origin_offsets_client_inside_frame():
    api = FakeWin32Api({2: GAME})
    api.frame_bounds = lambda hwnd: (234, 110, 1549, 884)
    w = GameWindow.find(CFG, api=api)
    assert w.client_offset_in_frame() == (8, 31)


def test_closed_window_is_game_unavailable():
    from umabot.device.port import GameUnavailable

    api = FakeWin32Api({2: GAME})
    w = GameWindow.find(CFG, api=api)

    def gone(hwnd):
        raise OSError("invalid window handle (1400)")

    api.client_size = gone
    api.client_origin = gone
    with pytest.raises(GameUnavailable):
        w.client_rect()
    api.frame_bounds = gone
    with pytest.raises(GameUnavailable):
        w.client_offset_in_frame()


def test_find_ignores_the_titles_case_but_never_the_exe():
    """Full screen with Hachimi's target_fps the game's window is titled "umamusume" (live 2026-11-22, laptop)."""
    full = ("umamusume", "UmamusumePrettyDerby.exe", (1920, 1080), (0, 0), False)
    api = FakeWin32Api({1: ("umamusume", "chrome.exe", (100, 100), (0, 0), False), 2: full})
    w = GameWindow.find(CFG, api=api)
    assert w is not None and w.hwnd == 2
    assert GameWindow.find(CFG, api=FakeWin32Api({1: ("UMAMUSUME", "notepad.exe", (1, 1), (0, 0), False)})) is None
