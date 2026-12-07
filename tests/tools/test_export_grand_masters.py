"""tools/export_grand_masters.py reads master.mdb's Grandmasters ('venus') tables; tested on a tiny database."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import export_grand_masters as eg  # noqa: E402


def tiny_db() -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    con.executescript(
        """
        CREATE TABLE text_data (category INTEGER, "index" INTEGER, text TEXT);
        CREATE TABLE single_mode_scenario (id, turn_set_id, max_speed, max_stamina, max_pow, max_guts, max_wiz);
        CREATE TABLE single_mode_turn (id, turn_set_id, turn, year, month, half, training_set_id, race_entry_type);
        CREATE TABLE single_mode_venus_crystal_group (id, chara_id, venus_level, passive_effect_group_id,
            active_effect_group_id, active_effect_turn);
        CREATE TABLE single_mode_venus_spirit_effect (id, spirit_effect_group_id, effect_type, effect_value_1,
            effect_value_2, effect_value_3, effect_value_4);
        CREATE TABLE single_mode_venus_spirit_group (spirit_id, chara_id, bonus_group, spirit_effect_group_id_1,
            spirit_effect_group_id_2, spirit_effect_group_id_3, spirit_effect_group_id_4, spirit_effect_group_id_5);
        CREATE TABLE single_mode_venus_sprace_data (id, race_group_id, turn_num);
        CREATE TABLE single_mode_venus_training_plate (id, value_min, value_max);
        CREATE TABLE single_mode_training_effect (id, command_id, sub_id, result_state, target_type, effect_value,
            scenario_id);
        INSERT INTO text_data VALUES (237, 5, 'Grandmasters'), (6, 9040, 'Darley Arabian'),
            (6, 9041, 'Godolphin Barb'), (6, 9042, 'Byerley Turk');
        INSERT INTO single_mode_scenario VALUES (5, 5, 300, 200, 300, 100, 100);
        INSERT INTO single_mode_turn VALUES (1, 5, 1, 1, 4, 1, 1, 0), (2, 5, 37, 2, 7, 1, 2, 1),
            (3, 5, 73, 4, 1, 1, 1, 0), (4, 5, 78, 4, 1, 2, 1, 1);
        INSERT INTO single_mode_venus_crystal_group VALUES (1, 9040, 1, 4001, 401, 1), (10, 9041, 1, 4101, 411, 1);
        INSERT INTO single_mode_venus_spirit_effect VALUES (1, 11, 1, 1, 1, 0, 0), (2, 12, 1, 1, 2, 0, 0),
            (1001, 4001, 7, 0, 10, 0, 0), (1002, 4001, 2, 0, 5, 0, 0), (101, 401, 12, 0, 0, 0, 0),
            (1011, 4101, 3, 0, 20, 0, 0);
        INSERT INTO single_mode_venus_spirit_group VALUES (1, 9040, 1, 11, 12, 14, 13, 15);
        INSERT INTO single_mode_venus_sprace_data VALUES (1, 50001, 24);
        INSERT INTO single_mode_venus_training_plate VALUES (1, 1, 5);
        INSERT INTO single_mode_training_effect VALUES (1, 101, 1, 2, 1, 10, 5), (2, 101, 1, 2, 10, -19, 5),
            (3, 101, 1, 2, 1, 8, 3), (4, 601, 1, 2, 1, 14, 5);
        """
    )
    return con


def test_scenario_caps_and_name() -> None:
    s = eg.scenario(tiny_db())
    assert s["id"] == 5 and s["name"] == "Grandmasters"
    assert s["stat_caps"] == {"speed": 1500, "stamina": 1400, "power": 1500, "guts": 1300, "wit": 1300}


def test_turns_mark_the_final_years_training_turns_and_race() -> None:
    t = {x["turn"]: x for x in eg.turns(tiny_db(), 5)}
    assert t[37]["camp"] and t[37]["race"]
    assert t[73]["year"] == "finale" and not t[73]["race"]
    assert t[78]["race"]


def test_goddesses_by_level_with_raw_effects() -> None:
    g = eg.goddesses(tiny_db())
    darley = g["darley"]
    assert darley["chara_id"] == 9040 and darley["name"] == "Darley Arabian" and darley["colour"] == "red"
    assert darley["levels"][0] == {
        "level": 1,
        "passive": [{"type": 7, "values": [0, 10, 0, 0]}, {"type": 2, "values": [0, 5, 0, 0]}],
    }
    assert darley["active"] == [{"type": 12, "values": [0, 0, 0, 0]}]
    assert g["barb"]["levels"][0]["passive"] == [{"type": 3, "values": [0, 20, 0, 0]}]


def test_fragments_per_goddess_and_type() -> None:
    f = eg.fragments(tiny_db())
    assert f == [{"spirit_id": 1, "goddess": "darley", "type": "speed", "effect_groups": [11, 12, 14, 13, 15]}]
    assert eg.spirit_effects(tiny_db())[11] == [{"type": 1, "values": [1, 1, 0, 0]}]


def test_year_end_races_and_training_rows() -> None:
    con = tiny_db()
    assert eg.year_end_races(con) == [{"turn": 24, "race_group_id": 50001}]
    rows = eg.training(con)
    assert rows == [
        {"facility": "speed", "camp": False, "gains": {"speed": 10}, "energy": -19},
        {"facility": "speed", "camp": True, "gains": {"speed": 14}, "energy": 0},
    ]
    assert eg.training_plates(con) == [{"id": 1, "min": 1, "max": 5}]
