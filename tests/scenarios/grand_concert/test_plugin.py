"""Grand Concert plugin: phases, the turn map check, gates, the training filter and recovery."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from umabot.core.state import PERF, STATS, FacilityRead, Mood, TurnState
from umabot.perception.readers.base import Unsure
from umabot.policy.memory import CareerMemory
from umabot.policy.scenarios import load_scenario
from umabot.policy.scenarios.grand_concert import GrandConcert
from umabot.policy.scenarios.grand_concert.config import CONFIG_YAML, GCConfig
from umabot.policy.scenarios.grand_concert.state import GCState
from umabot.policy.types import Candidate, Facility

MEM = CareerMemory(career_id="c1", trainee="t", scenario="grand_concert")


def turn_state(**kw: object) -> TurnState:
    turn = int(kw.get("turn", 30))  # type: ignore[call-overload]
    gc = GrandConcert()
    nxt = gc.facts.next_concert(turn)
    lessons = gc.facts.turn(turn).lessons and nxt is not None
    base: dict[str, object] = {
        "year": "classic",
        "turn": turn,
        "date_text": "Classic Year Early Jun",
        "goal_text": "Win",
        "goal_turns_left": 4,
        "energy": 70,
        "mood": Mood.GOOD,
        "stats": dict.fromkeys(STATS, 100),
        "caps": dict.fromkeys(STATS, 1300),
        "skill_pts": 100,
        "infirmary_active": False,
        "concert_in": nxt - turn if lessons and nxt is not None else None,
        "performance": dict.fromkeys(PERF, 10) if lessons else None,
    }
    base.update(kw)
    return TurnState.model_validate(base)


def gstate(turn: int) -> GCState:
    return GrandConcert().scenario_state(turn_state(turn=turn))


def cand(facility: Facility) -> Candidate:
    return Candidate(kind="train", facility=facility)


def read(
    facility: Facility,
    gains_sum: int = 30,
    failure: int = 5,
    perf: dict[str, int] | None = None,
    cards: int = 1,
) -> FacilityRead:
    return FacilityRead(
        facility=facility,
        level=1,
        gains={**dict.fromkeys(STATS, 0), "speed": gains_sum, "sp": 5},
        failure=failure,
        bonds=("blue",) * cards,
        bond_fill=(30,) * cards,
        hints=0,
        performance_gain=perf if perf is not None else {"vo": 12, "da": 8},
    )


def test_phases() -> None:
    gc = GrandConcert()
    assert [gc.phase(t) for t in (4, 5, 24, 25, 37, 49, 61, 72, 73)] == [
        "pre_debut",
        "junior",
        "junior",
        "classic_1",
        "classic_2",
        "senior_1",
        "senior_2",
        "senior_2",
        "finale",
    ]


def test_concert_in_mismatch_is_unsure() -> None:  # Review Focus 5 sibling: turn 30 must show 6
    with pytest.raises(Unsure, match="concert_in"):
        GrandConcert().scenario_state(turn_state(turn=30, concert_in=5))


def test_failure_gate() -> None:
    gc, st = GrandConcert(cfg=GCConfig.load().with_old_bot(False)), gstate(30)  # the old 7% cutoff: test_old_bot_terms
    removed = gc.train_filter(cand("wit"), read("wit", gains_sum=10, failure=6), st)
    assert removed is not None and removed.rule == "GC-TRAIN-10"
    removed = gc.train_filter(cand("speed"), read("speed", gains_sum=30, failure=40), st)
    assert removed is not None and removed.rule == "GC-TRAIN-10"
    assert gc.train_filter(cand("speed"), read("speed", gains_sum=30, failure=14), st) is None


def test_power_needs_a_rainbow() -> None:
    removed = GrandConcert().train_filter(cand("power"), read("power", perf={"vo": 12}), gstate(30))
    assert removed is not None and removed.rule == "GC-TRAIN-09"
    assert GrandConcert().train_filter(cand("power"), read("power"), gstate(30)) is None


def test_camp_flags_from_facts() -> None:
    assert gstate(38).camp and not gstate(30).camp
    assert gstate(36).concert_turn and not gstate(35).concert_turn
    assert gstate(73).finale and gstate(73).phase == "finale" and not gstate(72).finale
    assert gstate(30).lessons_open and not gstate(4).lessons_open and not gstate(73).lessons_open


def test_infirmary_gate_first() -> None:
    gc = GrandConcert()
    state = turn_state(turn=30, infirmary_active=True, mood=Mood.AWFUL)
    d = gc.gates(state, gc.scenario_state(state), MEM)
    assert d is not None and d.chosen.kind == "infirmary" and d.layer == "gate" and "M4-INFIRMARY" in d.rules


def test_bad_mood_in_camp_is_rest_recreation() -> None:
    gc = GrandConcert()
    camp = turn_state(turn=38, mood=Mood.BAD)
    d = gc.gates(camp, gc.scenario_state(camp), MEM)
    assert d is not None and d.chosen.kind == "rest_recreation" and d.rules == ("GC-ENERGY-04",)
    off = turn_state(turn=30, mood=Mood.BAD)
    d = gc.gates(off, gc.scenario_state(off), MEM)
    assert d is not None and d.chosen.kind == "recreation" and d.rules == ("GC-ENERGY-06",)
    ok = turn_state(turn=30, mood=Mood.NORMAL)
    assert gc.gates(ok, gc.scenario_state(ok), MEM) is None


def test_recovery_prefers_wit_with_cards_then_rest() -> None:
    gc = GrandConcert()
    state = turn_state(turn=30)
    st = gc.scenario_state(state)
    d = gc.recovery(state, st, {"wit": read("wit")})
    assert d.chosen.key == "train:wit"
    d = gc.recovery(state, st, {"wit": read("wit", cards=0)})
    assert d.chosen.kind == "rest"
    d = gc.recovery(state, st, {"wit": read("wit", gains_sum=10, failure=20)})
    assert d.chosen.kind == "rest"
    camp = turn_state(turn=38)
    d = gc.recovery(camp, gc.scenario_state(camp), {})
    assert d.chosen.kind == "rest_recreation"


def test_performance_missing_after_turn_5_is_unsure() -> None:
    with pytest.raises(Unsure, match="performance"):
        GrandConcert().scenario_state(turn_state(turn=6, performance=None))


def test_finale_concert_in_must_be_none() -> None:
    with pytest.raises(Unsure, match="concert_in"):
        GrandConcert().scenario_state(turn_state(turn=73, concert_in=3, performance=None))


def test_weak_turn_comes_from_config() -> None:
    gc = GrandConcert()
    assert gc.weak_turn(gstate(30)) == 60 and gc.weak_turn(gstate(73)) == 0


def test_load_scenario_unknown_name() -> None:
    assert load_scenario("grand_concert").name == "grand_concert"
    with pytest.raises(KeyError, match="grand_concert"):
        load_scenario("nope")


def test_config_rejects_unknown_key(tmp_path: Path) -> None:
    raw = yaml.safe_load(CONFIG_YAML.read_text(encoding="utf-8"))
    raw["gates"]["bogus"] = 1
    p = tmp_path / "config.yaml"
    p.write_text(yaml.safe_dump(raw), encoding="utf-8")
    with pytest.raises(ValidationError):
        GCConfig.load(p)
    assert GCConfig.load().gates.recreation_mood_max is Mood.BAD


def test_finale_may_still_show_leftover_performance() -> None:
    # live 2026-11-14 turn 73: after the Grand Concert the turn screen still showed the points left over
    perf = {"da": 0, "pa": 131, "vo": 4, "vi": 0, "co": 28}
    st = GrandConcert().scenario_state(turn_state(turn=73, concert_in=None, performance=perf))
    assert st.finale and not st.lessons_open
    assert GrandConcert().scenario_state(turn_state(turn=73, concert_in=None, performance=None)).finale
