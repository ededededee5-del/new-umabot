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
        if self.running:
            return False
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
        from umabot.app.loop_bridge import Event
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


def test_start_run_reports_whether_it_started(api):
    a = api()
    assert a.start_run()["started"] is True
    assert a.start_run()["started"] is False


def test_save_settings_ignores_internal_keys(api):
    a = api()
    out = a.save_settings({"icon": "C:/evil.ico", "background_file": "C:/x.png", "window": {"x": 1, "y": 1, "w": 900, "h": 700},
                           "active_profile": "other", "theme": "Navy"})
    assert out["theme"] == "Navy"
    assert out["icon"] is None and out["background_file"] is None and out["window"] is None
    assert out["active_profile"] == "maruzensky-mile"


def test_state_reports_hotkeys_from_settings(api, tmp_path):
    a = api()
    (tmp_path / "settings.toml").write_text('dry_run = true\npause_key = "F6"\nstop_key = "F10"\n', encoding="utf-8")
    assert a.get_state()["keys"] == {"pause": "F6", "stop": "F10"}


def test_state_hotkeys_default_when_settings_bad(api, tmp_path):
    a = api()
    (tmp_path / "settings.toml").write_text("dry_run = true\nnot_a_setting = 1\n", encoding="utf-8")
    assert a.get_state()["keys"] == {"pause": "F8", "stop": "F9"}


def test_custom_icon_url_changes_with_the_file(api, tmp_path):
    a = api(dialog_path=None)
    src = tmp_path / "me.png"
    Image.new("RGB", (40, 30), (200, 0, 0)).save(src)
    a._dialogs.path = str(src)
    assert a.choose_icon()["ok"]
    url = a.get_state()["icon_url"]
    assert url.startswith("user/icon.png?v=")


def test_the_live_permission_writes_and_deletes_the_app_live_config(tmp_path):  # M10: the new bot's live gate
    from umabot.app.api import AppApi
    from umabot.app.settings_store import SettingsStore

    bot = tmp_path / "umabot.yaml"
    bot.write_text("safety:\n  dry_run: true\n", encoding="utf-8")
    live = tmp_path / "app_live.yaml"
    a = AppApi(SettingsStore(tmp_path / "app.json"), PROFILES, FakeBridge(), bot_config=bot, live_config=live)
    assert a._safety()["dry_run_setting"] is True
    a.set_dry_run_permission(True)
    assert live.exists() and a._safety()["dry_run_setting"] is False
    assert "dry_run: true" in bot.read_text(encoding="utf-8")  # the owner's config untouched
    a.set_dry_run_permission(False)
    assert not live.exists() and a._safety()["dry_run_setting"] is True


def test_saving_while_running_says_next_career(tmp_path):
    cfg = tmp_path / "umabot.yaml"
    cfg.write_text("safety:\n  dry_run: true\n", encoding="utf-8")
    dry, live = tmp_path / "app_dry.yaml", tmp_path / "app_live.yaml"
    a = AppApi(SettingsStore(tmp_path / "app.json"), PROFILES, FakeBridge(), settings_toml=tmp_path / "s.toml",
               changelog=tmp_path / "c.md", bot_config=cfg, live_config=live, dry_config=dry)
    assert a.save_bot_settings({"career.guest_legacy": True})["applies"] == "now"
    assert "guest_legacy: true" in dry.read_text(encoding="utf-8") and not live.exists()
    a._bridge.running = True
    live.write_text("x", encoding="utf-8")
    got = a.save_bot_settings({"career.packet_facilities": True})
    assert got["ok"] and got["applies"] == "next career"
    assert "packet_facilities: true" in live.read_text(encoding="utf-8")
    assert a.bot_settings()["career.guest_legacy"]["value"] is True
    assert a.bot_settings()["nav.still_s"]["value"] == 0.4
    assert cfg.read_text(encoding="utf-8") == "safety:\n  dry_run: true\n"


def _api_with_bot_config(tmp_path, text="safety:\n  dry_run: true\n  pause_key: F6\n  stop_key: F7\n"):
    cfg = tmp_path / "umabot.yaml"
    cfg.write_text(text, encoding="utf-8")
    return AppApi(SettingsStore(tmp_path / "app.json"), PROFILES, FakeBridge(), settings_toml=tmp_path / "s.toml",
                  changelog=tmp_path / "c.md", bot_config=cfg, live_config=tmp_path / "app_live.yaml",
                  dry_config=tmp_path / "app_dry.yaml", run_db=tmp_path / "runs" / "umabot.sqlite")


def test_keys_come_from_the_bot_config(tmp_path):
    assert _api_with_bot_config(tmp_path).get_state()["keys"] == {"pause": "F6", "stop": "F7"}


def test_open_path_only_opens_the_runs_folder_and_frames_in_it(tmp_path):
    a = _api_with_bot_config(tmp_path)
    opened = []
    a._open = opened.append
    runs = tmp_path / "runs"
    (runs / "r1" / "anomalies").mkdir(parents=True)
    frame = runs / "r1" / "anomalies" / "x.png"
    frame.write_bytes(b"png")
    assert a.open_path("runs")["ok"] and opened[-1] == runs
    assert a.open_path(str(frame))["ok"] and opened[-1] == frame
    assert not a.open_path(str(tmp_path / "app.json"))["ok"]
    assert not a.open_path(str(runs / ".." / "app.json"))["ok"]
    assert len(opened) == 2


def test_reset_look_keeps_profile_window_icon_and_bot(tmp_path):
    a = _api_with_bot_config(tmp_path)
    a._store.update({"theme": "Sakura", "radius": 14, "active_profile": "kita", "window": {"x": 1, "y": 2, "w": 900, "h": 700},
                     "bot": {"career.guest_legacy": True}, "hide_names": True})
    s = a.reset_look()["settings"]
    assert s["theme"] == "Midnight" and s["radius"] == 8 and s["hide_names"] is True  # privacy is kept
    assert s["active_profile"] == "kita" and s["window"]["w"] == 900 and s["bot"] == {"career.guest_legacy": True}


def test_save_settings_accepts_the_new_look_fields_but_not_app_owned_ones(tmp_path):
    a = _api_with_bot_config(tmp_path)
    got = a.save_settings({"solid_when_focused": False, "opacity": 60, "theme": "Sakura", "rainbow_border": True,
                           "custom_colors": {"bg": "#101010"}, "font": "Georgia", "anim_style": "snappy",
                           "bot": {"career.guest_legacy": True}, "window": {"x": 1, "y": 1, "w": 900, "h": 700},
                           "icon": "C:/evil.png", "active_profile": "x", "start_with_windows": True})
    assert got["solid_when_focused"] is False and got["opacity"] == 60 and got["theme"] == "Sakura"
    assert got["rainbow_border"] is True and got["custom_colors"] == {"bg": "#101010"} and got["font"] == "Georgia"
    assert got["bot"] == {} and got["window"] is None and got["icon"] is None and got["start_with_windows"] is False
    assert got["active_profile"] != "x"


def test_the_dashboard_snapshot_carries_the_daily_cap(tmp_path):
    a = _api_with_bot_config(tmp_path, "safety:\n  dry_run: true\n  daily_cap_hours: 8\n")
    assert a.live()["cap_hours"] == 8.0


def test_build_calls_go_to_the_builds_page(api, tmp_path):
    import json as _json

    from umabot.app.builds import BuildsPage
    from umabot.legacy.store import Legacy, LegacyStore

    store = tmp_path / "legs.json"
    LegacyStore(store).update([Legacy("own:1", True, 100101, 1, {"dirt": 3}, ({}, {}), created="2026-01-01 00:00:01"),
                               Legacy("own:2", True, 100201, 1, {"dirt": 1}, ({}, {}), created="2026-01-01 00:00:02")])
    owned = tmp_path / "owned.json"
    owned.write_text(_json.dumps({"trainees": [{"card_id": 104001, "card": "C"}]}), encoding="utf-8")
    roster = tmp_path / "roster.json"
    roster.write_text(_json.dumps([{"card_id": 100101, "character": "Special Week"}]), encoding="utf-8")
    a = api()
    a._builds = BuildsPage(store, tmp_path / "builds.json", roster, owned)
    assert a.save_build("C", ["dirt"], None, None) == {"ok": True}
    assert a.build_page("C")["build"]["sparks"] == ["dirt"]
    assert a.build_candidates("C", ["dirt"])["rows"][0]["name"] == "Special Week"
    a.save_settings({"hide_names": True})
    assert "Special Week" not in str(a.build_page("C"))
    assert a.clear_build("C") == {"ok": True} and a.build_page("C")["build"] is None


def test_roster_rows_carry_the_build(api, tmp_path, monkeypatch):
    from umabot.app import api as api_mod
    from umabot.app.builds import BuildsPage
    from umabot.legacy.builds import Build

    a = api()
    monkeypatch.setattr(api_mod._roster, "roster", lambda *args, **kw: [{"card": "C", "name": "C"}, {"card": "D", "name": "D"}])
    a._builds = BuildsPage(tmp_path / "s.json", tmp_path / "builds.json", tmp_path / "r.json", tmp_path / "o.json")
    a._builds.builds.put("C", Build(("dirt", "late")))
    rows = {r["card"]: r for r in a.roster()}
    assert rows["C"]["build"] == ["dirt", "late"] and rows["D"]["build"] is None


def test_build_page_works_with_names_hidden(api, tmp_path):
    import json as _json

    from umabot.app.builds import BuildsPage
    from umabot.legacy.store import Legacy, LegacyStore

    store = tmp_path / "legs.json"
    LegacyStore(store).update([Legacy("own:1", True, 100101, 1, {"dirt": 3}, ({}, {}), created="2026-01-01 00:00:01"),
                               Legacy("own:2", True, 100201, 1, {"dirt": 1}, ({}, {}), created="2026-01-01 00:00:02")])
    owned = tmp_path / "owned.json"
    owned.write_text(_json.dumps({"trainees": [{"card_id": 104001, "card": "[x] El Condor Pasa"}]}), encoding="utf-8")
    a = api()
    a._builds = BuildsPage(store, tmp_path / "builds.json", tmp_path / "r.json", owned)
    a._owned = owned
    a.save_settings({"hide_names": True})
    trainees = a.build_trainees()
    assert trainees == [{"id": 104001, "label": "Trainee hidden"}]
    assert a.save_build(104001, ["dirt"], None, None) == {"ok": True}
    page = a.build_page(104001)
    assert page["build"]["sparks"] == ["dirt"] and "Condor" not in str(page)
    assert a.clear_build(104001) == {"ok": True}
    a.save_settings({"hide_names": False})
    assert a.build_trainees() == [{"id": 104001, "label": "[x] El Condor Pasa"}]
