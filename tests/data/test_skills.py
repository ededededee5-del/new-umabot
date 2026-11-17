"""The skill rating table (umabot/data/skills.py) after knowledge-base plan Task 3."""

from umabot.data.skills import load_catalogue

NEW_GOLDS = ("Crescent Gale", "Sharp Arc", "Master of Declines")  # master.mdb 2026-11-17; KB-A D8 agrees


def test_new_golds_are_in_the_catalogue() -> None:
    cat = load_catalogue()
    for name in NEW_GOLDS:
        info = cat.buyable(name)
        assert info is not None, name
        assert (info.rarity, info.grade) == (2, 508)
