"""The Our Grand Concert scenario plugin (M4 spec 4.2)."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import yaml

from umabot.core.state import FacilityRead, TurnState
from umabot.perception.readers.base import Unsure
from umabot.policy.events.chooser import EventOverride, EventWeights
from umabot.policy.memory import CareerMemory
from umabot.policy.scenarios.base import ScenarioState
from umabot.policy.scenarios.grand_concert.config import GCConfig
from umabot.policy.scenarios.grand_concert.facts import GCFacts, load_facts
from umabot.policy.scenarios.grand_concert.state import GCState
from umabot.policy.types import Candidate, Removed, TurnDecision

__all__ = ["GCConfig", "GCState", "GrandConcert"]

EVENTS_YAML = Path(__file__).parent / "events.yaml"
_PHASES = ("junior", "classic_1", "classic_2", "senior_1", "senior_2")  # one per concert period


class GrandConcert:
    name = "grand_concert"

    def __init__(self, facts: GCFacts | None = None, cfg: GCConfig | None = None) -> None:
        self.facts = facts or load_facts()
        self.cfg = cfg or GCConfig.load()
        self.scorer = self.cfg.scorer
        self.races = self.cfg.races

    def phase(self, turn: int) -> str:
        if turn < self.facts.lessons_from():
            return "pre_debut"
        nxt = self.facts.next_concert(turn)
        if nxt is None:
            return "finale"
        return _PHASES[self.facts.concert_turns().index(nxt)]

    def concert_turns(self) -> tuple[int, ...]:
        return self.facts.concert_turns()

    def scenario_state(self, state: TurnState) -> GCState:
        """GC-CONCERT-01: `concert_in` follows the turn map; `performance` shows exactly while lessons are open."""
        turn = state.turn
        info = self.facts.turn(turn)
        nxt = self.facts.next_concert(turn)
        lessons_open = info.lessons and nxt is not None
        expected = nxt - turn if lessons_open and nxt is not None else None
        if state.concert_in != expected:
            raise Unsure("concert_in", f"turn {turn} needs {expected}, read {state.concert_in}")
        if lessons_open != (state.performance is not None):
            raise Unsure("performance", f"turn {turn}: lessons open={lessons_open}, performance={state.performance}")
        return GCState(
            turn=turn,
            phase=self.phase(turn),
            camp=info.camp,
            concert_turn=turn in self.facts.concert_turns(),
            finale=nxt is None,
            lessons_open=lessons_open,
            concert_in=state.concert_in,
            performance=state.performance,
        )

    def gates(self, state: TurnState, st: ScenarioState, memory: CareerMemory) -> TurnDecision | None:
        if state.infirmary_active:
            c = Candidate(kind="infirmary", rules=("M4-INFIRMARY",))
            return TurnDecision(chosen=c, layer="gate", candidates=(c,), rules=c.rules)
        if state.mood <= self.cfg.gates.recreation_mood_max:
            if st.camp:
                c = Candidate(kind="rest_recreation", rules=("GC-ENERGY-04",))
            else:
                c = Candidate(kind="recreation", rules=("GC-ENERGY-06",))
            return TurnDecision(chosen=c, layer="gate", candidates=(c,), rules=c.rules)
        return None

    def train_filter(self, c: Candidate, read: FacilityRead, st: ScenarioState) -> Removed | None:
        g = self.cfg.gates
        gain = sum(v for k, v in read.gains.items() if k != "sp")
        if read.failure >= g.failure_max or gain < g.failure_ratio * read.failure:
            return Removed(key=c.key, rule="GC-TRAIN-10", why=f"failure {read.failure}% against {gain} stat gain")
        if read.facility == "power" and len(read.performance_gain) < 2:
            return Removed(key=c.key, rule="GC-TRAIN-09", why="power without a rainbow (under 2 performance types)")
        return None

    def recovery(self, state: TurnState, st: ScenarioState, reads: Mapping[str, FacilityRead]) -> TurnDecision:
        wit = reads.get("wit")
        if wit is not None and len(wit.bonds) >= 1:
            c = Candidate(kind="train", facility="wit", rules=("GC-ENERGY-01",))
            if self.train_filter(c, wit, st) is None:
                return TurnDecision(chosen=c, layer="gate", candidates=(c,), rules=c.rules)
        if st.camp:
            c = Candidate(kind="rest_recreation", rules=("GC-ENERGY-04",))
        else:
            c = Candidate(kind="rest", rules=("GC-ENERGY-01",))
        return TurnDecision(chosen=c, layer="gate", candidates=(c,), rules=c.rules)

    def weak_turn(self, st: ScenarioState) -> float:
        return self.cfg.scorer.weak_turn[st.phase]

    def camp_prep(self, state: TurnState, st: ScenarioState) -> bool:
        g = self.cfg.gates
        return state.turn in g.camp_prep_turns and state.energy < g.camp_energy_min

    def event_weights(self) -> EventWeights:
        e, sc = self.cfg.events, self.cfg.scorer
        return EventWeights(
            energy_value=e.energy_value,
            mood_value=e.mood_value,
            token_value=e.token_value,
            hint_value=e.hint_value,
            sp_rating=sc.sp_rating,
            halve_above=sc.halve_above,
        )

    def event_overrides(self) -> tuple[EventOverride, ...]:
        raw = yaml.safe_load(EVENTS_YAML.read_text(encoding="utf-8"))
        return tuple(EventOverride.model_validate(o) for o in raw["overrides"])
