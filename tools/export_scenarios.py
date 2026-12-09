"""Export the URA Finale, Unity Cup and Trackblazer (TS Climax) facts from master.mdb into their plugins' data/ folders.

Read-only: master.mdb is copied first (export_roster.open_copy), or you pass a copy that is opened mode=ro.
Writes scenario.json (id, name, turn set, stat caps) and turns.json (the turn map) per scenario (M8).
Usage: python tools/export_scenarios.py [path-to-a-copy-of-master.mdb]
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_grand_concert import CAP_BASE, HALVES, YEARS, open_readonly
from export_roster import DEFAULT_MDB, open_copy

SCENARIOS = {"ura": 1, "unity": 2, "trackblazer": 4}  # plugin -> single_mode_scenario.id (4 = "TS Climax")
PLUGINS_DIR = Path(__file__).resolve().parent.parent / "umabot" / "policy" / "scenarios"


def turns(con: sqlite3.Connection, turn_set: int) -> list[dict[str, Any]]:
    rows = con.execute(
        "SELECT turn, year, month, half, training_set_id, race_entry_type FROM single_mode_turn "
        "WHERE turn_set_id = ? ORDER BY turn",
        (turn_set,),
    ).fetchall()
    out: list[dict[str, Any]] = []
    for turn, year, month, half, training_set, race in rows:
        finale = year == 4  # the finale has no calendar date on screen
        out.append(
            {
                "turn": turn,
                "year": YEARS[year],
                "month": None if finale else month,
                "half": None if finale else HALVES[half],
                "camp": training_set == 2,
                "race": race == 1,
            }
        )
    return out


def export(con: sqlite3.Connection, scenario_id: int) -> dict[str, Any]:
    speed, stamina, power, guts, wit, turn_set = con.execute(
        "SELECT max_speed, max_stamina, max_pow, max_guts, max_wiz, turn_set_id FROM single_mode_scenario WHERE id = ?",
        (scenario_id,),
    ).fetchone()
    name = con.execute('SELECT text FROM text_data WHERE category = 237 AND "index" = ?', (scenario_id,)).fetchone()
    caps = {
        "speed": CAP_BASE + speed,
        "stamina": CAP_BASE + stamina,
        "power": CAP_BASE + power,
        "guts": CAP_BASE + guts,
        "wit": CAP_BASE + wit,
    }
    scenario = {"id": scenario_id, "name": name[0] if name else "", "turn_set_id": turn_set, "stat_caps": caps}
    return {"scenario": scenario, "turns": turns(con, turn_set)}


def main() -> None:
    arg = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    con = open_readonly(arg) if arg and arg != DEFAULT_MDB else open_copy(DEFAULT_MDB)
    for plugin, scenario_id in SCENARIOS.items():
        data_dir = PLUGINS_DIR / plugin / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        for name, rows in export(con, scenario_id).items():
            path = data_dir / f"{name}.json"
            path.write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
            print(f"wrote {path}")


if __name__ == "__main__":
    main()
