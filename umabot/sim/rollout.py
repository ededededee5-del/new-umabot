"""A rollout decider for the simulator (M6 Task 5): each of the greedy scorer's best few candidates is played to the
career's end with the greedy policy a few times, and the one with the best mean rating is taken.

Gate decisions (energy, mood, condition and race rules) stand as they are: they guard against losses the rollouts
would need many samples to see. Each rollout plays a copy of the career with its own random seed (derived from the
career seed, the turn and the rollout number, so a decision is repeatable); the real career is never touched. Past
`budget_s` the greedy pick stands.
"""

from __future__ import annotations

import copy
import random
import time
from collections.abc import Callable

from umabot.core.state import TurnState
from umabot.policy.memory import CareerMemory
from umabot.policy.scenarios.grand_concert import GrandConcert
from umabot.policy.types import TurnDecision
from umabot.sim import career as C
from umabot.sim.adapter import PolicyPlayer, _action

ROLLOUT_RULE = "M6-ROLLOUT"


class RolloutPlayer(PolicyPlayer):
    def __init__(
        self,
        scenario: GrandConcert | None = None,
        buy_skills: bool = True,
        rollouts: int = 4,
        top_k: int = 3,
        budget_s: float = 30.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        super().__init__(scenario, buy_skills)
        self.rollouts = rollouts
        self.top_k = top_k
        self.budget_s = budget_s
        self.clock = clock

    def decide(self, car: C.Career, state: TurnState, memory: CareerMemory) -> TurnDecision:
        base = super().decide(car, state, memory)
        if self.rollouts <= 0 or base.layer == "gate" or len(base.candidates) < 2:
            return base
        cands = sorted(base.candidates, key=lambda c: -c.value)[: self.top_k]
        if base.chosen not in cands:
            cands.append(base.chosen)
        start = self.clock()
        means: dict[str, float] = {}
        for cand in cands:
            scores = []
            for k in range(self.rollouts):
                if self.clock() - start > self.budget_s:
                    return base
                scores.append(self._rollout(car, memory, _action(cand.kind, cand.facility), k))
            means[cand.key] = sum(scores) / len(scores)
        best = max(cands, key=lambda c: (means[c.key], c == base.chosen))  # a tie keeps the greedy pick
        if best == base.chosen:
            return base
        return base.model_copy(update={"chosen": best, "rules": (*base.rules, ROLLOUT_RULE)})

    def _rollout(self, car: C.Career, memory: CareerMemory, action: str, k: int) -> float:
        c2 = copy.deepcopy(car)
        c2.rng = random.Random(car.seed * 1_000_003 + car.turn * 101 + k)
        greedy = PolicyPlayer(self.scenario, self.buy_skills)
        res = greedy.finish(c2, memory, first_action=action)
        return float(res["rating"])  # type: ignore[arg-type]
