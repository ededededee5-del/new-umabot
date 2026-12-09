"""Dated catalogs of master.mdb names (ADR 0010, M5 Task 7): what the game knows by id, and what an update changed.

A snapshot is {table: {id: name}} from `text_data`, the game's own English names: trainees (category 4, "[title] name"),
support cards (75), skills (47), races (32) and Career story events (181). `tools/export_catalog.py` writes one per game
data version and a diff against the one before, so a game update's new cards, skills and events show up as a gap
report. Opened read-only, from a copy (CLAUDE.md).

`tables()` and `diff_tables()` (D2, patch diffing) add every table's columns and row count, so an update's new tables
and columns (a scenario's single_mode_* tables) show even before they have English names.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from umabot.telemetry.rundb import read_only_uri

CATEGORIES = {"trainees": 4, "cards": 75, "skills": 47, "races": 32, "events": 181}

Snapshot = dict[str, dict[str, str]]
Tables = dict[str, dict[str, object]]  # {table: {"columns": [name, ...], "rows": n}}


def snapshot(mdb_copy: Path) -> Snapshot:
    """{table: {id: name}} for every table in CATEGORIES (empty when the category has no rows)."""
    con = sqlite3.connect(read_only_uri(mdb_copy), uri=True)
    try:
        out: Snapshot = {}
        for table, category in CATEGORIES.items():
            rows = con.execute(
                'SELECT "index", text FROM text_data WHERE category = ? ORDER BY "index"', (category,)
            ).fetchall()
            out[table] = {str(i): str(t) for i, t in rows}
        return out
    finally:
        con.close()


def diff(old: Snapshot, new: Snapshot) -> dict[str, dict[str, list[str]]]:
    """Per changed table: `added` and `removed` as "<id> <name>", `renamed` as "<id> <old> -> <new>"."""
    out: dict[str, dict[str, list[str]]] = {}
    for table in sorted(set(old) | set(new)):
        a, b = old.get(table, {}), new.get(table, {})
        added = [f"{i} {b[i]}" for i in sorted(set(b) - set(a), key=_order)]
        removed = [f"{i} {a[i]}" for i in sorted(set(a) - set(b), key=_order)]
        renamed = [f"{i} {a[i]} -> {b[i]}" for i in sorted(set(a) & set(b), key=_order) if a[i] != b[i]]
        if added or removed or renamed:
            out[table] = {"added": added, "removed": removed, "renamed": renamed}
    return out


def tables(mdb_copy: Path) -> Tables:
    """Every table's column names (in order) and row count."""
    con = sqlite3.connect(read_only_uri(mdb_copy), uri=True)
    try:
        names = [
            str(n)
            for (n,) in con.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        ]
        out: Tables = {}
        for name in names:
            quoted = '"' + name.replace('"', '""') + '"'
            columns = [str(r[1]) for r in con.execute(f"PRAGMA table_info({quoted})")]
            rows = int(con.execute(f"SELECT COUNT(*) FROM {quoted}").fetchone()[0])
            out[name] = {"columns": columns, "rows": rows}
        return out
    finally:
        con.close()


def diff_tables(old: Tables, new: Tables) -> dict[str, list[str]]:
    """What changed in the tables' shapes: only the non-empty parts of tables added/removed, columns added/removed and
    row counts."""
    added = [f"{t} ({new[t]['rows']} rows)" for t in sorted(set(new) - set(old))]
    removed = sorted(set(old) - set(new))
    cols_added: list[str] = []
    cols_removed: list[str] = []
    counts: list[str] = []
    for t in sorted(set(old) & set(new)):
        a, b = list(old[t]["columns"]), list(new[t]["columns"])  # type: ignore[call-overload]
        cols_added += [f"{t}.{c}" for c in b if c not in a]
        cols_removed += [f"{t}.{c}" for c in a if c not in b]
        n, m = int(old[t]["rows"]), int(new[t]["rows"])  # type: ignore[call-overload]
        if n != m:
            counts.append(f"{t} {n} -> {m} ({m - n:+d})")
    parts = {
        "tables added": added,
        "tables removed": removed,
        "columns added": cols_added,
        "columns removed": cols_removed,
        "row counts": counts,
    }
    return {k: v for k, v in parts.items() if v}


def _order(i: str) -> tuple[int, str]:
    return (int(i), i) if i.isdigit() else (0, i)
