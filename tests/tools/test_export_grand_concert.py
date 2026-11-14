"""The exporter reads master.mdb tables; tested against a tiny database built here."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import export_grand_concert as eg  # noqa: E402


def tiny_db(path: Path | None = None) -> sqlite3.Connection:
    con = sqlite3.connect(str(path) if path else ":memory:")
    con.executescript(
        """
        CREATE TABLE text_data (category INTEGER, "index" INTEGER, text TEXT);
        CREATE TABLE single_mode_live_square (id, square_title_text_id, square_content_text_id, master_bonus_id,
            square_type, perf_type_1, perf_value_1, perf_type_2, perf_value_2, perf_type_3, perf_value_3,
            perf_type_4, perf_value_4, perf_type_5, perf_value_5);
        CREATE TABLE single_mode_live_master_bonus (id, master_bonus_type, master_bonus_type_value,
            master_bonus_gain_type_1, master_bonus_gain_value_1_1);
        CREATE TABLE single_mode_live_song_list (id, command_id, live_id, level, master_bonus_content_text_id,
            live_bonus_type, live_bonus_value);
        CREATE TABLE single_mode_live_live_data (id, live_type, turn_num, great_success_num, song_num,
            normal_music_id, special_music_id);
        CREATE TABLE single_mode_turn (id, turn_set_id, turn, year, month, half, period, unique_command,
            training_set_id, race_entry_type);
        CREATE TABLE single_mode_scenario (id, turn_set_id, max_speed, max_stamina, max_pow, max_guts, max_wiz);
        INSERT INTO text_data VALUES (209, 1, 'Facial-Slimming Massage'), (209, 2, 'Run n'' Run!'),
            (207, 3, 'Skill Pts <color=#ff911c>+22</color>');
        INSERT INTO single_mode_live_square VALUES (30000, 1, 1, 30000, 3, 4, 25, 0, 0, 0, 0, 0, 0, 0, 0);
        INSERT INTO single_mode_live_master_bonus VALUES (30000, 3, 0, 5, 20), (40003, 4, 1006, 1, 22);
        INSERT INTO single_mode_live_square VALUES (40003, 2, 3, 40003, 4, 1, 14, 4, 16, 5, 14, 0, 0, 0, 0);
        INSERT INTO single_mode_live_song_list VALUES (1, 1006, 1006, 1, 40091, 3, 5);
        INSERT INTO single_mode_live_live_data VALUES (1, 1, 24, 3, 0, 0, 0);
        INSERT INTO single_mode_turn VALUES (1, 3, 1, 1, 4, 1, 1, 0, 1, 0), (2, 3, 5, 1, 5, 1, 1, 1, 1, 0),
            (3, 3, 37, 2, 7, 1, 2, 1, 2, 0), (4, 3, 74, 4, 1, 2, 3, 1, 1, 1), (5, 4, 13, 1, 1, 1, 1, 1, 1, 0);
        INSERT INTO single_mode_scenario VALUES (3, 3, 400, 100, 100, 300, 100);
        """
    )
    return con


def test_export_maps_token_ids_and_kinds() -> None:
    out = eg.export(tiny_db())
    lessons = {x["id"]: x for x in out["lessons"]}  # type: ignore[union-attr]
    # perf_type 4 is Visual ("vi"); square_type 3 is an energy technique
    assert lessons[30000]["kind"] == "energy" and lessons[30000]["cost"] == {"vi": 25}
    assert lessons[30000]["energy"] == 20 and lessons[30000]["name"] == "Facial-Slimming Massage"
    song = out["songs"][0]  # type: ignore[index]
    assert song["cost"] == {"da": 14, "vi": 16, "co": 14} and song["mastery"] == "Skill Pts +22"
    assert song["bonus"] == "friendship" and song["bonus_value"] == 5
    caps = out["scenario"]["stat_caps"]  # type: ignore[index]
    assert caps == {"speed": 1600, "stamina": 1300, "power": 1300, "guts": 1500, "wit": 1300}


def test_export_turns_and_concerts() -> None:
    out = eg.export(tiny_db())
    turns = {t["turn"]: t for t in out["turns"]}  # type: ignore[union-attr]
    assert set(turns) == {1, 5, 37, 74}  # only the scenario's own turn set
    assert turns[5]["lessons"] is True and turns[1]["lessons"] is False
    assert turns[37]["camp"] is True and turns[74]["race"] is True
    assert turns[74]["year"] == "finale" and turns[74]["month"] is None
    assert turns[5]["year"] == "junior" and turns[5]["half"] == "early" and turns[5]["month"] == 5
    assert out["concerts"] == [{"turn": 24, "great_success_songs": 3, "special_songs": 0}]


def test_export_never_opens_rw(tmp_path: Path) -> None:
    db = tmp_path / "copy.mdb"
    tiny_db(db).commit()
    con = eg.open_readonly(db)
    with pytest.raises(sqlite3.OperationalError):
        con.execute("CREATE TABLE x (a)")
    assert eg.export(con)["songs"]
