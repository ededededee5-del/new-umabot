"""Export the Grand Concert (scenario 3) facts from master.mdb into the plugin's data/ folder.

Read-only: master.mdb is copied first (export_roster.open_copy), or you pass a copy that is opened mode=ro.
Writes songs, lessons, turns, concerts and scenario JSON. It never writes playbook.yaml (hand-written
facts that master.mdb does not hold).
Usage: python tools/export_grand_concert.py [path-to-a-copy-of-master.mdb]
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_roster import DEFAULT_MDB, open_copy, read_only_uri

SCENARIO = 3  # Grand Live / Our Grand Concert
DATA_DIR = Path(__file__).resolve().parent.parent / "umabot" / "policy" / "scenarios" / "grand_concert" / "data"

# Token type ids, read from the technique names (findings: "Token type ids").
PERF_IDS = {1: "da", 2: "pa", 3: "vo", 4: "vi", 5: "co"}
LESSON_KINDS = {1: "stat", 2: "hint", 3: "energy", 4: "song"}
SONG_BONUS = {1: "specialty", 2: "chain", 3: "friendship"}  # single_mode_live_song_list.live_bonus_type
YEARS = {1: "junior", 2: "classic", 3: "senior", 4: "finale"}
HALVES = {1: "early", 2: "late"}
# Stat caps are 1200 plus the single_mode_scenario column (findings C-01).
CAP_BASE = 1200

_TAG = re.compile(r"</?color[^>]*>")


def open_readonly(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(read_only_uri(path), uri=True)


def text(con: sqlite3.Connection, category: int, index: int) -> str:
    row = con.execute('SELECT text FROM text_data WHERE category=? AND "index"=?', (category, index)).fetchone()
    return _TAG.sub("", row[0]) if row else ""


def cost_of(row: sqlite3.Row | tuple[Any, ...]) -> dict[str, int]:
    """Nonzero token costs from the interleaved perf_type_n / perf_value_n columns."""
    cost: dict[str, int] = {}
    for i in range(0, 10, 2):
        kind, value = row[i], row[i + 1]
        if kind and value:
            key = PERF_IDS[kind]
            cost[key] = cost.get(key, 0) + value
    return cost


_SQUARE = (
    "SELECT s.id, s.square_title_text_id, s.square_content_text_id, s.square_type, "
    "s.perf_type_1, s.perf_value_1, s.perf_type_2, s.perf_value_2, s.perf_type_3, s.perf_value_3, "
    "s.perf_type_4, s.perf_value_4, s.perf_type_5, s.perf_value_5, "
    "b.master_bonus_type_value, b.master_bonus_gain_value_1_1 "
    "FROM single_mode_live_square s LEFT JOIN single_mode_live_master_bonus b ON b.id = s.master_bonus_id "
    "ORDER BY s.id"
)


def _squares(con: sqlite3.Connection) -> list[tuple[Any, ...]]:
    return con.execute(_SQUARE).fetchall()


def _lessons(con: sqlite3.Connection) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for r in _squares(con):
        kind = LESSON_KINDS[r[3]]
        out.append(
            {
                "id": r[0],
                "name": text(con, 209, r[1]),
                "kind": kind,
                "cost": cost_of(r[4:14]),
                "energy": r[15] if kind == "energy" else None,
            }
        )
    return out


def _songs(con: sqlite3.Connection) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for r in _squares(con):
        if r[3] != 4:
            continue
        bonus = con.execute(
            "SELECT live_bonus_type, live_bonus_value FROM single_mode_live_song_list WHERE live_id = ? "
            "ORDER BY level, id LIMIT 1",
            (r[14],),
        ).fetchone()
        if bonus is None:
            raise SystemExit(f"song {r[0]}: no row in single_mode_live_song_list for live_id {r[14]}")
        out.append(
            {
                "id": r[0],
                "name": text(con, 209, r[1]),
                "cost": cost_of(r[4:14]),
                "mastery": text(con, 207, r[2]),
                "bonus": SONG_BONUS[bonus[0]],
                "bonus_value": bonus[1],
            }
        )
    return out


def _turns(con: sqlite3.Connection, turn_set: int) -> list[dict[str, Any]]:
    rows = con.execute(
        "SELECT turn, year, month, half, training_set_id, unique_command, race_entry_type "
        "FROM single_mode_turn WHERE turn_set_id = ? ORDER BY turn",
        (turn_set,),
    ).fetchall()
    out: list[dict[str, Any]] = []
    for turn, year, month, half, training_set, unique, race in rows:
        finale = year == 4  # the finale has no calendar date on screen
        out.append(
            {
                "turn": turn,
                "year": YEARS[year],
                "month": None if finale else month,
                "half": None if finale else HALVES[half],
                "camp": training_set == 2,
                "lessons": unique == 1,
                "race": race == 1,
            }
        )
    return out


def _concerts(con: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = con.execute(
        "SELECT turn_num, great_success_num, song_num FROM single_mode_live_live_data ORDER BY turn_num"
    ).fetchall()
    return [{"turn": t, "great_success_songs": g, "special_songs": s} for t, g, s in rows]


def export(con: sqlite3.Connection) -> dict[str, Any]:
    speed, stamina, power, guts, wit, turn_set = con.execute(
        "SELECT max_speed, max_stamina, max_pow, max_guts, max_wiz, turn_set_id FROM single_mode_scenario WHERE id = ?",
        (SCENARIO,),
    ).fetchone()
    caps = {
        "speed": CAP_BASE + speed,
        "stamina": CAP_BASE + stamina,
        "power": CAP_BASE + power,
        "guts": CAP_BASE + guts,
        "wit": CAP_BASE + wit,
    }
    return {
        "songs": _songs(con),
        "lessons": _lessons(con),
        "turns": _turns(con, turn_set),
        "concerts": _concerts(con),
        "scenario": {"id": SCENARIO, "turn_set_id": turn_set, "stat_caps": caps},
    }


def main() -> None:
    arg = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    con = open_readonly(arg) if arg and arg != DEFAULT_MDB else open_copy(DEFAULT_MDB)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for name, rows in export(con).items():
        path = DATA_DIR / f"{name}.json"
        path.write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {path} ({len(rows)})")


if __name__ == "__main__":
    main()
