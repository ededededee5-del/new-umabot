"""M5 Task 7: dated master.mdb catalogs (names by id) and what a game update changed."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from umabot.data.catalog import CATEGORIES, diff, snapshot

OLD = {"skills": {"1": "Corner Adept", "2": "Straightaway Adept"}, "races": {"10": "Japan Cup"}}
NEW = {"skills": {"1": "Corner Adept ○", "3": "Moxie"}, "races": {"10": "Japan Cup"}}


def test_added_removed_and_renamed_per_table() -> None:
    d = diff(OLD, NEW)
    assert d == {
        "skills": {
            "added": ["3 Moxie"],
            "removed": ["2 Straightaway Adept"],
            "renamed": ["1 Corner Adept -> Corner Adept ○"],
        }
    }


def test_no_change_is_an_empty_diff() -> None:
    assert diff(OLD, OLD) == {}


def test_a_new_table_counts_as_added() -> None:
    assert diff({}, {"events": {"5": "Victory!"}}) == {
        "events": {"added": ["5 Victory!"], "removed": [], "renamed": []}
    }


def test_snapshot_reads_names_by_category(tmp_path: Path) -> None:
    db = tmp_path / "master.mdb"
    con = sqlite3.connect(db)
    con.execute('CREATE TABLE text_data (id INTEGER, category INTEGER, "index" INTEGER, text TEXT)')
    rows = [
        (1, CATEGORIES["skills"], 200362, "Straightaway Adept"),
        (2, CATEGORIES["events"], 10001003, "After the Debut"),
        (3, 999, 1, "other"),
    ]
    con.executemany("INSERT INTO text_data VALUES (?, ?, ?, ?)", rows)
    con.commit()
    con.close()
    snap = snapshot(db)
    assert snap["skills"] == {"200362": "Straightaway Adept"}
    assert snap["events"] == {"10001003": "After the Debut"}
    assert set(snap) == set(CATEGORIES)


def _mdb(path: Path, rows: list[tuple[int, int, int, str]]) -> Path:
    con = sqlite3.connect(path)
    con.execute('CREATE TABLE text_data (id INTEGER, category INTEGER, "index" INTEGER, text TEXT)')
    con.executemany("INSERT INTO text_data VALUES (?, ?, ?, ?)", rows)
    con.commit()
    con.close()
    return path


def test_the_tool_writes_a_new_folder_and_a_diff_only_when_the_data_changed(tmp_path: Path) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "export_catalog", Path(__file__).parents[2] / "tools" / "export_catalog.py"
    )
    assert spec is not None and spec.loader is not None
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    out = tmp_path / "catalog"
    old = _mdb(tmp_path / "a.mdb", [(1, CATEGORIES["skills"], 1, "Corner Adept")])
    first = tool.main(old, out)
    assert (first / "catalog.json").exists() and not (first / "diff.md").exists()
    assert tool.main(old, out) == first  # the same data: nothing new
    new = _mdb(
        tmp_path / "b.mdb", [(1, CATEGORIES["skills"], 1, "Corner Adept"), (2, CATEGORIES["skills"], 2, "Moxie")]
    )
    second = tool.main(new, out)
    assert second != first
    assert "- 2 Moxie" in (second / "diff.md").read_text(encoding="utf-8")
