"""Fixes from the final whole-branch review of the app restyle (2026-11-18)."""

from tests.app.test_api import _api_with_bot_config
from tests.app.test_live import db_at, memory, state
from umabot.app import live as live_mod
from umabot.app.live import live_snapshot


def test_live_is_idle_once_the_apps_bot_has_stopped(tmp_path):
    db, clock, path = db_at(tmp_path)
    cid = db.open_career("shadow")  # the app's Stop kills the shadow run: its row stays open
    memory(db, cid, turn=12, last_state=state(12))
    db.close()
    a = _api_with_bot_config(tmp_path)
    a._run_db = path
    a._now = lambda: clock.t
    a._bridge.running = True
    assert a.live()["mode"] == "watching"
    a._bridge.running = False
    assert a.live()["mode"] == "idle"


def test_a_playing_career_quiet_for_a_minute_without_the_apps_bot_is_idle(tmp_path):
    db, clock, path = db_at(tmp_path)
    cid = db.open_career("run")
    db.seen(cid, 42, state(42), "career_turn")
    db.close()
    a = _api_with_bot_config(tmp_path)
    a._run_db = path
    a._now = lambda: clock.t + 10
    assert a.live()["mode"] == "playing"  # a loop started outside the app, still writing
    a._now = lambda: clock.t + 120
    assert a.live()["mode"] == "idle"


def test_start_rewrites_the_dry_config_from_the_current_umabot_yaml(tmp_path):
    a = _api_with_bot_config(tmp_path)
    (tmp_path / "umabot.yaml").write_text("safety:\n  dry_run: true\n  pause_key: F4\n", encoding="utf-8")
    assert a.start_run()["started"]
    assert "pause_key: F4" in (tmp_path / "app_dry.yaml").read_text(encoding="utf-8")


def test_a_broken_umabot_yaml_stops_start_with_a_message(tmp_path):
    a = _api_with_bot_config(tmp_path)
    (tmp_path / "umabot.yaml").write_text("safety: [unclosed\n", encoding="utf-8")
    got = a.start_run()
    assert got["started"] is False and "umabot.yaml" in got["error"]
    assert a._bridge.started == 0


def test_reset_look_keeps_window_privacy_and_notification_choices(tmp_path):
    a = _api_with_bot_config(tmp_path)
    keep = {"start_with_windows": True, "keep_over_side_panel": True, "always_on_top": True, "hide_names": True,
            "toast": False, "sound_on_stop": False}
    a._store.update({**keep, "theme": "Sakura"})
    s = a.reset_look()["settings"]
    assert s["theme"] == "Midnight"
    assert {k: s[k] for k in keep} == keep


def test_last_career_does_not_read_every_career(tmp_path, monkeypatch):
    db, clock, path = db_at(tmp_path)
    db.close()
    monkeypatch.setattr(live_mod, "history", lambda p: (_ for _ in ()).throw(AssertionError("unbounded read")), raising=False)
    assert live_snapshot(path, now=clock.t)["last_career"] is None


def test_hidden_names_hide_the_pictures_too(tmp_path):
    from tests.app.test_roster import files

    a = _api_with_bot_config(tmp_path)
    a._owned, a._plans = files(tmp_path)
    a._store.update({"hide_names": True})
    assert {r["card_id"] for r in a.roster()} == {None}
    assert {r["chara_id"] for r in a.roster()} == {None}


def test_opacity_at_100_on_a_plain_window_makes_no_win32_call():
    from umabot.app.window import opacity_plan

    assert opacity_plan(100, layered=False) == (False, None)
    assert opacity_plan(60, layered=False) == (True, 153)
    assert opacity_plan(60, layered=True) == (False, 153)
    assert opacity_plan(100, layered=True) == (False, 255)


def test_open_path_opens_folders_and_pictures_only(tmp_path):
    a = _api_with_bot_config(tmp_path)
    opened = []
    a._open = opened.append
    runs = tmp_path / "runs"
    runs.mkdir()
    (runs / "evil.bat").write_text("echo hi")
    (runs / "f.png").write_bytes(b"x")
    assert not a.open_path(str(runs / "evil.bat"))["ok"]
    assert a.open_path(str(runs / "f.png"))["ok"]
    assert opened == [runs / "f.png"]


def test_the_live_snapshot_says_when_it_was_last_written(tmp_path):
    db, clock, path = db_at(tmp_path)
    cid = db.open_career("run")
    db.seen(cid, 42, state(42), "career_turn")
    db.close()
    snap = live_snapshot(path, now=clock.t)
    assert snap["updated"] == clock.t
