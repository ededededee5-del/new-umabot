"""The events database (data/events.json, imported from the old UmaBot): lookup by title, scope and outcome sums."""

from __future__ import annotations

import json

import pytest

from umabot.core.config import ROOT
from umabot.core.state import STATS, Effect
from umabot.policy.events.database import EventDatabase, outcome_effects

DB = EventDatabase.load()
MARUZENSKY = ("[Hot☆Summer Night] Maruzensky", "Maruzensky")
KITASAN = ("[Gilded Shrine to Glory] Kitasan Black", "Kitasan Black")
DATASETS = ROOT / "datasets"
TRAINEE = {"dev-a": MARUZENSKY, "golden-b": MARUZENSKY, "golden-c": MARUZENSKY}  # the rest are Kitasan careers


def stat(key: str, n: int) -> Effect:
    return Effect(kind="stat", key=key, amount=n)


def test_the_file_says_where_it_came_from() -> None:
    meta = json.loads((ROOT / "data" / "events.json").read_text(encoding="utf-8"))["meta"]
    assert "68f5fb9" in meta["imported_from"] and meta["original"]["server"] == "global (Steam)"
    assert meta["count"] > 3000


def test_a_common_event() -> None:
    m = DB.find("New Year's Shrine Visit", 3)
    assert m is not None and m.event.owner_type == "common"
    energy, stats, sp = m.event.choices
    assert energy == (Effect(kind="energy", key="energy", amount=30),)
    assert stats == tuple(stat(s, 5) for s in STATS)  # all stats +5
    assert sp == (Effect(kind="sp", key="sp", amount=35),)


def test_an_outfit_event_needs_the_trainee() -> None:
    m = DB.find("New Year's Resolutions", 3, MARUZENSKY)
    assert m is not None and m.event.choices[0] == (stat("speed", 25),)
    assert DB.find("New Year's Resolutions", 3) is None  # every outfit has its own stat: refused, not guessed


def test_another_trainees_event_never_matches() -> None:
    assert DB.find("Let's Cook!", 2, MARUZENSKY) is not None
    assert DB.find("Let's Cook!", 2, KITASAN) is None


def test_the_choice_count_must_match() -> None:
    assert DB.find("New Year's Shrine Visit", 2) is None


def test_tutorial_is_never_looked_up() -> None:
    assert DB.find("Tutorial", 2) is None


def test_outcomes_stop_at_the_first_branch() -> None:
    eff = outcome_effects([["energy", "-5"], ["last_trained_stat", "+5"], ["bond", "+5"], ["branch"], ["wit", "+9"]])
    assert eff == (Effect(kind="energy", key="energy", amount=-5), Effect(kind="bond", key="bond", amount=5))


@pytest.mark.parametrize(
    ("title", "trainee"),
    [
        ("Let's Cook!", MARUZENSKY),  # titles the event reader reads on tests/fixtures/readers/event
        ("New Year's Resolutions", MARUZENSKY),
        ("Maruzensky's Treasure", MARUZENSKY),
        ("Rain or Shine", KITASAN),
        ("Happenstance Introduced Through Intervention", MARUZENSKY),
        ("I Love Complicated Things!", MARUZENSKY),
    ],
)
def test_fixture_titles_match(title: str, trainee: tuple[str, str]) -> None:
    assert DB.find(title, 2 if "New Year" not in title else 3, trainee) is not None


def _label_keys(choice: str) -> set[str]:
    """`speed+20,energy+10` -> {"speed", "energy"}; performance points aren't in the database."""
    keys = {tok.rstrip("+-0123456789") for tok in choice.split(",") if tok}
    return keys - {"da", "pa", "vo", "vi", "co"}


def _db_keys(effects: tuple[Effect, ...]) -> set[str]:
    return {e.kind if e.kind in ("bond", "hint") else e.key for e in effects}


@pytest.mark.skipif(not (DATASETS / "sessions.json").exists(), reason="datasets/ not present")
def test_database_agrees_with_the_labelled_panels() -> None:
    """Every labelled event (title + panel effects) the database matches lists the same effects for each choice the
    panel read (the amounts may differ: the database holds base values)."""
    checked = 0
    for path in sorted(DATASETS.glob("*/labels.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            rec = json.loads(line)
            f = rec.get("fields") or {}
            if not f.get("title") or not f.get("effects"):
                continue
            label = f["effects"].split("|")
            m = DB.find(f["title"], len(label), TRAINEE.get(rec["session"], KITASAN))
            if m is None:
                continue
            for part, effects in zip(label, m.event.choices, strict=True):
                body = part.split(":", 1)[1]
                if body != "?" and _label_keys(body) and effects:
                    assert _label_keys(body) == _db_keys(effects), (rec["id"], f["title"], part, effects)
                    checked += 1
    assert checked >= 30
