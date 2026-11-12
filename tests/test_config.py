from umabot.config import Settings, load_settings


def test_defaults_when_missing(tmp_path):
    s = load_settings(tmp_path / "nope.toml")
    assert s == Settings()
    assert s.dry_run is True
    assert s.pause_key == "F8" and s.stop_key == "F9"


def test_toml_overrides(tmp_path):
    p = tmp_path / "settings.toml"
    p.write_text("dry_run = false\nclick_jitter_px = 2\n", encoding="utf-8")
    s = load_settings(p)
    assert s.dry_run is False
    assert s.click_jitter_px == 2
    assert s.stall_seconds == 60.0
