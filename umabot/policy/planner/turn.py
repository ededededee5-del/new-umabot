"""The turn decider (M4 spec 4.3, minimal form of plan Task 9): gates, candidates, filters, score, weak-turn recovery.

The value is the current-stat form (plan ruling 15): the rating gain of the stat points, the skill points, minus the
failure cost, plus the goal-ready push (value/goal_ready.py) for Stamina, Speed and Power short of what the placing goal
races ahead need. With `scorer.old_bot.enabled` the old UmaBot's terms join it (value/old_bot.py): the stat value
blends the old target value (early) into the rating gain (late), the cap keeps room for the finale, bond and hint
terms per support card, the facility's energy, a dearer failure at low energy, and a Rest worth more than every
training is taken. Projection and Light Hello terms are M4.3. Every number comes from the scenario's config.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from umabot.core.state import STATS, FacilityRead, TurnState
from umabot.policy.memory import CareerMemory
from umabot.policy.scenarios.base import ScenarioPolicy, ScenarioState, ScorerWeights
from umabot.policy.trainees.goals import GoalRace, goal_races
from umabot.policy.trainees.plan import TraineePlan
from umabot.policy.types import Candidate, Removed, TurnDecision
from umabot.policy.value.goal_ready import GOAL_STATS, floor_for, goal_ready_value, weight_for
from umabot.policy.value.old_bot import (
    FINALE_FROM,
    energy_points,
    projected_end,
    rank_share,
    stat_points,
    support_points,
)
from umabot.policy.value.rating import RatingTables
from umabot.policy.value.tokens import token_value

FACILITIES = ("speed", "stamina", "power", "guts", "wit")
WEAK_TURN_RULE = "M4-WEAK-TURN"  # the weak-turn rule of spec 4.3 step 7 (no playbook id)
CAMP_PREP_RULE = "GC-ENERGY-03"
NO_CANDIDATE_RULE = "M4-NO-CANDIDATE"  # every training removed without a removing rule to cite (cannot happen today)
POWER_RAINBOW_RULE = "GC-TRAIN-09"  # Grand Concert: Power only as a rainbow (grand_concert/__init__.py train_filter)
REST_EV_RULE = "M4-REST-EV"  # old UmaBot decide/home.py `_rest_beats_training` (68f5fb9): Rest beats every training


class TurnDecider:
    def __init__(
        self,
        scenario: ScenarioPolicy,
        rating: RatingTables,
        plan: TraineePlan,
        weights: ScorerWeights,
        goals: Sequence[GoalRace] | None = None,
    ) -> None:
        self.scenario = scenario
        self.rating = rating
        self.plan = plan
        self.weights = weights
        self.goals = tuple(goal_races(plan) if goals is None else goals)  # the plan's goal races unless given

    def before_scan(self, state: TurnState, st: ScenarioState, memory: CareerMemory) -> TurnDecision | None:
        """Gates that need no training scan (an active Infirmary, a bad mood)."""
        return self.scenario.gates(state, st, memory)

    def train_terms(self, state: TurnState, read: FacilityRead, akikawa: int | None = None) -> dict[str, float]:
        """The value terms of training this facility, in rating points. `akikawa`: Director Akikawa's bond when she is
        on this facility and her bond is known (KB U5), else None."""
        w = self.weights
        ob = w.old_bot if w.old_bot.enabled else None
        terms: dict[str, float] = {}
        for s in STATS:
            g = read.gains[s]
            if g <= 0:
                continue
            p = state.stats[s]
            full = max(0, min(g, w.halve_above - p))  # the part of the gain up to the halving line
            eff = full + (g - full) // 2  # what the game adds: half of the part above it
            cap = state.caps[s]
            if ob is not None and state.turn < FINALE_FROM:
                cap = max(p, cap - ob.finale_stat_reserve)  # old: keep room for what the finale races still give
            after = min(p + eff, cap)
            value = float(self.rating.sst(after) - self.rating.sst(p))
            if ob is not None:  # old goal 'rank': target value early, rating value late (value/old_bot.py)
                share = rank_share(state.turn, ob)
                if ob.project_end and share > 0:
                    value = self._end_value(g, p, after - p, cap, state.turn, ob.project_pace)
                points = stat_points(s, after - p, p, self.plan.targets.get(s), ob)
                value = (1 - share) * points * ob.points_to_rating + share * value
            terms[f"stat:{s}"] = value
            push = self._goal_ready(s, state.turn, p, after)
            if push:
                terms[f"goal:{s}"] = push
        if read.gains["sp"]:
            terms["sp"] = w.sp_rating * read.gains["sp"]
        tokens = self.scenario.kb().tokens
        if tokens.enabled and read.performance_gain:  # KB U1 (KB-A 8.3): what the tokens buy later
            last = max(self.scenario.concert_turns(), default=0)
            terms["tokens"] = token_value(read.performance_gain, state.performance, state.turn, last, tokens)
        terms["fail"] = -w.fail_cost * read.failure
        fm = self.scenario.kb().fan_milestones
        if akikawa is not None and fm.akikawa_weight and state.turn < fm.akikawa_until and akikawa < fm.akikawa_green:
            terms["akikawa"] = fm.akikawa_weight * (fm.akikawa_green - akikawa)  # KB U5: the April unique-level check
        if ob is not None:
            if read.failure and state.energy < ob.low_energy_below:
                terms["fail"] *= ob.low_energy_failure_mult
            bond, hint = support_points(read, state.turn, ob, self.scenario.kb().bond)
            if bond:
                terms["bond"] = bond * ob.points_to_rating
            if hint:
                terms["hint"] = hint * ob.points_to_rating
            terms["energy"] = energy_points(read.facility, read.level, state.energy, ob) * ob.points_to_rating
        return terms

    def _end_value(self, gain: int, cur: int, add: int, cap: int, turn: int, pace: float) -> float:
        """The rating `gain` adds where the stat will end the career (old `_rating_value`): projected at `pace`, kept
        just under the cap, the gain halved past the halving line there."""
        base = max(cur, min(projected_end(cur, turn, pace), cap - add))
        full = max(0, min(gain, self.weights.halve_above - base))
        add_end = max(0, min(full + (gain - full) // 2, cap - base))
        return float(self.rating.sst(base + add_end) - self.rating.sst(base))

    def _goal_ready(self, stat: str, turn: int, cur: int, after: int) -> float:
        """The goal-ready push for raising `stat` from `cur` to `after`, in rating points. Ruling (the old bot counted
        stat points, this scorer rating points): the old push in points, times the rating per point of this gain."""
        if stat not in GOAL_STATS or after <= cur:
            return 0.0
        w = self.weights.goal_ready
        floor = floor_for(stat, turn, self.goals, w, self.plan.style)
        points = goal_ready_value(after - cur, cur, floor, weight_for(stat, w), w.escalate)
        if not points:
            return 0.0
        if self.weights.old_bot.enabled:
            # with the old terms on, the stat value is in old points too: the old bot added the push to it unblended
            return points * self.weights.old_bot.points_to_rating
        per_point = (self.rating.sst(after) - self.rating.sst(cur)) / (after - cur)
        return points * per_point

    def _short_for_goal(self, stat: str, state: TurnState) -> bool:
        """`stat` is under its goal-ready floor and the trainee's running style is one whose floor lifts GC-TRAIN-09
        (M7 weak trainees: the rule kept Power training off every simulated Pace/Late/End career, which lost the Derby
        and Kikuka Sho blocked at Power ~200-280)."""
        w = self.weights.goal_ready
        if self.plan.style.lower() not in w.power_beats_rainbow_rule:
            return False
        floor = floor_for(stat, state.turn, self.goals, w, self.plan.style)
        return floor is not None and state.stats[stat] < floor

    def decide(
        self,
        state: TurnState,
        st: ScenarioState,
        memory: CareerMemory,
        reads: Mapping[str, FacilityRead],
        akikawa: Mapping[str, int] | None = None,
    ) -> TurnDecision:
        """`akikawa`: facility -> Director Akikawa's bond, for the facility she's on (KB U5); None when unknown."""
        scored: list[Candidate] = []
        removed: list[Removed] = []
        for f in FACILITIES:
            read = reads.get(f)
            if read is None:
                continue
            c = Candidate(kind="train", facility=f)
            gone = self.scenario.train_filter(c, read, st)
            if gone is not None and gone.rule == POWER_RAINBOW_RULE and self._short_for_goal("power", state):
                gone = None  # a goal race short of Power outranks the rank rule "Power only as a rainbow"
            if gone is not None:
                removed.append(gone)
                continue
            terms = self.train_terms(state, read, (akikawa or {}).get(f))
            scored.append(c.model_copy(update={"value": sum(terms.values()), "terms": terms}))
        if not scored:
            trigger = removed[0].rule if removed else NO_CANDIDATE_RULE
            return self._recover(state, st, reads, trigger, scored, removed)
        if self.scenario.camp_prep(state, st):
            return self._recover(state, st, reads, CAMP_PREP_RULE, scored, removed)
        best = max(c.value for c in scored)
        rest = self.scenario.rest_value(state, st)
        if rest is not None and rest > best:  # old `_rest_beats_training`: a Rest is worth more than any training
            c = Candidate(kind="rest", value=rest, rules=(REST_EV_RULE,))
            return TurnDecision(chosen=c, layer="gate", candidates=(*scored, c), removed=tuple(removed), rules=c.rules)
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
