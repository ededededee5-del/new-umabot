"""Phase G3: the Grandmasters simulator (umabot/sim/grand_masters.py) and the policy playing it."""

from __future__ import annotations

import json
import random
from pathlib import Path

import pytest

from umabot.sim.data import deck_from, plan_deck, trainee
from umabot.sim.grand_masters import (
    FINAL_TURN,
    GMCareer,
    GMState,
    gm_facts,
    gm_training_table,
    play_gm_career,
)
from umabot.sim.mechanics import STATS

KITASAN = "[Gilded Shrine to Glory] Kitasan Black"
DATA = Path(__file__).resolve().parents[2] / "umabot" / "policy" / "scenarios" / "grand_masters" / "data"


@pytest.fixture(scope="module")
def tr():
    return trainee(KITASAN)


@pytest.fixture(scope="module")
def deck(tr):
    return deck_from([(n, 4) for n in plan_deck(tr.plan.card)], tr.plan.character)


def test_training_table_matches_master_mdb_lv1_and_camp():
    table = gm_training_table()
    rows = json.loads((DATA / "training.json").read_text(encoding="utf-8"))["rows"]
    for r in rows:
        level = 5 if r["camp"] else 1
        row = table[(r["facility"], level)]
        assert row.gains == r["gains"], r
        assert row.energy == r["energy"], r
    assert (("speed", 6) in table) and table[("speed", 6)].gains["speed"] > table[("speed", 5)].gains["speed"]


def test_facility_level_by_points():
    s = GMState()
    assert s.level("speed", turn=10) == 1
    s.points["speed"] = 12
    assert s.level("speed", turn=10) == 2
    s.points["speed"] = 100
    assert s.level("speed", turn=10) == 5
    assert GMState().level("speed", turn=38) == 5  # summer camp
    s2 = GMState()
    s2.active = "darley"
    assert s2.level("power", turn=10) == 6  # Darley pushes every facility past Lv5 for the turn


def test_fragment_rules():
    s = GMState()
    rng = random.Random(1)
    s.add_fragments(2, ("red", "blue"), "speed", rng)
    assert len(s.slots) == 2
    s.slots = [("red", "speed")] * 7
    s.add_fragments(2, ("red", "blue"), "speed", rng)  # at 7 a double gives one
    assert len(s.slots) == 8
    s.add_fragments(1, ("red",), "speed", rng)  # at 8 nothing
    assert len(s.slots) == 8


def test_fragment_bonus_adds_to_stats_the_training_raises():
    s = GMState()
    s.slots = [("red", "speed"), ("red", "speed"), ("blue", "power")]
    # a pair is a crystal: +2 same colour (instead of 1 + 1); the third is a single +1
    assert s.bonus({"speed": 10, "power": 3, "skill_pts": 5}) == {"speed": 2, "power": 1}
    s.slots = [("red", "speed"), ("blue", "wit")]  # mixed pair: +3, on the left piece's type
    assert s.bonus({"speed": 10, "power": 3}) == {"speed": 3}
    assert s.bonus({"stamina": 8, "guts": 6}) == {}


def test_absorb_levels_the_goddess_and_clears_the_tree(tr, deck):
    car = GMCareer(tr, seed=3, deck=deck)
    car.gm.slots = [("red", "speed")] * 8
    car.energy = 30
    car.absorb()
    assert car.gm.levels["darley"] == 1 and car.gm.slots == []
    assert car.energy == 80 and car.mood == 5
    assert car.gm.active == "darley"
    assert car.gm.training_bonus() == 5


def test_career_has_year_end_races_and_no_urafinale(tr, deck):
    car = GMCareer(tr, seed=0, deck=deck)
    assert car.caps == gm_facts().stat_caps
    kinds = {g.turn: g.kind for g in car.goals}
    assert {kinds.get(t) for t in (24, 48, 72, 78)} == {"gm"}
    assert not any(g.kind == "finale" for g in car.goals)


def test_policy_plays_a_whole_career_deterministically():
    a, pa = play_gm_career(KITASAN, seed=5)
    b, _ = play_gm_career(KITASAN, seed=5)
    assert a == b
    assert a["turn"] == FINAL_TURN
    gm = a["gm"]
    assert 4 <= sum(gm["levels"].values()) <= 15  # GameTora: 9-11 levels a run
    assert len(gm["year_end"]) == 4
    assert all(0 < v <= c for v, c in zip(a["stats"].values(), gm_facts().stat_caps.values(), strict=True))
    assert a["n_train"] > 30
    assert any(r == "GM-ABSORB" for _, _, _, rules in pa.trace for r in rules)


def test_stats_stay_in_bounds_over_seeds():
    for seed in range(4):
        r, _ = play_gm_career(KITASAN, seed=seed)
        for s in STATS:
            assert 1 <= r["stats"][s] <= gm_facts().stat_caps[s]
