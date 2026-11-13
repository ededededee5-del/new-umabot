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
