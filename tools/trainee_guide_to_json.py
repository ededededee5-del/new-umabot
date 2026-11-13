"""Turn the owner's trainee guide (data/trainee_guide.xlsx) into data/trainee_plans.json for the bot.

One entry per trainee card with the owner's plan parsed into fields (stat targets as numbers, priority and skills as
lists, the deck split into main/budget/alternates, extra races as {when, race, why}), plus the game-data columns and
the "Grand Concert reference" sheet as key/value notes. The xlsx stays the source the owner edits; re-run this after
each edit. Needs openpyxl (not a project dependency; run it with any Python that has it).
Usage: python tools/trainee_guide_to_json.py [--xlsx data/trainee_guide.xlsx] [--out data/trainee_plans.json]
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
STATS = ("speed", "stamina", "power", "guts", "wit")
CARD_SPLIT = re.compile(
    r",\s*(?=\[)"
)  # card names are "[Title] Name SSR"; titles may hold commas, lists split before '['
RACE_LINE = re.compile(r"^(?P<when>[^:]+):\s*(?P<race>[^(]+?)\s*(?:\((?P<why>.*)\))?$")


def lines(v: Any) -> list[str]:
    return [s.strip() for s in str(v or "").splitlines() if s.strip()]


def number(v: Any) -> int | None:
    if v in (None, ""):
        return None
    return int(float(v))


def deck(v: Any) -> dict[str, Any]:
    main: list[str] = []
    out: dict[str, Any] = {"main": main, "budget": [], "alternates": ""}
    for line in lines(v):
        if line.startswith("Budget:"):
            out["budget"] = [c.strip() for c in CARD_SPLIT.split(line.removeprefix("Budget:").strip()) if c.strip()]
        elif line.startswith("Alternates:"):
            out["alternates"] = line.removeprefix("Alternates:").strip()
        else:
            main.append(line)
    if len(main) > 6 and not out["budget"]:  # a few rows list the budget deck as six more lines, unlabelled
        out["budget"] = main[6:]
        del main[6:]
    return out


def races(v: Any) -> list[dict[str, str]]:
    out = []
    for line in lines(v):
        m = RACE_LINE.match(line)
        out.append(
            {"when": m["when"].strip(), "race": m["race"].strip(), "why": (m["why"] or "").strip()}
            if m
            else {"when": "", "race": line, "why": ""}
        )
    return out


def convert(xlsx: Path) -> dict[str, Any]:
    wb = load_workbook(xlsx, read_only=True, data_only=True)
    ws = wb["Trainees"]
    rows = ws.iter_rows(values_only=True)
    header = [str(h) for h in next(rows)]
    trainees = []
    for row in rows:
        if not row or not row[0]:
            continue
        c = dict(zip(header, row, strict=False))
        use = str(c.get("Use? (Y)") or "").strip().upper()
        trainees.append(
            {
                "card": c["Card"],
                "character": c["Character"],
                "stars": c["Stars"],
                "use": use != "N",  # owner 2026-11-13: every trainee is fair game unless marked N
                "style": c["Running style"],
                "distance": c["Target distance"],
                "surface": c["Surface"],
                "targets": {s: number(c[f"{s.capitalize()} target"]) for s in STATS},
                "priority": [p.strip().lower() for p in str(c["Training priority"] or "").split(">") if p.strip()],
                "skills_buy": lines(c["Skills to buy (in order)"]),
                "skills_skip": lines(c["Skills to skip"]),
                "deck": deck(c["Deck: 6 support cards"]),
                "parents": lines(c["Parents / legacy"]),
                "extra_races": races(c["Extra races"]),
                "notes": str(c["Notes"] or ""),
                "game": {
                    "default_style": c["Game's default style"],
                    "aptitudes": {k: c[k] for k in ("Turf", "Dirt", "Sprint", "Mile", "Medium", "Long")}
                    | {k: c[k] for k in ("Front", "Pace", "Late", "End")},
                    "growth": c["Growth bonuses"],
                    "unique_skill": c["Unique skill"],
                    "innate_skills": lines(c["Innate skills"]),
                    "awakening_skills": lines(c["Awakening skills (Lv2-5)"]),
                    "career_goals": lines(c["Career goals"]),
                },
            }
        )
    reference: dict[str, str] = {}
    if "Grand Concert reference" in wb.sheetnames:
        for key, value in wb["Grand Concert reference"].iter_rows(min_col=1, max_col=2, values_only=True):
            if key and value:
                reference[str(key).strip()] = str(value).strip()
    return {"source": xlsx.name, "trainees": trainees, "grand_concert_reference": reference}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--xlsx", type=Path, default=ROOT / "data" / "trainee_guide.xlsx")
    p.add_argument("--out", type=Path, default=ROOT / "data" / "trainee_plans.json")
    a = p.parse_args()
    data = convert(a.xlsx)
    a.out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {a.out} ({len(data['trainees'])} trainees, {len(data['grand_concert_reference'])} reference notes)")


if __name__ == "__main__":
    main()
