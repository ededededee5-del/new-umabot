"""D2 patch diffing: master.mdb's table shapes (columns, row counts) next to the name catalog.

A game update that adds a scenario adds tables (Grandmasters' single_mode_* tables) and rows to existing ones; the name
catalog only sees text_data. `tables()` records every table's columns and row count, `diff_tables()` says what an
update changed, so patch day sees new mechanics even before they have English names.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from umabot.data.catalog import diff_tables, tables


def test_tables_lists_columns_and_row_counts(tmp_path: Path) -> None:
    db = tmp_path / "master.mdb"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE card_data (id INTEGER, chara_id INTEGER)")
    con.executemany("INSERT INTO card_data VALUES (?, ?)", [(100101, 1001), (100201, 1002)])
    con.execute("CREATE INDEX card_by_chara ON card_data(chara_id)")  # indexes are not tables
    con.commit()
    con.close()
    assert tables(db) == {"card_data": {"columns": ["id", "chara_id"], "rows": 2}}


def test_diff_tables_reports_new_and_gone_tables_columns_and_row_counts() -> None:
    old = {
        "card_data": {"columns": ["id", "chara_id"], "rows": 2},
        "skill_data": {"columns": ["id", "rarity", "old_col"], "rows": 10},
        "retired": {"columns": ["id"], "rows": 1},
    }
    new = {
        "card_data": {"columns": ["id", "chara_id"], "rows": 2},
        "skill_data": {"columns": ["id", "rarity", "evolve_id"], "rows": 14},
        "single_mode_gm_data": {"columns": ["id"], "rows": 5},
    }
    assert diff_tables(old, new) == {
        "tables added": ["single_mode_gm_data (5 rows)"],
        "tables removed": ["retired"],
        "columns added": ["skill_data.evolve_id"],
        "columns removed": ["skill_data.old_col"],
        "row counts": ["skill_data 10 -> 14 (+4)"],
    }


def test_the_same_tables_are_no_change() -> None:
    same = {"card_data": {"columns": ["id"], "rows": 2}}
    assert diff_tables(same, same) == {}
