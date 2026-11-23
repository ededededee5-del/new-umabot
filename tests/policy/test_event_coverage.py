"""The events database for the owner's trainees (data/owned_trainees.json) and support cards (data/owned_supports.json):
their events resolve through the chooser's database layer, and the uma.guide cross-check (tools/import_events.py
--uma-guide) left random choices counting only what they always give."""

from __future__ import annotations

import json

import pytest

from tests.policy.states import turn_state
from umabot.core.config import ROOT
from umabot.core.state import Effect, EventChoice, EventRead
from umabot.policy.events.chooser import DATABASE_RULE, EventChooser
from umabot.policy.events.database import EventDatabase
from umabot.policy.scenarios import load_scenario
from umabot.policy.value.rating import RatingTables

DB = EventDatabase.load()
DOC = json.loads((ROOT / "data" / "events.json").read_text(encoding="utf-8"))
TRAINEES = json.loads((ROOT / "data" / "owned_trainees.json").read_text(encoding="utf-8"))["trainees"]
SUPPORTS = json.loads((ROOT / "data" / "owned_supports.json").read_text(encoding="utf-8"))["cards"]
KITASAN = ("[Gilded Shrine to Glory] Kitasan Black", "Kitasan Black")
STATE = turn_state(turn=30, energy=50)


def scope(card: str) -> tuple[str, str]:
    return card, card.split("] ", 1)[1]


def chooser(trainee: tuple[str, str]) -> EventChooser:
    gc = load_scenario("grand_concert")
    return EventChooser(RatingTables.load(), gc.event_weights(), (), database=DB, trainee=trainee)


def bare(title: str, n: int) -> EventRead:
    """The panel couldn't be read: only the title and the rows."""
    return EventRead(
        title=title,
        choices=tuple(EventChoice(index=i, label=f"c{i}", effects=(), parsed=False) for i in range(1, n + 1)),
    )


def multi(owner: str) -> list[dict]:  # type: ignore[type-arg]
    return [r for r in DOC["records"] if r["owner"] == owner and len(r["choices"]) >= 2]


@pytest.mark.parametrize("card", [t["card"] for t in TRAINEES])
def test_each_owned_trainees_events_resolve(card: str) -> None:
    """Every owned trainee's own two-or-more-choice events (character and outfit) score from the database."""
    me = scope(card)
    recs = [
        r
        for r in multi(me[1]) + multi(card)
        if [c["index"] for c in r["choices"]] == list(range(1, len(r["choices"]) + 1))
    ]
    assert len(recs) >= 3, card
    pick = chooser(me)
    for r in recs:
        p = pick.choose(bare(r["title"], len(r["choices"])), STATE)
        assert p.layer == "value" and p.rules == (DATABASE_RULE,), (card, r["title"])


def card_events(card_id: int) -> list[dict]:  # type: ignore[type-arg]
    """A support card's own events: story id 8 + the card id + a 3-digit event number (830088001: card 30088)."""
    return [
        r for r in DOC["records"] if str(r["story_id"]).isdigit() and int(r["story_id"]) // 1000 == 800000 + card_id
    ]


def owned_story_ids() -> set[str]:
    """The owned cards' events: their own, their characters' shared ones (801...) and the friend cards' (809...)."""
    chars = {c["card"].split("] ", 1)[1] for c in SUPPORTS}
    ids = {str(r["story_id"]) for c in SUPPORTS for r in card_events(c["card_id"])}
    return ids | {
        str(r["story_id"])
        for r in DOC["records"]
        if r["owner_type"] in ("support_shared", "support_friend") and r["owner"] in chars
    }


def test_owned_support_events_resolve() -> None:
    """Every owned support card's two-or-more-choice events score from the database."""
    pick = chooser(KITASAN)
    n = 0
    for c in SUPPORTS:
        for r in card_events(c["card_id"]):
            if len(r["choices"]) >= 2:
                p = pick.choose(bare(r["title"], len(r["choices"])), STATE)
                assert p.layer == "value" and p.rules == (DATABASE_RULE,), (c["card"], r["title"])
                n += 1
    assert n == 36  # the owner's cards as the game listed them on 2026-11-22 (31 on 2026-11-16's 48 cards)


def test_owned_support_coverage() -> None:
    """51 of the 53 owned cards (the game's list, 2026-11-22; was 47 of 48) have their events (115, 36 with a choice).
    [Fondente Smile] Hishi Akebono's three are on GameTora and uma.guide with Japanese titles only, so they can't be
    matched to the screen; [Marvelous☆Chocolate Show] Marvelous Sunday (got 2026-11-22) isn't in data/events.json
    yet."""
    have = [c["card"] for c in SUPPORTS if card_events(c["card_id"])]
    assert len(have) == 51
    assert "[Fondente Smile] Hishi Akebono" not in have and "[Marvelous☆Chocolate Show] Marvelous Sunday" not in have
    assert sum(len(card_events(c["card_id"])) for c in SUPPORTS) == 115


def test_the_uma_guide_correction_is_recorded() -> None:
    """The coverage that went up: owned support events whose certain outcomes agree with uma.guide's every-outcome
    floor, 177 -> 196 of the 216 both list (the other 20 differ in amounts and were left alone)."""
    (step,) = DOC["meta"]["corrections"]
    assert step["source"].startswith("https://uma.guide/assets/chunks/event-rewards-data.")
    assert step["date"] == "2026-11-17"
    assert len(step["choices"]) == 81  # choices whose certain outcomes were the best case of a random choice
    assert "809005005#1" in step["choices"] and "820016002#2" in step["choices"]
    owned = owned_story_ids()
    # of the 80 events corrected, the owner's cards hold 26 (24 on 2026-11-16's list; 2026-11-22's game list)
    assert len({ch.split("#")[0] for ch in step["choices"]} & owned) == 26


def effects(title: str, owner: str) -> tuple[tuple[Effect, ...], ...]:
    (e,) = [e for e in DB.events if e.title == title and e.owner == owner]
    return e.choices


def test_a_random_choice_counts_its_floor() -> None:
    # Sasami's "Trusty Teamwork?!": energy +30 and mood +1, or energy +10, mood -1 and bond +5. Was: +30 and +1.
    (only,) = effects("Trusty Teamwork?!", "Sasami Anshinzawa")
    assert only == (
        Effect(kind="energy", key="energy", amount=10),
        Effect(kind="mood", key="mood", amount=-1),
        Effect(kind="bond", key="bond", amount=5),
    )


def test_a_corrected_choice_changes_the_pick() -> None:
    # [Fate's Forecast] Matikanefukukitaru's "Guidance and Friends": skill points +45 | energy +10, mood +1 and a hint,
    # or energy -20 and a hint. The bottom choice used to count its good branch only and won; its floor (energy -20)
    # now loses to the sure skill points.
    second = effects("Guidance and Friends", "[Fate's Forecast] Matikanefukukitaru")[1]
    assert Effect(kind="energy", key="energy", amount=-20) in second
    p = chooser(KITASAN).choose(bare("Guidance and Friends", 2), STATE)
    assert (p.index, p.layer, p.rules) == (1, "value", (DATABASE_RULE,))


@pytest.mark.parametrize(
    ("title", "trainee", "n", "index"),
    [
        ("Let's Cook!", scope("[Hot☆Summer Night] Maruzensky"), 2, 2),  # energy +10 and guts +10 at energy 50
        ("Oil and Water", KITASAN, 2, 2),  # Sirius Symboli SR: sure skill points and a hint beat a random stat gain
        ("#CurrenPotential", KITASAN, 2, 2),  # Curren Chan SSR: energy +30 and a hint beat speed/wit +5 at energy 50
    ],
)
def test_concrete_events_take_a_scored_non_top_choice(title: str, trainee: tuple[str, str], n: int, index: int) -> None:
    p = chooser(trainee).choose(bare(title, n), STATE)
    assert (p.index, p.layer, p.rules) == (index, "value", (DATABASE_RULE,))
