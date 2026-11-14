"""The turn decider (M4 spec 4.3, minimal form of plan Task 9): gates, candidates, filters, score, weak-turn recovery.

The value is the current-stat form (plan ruling 15): the rating gain of the stat points, the skill points, minus the
failure cost. Projection, bond and Light Hello terms are M4.3. Every number comes from the scenario's config.
"""

from __future__ import annotations

from collections.abc import Mapping

from umabot.core.state import STATS, FacilityRead, TurnState
from umabot.policy.memory import CareerMemory
from umabot.policy.scenarios.base import ScenarioPolicy, ScenarioState, ScorerWeights
from umabot.policy.trainees.plan import TraineePlan
from umabot.policy.types import Candidate, Removed, TurnDecision
from umabot.policy.value.rating import RatingTables

FACILITIES = ("speed", "stamina", "power", "guts", "wit")
WEAK_TURN_RULE = "M4-WEAK-TURN"  # the weak-turn rule of spec 4.3 step 7 (no playbook id)
CAMP_PREP_RULE = "GC-ENERGY-03"
NO_CANDIDATE_RULE = "M4-NO-CANDIDATE"  # every training removed without a removing rule to cite (cannot happen today)


class TurnDecider:
    def __init__(
        self, scenario: ScenarioPolicy, rating: RatingTables, plan: TraineePlan, weights: ScorerWeights
    ) -> None:
        self.scenario = scenario
        self.rating = rating
        self.plan = plan
        self.weights = weights

    def before_scan(self, state: TurnState, st: ScenarioState, memory: CareerMemory) -> TurnDecision | None:
        """Gates that need no training scan (an active Infirmary, a bad mood)."""
        return self.scenario.gates(state, st, memory)

    def train_terms(self, state: TurnState, read: FacilityRead) -> dict[str, float]:
        """The value terms of training this facility, in rating points."""
        w = self.weights
        terms: dict[str, float] = {}
        for s in STATS:
            g = read.gains[s]
            if g <= 0:
                continue
            p = state.stats[s]
            full = max(0, min(g, w.halve_above - p))  # the part of the gain up to the halving line
            eff = full + (g - full) // 2  # what the game adds: half of the part above it
            after = min(p + eff, state.caps[s])
            terms[f"stat:{s}"] = float(self.rating.sst(after) - self.rating.sst(p))
        if read.gains["sp"]:
            terms["sp"] = w.sp_rating * read.gains["sp"]
        terms["fail"] = -w.fail_cost * read.failure
        return terms

    def decide(
        self, state: TurnState, st: ScenarioState, memory: CareerMemory, reads: Mapping[str, FacilityRead]
    ) -> TurnDecision:
        scored: list[Candidate] = []
        removed: list[Removed] = []
        for f in FACILITIES:
            read = reads.get(f)
            if read is None:
                continue
            c = Candidate(kind="train", facility=f)
            gone = self.scenario.train_filter(c, read, st)
            if gone is not None:
                removed.append(gone)
                continue
            terms = self.train_terms(state, read)
            scored.append(c.model_copy(update={"value": sum(terms.values()), "terms": terms}))
        if not scored:
            trigger = removed[0].rule if removed else NO_CANDIDATE_RULE
            return self._recover(state, st, reads, trigger, scored, removed)
        if self.scenario.camp_prep(state, st):
            return self._recover(state, st, reads, CAMP_PREP_RULE, scored, removed)
        best = max(c.value for c in scored)
        if best < self.scenario.weak_turn(st):
            return self._recover(state, st, reads, WEAK_TURN_RULE, scored, removed)
        pick = self._break_tie([c for c in scored if best - c.value <= self.weights.tie_margin], reads)
        return TurnDecision(
            chosen=pick, layer="value", candidates=tuple(scored), removed=tuple(removed), rules=pick.rules
        )

    def _break_tie(self, tied: list[Candidate], reads: Mapping[str, FacilityRead]) -> Candidate:
        """Among candidates within the tie margin: the higher facility level, then the trainee's priority order."""
        order = {name: i for i, name in enumerate(self.plan.priority)}

        def key(c: Candidate) -> tuple[int, int]:
            assert c.facility is not None
            return (-reads[c.facility].level, order.get(c.facility, len(order)))

        return min(tied, key=key)

    def _recover(
        self,
        state: TurnState,
        st: ScenarioState,
        reads: Mapping[str, FacilityRead],
        trigger: str,
        scored: list[Candidate],
        removed: list[Removed],
    ) -> TurnDecision:
        rec = self.scenario.recovery(state, st, reads)
        rules = (trigger, *(r for r in rec.rules if r != trigger))
        return TurnDecision(
            chosen=rec.chosen,
            layer="gate",
            candidates=(*scored, *rec.candidates),
            removed=(*removed, *rec.removed),
            rules=rules,
        )
