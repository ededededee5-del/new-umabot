"""Dated catalogs of master.mdb names (ADR 0010, M5 Task 7): what the game knows by id, and what an update changed.

A snapshot is {table: {id: name}} from `text_data`, the game's own English names: trainees (category 4, "[title] name"),
support cards (75), skills (47), races (32) and Career story events (181). `tools/export_catalog.py` writes one per game
data version and a diff against the one before, so a game update's new cards, skills and events show up as a gap
report. Opened read-only, from a copy (CLAUDE.md).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from umabot.telemetry.rundb import read_only_uri

CATEGORIES = {"trainees": 4, "cards": 75, "skills": 47, "races": 32, "events": 181}

Snapshot = dict[str, dict[str, str]]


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


def _order(i: str) -> tuple[int, str]:
    return (int(i), i) if i.isdigit() else (0, i)
