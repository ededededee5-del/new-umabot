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
from umabot.policy.scenarios.kb import KbConfig
from umabot.policy.types import ActionKind, Candidate, Removed, TurnDecision
from umabot.policy.value.old_bot import FINALE_FROM, failure_cutoff, rainbow_cards, rest_points

__all__ = ["GCConfig", "GCState", "GrandConcert"]

EVENTS_YAML = Path(__file__).parent / "events.yaml"
_PHASES = ("junior", "classic_1", "classic_2", "senior_1", "senior_2")  # one per concert period
FINAL_TURN = 78
# gates ported from the owner's old UmaBot (uma_bot/game/decide/home.py `decide_turn`, commit 68f5fb9); no playbook id
REST_FLOOR_RULE = "M4-REST-FLOOR"
PRE_CAMP_REST_RULE = "M4-PRE-CAMP-REST"
PRE_CAMP_MOOD_RULE = "M4-PRE-CAMP-MOOD"
PRE_GOAL_MOOD_RULE = "M4-PRE-GOAL-MOOD"
FAIL_CUTOFF_RULE = "M4-FAIL-CUTOFF"  # old score_training: over the failure cutoff (value/old_bot.py failure_cutoff)


def _gate(kind: ActionKind, rule: str) -> TurnDecision:
    c = Candidate(kind=kind, rules=(rule,))
    return TurnDecision(chosen=c, layer="gate", candidates=(c,), rules=c.rules)


class GrandConcert:
    name = "grand_concert"
    unverified_screens: tuple[str, ...] = ()  # every screen it uses has real frames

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
        # In the finale (no concert left) the turn screen may still show the points left over (live 2026-11-14 turn 73)
        if lessons_open != (state.performance is not None) and not (nxt is None and state.performance is not None):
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
        """The turn's gates, in the old UmaBot's order (uma_bot/game/decide/home.py `decide_turn`, commit 68f5fb9)."""
        g = self.cfg.gates
        turn = state.turn
        # old home.py: `bad and b.get("infirmary") and memory["infirmary_turn"] != t` (once per turn)
        if state.infirmary_active and memory.infirmary_turn != turn:
            return _gate("infirmary", "M4-INFIRMARY")
        # old home.py: `if t >= 73`: the finale trains; energy has nothing left to be saved for (GC-PHASE-09)
        if st.finale:
            return None
        # old home.py: `if state.energy < floor` rests, unless a guaranteed energy event opens next turn
        floor = g.camp_rest_floor_energy if st.camp else g.rest_floor_energy
        if state.energy < floor and turn + 1 not in g.energy_event_turns:
            return _gate("rest_recreation" if st.camp else "rest", REST_FLOOR_RULE)
        if state.mood <= g.recreation_mood_max:
            return _gate("rest_recreation", "GC-ENERGY-04") if st.camp else _gate("recreation", "GC-ENERGY-06")
        # old home.py: `t in PRE_SUMMER_TURNS`: rest below pre_summer_energy, then lift the mood (pre_summer_mood)
        if self._camp_next(turn) and not st.camp:
            ob = self.cfg.scorer.old_bot  # old Grand Concert tuning: pre_summer_energy 57 (default 70)
            if state.energy < (ob.pre_summer_energy if ob.enabled else g.pre_camp_energy_min):
                return _gate("rest", PRE_CAMP_REST_RULE)
            if state.mood <= g.pre_camp_mood_max:
                return _gate("recreation", PRE_CAMP_MOOD_RULE)
        # old home.py: `pre_goal_recreation`: a goal race next turn and mood <= normal
        race_next = memory.goal is not None and memory.goal.kind == "race" and state.goal_turns_left == 1
        if race_next and state.mood <= g.pre_goal_mood_max:
            return _gate("rest_recreation" if st.camp else "recreation", PRE_GOAL_MOOD_RULE)
        return None

    def _camp_next(self, turn: int) -> bool:
        return turn < FINAL_TURN and self.facts.turn(turn + 1).camp

    def train_filter(self, c: Candidate, read: FacilityRead, st: ScenarioState) -> Removed | None:
        g = self.cfg.gates
        gain = sum(v for k, v in read.gains.items() if k != "sp")
        if read.failure >= g.failure_max or gain < g.failure_ratio * read.failure:
            return Removed(key=c.key, rule="GC-TRAIN-10", why=f"failure {read.failure}% against {gain} stat gain")
        ob = self.cfg.scorer.old_bot
        if ob.enabled:
            cut = failure_cutoff(st.turn, rainbow_cards(read), ob)
            if read.failure > cut:
                return Removed(key=c.key, rule=FAIL_CUTOFF_RULE, why=f"failure {read.failure}% over the {cut}% cutoff")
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

    def rest_value(self, state: TurnState, st: ScenarioState) -> float | None:
        """Old UmaBot `_rest_beats_training` (decide/home.py, 68f5fb9): a Rest's expected value, never in camp (its
        Rest is Rest & Recreation), the finale (energy has nothing left to be saved for) or the turn before a
        guaranteed energy event."""
        ob = self.cfg.scorer.old_bot
        if not ob.enabled or st.camp or st.turn >= FINALE_FROM or st.turn + 1 in self.cfg.gates.energy_event_turns:
            return None
        return rest_points(state.energy, ob) * ob.points_to_rating

    def kb(self) -> KbConfig:
        return self.cfg.kb

    def event_weights(self) -> EventWeights:
        e, sc = self.cfg.events, self.cfg.scorer
        return EventWeights(
            energy_value=e.energy_value,
            mood_value=e.mood_value,
            token_value=e.token_value,
            hint_value=e.hint_value,
            sp_rating=sc.sp_rating,
            halve_above=sc.halve_above,
            bond_value=e.bond_value,
            low_energy_below=e.low_energy_below,
            low_energy_mult=e.low_energy_mult,
            mood_horizon=e.mood_horizon,
            mood_turn_rating=e.mood_turn_rating,
            mood_step_gain=e.mood_step_gain,
            tokens=self.cfg.kb.tokens,
            last_concert=max(self.concert_turns(), default=0),
        )

    def event_overrides(self) -> tuple[EventOverride, ...]:
        raw = yaml.safe_load(EVENTS_YAML.read_text(encoding="utf-8"))
        return tuple(EventOverride.model_validate(o) for o in raw["overrides"])
