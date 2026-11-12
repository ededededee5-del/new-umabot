import pytest

from umabot.platform.geometry import Rect
from umabot.platform.window import SW_MINIMIZE, SW_RESTORE, GameWindow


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
    w = GameWindow.find(api=api)
    assert w is not None and w.hwnd == 2


def test_find_returns_none_without_game():
    api = FakeWin32Api({1: ("Umamusume", "chrome.exe", (100, 100), (0, 0), False)})
    assert GameWindow.find(api=api) is None


def test_client_rect_uses_client_to_screen():
    api = FakeWin32Api({2: GAME})
    assert GameWindow.find(api=api).client_rect() == Rect(242, 141, 1307, 735)


def test_focus_restores_minimised():
    t, e, s, o, _ = GAME
    api = FakeWin32Api({2: (t, e, s, o, True)}, foreground=99)
    w = GameWindow.find(api=api)
    assert w.focus() is True
    assert api.calls[0] == ("show", SW_RESTORE)
    assert ("fg", 2) in api.calls
    assert not w.is_minimised()


def test_focus_fallback_minimise_restore():
    api = FakeWin32Api({2: GAME}, foreground=99, stubborn=1)
    w = GameWindow.find(api=api)
    assert w.focus() is True
    assert ("show", SW_MINIMIZE) in api.calls


def test_focus_gives_up_when_still_not_foreground():
    api = FakeWin32Api({2: GAME}, foreground=99, stubborn=10)
    assert GameWindow.find(api=api).focus() is False


@pytest.mark.live
def test_finds_real_game_window():
    w = GameWindow.find()
    assert w is not None
    assert w.client_rect().width > 600


def test_owns_point_compares_root_window():
    api = FakeWin32Api({2: GAME})
    api.root_window_at = lambda x, y: 2 if x < 1000 else 7
    w = GameWindow.find(api=api)
    assert w.owns_point(500, 500) is True
    assert w.owns_point(1500, 500) is False
