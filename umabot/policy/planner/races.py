"""Goal races and fan goals (M4.1 Task 11; rule GC-RACE-02, plan ruling 1).

`GoalPlanner` answers four questions from what the screens showed:
- is the selected race on the list the goal's race (`name_matches`);
- which row on the list is the goal's race, and how that is known (`goal_choice`: the Goal ribbon, the banner name,
  or the URA Finale's EX badge);
- is it time to look at the race list for a fan goal (`needs_fan_check`);
- which race, if any, earns the missing fans (`fan_race`, `fan_choice`).

It holds no game data of its own: the aptitude bar and the check window come from the scenario's `config.yaml`, the
grades' order and the trainee's aptitudes from the trainee plan.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from rapidfuzz import fuzz

from umabot.core.state import Goal, Grade, RaceListRead, RaceRow, TurnState
from umabot.perception.readers.goal import fans_to_go, goal_label
from umabot.policy.memory import CareerMemory
from umabot.policy.planner.entry import ENTRY_MARGIN, ENTRY_RACE_FANS, entry_due
from umabot.policy.scenarios.base import RaceWeights, ScenarioPolicy
from umabot.policy.trainees.plan import TraineePlan

FAN_RULE = "GC-RACE-02"
FALLBACK_RULE = "GC-RACE-02-fallback"  # no race fits the trainee: the one that pays most is taken anyway
APTITUDE_ORDER = "SABCDEFG"  # best first
# Higher is a bigger race. EX is the URA Finale's own; no fan goal is ever met there.
GRADE_RANK: dict[Grade, int] = {"EX": 7, "G1": 6, "G2": 5, "G3": 4, "OP": 3, "Pre-OP": 2, "Debut": 1, "Maiden": 0}
SURFACE_KEY = {"turf": "Turf", "dirt": "Dirt"}
DISTANCE_KEY = {"sprint": "Sprint", "mile": "Mile", "medium": "Medium", "long": "Long"}


GoalHow = Literal["ribbon", "name", "finale"]


@dataclass(frozen=True)
class GoalPick:
    row: RaceRow
    index: int  # 1-based position among the pickable rows: the graph's `race_row_<index>`
    how: GoalHow  # what on the screen says this row is the goal's race


@dataclass(frozen=True)
class FanPick:
    row: RaceRow
    index: int  # 1-based position among the pickable rows: the graph's `race_row_<index>`
    rule: str


MILESTONE_LOOKAHEAD = 12  # turns before a unique-level fan check when its fans are looked at (KbConfig default)


def milestone_targets(scenario: ScenarioPolicy, plan: TraineePlan) -> tuple[tuple[int, int], ...]:
    """KB U5: the unique-skill fan checks as (turn, fans) for this trainee (dirt trainees have lower bars), or ()
    when the switch is off or the scenario has none."""
    if not scenario.kb().fan_milestones.enabled:
        return ()
    facts = getattr(scenario, "facts", None)
    dirt = plan.surface.lower() == "dirt"
    return tuple((m.turn, m.fans_dirt if dirt else m.fans) for m in getattr(facts, "fan_milestones", ()))


def goal_planner(plan: TraineePlan, scenario: ScenarioPolicy) -> GoalPlanner:
    """The planner with the scenario's race weights and, when KB U5 is on, its unique-level fan checks."""
    return GoalPlanner(plan, scenario.races, milestone_targets(scenario, plan), scenario.kb().fan_milestones.lookahead)


class GoalPlanner:
    def __init__(
        self,
        plan: TraineePlan,
        weights: RaceWeights,
        milestones: Sequence[tuple[int, int]] = (),
        lookahead: int = MILESTONE_LOOKAHEAD,
    ) -> None:
        self.plan = plan
        self.weights = weights
        self.milestones = tuple(milestones)  # KB U5: (turn, fans) unique-level checks; () = off
        self.lookahead = lookahead

    def milestone_short(self, turn: int, fans: int) -> int:
        """KB U5: fans to race for now for the next unique-level check, paced like entry fans (planner/entry.py): only
        within `lookahead` turns of it and once the free turns left are no more than the races needed plus
        ENTRY_MARGIN. 0 when it's met, behind, far off or not yet pressing."""
        for check, need in self.milestones:
            if check < turn or fans >= need:
                continue
            left = check - turn
            short = need - fans
            if left <= self.lookahead and left <= math.ceil(short / ENTRY_RACE_FANS) + ENTRY_MARGIN:
                return short
            return 0  # the nearest unmet check decides; a later one waits for it
        return 0

    def name_matches(self, goal: Goal, read: RaceListRead) -> bool:
        """The selected race is the goal's. The goal line's name is compared with the banner title when it was read
        (lower case, rapidfuzz ratio); the game's own Goal ribbon on the selected row says the same without it."""
        if goal.kind != "race" or goal.race is None:
            return False
        if read.selected_row.goal:
            return True
        return self._same_race(goal.race, read.selected_name)

    def goal_choice(self, goal: Goal, read: RaceListRead) -> GoalPick | None:
        """The row that is the goal's race, or None when nothing on the screen says which.

        Adapted from the owner's old UmaBot (uma_ref/own/umabot @ 68f5fb9) uma_bot/game/decide/races.py `choose_race`,
        lines 44-55: the goal race by its tag; else by the goal line's race name (here the banner title, as rows carry
        no name); else, for a finale goal, the finale's race. The old bot took any race from turn 73 on; here only a
        single EX row counts (EX is the URA Finale's own grade) and only when the goal line names a Finale.
        Two Goal ribbons is a misread (the game draws one): None, so the flow pauses rather than picks one."""
        if goal.kind != "race" or goal.race is None:
            return None
        rows = list(enumerate(read.rows, start=1))
        ribbons = [(i, r) for i, r in rows if r.goal]
        if len(ribbons) > 1:
            return None
        if ribbons:
            i, r = ribbons[0]
            return GoalPick(r, i, "ribbon")
        if "finale" in goal.race.lower():
            ex = [(i, r) for i, r in rows if r.grade == "EX"]
            if len(ex) == 1:
                i, r = ex[0]
                return GoalPick(r, i, "finale")
        if self._same_race(goal.race, read.selected_name):
            i, r = next((i, r) for i, r in rows if r.selected)
            return GoalPick(r, i, "name")
        return None

    def _same_race(self, goal_race: str, name: str) -> bool:
        """The goal line's race and a banner title name the same race (lower case, rapidfuzz ratio)."""
        if not name:
            return False
        return fuzz.ratio(goal_race.lower(), name.lower()) >= self.weights.name_match_min

    def needs_fan_check(self, goal: Goal | None, state: TurnState, memory: CareerMemory) -> bool:
        """A fan goal not yet seen met, or a race goal whose entry criteria line still reads "N fans to go" (live
        2026-11-16: Arima Kinen), with at most `fan_check_turns` turns left to its deadline."""
        if goal is None:
            return False
        if self.entry_short(state.turn, memory.fans or 0) > 0:
            return True  # a goal race ahead needs more fans than the race list last showed (planner/entry.py)
        if self.milestone_short(state.turn, memory.fans or 0) > 0:
            return True  # KB U5: a unique-level fan check is near and short
        if state.goal_turns_left is None:
            return False
        if goal.kind == "race":
            to_go = fans_to_go(state.goal_criteria)
            return to_go is not None and to_go > 0 and state.goal_turns_left <= self.weights.fan_check_turns
        if goal.kind != "fans":
            return False
        if memory.goal_met == goal_label(goal):
            return False
        return state.goal_turns_left <= self.weights.fan_check_turns

    def entry_short(self, turn: int, fans: int) -> int:
        """Fans to race for now for a goal race ahead that needs some to enter (planner/entry.py `entry_due`)."""
        return entry_due(self.plan, turn, fans)

    def fan_race(self, goal: Goal, read: RaceListRead, to_go: int | None = None) -> RaceRow | None:
        pick = self.fan_choice(goal, read, to_go)
        return None if pick is None else pick.row

    def fan_choice(
        self, goal: Goal, read: RaceListRead, to_go: int | None = None, milestone: int = 0
    ) -> FanPick | None:
        """None when the fans are there (a fan goal's count reached; a race goal: `to_go`, its entry criteria's "N fans
        to go", not above 0). Otherwise the biggest race the trainee is fit for (surface and distance aptitude at least
        `min_aptitude`: highest grade, then most fans), or, with none fit, the one paying most. `milestone` (KB U5):
        fans still short for a unique-level check; above 0 it races even when the goal itself needs none."""
        if milestone <= 0:
            if goal.kind == "race":
                if not to_go or to_go <= 0:
                    return None
            elif goal.fans is None or read.fans >= goal.fans:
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
