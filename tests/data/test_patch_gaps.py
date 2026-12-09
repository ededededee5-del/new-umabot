"""D2 patch diffing: which catalog items the bot's own data files don't cover, and what the bot does with them.

A game update's new trainee, card, skill, race or event is unknown to the bot until its data is re-exported. Each
kind already has a safe default at runtime (umabot/data/patch.py SAFE_DEFAULT says which); the patch-day report
lists the uncovered items next to it, so nothing new is a surprise.
"""

from __future__ import annotations

import json
from pathlib import Path

from umabot.data.patch import SAFE_DEFAULT, BotData, known, uncovered

SNAP = {
    "trainees": {"100101": "[Special Dreamer] Special Week", "110201": "[Turbo Booster] Twin Turbo"},
    "cards": {"30008": "[Foolproof Plan] Seiun Sky", "30137": "[Chasing Eternal Glory] Progenitors and Guides"},
    "skills": {"200362": "Straightaway Adept", "210999": "Brand New Gold"},
    "races": {"1001": "Japan Cup", "1999": "Brand New Stakes"},
    "events": {"501": "Mysterious Comet", "502": "A Brand New Event"},
}
BOT = BotData(
    trainees={"[Special Dreamer] Special Week"},
    cards={"30008"},
    skills={"200362"},
    races={"Japan Cup"},
    events={"Mysterious Comet"},
)


def test_uncovered_lists_what_the_bot_data_lacks_per_kind() -> None:
    assert uncovered(SNAP, BOT) == {
        "trainees": ["110201 [Turbo Booster] Twin Turbo"],
        "cards": ["30137 [Chasing Eternal Glory] Progenitors and Guides"],
        "skills": ["210999 Brand New Gold"],
        "races": ["1999 Brand New Stakes"],
        "events": ["502 A Brand New Event"],
    }


def test_uncovered_can_be_limited_to_the_ids_an_update_added() -> None:
    only = {"trainees": {"110201"}, "skills": set()}
    assert uncovered(SNAP, BOT, only=only) == {"trainees": ["110201 [Turbo Booster] Twin Turbo"]}


def test_every_kind_names_its_safe_default() -> None:
    assert set(SAFE_DEFAULT) == set(SNAP) and all(SAFE_DEFAULT.values())


def test_known_reads_the_bot_data_files(tmp_path: Path) -> None:
    (tmp_path / "data" / "sim").mkdir(parents=True)
    (tmp_path / "data" / "trainee_plans.json").write_text(
        json.dumps({"trainees": [{"card": "[Special Dreamer] Special Week"}]}), encoding="utf-8"
    )
    (tmp_path / "data" / "sim" / "support_cards.json").write_text(
        json.dumps({"values": [{"id": 30008, "name": "[Foolproof Plan] Seiun Sky"}]}), encoding="utf-8"
    )
    (tmp_path / "data" / "races.json").write_text(json.dumps({"races": {"Japan Cup": [2400]}}), encoding="utf-8")
    (tmp_path / "data" / "events.json").write_text(
        json.dumps({"records": [{"title": "Mysterious Comet"}]}), encoding="utf-8"
    )
    skills = tmp_path / "docs" / "reference" / "game-knowledge" / "data"
    skills.mkdir(parents=True)
    (skills / "skill_rating_global.csv").write_text("id,name\n200362,Straightaway Adept\n", encoding="utf-8")
    assert known(tmp_path) == BOT


def test_a_missing_data_file_covers_nothing(tmp_path: Path) -> None:
    assert known(tmp_path) == BotData(trainees=set(), cards=set(), skills=set(), races=set(), events=set())
