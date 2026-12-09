"""Export what the career simulator needs from master.mdb into data/sim/.

Read-only: master.mdb is copied first (export_roster.open_copy), or you pass a copy that is opened mode=ro.
Writes three files (each carries its source):
- data/sim/trainees.json: every trainee card's base stats by star rarity (`card_rarity_data` speed..wiz);
- data/sim/support_cards.json: every support card: name, type, its effect table (`support_card_effect_table`, raw
  per-level columns), its unique effect (`support_card_unique_effect`) and the skills it can hint
  (`single_mode_hint_gain`, hint_gain_type 0);
- data/sim/races.json: the career race calendar (`single_mode_program`, every program group, one row per turn, race
  and course, less the JBC venue variants that aren't on it: OFF_CALENDAR_RACES) with grade, course and the fans
  each placing pays (`single_mode_fan_count`).

Usage: python tools/export_sim_data.py [path-to-master.mdb]
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_roster import DEFAULT_MDB, open_copy  # type: ignore[import-not-found]

OUT = Path(__file__).resolve().parent.parent / "data" / "sim"
NAME_SUPPORT, CHARA_SUPPORT, RACE_NAME = 75, 77, 32  # text_data categories
LEVEL_COLUMNS = ("init", *(f"limit_lv{n}" for n in range(5, 55, 5)))  # level 1, 5, 10 ... 50
COMMAND_STAT = {101: "speed", 105: "stamina", 102: "power", 103: "guts", 106: "wit"}  # support_card_data.command_id
CARD_TYPE = {2: "friend", 3: "group"}  # support_card_type (1 = a stat card, typed by command_id)
GRADE = {100: "G1", 200: "G2", 300: "G3", 400: "OP", 700: "Pre-OP", 800: "Maiden", 900: "Debut"}
PERMISSION_YEARS = {1: (0,), 2: (1,), 3: (1, 2), 4: (2,)}  # race_permission -> career years (0 = Junior); 5 = finale.
# 3 = Classic and Senior (Mainichi Okan on the Classic list live, 2026-11-16), 4 = Senior (Osaka Hai, Tenno Sho Spring)
FINALE_TURN = {"URA Finale Qualifier": 74, "URA Finale Semifinal": 76, "URA Finale Finals": 78}
GROUND = {1: "turf", 2: "dirt"}
# JBC Classic / Sprint / Ladies' Classic at Kawasaki, Funabashi and Morioka (race ids 1111-1119): their programs are
# in other program groups, not the career calendar, whose JBC races are Ohi's (1103-1105: Classic 2000 m, Sprint
# 1200 m, Ladies' Classic 1800 m). GameTora race data (races.json `list_ura` empty for these), checked 2026-11-17.
OFF_CALENDAR_RACES = frozenset(range(1111, 1120))


def _text(con: sqlite3.Connection, category: int, index: int) -> str:
    row = con.execute('SELECT text FROM text_data WHERE category=? AND "index"=?', (category, index)).fetchone()
    return str(row[0]) if row else ""


def trainees(con: sqlite3.Connection) -> dict[str, dict[str, dict[str, int]]]:
    out: dict[str, dict[str, dict[str, int]]] = {}
    rows = con.execute("SELECT card_id, rarity, speed, stamina, pow, guts, wiz FROM card_rarity_data ORDER BY card_id")
    for card_id, rarity, *stats in rows:
        out.setdefault(str(card_id), {})[str(rarity)] = dict(
            zip(("speed", "stamina", "power", "guts", "wit"), stats, strict=True)
        )
    return out


def trainee_skills(con: sqlite3.Connection) -> dict[str, list[list[int]]]:
    """Each trainee card's own skills: available_skill_set rows (skill id, need_rank = the potential level it needs;
    0 = from the start), keyed by card id (M6: the simulated skill list)."""
    out: dict[str, list[list[int]]] = {}
    for card, sid, rank in con.execute(
        "SELECT available_skill_set_id, skill_id, need_rank FROM available_skill_set"
        " ORDER BY available_skill_set_id, id"
    ):
        out.setdefault(str(card), []).append([int(sid), int(rank)])
    return out


def support_cards(con: sqlite3.Connection) -> list[dict[str, object]]:
    cards: list[dict[str, object]] = []
    q = (
        "SELECT id, chara_id, rarity, effect_table_id, unique_effect_id, command_id, support_card_type "
        "FROM support_card_data"
    )
    for sid, chara, rarity, table_id, unique_id, command, ctype in con.execute(q).fetchall():
        effects = {
            str(row[0]): list(row[1:])
            for row in con.execute(
                f"SELECT type, {', '.join(LEVEL_COLUMNS)} FROM support_card_effect_table WHERE id=? ORDER BY type",
                (table_id,),
            )
        }
        unique = None
        u = con.execute(
            "SELECT lv, type_0, value_0, type_1, value_1 FROM support_card_unique_effect WHERE id=?", (unique_id,)
        ).fetchone()
        if u is not None:
            unique = {"lv": u[0], "effects": [[t, v] for t, v in ((u[1], u[2]), (u[3], u[4])) if t]}
        hints = [
            r[0]
            for r in con.execute(
                "SELECT hint_value_1 FROM single_mode_hint_gain WHERE support_card_id=? AND hint_gain_type=0 "
                "ORDER BY hint_group",
                (sid,),
            )
        ]
        cards.append(
            {
                "id": sid,
                "name": _text(con, NAME_SUPPORT, sid),
                "character": _text(con, CHARA_SUPPORT, sid),
                "chara_id": chara,
                "rarity": rarity,
                "type": COMMAND_STAT.get(command) if ctype == 1 else CARD_TYPE.get(ctype, "other"),
                "effects": effects,
                "unique": unique,
                "hint_skills": hints,
            }
        )
    return [c for c in cards if c["name"]]


def races(con: sqlite3.Connection) -> list[dict[str, object]]:
    q = (
        "SELECT p.race_permission, p.month, p.half, p.need_fan_count, p.fan_set_id, r.grade, t.text, s.distance, "
        "s.ground, r.id FROM single_mode_program p JOIN race_instance i ON i.id = p.race_instance_id "
        "JOIN race r ON r.id = i.race_id JOIN race_course_set s ON s.id = r.course_set "
        'JOIN text_data t ON t.category = ? AND t."index" = r.id'
    )
    fans: dict[int, list[int]] = {}
    for fan_set, _order, count in con.execute(
        'SELECT fan_set_id, "order", fan_count FROM single_mode_fan_count ORDER BY fan_set_id, "order"'
    ):
        fans.setdefault(fan_set, []).append(count)
    seen: set[tuple[object, ...]] = set()
    out: list[dict[str, object]] = []
    for perm, month, half, need, fan_set, grade, name, distance, ground, race_id in con.execute(q, (RACE_NAME,)):
        if race_id in OFF_CALENDAR_RACES:
            continue
        if perm == 5:
            turns: tuple[int, ...] = (FINALE_TURN[name],) if name in FINALE_TURN else ()
        else:
            turns = tuple(y * 24 + (month - 1) * 2 + half for y in PERMISSION_YEARS.get(perm, ()))
        for turn in turns:
            key = (turn, name, distance, ground)
            if key in seen or grade not in GRADE:
                continue
            seen.add(key)
            out.append(
                {
                    "turn": turn,
                    "name": name,
                    "grade": GRADE[grade],
                    "distance": distance,
                    "surface": GROUND.get(ground, "turf"),
                    "fans_needed": need,
                    "fans": fans.get(fan_set, []),
                }
            )
    return sorted(out, key=lambda r: (r["turn"], r["name"], r["distance"]))  # type: ignore[arg-type,return-value]


def main() -> None:
    mdb = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_MDB
    con = open_copy(mdb)
    OUT.mkdir(parents=True, exist_ok=True)
    docs = {
        "trainees.json": ("master.mdb card_rarity_data speed/stamina/pow/guts/wiz by rarity", trainees(con)),
        "trainee_skills.json": (
            "master.mdb available_skill_set by card id: [skill_id, need_rank (potential level; 0 = from the start)]",
            trainee_skills(con),
        ),
        "support_cards.json": (
            "master.mdb support_card_data + support_card_effect_table (columns: level 1, 5, 10 ... 50; -1 = no "
            "change) + support_card_unique_effect + single_mode_hint_gain; names text_data 75/77",
            support_cards(con),
        ),
        "races.json": (
            "master.mdb single_mode_program (every program group) + race + race_course_set + single_mode_fan_count "
            "(fans by placing); names text_data 32; less the JBC venue variants off the career calendar "
            "(OFF_CALENDAR_RACES; checked against GameTora race data 2026-11-17)",
            races(con),
        ),
    }
    for name, (source, values) in docs.items():
        doc = {"source": f"{source} (tools/export_sim_data.py)", "values": values}
        (OUT / name).write_text(
            json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n"
        )
        print(f"{name}: {len(values)} entries")


if __name__ == "__main__":
    main()
