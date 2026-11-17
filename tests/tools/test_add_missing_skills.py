"""tools/add_missing_skills.py: skill rows master.mdb has and the rating CSV lacks (plan Task 3, spec D-2)."""

from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("add_missing_skills", ROOT / "tools" / "add_missing_skills.py")
assert _spec is not None and _spec.loader is not None
ams = importlib.util.module_from_spec(_spec)
sys.modules["add_missing_skills"] = ams
_spec.loader.exec_module(ams)


def _db() -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    con.executescript(
        """
        CREATE TABLE skill_data (id INTEGER, rarity INTEGER, group_id INTEGER, grade_value INTEGER,
                                 condition_1 TEXT, disable_singlemode INTEGER);
        CREATE TABLE text_data (category INTEGER, "index" INTEGER, text TEXT);
        CREATE TABLE single_mode_skill_need_point (id INTEGER, need_skill_point INTEGER);
        INSERT INTO skill_data VALUES (201253, 2, 20125, 508, 'running_style==1&all_corner_random==1', 0);
        INSERT INTO skill_data VALUES (200011, 1, 20001, 174, 'rotation==1', 0);
        INSERT INTO skill_data VALUES (999999, 1, 99999, 100, '', 0);
        INSERT INTO text_data VALUES (47, 201253, 'Crescent Gale');
        INSERT INTO text_data VALUES (48, 201253, 'Increase velocity on corners. (Front Runner)');
        INSERT INTO text_data VALUES (47, 200011, 'Right-Handed ◎');
        INSERT INTO single_mode_skill_need_point VALUES (201253, 150);
        INSERT INTO single_mode_skill_need_point VALUES (200011, 110);
        """
    )
    return con


def test_missing_rows_returns_only_new_ids_in_csv_columns() -> None:
    rows = ams.missing_rows(_db(), {200011})
    assert [r["id"] for r in rows] == ["201253"]
    r = rows[0]
    assert list(r) == ams.COLUMNS
    assert r["name"] == "Crescent Gale"
    assert (r["rarity"], r["grade_value"], r["base_cost"], r["group_id"]) == ("2", "508", "150", "20125")
    assert r["rating_per_sp"] == "3.387"
    assert r["condition_1"] == "running_style==1&all_corner_random==1"
    assert r["disabled_in_career"] == "0"
    assert r["description"] == "Increase velocity on corners. (Front Runner)"


def test_missing_rows_skips_skills_without_a_name() -> None:
    assert all(r["id"] != "999999" for r in ams.missing_rows(_db(), set()))


def test_columns_match_the_csv_header() -> None:
    header = (ROOT / "docs/reference/game-knowledge/data/skill_rating_global.csv").read_text(encoding="utf-8")
    assert header.splitlines()[0].split(",") == ams.COLUMNS
