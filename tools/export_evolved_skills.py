"""Export the evolved skills from master.mdb into data/evolved_skills.json (D1 of the 2026-12 master prompt).

Evolved skills came to Global with the 2026-12-01 update (skill_upgrade_description.start_date 2026-12-01 22:00 UTC).
Per trainee card and potential rank (3 or 5), skill_upgrade_description names the skill it can evolve into (skill_data
rarity 6, no skill point cost: never on the skill list), and skill_upgrade_condition its conditions with their English
text (text_data category 290). Condition slots (`num`) and alternatives within a slot (`sub_num`) are kept raw, with
`timing_type` and `count_type`, until their meaning is checked live; nothing in the bot reads this file yet.

Read-only: master.mdb is copied first (export_roster.open_copy), or you pass a copy that is opened mode=ro.
Usage: python tools/export_evolved_skills.py [path-to-master.mdb]
"""

from __future__ import annotations

import json
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_roster import DEFAULT_MDB, open_copy, read_only_uri

OUT = Path(__file__).resolve().parent.parent / "data" / "evolved_skills.json"
NAME, DESCRIPTION, CARD, CONDITION = 47, 48, 4, 290  # text_data categories


def evolved(con: sqlite3.Connection) -> list[dict[str, object]]:
    """Every evolved skill, by id; [] when the client has no skill_upgrade_description table."""
    if not con.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='skill_upgrade_description'"
    ).fetchone():
        return []
    text = {
        (c, i): str(t)
        for c, i, t in con.execute(
            'SELECT category, "index", text FROM text_data WHERE category IN (?, ?, ?, ?)',
            (NAME, DESCRIPTION, CARD, CONDITION),
        )
    }
    conditions: dict[int, list[dict[str, object]]] = {}
    for cid, desc, num, sub, timing, count in con.execute(
        "SELECT id, description_id, num, sub_num, timing_type, count_type FROM skill_upgrade_condition "
        "ORDER BY description_id, num, sub_num, id"
    ):
        conditions.setdefault(int(desc), []).append(
            {
                "id": int(cid),
                "num": int(num),
                "sub_num": int(sub),
                "timing_type": int(timing),
                "count_type": int(count),
                "text": text.get((CONDITION, int(cid)), ""),
            }
        )
    out: list[dict[str, object]] = []
    for did, card, rank, sid, start in con.execute(
        "SELECT d.id, d.card_id, d.rank, d.skill_id, d.start_date FROM skill_upgrade_description d ORDER BY d.skill_id"
    ):
        skill = con.execute("SELECT grade_value, condition_1 FROM skill_data WHERE id = ?", (sid,)).fetchone()
        out.append(
            {
                "id": int(sid),
                "name": text.get((NAME, int(sid)), ""),
                "card_id": int(card),
                "card": text.get((CARD, int(card)), ""),
                "rank": int(rank),
                "grade_value": int(skill[0]) if skill else None,
                "condition_1": (skill[1] or "") if skill else "",
                "description": text.get((DESCRIPTION, int(sid)), ""),
                "start": time.strftime("%Y-%m-%d", time.gmtime(int(start))) if start else "",
                "conditions": conditions.get(int(did), []),
            }
        )
    return out


def main(argv: list[str]) -> None:
    arg = Path(argv[0]) if argv else None
    con = sqlite3.connect(read_only_uri(arg), uri=True) if arg and arg != DEFAULT_MDB else open_copy(DEFAULT_MDB)
    try:
        rows = evolved(con)
    finally:
        con.close()
    doc = {
        "source": "master.mdb skill_upgrade_description + skill_upgrade_condition + skill_data, names text_data "
        "47/48/4, condition text 290 (tools/export_evolved_skills.py)",
        "values": rows,
    }
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(rows)} evolved skills -> {OUT}")


if __name__ == "__main__":
    main(sys.argv[1:])
