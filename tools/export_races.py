"""Export race names and distances from master.mdb into data/races.json.

Read-only: master.mdb is copied first (export_roster.open_copy), or you pass a copy that is opened mode=ro.
The goal-ready training floors (umabot/policy/value/goal_ready.py) look up a goal race's distance here by the
English name the trainee plan's career goals use (text_data category 32).
Usage: python tools/export_races.py [path-to-master.mdb]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_roster import DEFAULT_MDB, open_copy

OUT = Path(__file__).resolve().parent.parent / "data" / "races.json"
NAME_CATEGORY = 32  # race name by race.id
_QUERY = (
    "SELECT t.text, s.distance FROM race r "
    "JOIN race_course_set s ON s.id = r.course_set "
    'JOIN text_data t ON t.category = ? AND t."index" = r.id'
)


def export(mdb: Path) -> dict[str, list[int]]:
    con = open_copy(mdb)
    races: dict[str, set[int]] = {}
    for name, distance in con.execute(_QUERY, (NAME_CATEGORY,)):
        if name and distance:
            races.setdefault(name, set()).add(int(distance))
    return {name: sorted(d) for name, d in sorted(races.items())}


def main() -> None:
    mdb = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_MDB
    races = export(mdb)
    doc = {
        "source": "master.mdb race + race_course_set, names from text_data category 32 (tools/export_races.py)",
        "races": races,
    }
    OUT.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(races)} race names -> {OUT}")


if __name__ == "__main__":
    main()
