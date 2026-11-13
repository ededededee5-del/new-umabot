"""Write the owner's trainee guide spreadsheet: every trainee from master.mdb, with the game data filled in and empty
columns for the owner's training plan (running style, stat targets, skills, deck, parents, extra races, notes).

Reads a read-only copy of master.mdb (through tools/export_roster.py). Needs openpyxl, which is not a project
dependency: run it with any Python that has openpyxl, e.g. a throwaway venv.
Usage: python tools/export_trainee_sheet.py [--out data/trainee_guide.xlsx] [--force] [path-to-master.mdb]
Refuses to overwrite an existing guide (the owner fills it in) unless --force.
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.worksheet import Worksheet

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_roster import DEFAULT_MDB, export, open_copy

ROOT = Path(__file__).resolve().parent.parent
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
YEARS = ("Junior", "Classic", "Senior")
PLACE = {0: "run", 1: "win", 2: "top 2", 3: "top 3", 4: "top 4", 5: "top 5"}
GRADE_OR_HIGHER = {100: "G1", 200: "G2 or higher", 300: "G3 or higher", 400: "OP or higher", 700: "Pre-OP or higher"}
STYLE_NAME = {1: "Front", 2: "Pace", 3: "Late", 4: "End"}
GAME_FILL = PatternFill("solid", start_color="EDEDED")
OWNER_FILL = PatternFill("solid", start_color="FFF2CC")
HEADER_FONT = Font(name="Arial", bold=True, color="FFFFFF")
FONT = Font(name="Arial", size=10)
THIN = Border(bottom=Side(style="thin", color="BFBFBF"))

GAME_COLS = [  # (header, width)
    ("Card", 40),
    ("Character", 20),
    ("Stars", 6),
    ("Game's default style", 11),
    ("Turf", 6),
    ("Dirt", 6),
    ("Sprint", 7),
    ("Mile", 6),
    ("Medium", 8),
    ("Long", 6),
    ("Front", 7),
    ("Pace", 6),
    ("Late", 6),
    ("End", 6),
    ("Growth bonuses", 22),
    ("Unique skill", 26),
    ("Innate skills", 34),
    ("Awakening skills (Lv2-5)", 40),
    ("Career goals", 70),
]
OWNER_COLS = [
    ("Use? (Y)", 8),
    ("Running style", 11),
    ("Target distance", 11),
    ("Surface", 9),
    ("Speed target", 9),
    ("Stamina target", 9),
    ("Power target", 9),
    ("Guts target", 9),
    ("Wit target", 9),
    ("Training priority", 26),
    ("Skills to buy (in order)", 40),
    ("Skills to skip", 28),
    ("Deck: 6 support cards", 50),
    ("Parents / legacy", 34),
    ("Extra races", 30),
    ("Notes", 50),
]


def turn_label(turn: int) -> str:
    """Turn 1 = Junior Early Jan, 24 = Junior Late Dec, 25 = Classic Early Jan, ... 72 = Senior Late Dec."""
    year = YEARS[min((turn - 1) // 24, 2)]
    t = (turn - 1) % 24
    return f"{year} {'Early' if t % 2 == 0 else 'Late'} {MONTHS[t // 2]}"


def program_race(con: sqlite3.Connection, program_id: int) -> str:
    row = con.execute(
        "SELECT ri.race_id FROM single_mode_program p JOIN race_instance ri ON ri.id = p.race_instance_id "
        "WHERE p.id = ?",
        (program_id,),
    ).fetchone()
    if not row:
        return f"race program {program_id}"
    name = con.execute('SELECT text FROM text_data WHERE category = 32 AND "index" = ?', (row[0],)).fetchone()
    return name[0] if name else f"race {row[0]}"


def goals(con: sqlite3.Connection, chara_id: int) -> list[str]:
    """The trainee's career goals (scenario-independent route, group 100), one line each, in order."""
    out = []
    rows = con.execute(
        "SELECT x.turn, x.condition_type, x.condition_id, x.condition_value_1, x.condition_value_2 "
        "FROM single_mode_route r JOIN single_mode_route_race x ON x.race_set_id = r.race_set_id "
        "WHERE r.chara_id = ? AND x.scenario_group_id = 100 ORDER BY r.priority, x.sort_id",
        (chara_id,),
    ).fetchall()
    for turn, ctype, cid, v1, v2 in rows:
        when = turn_label(turn)
        if ctype == 1:
            out.append(f"{when}: {program_race(con, cid)} ({PLACE.get(v1, f'place {v1}')})")
        elif ctype == 2:
            grade = GRADE_OR_HIGHER.get(cid, f"grade {cid}")
            out.append(f"by {when}: {PLACE.get(v1, f'place {v1}')} in {v2} {grade} race(s)")
        elif ctype == 3:
            out.append(f"by {when}: {v1:,} fans")
        else:
            out.append(f"{when}: condition {ctype}/{cid}/{v1}/{v2}")
    return out


def skill_name(con: sqlite3.Connection, skill_id: int) -> str:
    row = con.execute('SELECT text FROM text_data WHERE category = 47 AND "index" = ?', (skill_id,)).fetchone()
    return row[0] if row else str(skill_id)


def card_extras(con: sqlite3.Connection, card_id: int) -> tuple[str, list[str], list[str], int]:
    """Default running style, innate skills, awakening skills and chara id of a trainee card."""
    row = con.execute(
        "SELECT running_style, available_skill_set_id, chara_id FROM card_data WHERE id = ?", (card_id,)
    ).fetchone()
    style, set_id, chara = row
    innate, awaken = [], []
    for skill_id, rank in con.execute(
        "SELECT skill_id, need_rank FROM available_skill_set WHERE available_skill_set_id = ? ORDER BY need_rank, id",
        (set_id,),
    ):
        (innate if rank == 0 else awaken).append(skill_name(con, skill_id) + ("" if rank == 0 else f" (Lv{rank})"))
    return STYLE_NAME.get(style, str(style)), innate, awaken, chara


def build(mdb: Path, out: Path) -> int:
    roster = [c for c in export(mdb) if c.get("status") == "released"]
    con = open_copy(mdb)
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Trainees"
    headers = GAME_COLS + OWNER_COLS
    for i, (name, width) in enumerate(headers, 1):
        cell = ws.cell(row=1, column=i, value=name)
        cell.font = HEADER_FONT
        cell.fill = PatternFill("solid", start_color="595959" if i <= len(GAME_COLS) else "BF8F00")
        cell.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        ws.column_dimensions[get_column_letter(i)].width = width
    ws.row_dimensions[1].height = 42
    for r, c in enumerate(sorted(roster, key=lambda c: (c["character"], c["card_id"])), 2):
        style, innate, awaken, chara = card_extras(con, c["card_id"])
        growth = ", ".join(f"{k} +{v}%" for k, v in c["growth_bonus_pct"].items())
        values = [
            c["name"],
            c["character"],
            c["base_stars"],
            style,
            c["surface"]["Turf"],
            c["surface"]["Dirt"],
            c["distance"]["Sprint"],
            c["distance"]["Mile"],
            c["distance"]["Medium"],
            c["distance"]["Long"],
            c["style"]["Front"],
            c["style"]["Pace"],
            c["style"]["Late"],
            c["style"]["End"],
            growth,
            c["unique_skill"],
            "\n".join(innate),
            "\n".join(awaken),
            "\n".join(goals(con, chara)),
        ]
        for i, v in enumerate(values, 1):
            cell = ws.cell(row=r, column=i, value=v)
            cell.font, cell.fill, cell.border = FONT, GAME_FILL, THIN
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        for i in range(len(GAME_COLS) + 1, len(headers) + 1):
            cell = ws.cell(row=r, column=i)
            cell.font, cell.fill, cell.border = FONT, OWNER_FILL, THIN
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    last = ws.max_row
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{last}"
    first_owner = len(GAME_COLS) + 1

    def col(n: int) -> str:
        return get_column_letter(first_owner + n)

    for formula, column in (
        ('"Y,N"', col(0)),
        ('"Front,Pace,Late,End"', col(1)),
        ('"Sprint,Mile,Medium,Long"', col(2)),
        ('"Turf,Dirt"', col(3)),
    ):
        dv = DataValidation(type="list", formula1=formula, allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"{column}2:{column}{last}")
    stat_dv = DataValidation(type="whole", operator="between", formula1="0", formula2="2000", allow_blank=True)
    ws.add_data_validation(stat_dv)
    stat_dv.add(f"{col(4)}2:{col(8)}{last}")
    help_sheet(wb.create_sheet("How to fill in"))
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return last - 1


def help_sheet(ws: Worksheet) -> None:
    lines = [
        ("Trainee guide for Umabot", True),
        ("", False),
        (
            "Grey columns come from the game's own data (master.mdb). Don't edit them: they are re-generated when new "
            "trainees come out.",
            False,
        ),
        (
            "Yellow columns are yours. Fill in only the trainees you care about; anything left blank uses the bot's "
            "automatic plan (best distance and style from the aptitudes, training priority from the growth bonuses).",
            False,
        ),
        (
            "Use the exact names the game shows for skills and support cards, one per line (Alt+Enter) or separated by "
            "commas.",
            False,
        ),
        ("", False),
        ("Column", True),
        ("Use? (Y) — Y for trainees you want the bot to raise.", False),
        ("Running style / Target distance / Surface — pick from the list.", False),
        ("Stat targets — the numbers you want by the end of the career (0-2000).", False),
        ("Training priority — order of facilities, e.g. Speed > Power > Wit > Stamina > Guts.", False),
        ("Skills to buy — in priority order. Skills to skip — never buy these.", False),
        ("Deck — the 6 support cards, e.g. [Wild Rider] Vodka SSR; add 'or' alternatives if you like.", False),
        ("Parents / legacy — parent umas or the sparks you want (e.g. Speed 3★, Long 2★).", False),
        ("Extra races — races to enter beyond the career goals, with the year if it matters.", False),
        ("Notes — anything else (e.g. rest before summer camp, avoid racing in a row).", False),
        ("", False),
        ("Example row (format only; not real advice)", True),
        (
            "Kitasan Black: Use Y | Front | Medium | Turf | Speed 1200, Stamina 800, Power 900, Guts 400, Wit 500 | "
            "Speed > Power > Stamina > Wit | Concentration, Professor of Curvature, Corner Recovery | Pressure | "
            "[deck of 6] | Speed 3★ + Medium 2★ parents | Takarazuka Kinen, Japan Cup | rest before summer camp",
            False,
        ),
        ("", False),
        (
            "Career goals read: 'run' = just enter, 'win' = 1st, 'top 3' = place 3rd or better. Goals like "
            "'top 3 in 2 G2 or higher race(s)' are read from the game's goal table; check them in game if one looks "
            "odd. The URA Finale races (turns 74/76/78) are not listed.",
            False,
        ),
    ]
    for r, (text, bold) in enumerate(lines, 1):
        cell = ws.cell(row=r, column=1, value=text)
        cell.font = Font(name="Arial", size=12 if r == 1 else 10, bold=bold)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["A"].width = 120


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("mdb", nargs="?", type=Path, default=DEFAULT_MDB)
    p.add_argument("--out", type=Path, default=ROOT / "data" / "trainee_guide.xlsx")
    p.add_argument("--force", action="store_true", help="overwrite an existing guide")
    a = p.parse_args()
    if a.out.exists() and not a.force:
        sys.exit(f"{a.out} exists (it may hold your plans); use --force or --out to write elsewhere")
    n = build(a.mdb, a.out)
    print(f"wrote {a.out} ({n} trainees)")


if __name__ == "__main__":
    main()
