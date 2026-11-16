"""The turn decider (M4 Task 9): terms, filters, ties, and the recovery triggers."""

from __future__ import annotations

import time

import pytest

from tests.policy.states import turn_state
from umabot.core.state import STATS, FacilityRead, Mood, TurnState
from umabot.policy.memory import CareerMemory
from umabot.policy.planner.turn import TurnDecider
from umabot.policy.scenarios.base import ScenarioState
from umabot.policy.scenarios.grand_concert import GrandConcert
from umabot.policy.scenarios.grand_concert.config import GCConfig
from umabot.policy.trainees.plan import load_plans
from umabot.policy.value.rating import RatingTables

FACILITIES = ("speed", "stamina", "power", "guts", "wit")
MEM = CareerMemory(career_id="c1", trainee="t", scenario="grand_concert")
RATING = RatingTables.load()
PLAN = next(p for p in load_plans() if p.use)


def sst(v: int) -> int:
    return RATING.sst(v)


def decider() -> TurnDecider:
    gc = GrandConcert(cfg=GCConfig.load().with_old_bot(False))  # the rating model alone (old-bot terms: their own file)
    return TurnDecider(gc, RATING, PLAN, gc.scorer)


def state(turn: int = 30, **kw: object) -> TurnState:
    stats = dict.fromkeys(STATS, 600)
    for k in STATS:
        if k in kw:
            stats[k] = int(kw.pop(k))  # type: ignore[call-overload]
    return turn_state(turn=turn, stats=stats, **kw)


def st(s: TurnState) -> ScenarioState:
    return GrandConcert().scenario_state(s)


def read(
    facility: str,
    failure: int = 0,
    level: int = 1,
    bonds: int = 1,
    sp: int = 0,
    perf: dict[str, int] | None = None,
    **gains: int,
) -> FacilityRead:
    return FacilityRead.model_validate(
        {
            "facility": facility,
            "level": level,
            "gains": {**dict.fromkeys(STATS, 0), "sp": sp, **gains},
            "failure": failure,
            "bonds": ("blue",) * bonds,
            "bond_fill": (30,) * bonds,
            "hints": 0,
            "performance_gain": perf if perf is not None else {"vo": 12, "da": 8},
        }
    )


def decide(s: TurnState, reads: dict[str, FacilityRead]):  # type: ignore[no-untyped-def]
    return decider().decide(s, st(s), MEM, reads)


def test_higher_sst_gain_wins() -> None:  # Speed 600 +32 beats Wit 600 +30 at equal failure
    d = decide(state(), {"speed": read("speed", speed=32), "wit": read("wit", wit=30)})
    assert d.chosen.key == "train:speed" and d.layer == "value"


def test_gain_above_1200_counts_half() -> None:
    terms = decider().train_terms(state(speed=1190), read("speed", speed=20))
    assert terms["stat:speed"] == sst(1205) - sst(1190)  # 10 in full, 10 halved


def test_gain_capped_by_the_stat_cap() -> None:
    terms = decider().train_terms(state(speed=1295), read("speed", speed=20))  # cap 1300
    assert terms["stat:speed"] == sst(1300) - sst(1295)


def test_sp_and_failure_terms() -> None:
    terms = decider().train_terms(state(), read("speed", failure=10, speed=10, sp=7))
    assert terms["sp"] == pytest.approx(2.6 * 7) and terms["fail"] == -10.0 * 10  # sp_rating 2.6 (M6 tuning)


def test_everything_filtered_takes_recovery() -> None:
    d = decide(state(), {f: read(f, failure=45, **{f: 20}) for f in FACILITIES})
    assert d.chosen.kind == "rest" and d.rules[0] == "GC-TRAIN-10" and d.layer == "gate"
    assert len(d.removed) == 5


def test_tie_goes_to_level_then_priority() -> None:
    reads = {"speed": read("speed", level=1, speed=30), "stamina": read("stamina", level=2, stamina=30)}
    assert decide(state(), reads).chosen.key == "train:stamina"  # higher level
    reads = {"stamina": read("stamina", stamina=30), "wit": read("wit", wit=30)}
    # equal level: the plan's priority order puts wit before stamina
    assert PLAN.priority.index("wit") < PLAN.priority.index("stamina")
    assert decide(state(), reads).chosen.key == "train:wit"


def test_far_apart_values_are_not_a_tie() -> None:
    reads = {"speed": read("speed", level=1, speed=60), "stamina": read("stamina", level=5, stamina=5)}
    assert decide(state(), reads).chosen.key == "train:speed"


def test_weak_turn_takes_recovery() -> None:
    reads = {f: read(f, **{f: 12}) for f in ("speed", "stamina", "guts")}  # tiny gains, below the weak-turn bar
    d = decide(state(turn=26), reads)
    assert d.layer == "gate" and d.chosen.kind == "rest" and d.rules[0] == "M4-WEAK-TURN"


def test_camp_prep_low_energy_takes_wit() -> None:
    reads = {"speed": read("speed", speed=40), "wit": read("wit", wit=30, bonds=2)}
    d = decide(state(turn=35, energy=50), reads)
    assert d.chosen.key == "train:wit" and d.layer == "gate" and d.rules[0] == "GC-ENERGY-03"


def test_camp_prep_enough_energy_trains_normally() -> None:
    reads = {"speed": read("speed", speed=40), "wit": read("wit", wit=30, bonds=2)}
    d = decide(state(turn=35, energy=90), reads)
    assert d.chosen.key == "train:speed" and d.layer == "value"


def test_rest_in_camp_is_rest_recreation() -> None:
    d = decide(state(turn=38), {f: read(f, failure=45, **{f: 20}) for f in FACILITIES})
    assert d.chosen.kind == "rest_recreation"


def test_before_scan_is_the_scenario_gate() -> None:
    s = state(infirmary_active=True)
    d = decider().before_scan(s, st(s), MEM)
    assert d is not None and d.chosen.kind == "infirmary"
    s = state(mood=Mood.GOOD)
    assert decider().before_scan(s, st(s), MEM) is None


def test_decide_under_1_5_s() -> None:
    # decide() takes reads, not frames; the reader's own latency is measured by its bench
    reads = {f: read(f, sp=5, **{f: 15}) for f in FACILITIES}
    s = state()
    t0 = time.perf_counter()
    for _ in range(20):
        decide(s, reads)
    assert (time.perf_counter() - t0) / 20 < 1.5
