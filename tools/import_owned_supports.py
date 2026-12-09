"""Refresh data/owned_supports.json from the game's own support card list (D1 of the 2026-12 master prompt).

The game sends the owner's whole collection in the login response, `data.support_card_list` (support_card_id, exp,
limit_break_count), and CarrotBlender records it, redacted, into a run's packets.jsonl. This reads the last such list
in the file you name, and a read-only copy of master.mdb for each card's rarity, type and name, and the level its exp
reaches (support_card_level), capped by the limit break: SSR 30/35/40/45/50, SR 25/30/35/40/45. R cards are left out,
as in the 2026-11-22 file. A card master.mdb doesn't know stops the import: refresh master.mdb first, never guess.

To get a fresh list: start the game with the packet capture on (`umabot packets listen`, docs/runbooks/patch-day.md),
let it reach the home screen, then point this at that run's packets.jsonl. Prints the changes; --write saves.
Usage: python tools/import_owned_supports.py PACKETS_JSONL --mdb COPY_OF_MASTER_MDB [--write]
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sqlite3
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_roster import read_only_uri
from export_sim_data import CARD_TYPE, COMMAND_STAT

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "owned_supports.json"
RARITY = {3: "SSR", 2: "SR"}  # support_card_data.rarity; 1 (R) is left out
BASE_CAP = {"SSR": 30, "SR": 25}  # +5 per limit break
CARD_NAME = 75  # text_data category


def card_list(packets: Path) -> list[dict[str, Any]]:
    """The last `data.support_card_list` in a packets.jsonl (the login response's)."""
    found: list[dict[str, Any]] | None = None
    with packets.open(encoding="utf-8") as f:
        for line in f:
            body = json.loads(line).get("body")
            data = body.get("data") if isinstance(body, dict) else None
            if isinstance(data, dict) and isinstance(data.get("support_card_list"), list):
                found = data["support_card_list"]
    if found is None:
        raise ValueError(f"no data.support_card_list in {packets}: record a login (the game's start) first")
    return found


def owned(con: sqlite3.Connection, cards: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """The owned_supports.json rows for the SSR and SR cards in `cards`: SSR first, then SR, each by card id."""
    rows: list[dict[str, Any]] = []
    for c in cards:
        cid, exp, lb = int(c["support_card_id"]), int(c["exp"]), int(c["limit_break_count"])
        data = con.execute(
            "SELECT rarity, command_id, support_card_type FROM support_card_data WHERE id = ?", (cid,)
        ).fetchone()
        if data is None:
            raise ValueError(f"support card {cid} is not in master.mdb: refresh the master.mdb copy first")
        rarity = RARITY.get(int(data[0]))
        if rarity is None:
            continue
        ctype = int(data[2])
        kind = COMMAND_STAT.get(int(data[1])) if ctype == 1 else CARD_TYPE.get(ctype, "other")
        cap = BASE_CAP[rarity] + 5 * lb
        reached = con.execute(
            "SELECT MAX(level) FROM support_card_level WHERE rarity = ? AND total_exp <= ?", (int(data[0]), exp)
        ).fetchone()[0]
        name = con.execute('SELECT text FROM text_data WHERE category = ? AND "index" = ?', (CARD_NAME, cid)).fetchone()
        rows.append(
            {
                "card": str(name[0]) if name else "",
                "rarity": rarity,
                "level": min(int(reached or 1), cap),
                "cap": cap,
                "lb": lb,
                "card_id": cid,
                "type": kind,
            }
        )
    return sorted(rows, key=lambda r: (r["rarity"] != "SSR", r["card_id"]))


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("packets", type=Path, help="a run's packets.jsonl with a login response")
    ap.add_argument("--mdb", type=Path, required=True, help="a COPY of master.mdb (opened read-only)")
    ap.add_argument("--write", action="store_true", help=f"save {OUT.name} (default: print the changes only)")
    args = ap.parse_args(argv)
    con = sqlite3.connect(read_only_uri(args.mdb), uri=True)
    try:
        rows = owned(con, card_list(args.packets))
    finally:
        con.close()
    old = {c["card_id"]: c for c in json.loads(OUT.read_text(encoding="utf-8"))["cards"]} if OUT.exists() else {}
    new = {c["card_id"]: c for c in rows}
    for cid in sorted(set(old) | set(new)):
        a, b = old.get(cid), new.get(cid)
        if a != b:
            label = (b or a or {}).get("card", cid)
            was = f"Lv{a['level']} LB{a['lb']}" if a else "new"
            now = f"Lv{b['level']} LB{b['lb']}" if b else "gone"
            print(f"{label}: {was} -> {now}")
    print(f"{len(rows)} SSR/SR cards ({sum(r['rarity'] == 'SSR' for r in rows)} SSR)")
    if args.write:
        source = (
            "the game's own support card list (support_card_list in the login response, recorded by CarrotBlender "
            f"and redacted: {args.packets.parent.name}), imported {dt.date.today().isoformat()} by "
            "tools/import_owned_supports.py; level from exp via master.mdb support_card_level (read-only copy), capped "
            "by the limit break (SSR 30/35/40/45/50, SR 25/30/35/40/45)"
        )
        OUT.write_text(
            json.dumps({"source": source, "cards": rows}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"saved {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
