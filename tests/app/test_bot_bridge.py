import threading
import time

from umabot.app.bot_bridge import BotBridge
from umabot.app.settings_toml import read_dry_run, set_dry_run
from umabot.platform.input import DryRunMouse, StopRequested, SwitchableMouse


class RecMouse:
    def __init__(self):
        self.clicks = []

    def click(self, ref_pt, label):
        self.clicks.append((ref_pt, label))


# --- SwitchableMouse ----------------------------------------------------------

def test_switchable_routes_by_flag():
    live, dry = RecMouse(), DryRunMouse()
    m = SwitchableMouse(live, dry)
    m.click((1, 1), "a")
    m.set_live(True)
    m.click((2, 2), "b")
    assert dry.clicks == [((1, 1), "a")] and live.clicks == [((2, 2), "b")]


def test_switch_to_dry_mid_run():
    live, dry = RecMouse(), DryRunMouse()
    m = SwitchableMouse(live, dry)
    m.set_live(True)
    m.click((1, 1), "first")
    m.set_live(False)
    m.click((2, 2), "second")
    assert live.clicks == [((1, 1), "first")] and dry.clicks == [((2, 2), "second")]


# --- settings.toml ------------------------------------------------------------

def test_set_dry_run_keeps_comments(tmp_path):
    p = tmp_path / "settings.toml"
    p.write_text("# top comment\ndry_run = true          # keep me\npause_key = \"F8\"\n", encoding="utf-8")
    set_dry_run(p, False)
    text = p.read_text(encoding="utf-8")
    assert "# top comment" in text and "# keep me" in text and 'pause_key = "F8"' in text
    assert read_dry_run(p) is False


def test_set_dry_run_adds_missing_line(tmp_path):
    p = tmp_path / "settings.toml"
    p.write_text('pause_key = "F8"\n', encoding="utf-8")
    set_dry_run(p, False)
    assert read_dry_run(p) is False


def test_read_dry_run_defaults_true(tmp_path):
    assert read_dry_run(tmp_path / "missing.toml") is True


# --- BotBridge -----------------------------------------------------------------

class FakeRunner:
    def __init__(self, log, controls):
        self.log, self.controls = log, controls

    def run(self, max_steps=None):
        self.log("12:00:01 career_turn")
        self.log("12:00:02 training_preview")
        self.log("saved stall frame: C:\\captures\\stall\\x.png")
        while True:
            try:
                self.controls.check()
            except StopRequested:
                return "stopped"
            time.sleep(0.01)


def make_bridge(tmp_path, dry=True, hide=False):
    p = tmp_path / "settings.toml"
    p.write_text(f"dry_run = {'true' if dry else 'false'}\n", encoding="utf-8")
    holder = {}

    def make_runner(log, controls, mouse):
        holder["mouse"] = mouse
        return FakeRunner(log, controls)

    b = BotBridge(make_runner, p, hide_names=lambda: hide, make_live_mouse=lambda controls: RecMouse())
    return b, holder


def _wait(pred, timeout=2.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(0.01)
    return False


def test_start_stop_runs_runner_on_thread(tmp_path):
    b, _ = make_bridge(tmp_path)
    assert b.start() is True
    assert b.start() is False  # already running
    assert _wait(lambda: b.running)
    b.stop()
    assert _wait(lambda: not b.running)
    kinds = [e.kind for e in b.poll()]
    assert kinds[-1] == "stopped"


def test_events_in_order_and_screen_kind(tmp_path):
    b, _ = make_bridge(tmp_path)
    b.start()
    assert _wait(lambda: len(b.peek()) >= 3)
    b.stop()
    _wait(lambda: not b.running)
    ev = b.poll()
    assert [e.kind for e in ev[:3]] == ["screen", "screen", "log"]
    assert ev[0].text == "career_turn" and ev[1].text == "training_preview"


def test_hide_names_masks_paths(tmp_path):
    b, _ = make_bridge(tmp_path, hide=True)
    b.start()
    assert _wait(lambda: len(b.peek()) >= 3)
    b.stop()
    _wait(lambda: not b.running)
    texts = [e.text for e in b.poll()]
    assert not any("C:\\captures" in t for t in texts)
    assert any(t == "screenshot saved" for t in texts)


def test_go_live_refused_when_settings_dry(tmp_path):
    b, holder = make_bridge(tmp_path, dry=True)
    b.start()
    _wait(lambda: b.running)
    ok, msg = b.go_live()
    assert ok is False and "dry_run" in msg
    assert holder["mouse"].live is False
    b.stop()


def test_go_live_and_back_to_dry(tmp_path):
    b, holder = make_bridge(tmp_path, dry=False)
    b.start()
    _wait(lambda: b.running)
    ok, _ = b.go_live()
    assert ok is True and holder["mouse"].live is True and b.live_session is True
    b.go_dry()
    assert holder["mouse"].live is False and b.live_session is False
    b.stop()


def test_new_session_starts_dry(tmp_path):
    b, holder = make_bridge(tmp_path, dry=False)
    b.start()
    _wait(lambda: b.running)
    b.go_live()
    b.stop()
    _wait(lambda: not b.running)
    b.start()
    _wait(lambda: b.running)
    assert holder["mouse"].live is False and b.live_session is False
    b.stop()
