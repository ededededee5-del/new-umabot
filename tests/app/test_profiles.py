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


def test_a_profile_without_a_rotation_plays_its_own_trainee(tmp_path):
    (tmp_path / "a.toml").write_text('name = "A"\n[trainee]\ncard_id = 1\nname = "Card A"\n', encoding="utf-8")
    p = load_profiles(tmp_path)["a"]
    assert p.rotation == () and p.cards() == ["Card A"]


def test_a_rotation_lists_the_cards_new_careers_take_in_turn(tmp_path):
    (tmp_path / "r.toml").write_text(
        'name = "R"\nrotation = ["Card B", "Card C"]\n[trainee]\ncard_id = 1\nname = "Card A"\n', encoding="utf-8"
    )
    p = load_profiles(tmp_path)["r"]
    assert p.rotation == ("Card B", "Card C") and p.cards() == ["Card B", "Card C"]


def test_a_rotation_of_the_wrong_type_makes_the_profile_broken(tmp_path):
    (tmp_path / "x.toml").write_text('name = "X"\nrotation = "Card B"\n[trainee]\nname = "A"\n', encoding="utf-8")
    assert load_profiles(tmp_path) == {}
