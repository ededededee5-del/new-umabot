"""Export every trainee card's aptitudes and basics from the game's master.mdb.

Reads a read-only copy of master.mdb and writes data/roster.json and data/roster.csv.
Usage: python tools/export_roster.py [path-to-master.mdb]
"""
from __future__ import annotations

import csv
import json
import shutil
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from umabot.telemetry.rundb import read_only_uri as read_only_uri  # noqa: E402  (re-exported to the other tools)

DEFAULT_MDB = Path(
    r"C:\Program Files (x86)\Steam\steamapps\common\UmamusumePrettyDerby"
    r"\UmamusumePrettyDerby_Data\Persistent\master\master.mdb"
)
ROOT = Path(__file__).resolve().parent.parent
GRADE = {1: "G", 2: "F", 3: "E", 4: "D", 5: "C", 6: "B", 7: "A", 8: "S"}
DISTANCES = ("Sprint", "Mile", "Medium", "Long")
STYLES = ("Front", "Pace", "Late", "End")
SURFACES = ("Turf", "Dirt")
STATS = ("Speed", "Stamina", "Power", "Guts", "Wit")


def open_copy(mdb: Path) -> sqlite3.Connection:
    tmp = Path(tempfile.gettempdir()) / "umabot_master_copy.mdb"
    shutil.copyfile(mdb, tmp)
    return sqlite3.connect(read_only_uri(tmp), uri=True)  # as_uri(): a '#' in the path can't drop mode=ro


def text(con: sqlite3.Connection, category: int, index: int) -> str:
    row = con.execute(
        'SELECT text FROM text_data WHERE category=? AND "index"=?', (category, index)
    ).fetchone()
    return row[0] if row else ""


def best(names: tuple[str, ...], grades: list[int]) -> list[str]:
    """Names whose aptitude is A or better; if none, the top grade."""
    good = [n for n, g in zip(names, grades) if g >= 7]
    if good:
        return good
    top = max(grades)
    return [n for n, g in zip(names, grades) if g == top]


PERMANENT_AFTER = 2208988800  # 2040-01-01: a gacha ending later is a standing pool or ticket gacha, not a banner


def first_release(con: sqlite3.Connection, card_id: int) -> int | None:
    """The start of the card's first limited-time banner; a card only on permanent gachas (the launch trainees) gets
    their earliest start. The 2026-12 data's ticket gachas (start 2023-02-24, end 2050) list most trainees and would
    otherwise date them all to 2023 (tests/tools/test_export_roster_release.py)."""
    query = (
        "SELECT MIN(g.start_date) FROM gacha_available a JOIN gacha_data g ON g.id=a.gacha_id "
        "WHERE a.card_id=? AND a.card_type=1"
    )
    for sql, args in ((query + " AND g.end_date < ?", (card_id, PERMANENT_AFTER)), (query, (card_id,))):
        row = con.execute(sql, args).fetchone()
        if row and row[0]:
            return int(row[0])
    return None


def export(mdb: Path) -> list[dict]:
    con = open_copy(mdb)
    now = int(time.time())
    rows = []
    cards = con.execute(
        "SELECT id, chara_id, default_rarity, talent_speed, talent_stamina, talent_pow, "
        "talent_guts, talent_wiz, running_style FROM card_data ORDER BY id"
    ).fetchall()
    for card_id, chara_id, default_rarity, *talents_and_style in cards:
        talents, _style = talents_and_style[:5], talents_and_style[5]
        # Highest rarity row holds the trainee's base aptitudes and unique skill.
        r = con.execute(
            "SELECT rarity, skill_set, proper_distance_short, proper_distance_mile, "
            "proper_distance_middle, proper_distance_long, proper_running_style_nige, "
            "proper_running_style_senko, proper_running_style_sashi, "
            "proper_running_style_oikomi, proper_ground_turf, proper_ground_dirt "
            "FROM card_rarity_data WHERE card_id=? ORDER BY rarity DESC LIMIT 1",
            (card_id,),
        ).fetchone()
        if not r:
            continue
        _rarity, skill_set, *apt = r
        dist, style, surf = apt[0:4], apt[4:8], apt[8:10]
        unique_id = con.execute(
            "SELECT skill_id1 FROM skill_set WHERE id=?", (skill_set,)
        ).fetchone()
        unique_id = unique_id[0] if unique_id else 0
        released = first_release(con, card_id)
        rows.append(
            {
                "card_id": card_id,
                "name": text(con, 4, card_id),
                "character": text(con, 6, chara_id),
                "outfit": text(con, 5, card_id),
                "base_stars": default_rarity,
                "surface": {n: GRADE[g] for n, g in zip(SURFACES, surf)},
                "distance": {n: GRADE[g] for n, g in zip(DISTANCES, dist)},
                "style": {n: GRADE[g] for n, g in zip(STYLES, style)},
                "best_surface": best(SURFACES, list(surf)),
                "best_distances": best(DISTANCES, list(dist)),
                "best_styles": best(STYLES, list(style)),
                "growth_bonus_pct": {n: t for n, t in zip(STATS, talents) if t},
                "unique_skill": text(con, 47, unique_id),
                "unique_skill_desc": text(con, 48, unique_id).replace("\\n", " "),
                "first_banner": time.strftime("%Y-%m-%d", time.gmtime(released)) if released else "",
                "status": "upcoming" if released and released > now else "released",
            }
        )
    return rows


def main() -> None:
    mdb = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_MDB
    rows = export(mdb)
    out = ROOT / "data"
    out.mkdir(exist_ok=True)
    (out / "roster.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
    with (out / "roster.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, lineterminator="\n")  # the repo keeps LF; csv defaults to CRLF
        w.writerow(
            ["card_id", "name", "status", "first_banner", "best_surface", "best_distances", "best_styles"]
            + list(SURFACES) + list(DISTANCES) + list(STYLES)
            + ["growth_bonus", "unique_skill"]
        )
        for r in rows:
            w.writerow(
                [r["card_id"], r["name"], r["status"], r["first_banner"],
                 "/".join(r["best_surface"]), "/".join(r["best_distances"]), "/".join(r["best_styles"])]
                + [r["surface"][s] for s in SURFACES]
                + [r["distance"][d] for d in DISTANCES]
                + [r["style"][s] for s in STYLES]
                + [" ".join(f"{k}+{v}%" for k, v in r["growth_bonus_pct"].items()), r["unique_skill"]]
            )
    print(f"{len(rows)} cards -> {out / 'roster.json'}")
    print(f"released: {sum(r['status'] == 'released' for r in rows)}, upcoming: {sum(r['status'] == 'upcoming' for r in rows)}")


if __name__ == "__main__":
    main()
