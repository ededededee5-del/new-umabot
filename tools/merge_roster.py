"""Merge game-data roster (data/roster.json) with community advice (data/roster_community.json).

Writes data/roster_full.csv: one row per trainee card, sorted by Team Trials tier.
Usage: python tools/merge_roster.py
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TIER_ORDER = {"SS": 0, "S": 1, "A": 2, "B": 3, "C": 4, None: 9}


def main() -> None:
    game = {r["card_id"]: r for r in json.loads((ROOT / "data/roster.json").read_text(encoding="utf-8"))}
    comm = {r["card_id"]: r for r in json.loads((ROOT / "data/roster_community.json").read_text(encoding="utf-8"))}
    rows = []
    for cid, g in game.items():
        c = comm.get(cid, {})
        builds = "; ".join(f"{b['distance']} {b['style']}" for b in c.get("recommended") or [])
        by_dist = ", ".join(f"{d} {t}" for d, t in (c.get("tt_tier_by_distance") or {}).items())
        rows.append({
            "Trainee": g["name"],
            "TT tier": c.get("tt_tier") or "",
            "TT tier by distance": by_dist,
            "CM tier (current cup)": c.get("cm_tier") or "",
            "Recommended builds": builds,
            "Role": c.get("role") or "",
            "Surface": " ".join(f"{k} {v}" for k, v in g["surface"].items()),
            "Distance": " ".join(f"{k} {v}" for k, v in g["distance"].items()),
            "Style": " ".join(f"{k} {v}" for k, v in g["style"].items()),
            "Growth bonus": " ".join(f"{k} +{v}%" for k, v in g["growth_bonus_pct"].items()),
            "Unique skill": g["unique_skill"],
            "Key skills": ", ".join(c.get("key_skills") or []),
            "Sparks needed": c.get("sparks_needed") or "",
            "Notes": c.get("notes") or "",
            "Source": (c.get("sources") or [""])[0],
            "card_id": cid,
        })
    rows.sort(key=lambda r: (TIER_ORDER.get(r["TT tier"] or None, 9), r["Trainee"]))
    out = ROOT / "data/roster_full.csv"
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")  # the repo keeps LF
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} trainees -> {out}")


if __name__ == "__main__":
    main()
