"""Append the skills master.mdb has and the rating CSV lacks (knowledge-base plan Task 3, spec D-2).

`docs/reference/game-knowledge/data/skill_rating_global.csv` is UmaTools' export of master.mdb `skill_data`.
Every existing row matches master.mdb exactly (id, disable_singlemode, condition_1, grade_value; checked
2026-11-17). The owner's knowledge base A (D8) named skills newer than that export, such as Crescent Gale, Sharp Arc
and Master of Declines. This reads the owner's own master.mdb, from a read-only copy, and adds only skills the client
really has, in the CSV's columns.

Usage: python tools/add_missing_skills.py --mdb COPY_OF_MASTER_MDB [--write]
"""

from __future__ import annotations

import argparse
import csv
import sqlite3
import sys
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from umabot.telemetry.rundb import read_only_uri  # noqa: E402

CSV_PATH = ROOT / "docs" / "reference" / "game-knowledge" / "data" / "skill_rating_global.csv"
COLUMNS = [
    "id",
    "name",
    "rarity",
    "grade_value",
    "base_cost",
    "rating_per_sp",
    "group_id",
    "disabled_in_career",
    "condition_1",
    "description",
]
NAME, DESCRIPTION = 47, 48  # text_data categories
EVOLVED = 6  # skill_data rarity of an evolved skill: never sold, kept in data/evolved_skills.json instead


def missing_rows(con: sqlite3.Connection, have: set[int]) -> list[dict[str, str]]:
    """Rows for every skill_data id not in `have` that has a name and is not evolved, in the CSV columns, by id."""
    text = {
        (c, i): t for c, i, t in con.execute('SELECT category, "index", text FROM text_data WHERE category IN (47, 48)')
    }
    cost = dict(con.execute("SELECT id, need_skill_point FROM single_mode_skill_need_point"))
    out: list[dict[str, str]] = []
    q = "SELECT id, rarity, group_id, grade_value, condition_1, disable_singlemode FROM skill_data ORDER BY id"
    for sid, rarity, group, grade, cond, disabled in con.execute(q):
        name = text.get((NAME, sid))
        if sid in have or not name or rarity == EVOLVED:
            continue
        c = cost.get(sid)
        out.append(
            {
                "id": str(sid),
                "name": name.strip(),
                "rarity": str(rarity),
                "grade_value": str(grade),
                "base_cost": "" if c is None else str(c),
                "rating_per_sp": "" if not c else f"{round(grade / c, 3):.3f}",
                "group_id": str(group),
                "disabled_in_career": str(disabled),
                "condition_1": cond or "",
                "description": (text.get((DESCRIPTION, sid)) or "").strip(),
            }
        )
    return out


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mdb", type=Path, required=True, help="a COPY of master.mdb (opened read-only)")
    ap.add_argument("--write", action="store_true", help="append the rows to the CSV (default: print only)")
    args = ap.parse_args(argv)
    with CSV_PATH.open(encoding="utf-8", newline="") as f:
        have = {int(r["id"]) for r in csv.DictReader(f)}
    con = sqlite3.connect(read_only_uri(args.mdb), uri=True)
    try:
        rows = missing_rows(con, have)
    finally:
        con.close()
    for r in rows:
        print(f"{r['id']}  {r['name']}  rarity {r['rarity']}  grade {r['grade_value']}  cost {r['base_cost'] or '-'}")
    print(f"{len(rows)} skills missing from {CSV_PATH.name}")
    if args.write and rows:
        append_rows(rows)
        print("appended")
    return 0


def append_rows(rows: Sequence[dict[str, str]]) -> None:
    """Append `rows` to the CSV with the file's own line ends (LF in git; CRLF only if the file already has them)."""
    ending = "\r\n" if b"\r\n" in CSV_PATH.read_bytes() else "\n"
    with CSV_PATH.open("a", encoding="utf-8", newline="") as f:
        csv.DictWriter(f, fieldnames=COLUMNS, lineterminator=ending).writerows(rows)


if __name__ == "__main__":
    sys.exit(main())
