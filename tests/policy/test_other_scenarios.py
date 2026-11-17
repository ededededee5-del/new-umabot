"""M8: the URA Finale, Unity Cup and Trackblazer (Make a New Track / TS Climax) scenario plugins.

They share `scenarios/common.py` (the Grand Concert gates without concerts or lessons); facts come from master.mdb
(tools/export_scenarios.py), the scenario mechanics from the MQA and old UmaBot reference bots. Their screens have no
real frame yet, so the readers pause on them (`unverified_screens`).
"""

from __future__ import annotations

import pytest

from umabot.core.config import CareerConfig
from umabot.core.state import STATS, FacilityRead, Mood, TurnState
from umabot.perception.readers.base import Unsure
from umabot.policy.memory import CareerMemory
from umabot.policy.scenarios import load_scenario
from umabot.policy.scenarios.common import CommonScenario, load_scenario_facts
from umabot.policy.types import Candidate

NAMES = ("ura", "unity", "trackblazer")
CAPS = {
    "ura": dict.fromkeys(STATS, 1400),
    "unity": {"speed": 1300, "stamina": 1300, "power": 1300, "guts": 1300, "wit": 1800},
    "trackblazer": {"speed": 1200, "stamina": 1900, "power": 1200, "guts": 1200, "wit": 1500},
}
MEM = CareerMemory(career_id="c1", trainee="t", scenario="ura")


def plugin(name: str) -> CommonScenario:
    p = load_scenario(name)
    assert isinstance(p, CommonScenario)
    return p


def state(name: str, **kw: object) -> TurnState:
    base: dict[str, object] = {
        "year": "classic",
        "turn": 30,
        "date_text": "Classic Year Late Mar",
        "goal_text": "Run in the Japanese Oaks",
        "goal_turns_left": 6,
        "energy": 70,
        "mood": Mood.GOOD,
        "stats": dict.fromkeys(STATS, 300),
        "caps": dict(CAPS[name]),
        "skill_pts": 100,
        "infirmary_active": False,
    }
    base.update(kw)
    return TurnState.model_validate(base)


def facility(name: str = "speed", failure: int = 5, gain: int = 20) -> FacilityRead:
    gains = dict.fromkeys(STATS, 0) | {name: gain, "sp": 2}
    return FacilityRead(
        facility=name,
        level=1,
        gains=gains,
        failure=failure,
        bonds=(),
        bond_fill=(),
        hints=0,
        performance_gain={},
    )


@pytest.mark.parametrize("name", NAMES)
def test_facts_come_from_master_mdb(name: str) -> None:
    f = load_scenario_facts(name)
    assert f.stat_caps == CAPS[name]
    assert [t.turn for t in f.turns] == list(range(1, 79))
    assert f.camp_turns() == (37, 38, 39, 40, 61, 62, 63, 64)
    assert f.finale_race_turns() == (74, 76, 78)


@pytest.mark.parametrize("name", NAMES)
def test_each_scenario_is_selectable_by_career_scenario(name: str) -> None:
    assert CareerConfig(scenario=name).scenario == name
    p = plugin(name)
    assert p.name == name and p.concert_turns() == ()
    assert "career_turn" in p.unverified_screens  # no real frame of its turn screen yet: the reader pauses


def test_grand_concert_is_still_the_default_and_verified() -> None:
    gc = load_scenario(CareerConfig().scenario)
    assert gc.name == "grand_concert" and gc.unverified_screens == ()
    assert gc.concert_turns() == (24, 36, 48, 60, 72)


@pytest.mark.parametrize("name", NAMES)
def test_scenario_state_follows_the_turn_map(name: str) -> None:
    p = plugin(name)
    st = p.scenario_state(state(name, turn=38))
    assert st.camp and not st.finale and not st.concert_turn and not st.lessons_open and st.phase == "classic_2"
    assert p.scenario_state(state(name, turn=8, year="junior")).phase == "pre_debut"
    assert p.scenario_state(state(name, turn=75, year="senior")).finale


@pytest.mark.parametrize("name", NAMES)
def test_a_concert_box_means_the_wrong_scenario(name: str) -> None:
    with pytest.raises(Unsure, match="concert"):
        plugin(name).scenario_state(state(name, concert_in=6))


def test_caps_of_another_scenario_are_unsure() -> None:
    # a Grand Concert screen (speed cap 1600+) read by the URA plugin: the wrong scenario is playing
    gc_caps = {"speed": 1624, "stamina": 1300, "power": 1304, "guts": 1504, "wit": 1309}
    with pytest.raises(Unsure, match="caps"):
        plugin("ura").scenario_state(state("ura", caps=gc_caps))
    plugin("ura").scenario_state(state("ura", caps={s: 1412 for s in STATS}))  # a few points over: still URA


@pytest.mark.parametrize("name", NAMES)
def test_rest_floor_and_mood_gates(name: str) -> None:
    p = plugin(name)
    s = state(name, turn=31, energy=15)
    d = p.gates(s, p.scenario_state(s), MEM)
    assert d is not None and d.chosen.kind == "rest" and d.rules == ("M4-REST-FLOOR",)
    s = state(name, turn=31, mood=Mood.BAD)
    d = p.gates(s, p.scenario_state(s), MEM)
    assert d is not None and d.chosen.kind == "recreation"
    s = state(name, turn=38, mood=Mood.BAD)  # camp: the merged Rest & Recreation button
    d = p.gates(s, p.scenario_state(s), MEM)
    assert d is not None and d.chosen.kind == "rest_recreation"
    s = state(name, turn=75, year="senior", energy=5)
    assert p.gates(s, p.scenario_state(s), MEM) is None  # the finale trains


def test_trackblazer_waits_for_its_free_energy_and_mood_turns() -> None:
    p = plugin("trackblazer")
    s = state("trackblazer", turn=28, energy=15)  # turn 29: +20 energy for free (old UmaBot, MQA)
    assert p.gates(s, p.scenario_state(s), MEM) is None
    s = state("trackblazer", turn=26, mood=Mood.BAD)  # turn 27: +1 mood for free (MQA mant_free_bonus.py)
    assert p.gates(s, p.scenario_state(s), MEM) is None
    s = state("ura", turn=26, mood=Mood.BAD)  # URA has no such calendar
    assert plugin("ura").gates(s, plugin("ura").scenario_state(s), MEM) is not None
    s = state("trackblazer", turn=24, year="junior", energy=15)  # the generic New Year turn isn't Trackblazer's
    d = p.gates(s, p.scenario_state(s), MEM)
    assert d is not None and d.chosen.kind == "rest"


def test_ura_and_unity_wait_for_the_new_year_energy() -> None:
    for name in ("ura", "unity"):
        p = plugin(name)
        s = state(name, turn=49, year="senior", energy=15)  # turn 50: the raffle (old knowledge.py ENERGY_EVENTS)
        assert p.gates(s, p.scenario_state(s), MEM) is None


@pytest.mark.parametrize("turn", [24, 36, 48, 60, 72])
def test_a_unity_cup_team_race_turn_pauses(turn: int) -> None:
    p = plugin("unity")
    with pytest.raises(Unsure, match="Unity Cup"):
        p.scenario_state(state("unity", turn=turn, year="classic"))


def test_power_without_performance_is_not_removed_outside_grand_concert() -> None:
    p = plugin("ura")
    st = p.scenario_state(state("ura"))
    c = Candidate(kind="train", facility="power")
    assert p.train_filter(c, facility("power"), st) is None  # GC-TRAIN-09 is Grand Concert's (performance tokens)
    gone = p.train_filter(c, facility("power", failure=45), st)
    assert gone is not None and gone.rule == "GC-TRAIN-10"


@pytest.mark.parametrize("name", NAMES)
def test_events_and_weights_load(name: str) -> None:
    p = plugin(name)
    assert p.event_weights().sp_rating == p.scorer.sp_rating
    assert isinstance(p.event_overrides(), tuple)
    assert p.weak_turn(p.scenario_state(state(name))) >= 0


def test_an_unverified_screen_pauses_its_reader() -> None:
    import numpy as np

    from umabot.core.geometry import Rect, Viewport
    from umabot.device.port import Frame
    from umabot.policy.readers import CareerReaders, for_scenario

    vp = Viewport(
        client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080)
    )
    f = Frame(image=np.zeros((1080, 1920, 3), np.uint8), t=1.0, viewport=vp)
    seen: list[tuple[int, ...]] = []

    def turn_reader(frame: Frame, concert_turns: tuple[int, ...]) -> TurnState:
        seen.append(concert_turns)
        return state("ura")

    base = CareerReaders(turn_state=lambda fr: state("ura"), facility=lambda fr, e: facility(), has=lambda fr, n: False)
    ura = plugin("ura")
    r = for_scenario(base, ura, turn_reader)
    with pytest.raises(Unsure, match="unverified"):
        r.turn_state(f)
    with pytest.raises(Unsure, match="unverified"):
        r.facility(f, "speed")
    verified = for_scenario(base, replace_unverified(ura, ()), turn_reader)
    assert verified.turn_state(f) == state("ura") and seen == [()]  # read without the concert box
    assert verified.facility(f, "speed") == facility()
    gc = load_scenario("grand_concert")
    assert for_scenario(base, gc, turn_reader) is base  # Grand Concert: the readers as they are


def replace_unverified(p: CommonScenario, screens: tuple[str, ...]) -> CommonScenario:
    p.unverified_screens = screens
    return p
