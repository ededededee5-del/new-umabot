"""Goal races and fan goals (M4.1 Task 11; rule GC-RACE-02, plan ruling 1).

`GoalPlanner` answers three questions from what the screens showed:
- is the selected race on the list the goal's race (`name_matches`);
- is it time to look at the race list for a fan goal (`needs_fan_check`);
- which race, if any, earns the missing fans (`fan_race`, `fan_choice`).

It holds no game data of its own: the aptitude bar and the check window come from the scenario's `config.yaml`, the
grades' order and the trainee's aptitudes from the trainee plan.
"""

from __future__ import annotations

from dataclasses import dataclass

from rapidfuzz import fuzz

from umabot.core.state import Goal, Grade, RaceListRead, RaceRow, TurnState
from umabot.perception.readers.goal import goal_label
from umabot.policy.memory import CareerMemory
from umabot.policy.scenarios.base import RaceWeights
from umabot.policy.trainees.plan import TraineePlan

FAN_RULE = "GC-RACE-02"
FALLBACK_RULE = "GC-RACE-02-fallback"  # no race fits the trainee: the one that pays most is taken anyway
APTITUDE_ORDER = "SABCDEFG"  # best first
# Higher is a bigger race. EX is the URA Finale's own; no fan goal is ever met there.
GRADE_RANK: dict[Grade, int] = {"EX": 7, "G1": 6, "G2": 5, "G3": 4, "OP": 3, "Pre-OP": 2, "Debut": 1, "Maiden": 0}
SURFACE_KEY = {"turf": "Turf", "dirt": "Dirt"}
DISTANCE_KEY = {"sprint": "Sprint", "mile": "Mile", "medium": "Medium", "long": "Long"}


@dataclass(frozen=True)
class FanPick:
    row: RaceRow
    index: int  # 1-based position among the pickable rows: the graph's `race_row_<index>`
    rule: str


class GoalPlanner:
    def __init__(self, plan: TraineePlan, weights: RaceWeights) -> None:
        self.plan = plan
        self.weights = weights

    def name_matches(self, goal: Goal, read: RaceListRead) -> bool:
        """The selected race is the goal's. The goal line's name is compared with the banner title when it was read
        (lower case, rapidfuzz ratio); the game's own Goal ribbon on the selected row says the same without it."""
        if goal.kind != "race" or goal.race is None:
            return False
        if read.selected_row.goal:
            return True
        if not read.selected_name:
            return False
        return fuzz.ratio(goal.race.lower(), read.selected_name.lower()) >= self.weights.name_match_min

    def needs_fan_check(self, goal: Goal | None, state: TurnState, memory: CareerMemory) -> bool:
        """A fan goal not yet seen met, with at most `fan_check_turns` turns left to its deadline."""
        if goal is None or goal.kind != "fans" or state.goal_turns_left is None:
            return False
        if memory.goal_met == goal_label(goal):
            return False
        return state.goal_turns_left <= self.weights.fan_check_turns

    def fan_race(self, goal: Goal, read: RaceListRead) -> RaceRow | None:
        pick = self.fan_choice(goal, read)
        return None if pick is None else pick.row

    def fan_choice(self, goal: Goal, read: RaceListRead) -> FanPick | None:
        """None when the fans are there. Otherwise the biggest race the trainee is fit for (surface and distance
        aptitude at least `min_aptitude`: highest grade, then most fans), or, with none fit, the one paying most."""
        if goal.fans is None or read.fans >= goal.fans:
            return None
        fit = [(i, r) for i, r in enumerate(read.rows, start=1) if self._fit(r)]
        if fit:
            i, row = max(fit, key=lambda ir: (GRADE_RANK[ir[1].grade], ir[1].fans_reward))
            return FanPick(row, i, FAN_RULE)
        i, row = max(enumerate(read.rows, start=1), key=lambda ir: ir[1].fans_reward)
        return FanPick(row, i, FALLBACK_RULE)

    def _fit(self, row: RaceRow) -> bool:
        bar = APTITUDE_ORDER.index(self.weights.min_aptitude)
        keys = (SURFACE_KEY[row.surface], DISTANCE_KEY[row.distance])
        return all(APTITUDE_ORDER.index(self.plan.aptitude(k)) <= bar for k in keys)
