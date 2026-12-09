"""tools/export_evolved_skills.py: evolved skills (D1, live on Global with the 2026-12-01 update).

master.mdb's skill_upgrade_description lists, per trainee card and potential rank, the skill it can evolve into
(skill_data rarity 6), and skill_upgrade_condition the conditions, each with English text (text_data 290). The export
keeps them as data for the skill valuer; nothing in the bot buys or values them yet.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import export_evolved_skills  # noqa: E402


def _db() -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    con.executescript(
        """
        CREATE TABLE skill_data (id INTEGER, rarity INTEGER, group_id INTEGER, grade_value INTEGER, condition_1 TEXT);
        CREATE TABLE text_data (category INTEGER, "index" INTEGER, text TEXT);
        CREATE TABLE skill_upgrade_description (id INTEGER, card_id INTEGER, rank INTEGER, skill_id INTEGER,
                                                start_date INTEGER);
        CREATE TABLE skill_upgrade_condition (id INTEGER, description_id INTEGER, num INTEGER, sub_num INTEGER,
                                              timing_type INTEGER, count_type INTEGER);
        INSERT INTO skill_data VALUES (100101111, 6, 10010111, 633, 'running_style==2');
        INSERT INTO text_data VALUES (47, 100101111, 'Gluttonous Ruler');
        INSERT INTO text_data VALUES (48, 100101111, 'Recover endurance mid-race. (Pace Chaser)');
        INSERT INTO text_data VALUES (4, 100101, '[Special Dreamer] Special Week');
        INSERT INTO skill_upgrade_description VALUES (100101111, 100101, 3, 100101111, 1796162400);
        INSERT INTO skill_upgrade_condition VALUES (10010101, 100101111, 1, 1, 1, 1);
        INSERT INTO skill_upgrade_condition VALUES (10010102, 100101111, 2, 1, 1, 1);
        INSERT INTO text_data VALUES (290, 10010101, 'Attain at least 600 Stamina');
        INSERT INTO text_data VALUES (290, 10010102, 'Obtain at least 3 skills that increase velocity');
        """
    )
    return con


def test_each_evolved_skill_with_its_card_rank_and_conditions() -> None:
    assert export_evolved_skills.evolved(_db()) == [
        {
            "id": 100101111,
            "name": "Gluttonous Ruler",
            "card_id": 100101,
            "card": "[Special Dreamer] Special Week",
            "rank": 3,
            "grade_value": 633,
            "condition_1": "running_style==2",
            "description": "Recover endurance mid-race. (Pace Chaser)",
            "start": "2026-12-01",
            "conditions": [
                {"id": 10010101, "num": 1, "sub_num": 1, "timing_type": 1, "count_type": 1,
                 "text": "Attain at least 600 Stamina"},
                {"id": 10010102, "num": 2, "sub_num": 1, "timing_type": 1, "count_type": 1,
                 "text": "Obtain at least 3 skills that increase velocity"},
            ],
        }
    ]


def test_a_client_without_the_tables_has_no_evolved_skills() -> None:
    con = sqlite3.connect(":memory:")
    assert export_evolved_skills.evolved(con) == []
