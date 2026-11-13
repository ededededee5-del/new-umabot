from pathlib import Path

import pytest
from PIL import Image

from umabot.app.api import AppApi, parse_changelog
from umabot.app.settings_store import SettingsStore
from umabot.platform.geometry import Rect

PROFILES = Path(__file__).resolve().parents[2] / "config" / "profiles"


class FakeWindow:
    def __init__(self, rect):
        self.rect = rect

    def client_rect(self):
        return self.rect


class FakeDialogs:
    def __init__(self, path=None):
        self.path = path

    def open_file(self, title, patterns):
        return self.path


class FakeBridge:
    def __init__(self):
        self.running = False
        self.live_session = False
        self.started = 0

    def start(self):
        self.started += 1
        self.running = True
        return True

    def stop(self):
        self.running = False

    def go_live(self):
        return False, "Live is off in Settings › Safety (dry_run = true)."

    def go_dry(self):
        self.live_session = False

    def poll(self):
        return []


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("UMABOT_DATA_DIR", str(tmp_path / "data"))
    toml = tmp_path / "settings.toml"
    toml.write_text("dry_run = true\n", encoding="utf-8")
    cl = tmp_path / "CHANGELOG.md"
    cl.write_text("# Changelog\n\n## 0.1.0 — 2026-11-12\n- First item\n- Second item\n", encoding="utf-8")

    def make(window_rect=Rect(0, 0, 1920, 1080), dialog_path=None):
        return AppApi(SettingsStore(tmp_path / "app.json"), PROFILES, FakeBridge(),
                      settings_toml=toml, changelog=cl,
                      find_window=(lambda: FakeWindow(window_rect)) if window_rect else (lambda: None),
                      screen_size=lambda: (1920, 1080), dialogs=FakeDialogs(dialog_path))
    return make


def test_state_reports_game_and_profile(api):
    s = api().get_state()
    assert s["game"] == {"found": True, "width": 1920, "height": 1080, "fullscreen": True}
    assert s["profile"]["trainee_name"] == "[Hot☆Summer Night] Maruzensky"
    assert s["safety"] == {"dry_run_setting": True, "live_session": False}
    assert s["settings"]["theme"] == "Midnight" and s["running"] is False


def test_state_when_game_missing(api):
    assert api(window_rect=None).get_state()["game"]["found"] is False


def test_windowed_game_is_not_fullscreen(api):
    assert api(window_rect=Rect(250, 137, 1291, 726)).get_state()["game"]["fullscreen"] is False


def test_state_masks_names_when_hidden(api):
    a = api()
    a.save_settings({"hide_names": True})
    assert "Maruzensky" not in str(a.get_state()["profile"])


def test_save_settings_validates(api):
    out = api().save_settings({"dim": 500, "theme": "Navy"})
    assert out["dim"] == 85 and out["theme"] == "Navy"


def test_choose_background_cancel_returns_not_ok(api):
    assert api(dialog_path=None).choose_background("picture")["ok"] is False


def test_choose_background_sets_settings(api, tmp_path):
    src = tmp_path / "bg.png"
    Image.new("RGB", (8, 8)).save(src)
    a = api(dialog_path=str(src))
    r = a.choose_background("picture")
    assert r["ok"] is True and r["url"].startswith("user/backgrounds/") and r["url"].endswith(".png")
    st = a.get_state()
    assert st["settings"]["background"] == "picture"
    assert st["background_url"] == r["url"]


def test_background_url_none_when_file_missing(api):
    a = api()
    a.save_settings({"background": "picture", "background_file": "C:/nope/missing.png"})
    assert a.get_state()["background_url"] is None


class StoppingBridge(FakeBridge):
    def poll(self):
        from umabot.app.bot_bridge import Event
        return [Event("stopped", "stall", 1.0)]


def test_beep_on_stop_when_enabled(api):
    a = api()
    beeps = []
    a._bridge = StoppingBridge()
    a._beep = lambda: beeps.append(1)
    a.poll_events()
    a.save_settings({"sound_on_stop": False})
    a.poll_events()
    assert beeps == [1]


def test_choose_background_bad_file(api, tmp_path):
    bad = tmp_path / "x.exe"
    bad.write_bytes(b"MZ")
    r = api(dialog_path=str(bad)).choose_background("picture")
    assert r["ok"] is False and "x.exe" in r["error"]


def test_go_live_passes_bridge_message(api):
    r = api().go_live()
    assert r == {"ok": False, "message": "Live is off in Settings › Safety (dry_run = true)."}


def test_set_dry_run_permission(api):
    a = api()
    assert a.set_dry_run_permission(True)["dry_run_setting"] is False
    assert a.set_dry_run_permission(False)["dry_run_setting"] is True


def test_start_and_stop(api):
    a = api()
    assert a.start_run()["running"] is True
    assert a.stop_run()["running"] is False


def test_changelog_parsed(api):
    cl = api().get_state()["changelog"]
    assert cl == [{"version": "0.1.0", "date": "2026-11-12", "items": ["First item", "Second item"]}]


def test_parse_changelog_empty():
    assert parse_changelog("") == []
