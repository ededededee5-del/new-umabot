from pathlib import Path

import pytest
from pydantic import ValidationError

from umabot.core.config import ConfigError, UmabotConfig, load_config

ROOT = Path(__file__).resolve().parents[2]


def test_defaults_without_file(tmp_path: Path) -> None:
    cfg = load_config(tmp_path / "none.yaml")
    assert cfg.safety.dry_run is True
    assert cfg.safety.daily_cap_hours == 10.0
    assert cfg.capture.backend == "wgc"
    assert cfg.game.window_title == "Umamusume"


def test_yaml_values(tmp_path: Path) -> None:
    p = tmp_path / "c.yaml"
    p.write_text("safety:\n  daily_cap_hours: 6\n", encoding="utf-8")
    assert load_config(p).safety.daily_cap_hours == 6.0


def test_owner_idle_resume_is_off_by_default_and_never_negative(tmp_path: Path) -> None:
    assert load_config(tmp_path / "none.yaml").safety.owner_idle_resume_min == 0.0  # an owner stop stops the loop
    p = tmp_path / "c.yaml"
    p.write_text("safety:\n  owner_idle_resume_min: 10\n", encoding="utf-8")
    assert load_config(p).safety.owner_idle_resume_min == 10.0
    p.write_text("safety:\n  owner_idle_resume_min: -1\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(p)


def test_unknown_key_rejected(tmp_path: Path) -> None:
    p = tmp_path / "c.yaml"
    p.write_text("safety:\n  drey_run: false\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="drey_run"):
        load_config(p)


def test_bad_yaml_rejected(tmp_path: Path) -> None:
    p = tmp_path / "c.yaml"
    p.write_text("safety: [unclosed\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(p)


def test_config_is_frozen() -> None:
    cfg = UmabotConfig()
    with pytest.raises(ValidationError):
        cfg.safety.dry_run = False  # type: ignore[misc]


def test_game_lifecycle_defaults() -> None:
    g = UmabotConfig().game
    assert (g.steam_app_id, g.launch_timeout_s, g.close_timeout_s) == (3224770, 180.0, 10.0)


def test_watchdog_and_notify_defaults() -> None:
    cfg = UmabotConfig()
    w, n = cfg.watchdog, cfg.notify
    assert (w.hang_s, w.startup_grace_s, w.check_s, w.beat_s) == (90.0, 60.0, 5.0, 5.0)
    assert (w.max_rss_mb, w.max_restarts, w.window_s) == (1500.0, 3, 3600.0)
    assert (n.windows, n.discord_webhook, n.repeat_after_s) == (True, "", 600.0)


def test_watchdog_hang_must_outlast_the_beat(tmp_path: Path) -> None:
    p = tmp_path / "c.yaml"
    p.write_text("watchdog:\n  hang_s: 5\n  beat_s: 5\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="hang_s"):
        load_config(p)


def test_nav_defaults() -> None:  # plan M3 Task 7
    n = UmabotConfig().nav
    assert (n.poll_s, n.still_s, n.still_diff, n.min_confidence) == (0.1, 0.4, 1.5, 0.3)
    assert (n.unknown_still_s, n.stuck_after_s, n.frozen_after_s, n.frozen_diff) == (5.0, 30.0, 20.0, 0.5)
    assert (n.max_edges_per_go, n.dialog_timeout_s) == (12, 10.0)


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("nav:\n  still_s: 6\n", "need still_s < unknown_still_s"),  # still longer than the unknown-still check
        ("nav:\n  unknown_still_s: 40\n", "need still_s < unknown_still_s"),  # after the default wait ends
        ("nav:\n  poll_s: 0.5\n", "poll_s must be shorter"),  # a still frame needs at least two polls
        ("nav:\n  min_confidence: 1.5\n", "less than or equal to 1"),
    ],
)
def test_nav_rejects_inconsistent_values(tmp_path: Path, body: str, message: str) -> None:
    p = tmp_path / "c.yaml"
    p.write_text(body, encoding="utf-8")
    with pytest.raises(ConfigError, match=message):
        load_config(p)


def test_shipped_config_matches_defaults() -> None:
    assert load_config(ROOT / "config" / "umabot.yaml") == UmabotConfig()


@pytest.mark.parametrize(
    "body",
    [
        "safety:\n  stop_key: F13\n",
        "safety:\n  pause_key: Escape\n",
        "safety:\n  pause_key: F9\n  stop_key: F9\n",
        "input:\n  min_delay_s: 1.0\n  max_delay_s: 0.5\n",
    ],
)
def test_unsafe_values_rejected(tmp_path: Path, body: str) -> None:
    p = tmp_path / "c.yaml"
    p.write_text(body, encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(p)


# --- M7 dailies (plan 2026-11-21-m7-dailies, Task 5) -----------------------------------------------------------------


def test_dailies_are_off_by_default(tmp_path: Path) -> None:
    d = load_config(tmp_path / "missing.yaml").dailies
    assert (d.team_trials, d.daily_races, d.collect) == (False, False, False)
    assert d.banner == 2 and d.runner is None  # the owner's banner (decision log 2026-11-21); no runner until set


@pytest.mark.parametrize("banner", [0, 4])
def test_banner_must_be_1_to_3(tmp_path: Path, banner: int) -> None:
    p = tmp_path / "c.yaml"
    p.write_text(f"dailies:\n  banner: {banner}\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(p)


def test_shipped_config_keeps_the_dailies_off() -> None:
    d = load_config(Path(__file__).resolve().parents[2] / "config" / "umabot.yaml").dailies
    assert not (d.team_trials or d.daily_races or d.collect)
