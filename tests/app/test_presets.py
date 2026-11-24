import json

from umabot.app.presets import DECKS, card_names, preset_for


def test_every_preset_has_five_owned_cards():
    owned = card_names()
    data = json.loads(DECKS.read_text(encoding="utf-8"))
    for name, p in data["presets"].items():
        assert len(p["cards"]) == 5 and all(c in owned for c in p["cards"]), name
        assert isinstance(p["friend"], int), name


def test_every_mapped_deck_has_a_preset():
    data = json.loads(DECKS.read_text(encoding="utf-8"))
    assert set(data["decks"].values()) <= set(data["presets"])


def test_preset_for_kitasan():
    p = preset_for("[Gilded Shrine to Glory] Kitasan Black")
    assert p.name == "Long-K" and len(p.cards) == 5


def test_preset_for_unknown_trainee_is_none(tmp_path):
    assert preset_for("[Nobody] Nobody") is None
    assert preset_for("X", tmp_path / "missing.json") is None
