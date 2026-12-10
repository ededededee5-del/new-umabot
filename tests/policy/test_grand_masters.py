"""Phase G4: the Grandmasters scenario plugin (master.mdb 'venus', single_mode_scenario 5).

Facts come from master.mdb (tools/export_grand_masters.py). No screen of the scenario has a real frame yet, so its
readers pause (`unverified_screens`), and the year-end race turns are Unsure while their screens are unverified.
"""

from __future__ import annotations

import pytest

from umabot.core.config import CareerConfig
from umabot.core.state import STATS, FacilityRead, Mood, TurnState
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.career_start import SCENARIO_WORDS
from umabot.policy.memory import CareerMemory
from umabot.policy.scenarios import load_scenario
from umabot.policy.scenarios.grand_masters import GrandMasters, load_gm_facts
from umabot.policy.scenarios.grand_masters.policy import (
    GMTurn,
    absorb_now,
    gm_terms,
    wisdom_colour,
)

CAPS = {"speed": 1500, "stamina": 1400, "power": 1500, "guts": 1300, "wit": 1300}
MEM = CareerMemory(career_id="c1", trainee="t", scenario="grand_masters")


def plugin() -> GrandMasters:
    p = load_scenario("grand_masters")
    assert isinstance(p, GrandMasters)
    return p


def state(**kw: object) -> TurnState:
    base: dict[str, object] = {
        "year": "classic",
        "turn": 30,
        "date_text": "Classic Year Late Mar",
        "goal_text": "Run in the Japanese Oaks",
        "goal_turns_left": 6,
        "energy": 70,
        "mood": Mood.GOOD,
        "stats": dict.fromkeys(STATS, 300),
        "caps": dict(CAPS),
        "skill_pts": 100,
        "infirmary_active": False,
    }
    base.update(kw)
    return TurnState.model_validate(base)


def test_facts_come_from_master_mdb() -> None:
    f = load_gm_facts()
    assert f.id == 5 and f.name == "Grandmasters"
    assert f.stat_caps == CAPS
    assert [t.turn for t in f.turns] == list(range(1, 79))
    assert f.camp_turns() == (37, 38, 39, 40, 61, 62, 63, 64)
    assert f.finale_race_turns() == (78,)  # turns 73-77 train: five training turns after the SWBC


def test_selectable_by_career_scenario_and_scenario_select_words() -> None:
    assert CareerConfig(scenario="grand_masters").scenario == "grand_masters"
    assert "grandmasters" in SCENARIO_WORDS["grand_masters"]
    p = plugin()
    assert p.name == "grand_masters" and p.concert_turns() == ()


def test_every_new_screen_is_unverified() -> None:
    assert set(plugin().unverified_screens) >= {
        "career_turn",
        "training_preview",
        "insight_tree",
        "wisdom_absorb",
        "year_end_race",
        "those_who_ran_before",
    }


@pytest.mark.parametrize("turn", [24, 48, 72, 78])
def test_year_end_race_turns_pause_while_unverified(turn: int) -> None:
    with pytest.raises(Unsure):
        plugin().scenario_state(state(turn=turn, year="senior"))


def test_other_scenarios_caps_are_refused() -> None:
    with pytest.raises(Unsure):
        plugin().scenario_state(state(caps=dict.fromkeys(STATS, 1200)))


def test_final_years_training_turns_keep_the_gates() -> None:
    p = plugin()
    s = state(turn=75, year="senior", energy=10)
    st = p.scenario_state(s)
    assert not st.finale
    d = p.gates(s, st, MEM)
    assert d is not None and d.chosen.kind == "rest"


def test_wisdom_colour_majority_and_guarantee() -> None:
    # the 1st and 5th fragments matching (both merged crystals' left piece) guarantee that colour
    assert wisdom_colour(["red", "blue", "blue", "blue", "red", "blue", "blue", "yellow"]) == "red"
    # else the majority of the eight
    assert wisdom_colour(["red", "blue", "blue", "blue", "yellow", "blue", "red", "yellow"]) == "blue"
    # a tie: None (the game flips a coin)
    assert wisdom_colour(["red", "blue", "red", "blue", "yellow", "blue", "red", "yellow"]) is None


def _gm(**kw: object) -> GMTurn:
    base: dict[str, object] = {
        "turn": 30,
        "energy": 70,
        "slots": 8,
        "colour": "yellow",
        "full_for": 0,
        "max_cards": 2,
        "camp_next": False,
        "year_end_next": False,
    }
    base.update(kw)
    return GMTurn.model_validate(base)


def test_absorb_rules() -> None:
    w = plugin().gm
    assert not absorb_now(_gm(slots=7), w)
    assert absorb_now(_gm(colour="yellow", max_cards=3), w)  # Byerley on a crowded facility
    assert not absorb_now(_gm(colour="yellow", max_cards=2), w)
    assert absorb_now(_gm(colour="yellow", max_cards=2, full_for=w.absorb_hold_turns), w)  # waited long enough
    assert absorb_now(_gm(colour="red", energy=40), w)  # Darley when energy is low ...
    assert absorb_now(_gm(colour="red", energy=90, camp_next=True), w)  # ... or before camp
    assert not absorb_now(_gm(colour="red", energy=90), w)
    assert absorb_now(_gm(colour="blue", max_cards=3), w)


def test_gm_terms_value_the_double_and_facility_points() -> None:
    w = plugin().gm
    read = FacilityRead(
        facility="speed",
        level=2,
        gains=dict.fromkeys(STATS, 0) | {"speed": 15, "sp": 5},
        failure=0,
        bonds=(),
        bond_fill=(),
        hints=0,
        performance_gain={},
    )
    plain = gm_terms(read, rainbow=0, points_to_next=10, slots=0, w=w)
    double = gm_terms(read, rainbow=2, points_to_next=10, slots=0, w=w)
    assert double["gm:double"] == pytest.approx(w.fragment_value)
    assert "gm:double" not in plain
    assert plain["gm:facility"] == pytest.approx(2 * w.facility_point_value)
    assert gm_terms(read, rainbow=2, points_to_next=10, slots=7, w=w).get("gm:double", 0.0) == 0.0  # no double at 7
    maxed = gm_terms(read, rainbow=0, points_to_next=0, slots=0, w=w)
    assert "gm:facility" not in maxed  # Lv5: points buy nothing
