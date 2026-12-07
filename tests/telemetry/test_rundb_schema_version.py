"""The run DB carries a schema version (D3, M10 shortcuts audit: "no schema version").

SQLite's `PRAGMA user_version` holds it. A new or older file (every run DB written before this change reads 0, and its
tables are the version-1 schema) is stamped with SCHEMA_VERSION; a file stamped by a newer bot is refused, so an old
build never writes rows into a schema it doesn't know.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from umabot.telemetry.rundb import SCHEMA_VERSION, RunDb


def _version(path: Path) -> int:
    con = sqlite3.connect(path)
    try:
        return int(con.execute("PRAGMA user_version").fetchone()[0])
    finally:
        con.close()


def test_a_new_run_db_is_stamped_with_the_schema_version(tmp_path: Path) -> None:
    path = tmp_path / "umabot.sqlite"
    RunDb(path).close()
    assert SCHEMA_VERSION >= 1 and _version(path) == SCHEMA_VERSION


def test_a_run_db_from_before_the_version_keeps_its_rows_and_gets_stamped(tmp_path: Path) -> None:
    path = tmp_path / "umabot.sqlite"
    db = RunDb(path)
    career = db.open_career("old")
    db.seen(career, 12, None, "career_turn")
    db.close()
    con = sqlite3.connect(path)
    con.execute("PRAGMA user_version = 0")  # as every file written before the version existed
    con.close()
    db = RunDb(path)
    last = db.last(career)
    assert last is not None and last.turn == 12
    db.close()
    assert _version(path) == SCHEMA_VERSION


def test_a_run_db_from_a_newer_bot_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "umabot.sqlite"
    RunDb(path).close()
    con = sqlite3.connect(path)
    con.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")
    con.close()
    with pytest.raises(RuntimeError, match="newer"):
        RunDb(path)
    assert _version(path) == SCHEMA_VERSION + 1  # left as it was
