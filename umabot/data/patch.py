"""Patch-day coverage (D2): which master.mdb items the bot's data files don't know yet, and what the bot does then.

`tools/export_catalog.py` diffs each game data version's names (umabot/data/catalog.py). This module checks a catalog
against the files the bot reads at runtime, so a game update's new trainees, cards, skills, races and events show up
with the default the bot falls back to until their data is re-exported. Those defaults were checked in the code
(2026-12-07) and are all safe: nothing new is bought, picked or guessed at; a new trainee pauses at career start.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from umabot.data.catalog import Snapshot, _order

# What the bot does with an item its data doesn't cover (file:line as of 2026-12-07).
SAFE_DEFAULT = {
    "trainees": "no run plan in data/trainee_plans.json: career start pauses (policy/trainees/plan.py find_plan "
    "raises TraineeError)",
    "cards": "not in data/sim/support_cards.json: the deck optimiser and the simulator refuse it (sim/data.py raises), "
    "so no deck the bot builds uses it",
    "skills": "not in skill_rating_global.csv: the skill shop never buys it (data/skills.py buyable -> None, "
    "policy/skills/pick.py skips the offer)",
    "races": "not in data/races.json: goal-ready stamina floors skip it (policy/value/goal_ready.py); re-export "
    "data/races.json and data/sim/races.json before racing it",
    "events": "not in data/events.json: the chooser values the side panel's listed effects, and with none it takes "
    "the top choice (EVENT-DEFAULT) and saves the frame (policy/events/chooser.py)",
}


@dataclass(frozen=True)
class BotData:
    """What the bot's data files know, in catalog terms: trainee card names, support card ids, skill ids, race names
    and event titles."""

    trainees: set[str]
    cards: set[str]
    skills: set[str]
    races: set[str]
    events: set[str]


def _json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def known(root: Path) -> BotData:
    """Read the bot's data files under `root` (the repo). A missing or unreadable file covers nothing."""
    plans = _json(root / "data" / "trainee_plans.json") or {}
    cards = _json(root / "data" / "sim" / "support_cards.json") or {}
    races = _json(root / "data" / "races.json") or {}
    events = _json(root / "data" / "events.json") or {}
    skills: set[str] = set()
    csv_path = root / "docs" / "reference" / "game-knowledge" / "data" / "skill_rating_global.csv"
    try:
        with csv_path.open(encoding="utf-8", newline="") as f:
            skills = {str(r["id"]) for r in csv.DictReader(f)}
    except OSError:
        pass
    return BotData(
        trainees={str(t["card"]) for t in plans.get("trainees", [])},
        cards={str(c["id"]) for c in cards.get("values", [])},
        skills=skills,
        races=set(races.get("races", {})),
        events={str(r["title"]) for r in events.get("records", [])},
    )


def uncovered(snap: Snapshot, bot: BotData, only: dict[str, set[str]] | None = None) -> dict[str, list[str]]:
    """Per kind, "<id> <name>" for each catalog item the bot data lacks (only the ids in `only[kind]`, when given; a
    kind missing from `only` is skipped). Trainees, races and events are matched by name, cards and skills by id."""
    by_name = {"trainees": bot.trainees, "races": bot.races, "events": bot.events}
    by_id = {"cards": bot.cards, "skills": bot.skills}
    out: dict[str, list[str]] = {}
    for kind in SAFE_DEFAULT:
        items = snap.get(kind, {})
        ids = set(items) if only is None else only.get(kind, set()) & set(items)
        if kind in by_name:
            gap = [i for i in ids if items[i] not in by_name[kind]]
        else:
            gap = [i for i in ids if i not in by_id[kind]]
        if gap:
            out[kind] = [f"{i} {items[i]}" for i in sorted(gap, key=_order)]
    return out
