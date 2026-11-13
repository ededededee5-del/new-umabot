from pathlib import Path

from umabot.app.profiles import get_profile, load_profiles

PROFILES = Path(__file__).resolve().parents[2] / "config" / "profiles"


def test_loads_maruzensky_profile():
    p = get_profile(PROFILES, "maruzensky-mile")
    assert p is not None
    assert p.trainee_card_id == 100402
    assert p.trainee_name == "[Hot☆Summer Night] Maruzensky"
    assert (p.scenario, p.distance, p.style, p.surface) == ("Our Grand Concert", "Mile", "Front Runner", "Turf")


def test_missing_profile_is_none():
    assert get_profile(PROFILES, "nope") is None


def test_load_profiles_skips_broken_files(tmp_path):
    (tmp_path / "bad.toml").write_text("name = [", encoding="utf-8")
    (tmp_path / "ok.toml").write_text('name = "X"\nscenario = "URA Finale"\n[trainee]\ncard_id = 1\nname = "Y"\n',
                                      encoding="utf-8")
    assert list(load_profiles(tmp_path)) == ["ok"]
