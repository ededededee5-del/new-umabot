from pathlib import Path

import yaml

from umabot.app.botcfg import BOT_KEYS, current_values, write_bot_config

SRC = "safety:\n  dry_run: true\ninput:\n  frame_wait_s: 3.0\ncareer:\n  buy_skills: true\n"


def src(tmp_path: Path) -> Path:
    p = tmp_path / "umabot.yaml"
    p.write_text(SRC, encoding="utf-8")
    return p


def read(p: Path) -> dict:
    return yaml.safe_load(p.read_text(encoding="utf-8"))


def test_dry_config_always_has_dry_run_true_even_if_overridden(tmp_path):
    out = write_bot_config(src(tmp_path), tmp_path / "app_dry.yaml", {"safety.dry_run": False}, live=False)
    data = read(out)
    assert data["safety"]["dry_run"] is True
    assert data["input"].get("backend") != "plugin"


def test_unknown_keys_are_ignored(tmp_path):
    out = write_bot_config(
        src(tmp_path), tmp_path / "app_dry.yaml",
        {"career.packet_facilities": True, "career.carats": 999, "x": 1, "nav.still_s": "fast"}, live=False,
    )
    data = read(out)
    assert data["career"]["packet_facilities"] is True and "carats" not in data["career"]
    assert "x" not in data and "still_s" not in data.get("nav", {})


def test_an_override_the_config_rejects_is_dropped(tmp_path):
    # nav.still_s must stay above nav.poll_s; 0.01 would make the bot refuse its own config
    out = write_bot_config(src(tmp_path), tmp_path / "app_dry.yaml", {"nav.still_s": 0.01, "career.guest_legacy": True}, live=False)
    data = read(out)
    assert "still_s" not in data.get("nav", {}) and data["career"]["guest_legacy"] is True


def test_live_config_sets_plugin_backend_and_dry_run_false(tmp_path):
    out = write_bot_config(src(tmp_path), tmp_path / "app_live.yaml", {"nav.reuse_obs_s": 1.5}, live=True)
    data = read(out)
    assert data["safety"]["dry_run"] is False and data["input"]["backend"] == "plugin"
    assert data["nav"]["reuse_obs_s"] == 1.5


def test_source_config_is_never_written(tmp_path):
    s = src(tmp_path)
    before = s.read_bytes()
    write_bot_config(s, tmp_path / "app_live.yaml", {"career.buy_skills": False}, live=True)
    assert s.read_bytes() == before
    try:
        write_bot_config(s, s, {}, live=True)
    except ValueError:
        pass
    assert s.read_bytes() == before


def test_current_values_fall_back_to_the_bots_defaults(tmp_path):
    values = current_values(src(tmp_path))
    assert set(values) == set(BOT_KEYS)
    assert values["career.buy_skills"] is True and values["career.skill_visit_points"] == 600
    assert values["nav.still_s"] == 0.4 and values["career.packet_facilities"] is False


def test_idle_resume_after_an_owner_stop_reaches_the_live_config(tmp_path):  # owner 2026-11-20
    out = write_bot_config(src(tmp_path), tmp_path / "app_live.yaml", {"safety.owner_idle_resume_min": 10}, live=True)
    data = read(out)
    assert data["safety"]["owner_idle_resume_min"] == 10.0 and data["safety"]["dry_run"] is False
    assert current_values(out)["safety.owner_idle_resume_min"] == 10.0
    assert current_values(src(tmp_path))["safety.owner_idle_resume_min"] == 0.0  # off unless the owner turns it on


def test_every_bot_page_key_is_one_the_settings_store_keeps():
    # 2026-11-20: safety.owner_idle_resume_min was in BOT_KEYS but not BOT_OVERRIDE_KEYS, so the store dropped it
    # and the Bot page's auto-resume setting never reached the live config
    from umabot.app.settings_store import BOT_OVERRIDE_KEYS

    assert set(BOT_OVERRIDE_KEYS) == set(BOT_KEYS)


def test_settings_store_keeps_the_auto_resume_override(tmp_path):
    from umabot.app.settings_store import SettingsStore

    store = SettingsStore(tmp_path / "app_settings.json")
    store.update({"bot": {"safety.owner_idle_resume_min": 10.0}})
    assert store.load().bot == {"safety.owner_idle_resume_min": 10.0}


def test_step_timing_can_be_turned_on_for_the_live_config(tmp_path):
    """Speed roadmap S0: the timing report needs `telemetry.timing` on the live config; it is off by default."""
    from umabot.core.config import load_config

    assert current_values(src(tmp_path))["telemetry.timing"] is False
    out = write_bot_config(src(tmp_path), tmp_path / "app_live.yaml", {"telemetry.timing": True}, live=True)
    assert load_config(out).telemetry.timing is True


def test_faster_polling_can_be_turned_on_for_the_live_config(tmp_path):
    """Speed roadmap S10: nav.poll_s 0.05 (default 0.1) as an app switch; the stillness rule (still_s) is unchanged."""
    from umabot.core.config import load_config

    assert current_values(src(tmp_path))["nav.poll_s"] == 0.1
    out = write_bot_config(src(tmp_path), tmp_path / "app_live.yaml", {"nav.poll_s": 0.05, "nav.still_s": 0.3}, live=True)
    cfg = load_config(out)
    assert cfg.nav.poll_s == 0.05 and cfg.nav.still_s == 0.3


def test_deck_switching_can_be_turned_on_for_the_live_config(tmp_path):
    """Owner 2026-11-22: each trainee's own deck by name (data/trainee_decks.json); off until the decks exist."""
    from umabot.core.config import load_config

    assert current_values(src(tmp_path))["career.select_deck"] is False
    out = write_bot_config(src(tmp_path), tmp_path / "app_live.yaml", {"career.select_deck": True}, live=True)
    assert load_config(out).career.select_deck is True
