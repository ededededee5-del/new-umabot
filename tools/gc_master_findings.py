"""Print the Grand Concert (scenario 3) facts that master.mdb can prove.

Read-only: opens a copy of master.mdb (export_roster.open_copy), or a copy you pass in.
Backs docs/reference/master-mdb-findings.md.
Usage: python tools/gc_master_findings.py [path-to-master.mdb-or-copy]
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_roster import DEFAULT_MDB, open_copy

PERF = {1: "Da", 2: "Pa", 3: "Vo", 4: "Vi", 5: "Co"}
SCENARIO = 3  # Grand Live / Our Grand Concert


def show(con: sqlite3.Connection, title: str, sql: str, args: tuple = ()) -> None:
    print(f"\n== {title}\n-- {' '.join(sql.split())}")
    cur = con.execute(sql, args)
    print(" | ".join(d[0] for d in cur.description))
    for row in cur.fetchall():
        print(" | ".join(str(x) for x in row))


def songs(con: sqlite3.Connection) -> None:
    print("\n== Songs (single_mode_live_square.square_type=4)")
    rows = con.execute(
        "SELECT s.id, s.perf_type_1, s.perf_value_1, s.perf_type_2, s.perf_value_2, "
        "s.perf_type_3, s.perf_value_3, b.master_bonus_type_value, "
        '(SELECT text FROM text_data WHERE category=209 AND "index"=s.square_title_text_id), '
        '(SELECT text FROM text_data WHERE category=207 AND "index"=s.square_content_text_id) '
        "FROM single_mode_live_square s "
        "JOIN single_mode_live_master_bonus b ON b.id=s.master_bonus_id "
        "WHERE s.square_type=4 ORDER BY s.id"
    ).fetchall()
    totals = dict.fromkeys(PERF.values(), 0)
    for sid, t1, v1, t2, v2, t3, v3, live_id, name, mastery in rows:
        bonus = con.execute(
            "SELECT t.text FROM single_mode_live_song_list l "
            'JOIN text_data t ON t.category=208 AND t."index"=l.id WHERE l.live_id=?',
            (live_id,),
        ).fetchone()
        cost = []
        for t, v in ((t1, v1), (t2, v2), (t3, v3)):
            if t:
                cost.append(f"{PERF[t]}{v}")
                totals[PERF[t]] += v
        clean = mastery + " / " + (bonus[0] if bonus else "?")
        for tag in ("<color=#ff911c>", "</color>"):
            clean = clean.replace(tag, "")
        print(f"{sid} | {name} | {' '.join(cost)} | {clean}")
    print("totals:", totals, "sum:", sum(totals.values()), "songs:", len(rows))


def main() -> None:
    arg = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if arg and arg != DEFAULT_MDB:
        con = sqlite3.connect(f"file:{arg.as_posix()}?mode=ro", uri=True)
    else:
        con = open_copy(DEFAULT_MDB)
    show(
        con,
        "Scenario stat-cap bonuses (cap = 1200 + value)",
        "SELECT id, max_speed, max_stamina, max_pow, max_guts, max_wiz FROM single_mode_scenario",
    )
    show(con, "Concerts", "SELECT * FROM single_mode_live_live_data")
    show(
        con,
        "Turns with the scenario command (Lessons)",
        "SELECT turn_set_id, MIN(turn), MAX(turn) FROM single_mode_turn WHERE unique_command=1 GROUP BY turn_set_id",
    )
    show(
        con,
        "Finale turns",
        "SELECT turn, year, month, half, period, race_entry_type FROM single_mode_turn "
        "WHERE turn_set_id=? AND turn>=73",
        (SCENARIO,),
    )
    show(
        con,
        "Finale races (scenario group 701 covers scenarios 1-3)",
        "SELECT DISTINCT turn, race_type FROM single_mode_route_race WHERE scenario_group_id=701",
    )
    show(
        con,
        "Scenario-linked characters",
        "SELECT c.chara_id, t.text FROM single_mode_special_chara c "
        'JOIN text_data t ON t.category=6 AND t."index"=c.chara_id WHERE c.scenario_id=?',
        (SCENARIO,),
    )
    show(
        con,
        "Technique costs by kind (square_type 1 stat/SP, 2 skill hint, 3 energy, 4 song)",
        "SELECT square_type, COUNT(*), "
        "MIN(perf_value_1+perf_value_2+perf_value_3+perf_value_4+perf_value_5), "
        "MAX(perf_value_1+perf_value_2+perf_value_3+perf_value_4+perf_value_5) "
        "FROM single_mode_live_square GROUP BY square_type",
    )
    show(
        con,
        "Energy techniques",
        "SELECT s.id, t.text, s.perf_type_1, s.perf_value_1, b.master_bonus_gain_value_1_1 AS energy "
        "FROM single_mode_live_square s JOIN single_mode_live_master_bonus b ON b.id=s.master_bonus_id "
        'JOIN text_data t ON t.category=209 AND t."index"=s.square_title_text_id '
        "WHERE s.square_type=3",
    )
    songs(con)
    show(
        con,
        "Light Hello cards (outing_max) and SSR unique effect",
        "SELECT d.id, d.rarity, d.outing_max, u.lv, u.type_0, u.value_0, u.value_0_1, "
        '(SELECT text FROM text_data WHERE category=155 AND "index"=d.id) '
        "FROM support_card_data d LEFT JOIN support_card_unique_effect u ON u.id=d.id "
        "WHERE d.chara_id=9008",
    )
    show(
        con,
        "Gold/white scenario skills",
        "SELECT s.id, t.text, s.rarity, s.grade_value FROM skill_data s "
        'JOIN text_data t ON t.category=47 AND t."index"=s.id '
        "WHERE s.group_id IN (20166, 21007, 20228, 20043, 20050, 20071, 20170)",
    )
    show(con, "Rank thresholds (S, S+)", "SELECT id, min_value, max_value FROM single_mode_rank WHERE id IN (15, 16)")


if __name__ == "__main__":
    main()
