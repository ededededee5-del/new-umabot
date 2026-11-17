"""What the simulator reads: the new repo's own data, loaded once.

- training gains and failure constants: docs/reference/game-knowledge/data/training_tables_umasim_JP.csv, the Grand
  Concert (live) rows (master.mdb single_mode_training_effect values as umasim exported them; findings section 2
  matches: Speed +8 Spd / +4 Pow / +4 SP for 19 energy);
- the trainee: data/roster.json (growth), data/trainee_plans.json (aptitudes, style, goals, skills), data/sim/
  trainees.json (base stats by stars, master.mdb card_rarity_data);
- support cards: data/sim/support_cards.json; the race calendar: data/sim/races.json (tools/export_sim_data.py);
- the scenario: umabot/policy/scenarios/grand_concert/data (songs, lessons, turns, concerts: GCFacts);
- rating: umabot/policy/value/rating.py and the skill catalogue umabot/data/skills.py.
"""

from __future__ import annotations

import csv
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from umabot.core.config import ROOT
from umabot.data.skills import Catalogue, SkillInfo, load_catalogue
from umabot.policy.scenarios.grand_concert.facts import GCFacts, load_facts
from umabot.policy.trainees.plan import PLANS_JSON, TraineePlan, find_plan, load_plans
from umabot.policy.value.rating import RatingTables
from umabot.sim.deck import Card, card_from_record
from umabot.sim.mechanics import STATS

TRAINING_CSV = ROOT / "docs" / "reference" / "game-knowledge" / "data" / "training_tables_umasim_JP.csv"
GC_TRAINING_ROWS = "Grand Concert / Grand Live (live)"
SIM_DIR = ROOT / "data" / "sim"
ROSTER_JSON = ROOT / "data" / "roster.json"
GROWTH_KEYS = {"Speed": "speed", "Stamina": "stamina", "Power": "power", "Guts": "guts", "Wit": "wit"}


@dataclass(frozen=True)
class TrainingRow:
    failure_const: int
    gains: dict[str, int]  # stats + skill_pts
    energy: int  # negative = cost


@dataclass(frozen=True)
class Race:
    turn: int
    name: str
    grade: str
    distance: int
    surface: str  # turf / dirt
    fans_needed: int
    fans: tuple[int, ...]  # by placing, 1st first


@dataclass(frozen=True)
class Trainee:
    plan: TraineePlan
    card_id: int
    base_stats: dict[str, int]
    growth: dict[str, int]  # percent per stat
    skills: tuple[tuple[int, int], ...] = ()  # (skill id, need_rank): data/sim/trainee_skills.json (M6)


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


@cache
def training_table(path: Path = TRAINING_CSV) -> dict[tuple[str, int], TrainingRow]:
    out: dict[tuple[str, int], TrainingRow] = {}
    with path.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["scenario"] != GC_TRAINING_ROWS:
                continue
            gains = {s: int(r[s]) for s in STATS if int(r[s])}
            if int(r["skill_pts"]):
                gains["skill_pts"] = int(r["skill_pts"])
            out[(r["facility"], int(r["level"]))] = TrainingRow(int(r["failure_const"]), gains, int(r["energy"]))
    if len(out) != 25:
        raise ValueError(f"{path}: expected 25 Grand Concert training rows, got {len(out)}")
    return out


@cache
def races(path: Path = SIM_DIR / "races.json") -> tuple[Race, ...]:
    return tuple(
        Race(
            int(r["turn"]),
            str(r["name"]),
            str(r["grade"]),
            int(r["distance"]),
            str(r["surface"]),
            int(r["fans_needed"]),
            tuple(int(x) for x in r["fans"]),
        )
        for r in _read_json(path)["values"]
    )


def races_on(turn: int) -> list[Race]:
    return [r for r in races() if r.turn == turn]


@cache
def _support_records(path: Path = SIM_DIR / "support_cards.json") -> tuple[dict[str, Any], ...]:
    return tuple(_read_json(path)["values"])


def _plain(name: str) -> str:
    """A card name without a trailing rarity word and with letters only ('... Maruzensky SSR' -> '...maruzensky')."""
    name = re.sub(r"\s+(SSR|SR|R)$", "", name.strip())
    return re.sub(r"[^a-z0-9]", "", name.lower())


def support_card(key: int | str, lb: int) -> Card:
    """A card by support id or by full name ('[Piece of Mind] Super Creek', a trailing 'SSR' is allowed); a trailing
    '@N' is the card's level (default: the maximum at `lb`)."""
    recs = _support_records()
    level: int | None = None
    if isinstance(key, str) and "@" in key and key.rsplit("@", 1)[1].isdigit():
        key, lv = key.rsplit("@", 1)
        level = int(lv)
    if isinstance(key, int) or str(key).isdigit():
        found = [r for r in recs if r["id"] == int(key)]
    else:
        want = _plain(str(key))
        found = [r for r in recs if _plain(str(r["name"])) == want]
        if len(found) > 1:  # the same title at two rarities: the name's rarity word says which
            word = str(key).strip().rsplit(" ", 1)[-1]
            rarity = {"R": 1, "SR": 2, "SSR": 3}.get(word, 3)
            found = [r for r in found if r["rarity"] == rarity] or found[:1]
    if not found:
        raise ValueError(f"support card {key!r} is not in data/sim/support_cards.json")
    card = card_from_record(found[0], lb, level)
    card.event_stats = dict(card_event_stats(card.name, card.char_name))
    return card


@cache
def card_event_stats(name: str, char_name: str) -> dict[str, float]:
    """The share of each stat in a support card's events: its own titled events and its character's shared (or Pal)
    events in data/events.json (GameTora, Global), each choice's certain stat gains, a choice weighted 1 / choices.
    Only stats with a share are listed; empty when the database has no stat-giving event for the card.

    Why: UmaAi's generic support event raises a uniformly random stat, so a fifth of every event landed on Power even
    with the owner's live deck, which has no Power card and whose events are ~4 % Power (M6: Power ran ~35 % above
    live, Guts below it)."""
    from umabot.policy.events.database import EventDatabase, norm

    own, shared = norm(name), norm(char_name)
    points = dict.fromkeys(STATS, 0.0)
    for e in EventDatabase.load().events:
        if not e.owner_type.startswith("support") or norm(e.owner) not in (own, shared) or not e.choices:
            continue
        for effects in e.choices:
            for eff in effects:
                if eff.kind == "stat" and eff.key in points and eff.amount > 0:
                    points[eff.key] += eff.amount / len(e.choices)
    total = sum(points.values())
    return {s: v / total for s, v in points.items() if v > 0} if total else {}


def deck_from(specs: Sequence[tuple[int | str, int]], trainee: str) -> list[Card]:
    """Six (card, lb) slots. The trainee's own character and a character twice are refused (the game refuses them)."""
    if len(specs) != 6:
        raise ValueError(f"a deck has six cards, got {len(specs)}")
    out: list[Card] = []
    for key, lb in specs:
        c = support_card(key, lb)
        if c.char_name == trainee or any(o.char_name == c.char_name for o in out):
            raise ValueError(f"deck repeats a character or the trainee: {c.name}")
        out.append(c)
    return out


@cache
def plans() -> tuple[TraineePlan, ...]:
    return load_plans()


def trainee(card: str) -> Trainee:
    plan = find_plan(plans(), card)
    roster = [r for r in _read_json(ROSTER_JSON) if r["name"] == plan.card]
    if not roster:
        raise ValueError(f"{plan.card} is not in data/roster.json")
    row = roster[0]
    base = _read_json(SIM_DIR / "trainees.json")["values"].get(str(row["card_id"]), {})
    stars = str(plan.stars)
    if stars not in base:
        raise ValueError(f"{plan.card}: no {stars}-star base stats in data/sim/trainees.json")
    growth = {GROWTH_KEYS[k]: int(v) for k, v in (row.get("growth_bonus_pct") or {}).items()}
    skills_file = SIM_DIR / "trainee_skills.json"
    own = _read_json(skills_file)["values"].get(str(row["card_id"]), []) if skills_file.exists() else []
    return Trainee(plan, int(row["card_id"]), dict(base[stars]), growth, tuple((int(a), int(b)) for a, b in own))


@cache
def facts() -> GCFacts:
    return load_facts()


@cache
def rating_tables() -> RatingTables:
    return RatingTables.load()


@cache
def catalogue() -> Catalogue:
    return load_catalogue()


@cache
def skills_by_id() -> dict[int, SkillInfo]:
    return {s.id: s for s in catalogue().skills}


@cache
def _plan_rows() -> dict[str, dict[str, Any]]:
    return {str(r["card"]): r for r in _read_json(PLANS_JSON)["trainees"]}


def plan_game(card: str) -> dict[str, Any]:
    """The plan's `game` block (innate skills, awakening skills ...), which TraineePlan leaves out."""
    return dict(_plan_rows().get(card, {}).get("game") or {})


def plan_deck(card: str, which: str = "main") -> list[str]:
    """The plan's recommended deck (`deck.main` or `deck.budget`): six card names."""
    deck = _plan_rows().get(card, {}).get("deck") or {}
    return [str(n) for n in deck.get(which) or []]
