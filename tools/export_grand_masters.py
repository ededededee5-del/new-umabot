"""Export the Grandmasters scenario facts from master.mdb into its plugin's data/ folder (Phase G1).

master.mdb calls the scenario 'venus' (single_mode_scenario 5, text_data 237 'Grandmasters'). Read-only: master.mdb is
copied first (export_roster.open_copy), or you pass a copy that is opened mode=ro. Writes, under
umabot/policy/scenarios/grand_masters/data/:
- scenario.json: id, name, turn set, stat caps (1200 + the table's max_*)
- turns.json: the turn map (turns 73-77 are training turns, 78 the Grandmasters final)
- goddesses.json: the three goddesses (single_mode_venus_crystal_group) with each Wisdom level's passive effects and
  the absorb turn's active effects, as raw (effect_type, values) rows from single_mode_venus_spirit_effect
- fragments.json: the 18 fragments (single_mode_venus_spirit_group: goddess x stat/SP) and the effect rows of their
  five effect groups
- races.json: the year-end races (single_mode_venus_sprace_data) and the final, with their names and distances
- training.json: the scenario's Lv1 and summer-camp training rows (single_mode_training_effect, scenario 5)
What the effect types mean is not in master.mdb: docs/notes/grandmasters-data-2026-12-07.md maps them against
GameTora's description (master prompt section 8.1), and marks each mapping as inferred.
Usage: python tools/export_grand_masters.py [path-to-a-copy-of-master.mdb]
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_grand_concert import CAP_BASE, open_readonly
from export_roster import DEFAULT_MDB, open_copy
from export_scenarios import turns

SCENARIO_ID = 5
DATA_DIR = Path(__file__).resolve().parent.parent / "umabot" / "policy" / "scenarios" / "grand_masters" / "data"
# chara_id -> (key, colour); colours from GameTora (red Darley, blue Barb, yellow Byerley), matched to master.mdb by
# the passive effects (9040 has the energy discount 10..23 %, 9041 the hint rate 20..35 %, 9042 the 20..90 chain)
GODDESSES = {9040: ("darley", "red"), 9041: ("barb", "blue"), 9042: ("byerley", "yellow")}
# single_mode_venus_spirit_group.bonus_group -> what the fragment raises (effect type 1's value_1: 1-5 stats, 30 SP)
FRAGMENT_TYPES = {1: "speed", 2: "stamina", 3: "power", 4: "guts", 5: "wit", 6: "skill_pts"}
# single_mode_training_effect.command_id -> facility (normal, summer camp)
COMMANDS = {101: "speed", 105: "stamina", 102: "power", 103: "guts", 106: "wit"}
CAMP_COMMANDS = {601: "speed", 602: "stamina", 603: "power", 604: "guts", 605: "wit"}
TARGETS = {1: "speed", 2: "stamina", 3: "power", 4: "guts", 5: "wit", 30: "skill_pts"}
ENERGY_TARGET = 10
SUCCESS = 2  # result_state of a successful training
FINAL_RACE_GROUP = 50004  # single_mode_race_group: the Grandmasters final (programs on Jan late of year 4)
FINAL_TURN = 78


def _text(con: sqlite3.Connection, category: int, index: int) -> str:
    row = con.execute('SELECT text FROM text_data WHERE category = ? AND "index" = ?', (category, index)).fetchone()
    return row[0] if row else ""


def scenario(con: sqlite3.Connection) -> dict[str, Any]:
    speed, stamina, power, guts, wit, turn_set = con.execute(
        "SELECT max_speed, max_stamina, max_pow, max_guts, max_wiz, turn_set_id FROM single_mode_scenario WHERE id = ?",
        (SCENARIO_ID,),
    ).fetchone()
    keys = ("speed", "stamina", "power", "guts", "wit")
    caps = {k: CAP_BASE + v for k, v in zip(keys, (speed, stamina, power, guts, wit), strict=True)}
    return {"id": SCENARIO_ID, "name": _text(con, 237, SCENARIO_ID), "turn_set_id": turn_set, "stat_caps": caps}


def spirit_effects(con: sqlite3.Connection) -> dict[int, list[dict[str, Any]]]:
    out: dict[int, list[dict[str, Any]]] = {}
    for _id, group, kind, *values in con.execute(
        "SELECT id, spirit_effect_group_id, effect_type, effect_value_1, effect_value_2, effect_value_3, "
        "effect_value_4 FROM single_mode_venus_spirit_effect ORDER BY id"
    ):
        out.setdefault(group, []).append({"type": kind, "values": list(values)})
    return out


def goddesses(con: sqlite3.Connection) -> dict[str, dict[str, Any]]:
    effects = spirit_effects(con)
    out: dict[str, dict[str, Any]] = {}
    for chara, level, passive, active in con.execute(
        "SELECT chara_id, venus_level, passive_effect_group_id, active_effect_group_id "
        "FROM single_mode_venus_crystal_group ORDER BY chara_id, venus_level"
    ):
        key, colour = GODDESSES[chara]
        g = out.setdefault(
            key,
            {
                "chara_id": chara,
                "name": _text(con, 6, chara),
                "colour": colour,
                "active": effects.get(active, []),
                "levels": [],
            },
        )
        g["levels"].append({"level": level, "passive": effects.get(passive, [])})
    return out


def fragments(con: sqlite3.Connection) -> list[dict[str, Any]]:
    return [
        {
            "spirit_id": sid,
            "goddess": GODDESSES[chara][0],
            "type": FRAGMENT_TYPES[bonus],
            "effect_groups": list(groups),
        }
        for sid, chara, bonus, *groups in con.execute(
            "SELECT spirit_id, chara_id, bonus_group, spirit_effect_group_id_1, spirit_effect_group_id_2, "
            "spirit_effect_group_id_3, spirit_effect_group_id_4, spirit_effect_group_id_5 "
            "FROM single_mode_venus_spirit_group ORDER BY spirit_id"
        )
    ]


def year_end_races(con: sqlite3.Connection) -> list[dict[str, Any]]:
    return [
        {"turn": turn, "race_group_id": group}
        for group, turn in con.execute(
            "SELECT race_group_id, turn_num FROM single_mode_venus_sprace_data ORDER BY turn_num"
        )
    ]


def race_details(con: sqlite3.Connection, group: int) -> dict[str, Any]:
    """The race's name and the distances its 41 programs offer (the course follows the trainee's most-run type)."""
    rows = con.execute(
        "SELECT t.text, cs.distance, cs.ground FROM single_mode_race_group g "
        "JOIN single_mode_program p ON p.id = g.race_program_id "
        "JOIN race_instance ri ON ri.id = p.race_instance_id JOIN race r ON r.id = ri.race_id "
        "JOIN race_course_set cs ON cs.id = r.course_set "
        'LEFT JOIN text_data t ON t.category = 32 AND t."index" = r.id WHERE g.race_group_id = ?',
        (group,),
    ).fetchall()
    names = sorted({n for n, _, _ in rows if n})
    return {
        "name": names[0] if len(names) == 1 else names,
        "programs": len(rows),
        "distances": sorted({d for _, d, _ in rows}),
        "surfaces": sorted({"turf" if g == 1 else "dirt" for _, _, g in rows}),
    }


def training(con: sqlite3.Connection) -> list[dict[str, Any]]:
    rows: dict[tuple[str, bool], dict[str, Any]] = {}
    for command, target, value in con.execute(
        "SELECT command_id, target_type, effect_value FROM single_mode_training_effect "
        "WHERE scenario_id = ? AND result_state = ? ORDER BY command_id, target_type",
        (SCENARIO_ID, SUCCESS),
    ):
        camp = command in CAMP_COMMANDS
        facility = CAMP_COMMANDS.get(command) or COMMANDS.get(command)
        if facility is None:
            continue  # rest / outing / infirmary commands
        row = rows.setdefault((facility, camp), {"facility": facility, "camp": camp, "gains": {}, "energy": 0})
        if target == ENERGY_TARGET:
            row["energy"] = value
        elif target in TARGETS:
            row["gains"][TARGETS[target]] = value
    order = list(COMMANDS.values())
    return sorted(rows.values(), key=lambda r: (r["camp"], order.index(r["facility"])))


def training_plates(con: sqlite3.Connection) -> list[dict[str, int]]:
    return [
        {"id": i, "min": lo, "max": hi}
        for i, lo, hi in con.execute(
            "SELECT id, value_min, value_max FROM single_mode_venus_training_plate ORDER BY id"
        )
    ]


def export(con: sqlite3.Connection) -> dict[str, Any]:
    s = scenario(con)
    races = [r | race_details(con, r["race_group_id"]) for r in year_end_races(con)]
    races.append({"turn": FINAL_TURN, "race_group_id": FINAL_RACE_GROUP} | race_details(con, FINAL_RACE_GROUP))
    effects = spirit_effects(con)
    used = {g for f in fragments(con) for g in f["effect_groups"]}
    return {
        "scenario": s,
        "turns": turns(con, s["turn_set_id"]),
        "goddesses": goddesses(con),
        "fragments": {
            "fragments": fragments(con),
            "effect_groups": {str(g): effects[g] for g in sorted(used) if g in effects},
        },
        "races": races,
        "training": {"rows": training(con), "plates": training_plates(con)},
    }


def main() -> None:
    arg = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    con = open_readonly(arg) if arg and arg != DEFAULT_MDB else open_copy(DEFAULT_MDB)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for name, rows in export(con).items():
        path = DATA_DIR / f"{name}.json"
        path.write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
