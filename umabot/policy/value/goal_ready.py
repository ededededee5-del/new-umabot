"""Goal-ready training floors: the Stamina, Speed and Power wanted now for the placing goal races ahead.

A career ends at the first lost goal race, and the current-stat rating value alone trains Wit into a 2400 m Derby on
134 Stamina. These floors push the three stats toward what the next placing goal race needs, ramping from half the
need `turns` ahead to all of it on race day; far short of the floor, the push grows with the share missing.
In the old bot's simulator this took Grand Concert goal-race completion from 74% to 95%.

Ported from the owner's old UmaBot, C:/Users/edede/uma_ref/own/umabot @ 68f5fb9 (branch port/3.3.48-3.3.62):
- the need tables and `career_stamina_need` / `career_stat_need` / `_interp`: uma_bot/game/knowledge.py;
- `goal_floor` / `goal_stamina_floor` / `goal_stat_floor` / `goal_ready_value`: uma_bot/game/decide/training.py
  (`_goal_floor`, `goal_stamina_floor`, `goal_stat_floor`, `_goal_ready_value`);
- the Grand Concert weights (config.yaml `scorer.goal_ready`): data/rank_weights_grand_concert.json, and
  `goal_ready_escalate` from uma_bot/game/rules_base.py WEIGHTS (the GC file does not override it).
`goal_ready_value` is in the old units (stat points); the turn decider turns it into rating points (planner/turn.py).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from itertools import pairwise
from typing import Protocol

from umabot.policy.trainees.goals import GoalRace

# Stamina a CAREER race needs against career fields (not the end-game chart): by distance, rising through the career.
# Old bot: fitted to live 11-07 (Maruzensky, Grand Concert): ~130 Stamina passed the 1600 m and 1800 m goals and the
# Satsuki Sho, failed the 2400 m Derby four times; ~200 passed the Derby on 11-06. ASSUMPTION beyond those points.
CAREER_STAMINA_NEED = ((1200, 0.0), (1600, 90.0), (2000, 180.0), (2400, 380.0), (3200, 600.0))
CAREER_STAMINA_RAMP = ((0, 0.8), (72, 1.2))

# PROVISIONAL (old bot): fitted to the simulator's completed Grand Concert careers ([Hot☆Summer Night] Maruzensky,
# 3-star, live deck); live has never failed the Futurity or the Satsuki Sho. (turn, need). Sim careers that failed an
# early goal race had Power 145 / Speed 245 before the Futurity against 199 / 274 for those that passed (11-09).
CAREER_STAT_NEED: dict[str, tuple[tuple[int, float], ...]] = {
    "power": ((1, 90.0), (12, 130.0), (23, 195.0), (31, 255.0), (34, 285.0), (48, 300.0)),
    "speed": ((1, 150.0), (12, 220.0), (23, 285.0), (31, 330.0), (34, 370.0), (48, 400.0)),
}
GOAL_STATS = ("stamina", "speed", "power")
UNKNOWN_DISTANCE = 2000  # metres; the old bot's default for a race of unknown distance


class GoalReadyWeights(Protocol):
    """A scenario's `scorer.goal_ready` config."""

    @property
    def stamina_weight(self) -> float: ...  # extra value per Stamina point short of the floor (stat points)

    @property
    def stamina_turns(self) -> int: ...  # look this many turns ahead; the need ramps from half to all of it

    @property
    def stamina_margin(self) -> float: ...  # aim this far above the fitted need (it is an estimate)

    @property
    def speed_weight(self) -> float: ...

    @property
    def power_weight(self) -> float: ...

    @property
    def stat_turns(self) -> int: ...  # Speed / Power window and ramp length

    @property
    def stat_margin(self) -> float: ...  # margin above CAREER_STAT_NEED

    @property
    def escalate(self) -> float: ...  # the weight times (1 + this x the share of the floor still missing)

    @property
    def style_scale(self) -> Mapping[str, Mapping[str, float]]: ...  # stat -> running style -> floor multiplier

    @property
    def power_beats_rainbow_rule(self) -> Sequence[str]: ...  # styles whose Power under its floor trains anyway


def _interp(x: float, pts: Sequence[tuple[float, float]]) -> float:
    if x <= pts[0][0]:
        return pts[0][1]
    for (x0, y0), (x1, y1) in pairwise(pts):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return pts[-1][1]


def career_stamina_need(distance: int | None, turn: float) -> float:
    return _interp(distance or UNKNOWN_DISTANCE, CAREER_STAMINA_NEED) * _interp(turn or 0, CAREER_STAMINA_RAMP)


def career_stat_need(stat: str, turn: float) -> float | None:
    """Speed/Power a placing goal race on this turn needs; None for any other stat."""
    pts = CAREER_STAT_NEED.get(stat)
    return None if pts is None else _interp(turn or 0, pts)


def goal_floor(
    turn: int, races: Sequence[GoalRace], need_of: Callable[[GoalRace], float | None], turns: int, margin: float
) -> float | None:
    """Max over placing goal races within `turns` ahead of need_of(race) * margin, ramping from half the need
    (`turns` ahead) to all of it (race day). None: no such race ahead."""
    h = max(1, int(turns))
    best: float | None = None
    for g in races:
        if g.place <= 0:  # only goal races that need a placing
            continue
        ahead = g.turn - turn
        if ahead < 0 or ahead > h:
            continue
        need = need_of(g)
        if need is None:
            continue
        floor = need * margin * (1.0 - 0.5 * ahead / h)
        best = floor if best is None else max(best, floor)
    return best


def goal_stamina_floor(turn: int, races: Sequence[GoalRace], w: GoalReadyWeights) -> float | None:
    """Stamina wanted now for the next placing goal race (old live 11-07: Maruzensky went into the 2400 m Derby with
    134 Stamina and lost it four times; the career ended there). A race of unknown distance is skipped (ruling: the
    old bot left such races out of its goal list)."""

    def need(g: GoalRace) -> float | None:
        return None if g.distance is None else career_stamina_need(g.distance, g.turn)

    return goal_floor(turn, races, need, w.stamina_turns, w.stamina_margin)


def goal_stat_floor(stat: str, turn: int, races: Sequence[GoalRace], w: GoalReadyWeights) -> float | None:
    """Speed/Power wanted now for the placing goal races ahead (old 3.3.52: about 25% of simulated Grand Concert
    careers failed the Futurity, Satsuki Sho or Derby short of Power and Speed). The need is the race turn's."""
    return goal_floor(turn, races, lambda g: career_stat_need(stat, g.turn), w.stat_turns, w.stat_margin)


def floor_for(
    stat: str, turn: int, races: Sequence[GoalRace], w: GoalReadyWeights, style: str | None = None
) -> float | None:
    """The floor for `stat`, times the trainee's running style's `style_scale` (the needs above are fitted on a Front
    runner, Maruzensky; M7 weak trainees: the simulator's race model blocks Pace, Late and End runners short of Power
    far more, so their careers ended at the Derby and Kikuka Sho with the floors met)."""
    if stat == "stamina":
        floor = goal_stamina_floor(turn, races, w)
    elif stat in ("speed", "power"):
        floor = goal_stat_floor(stat, turn, races, w)
    else:
        return None
    if floor is None or not style:
        return floor
    return floor * w.style_scale.get(stat, {}).get(style.lower(), 1.0)


def weight_for(stat: str, w: GoalReadyWeights) -> float:
    return {"stamina": w.stamina_weight, "speed": w.speed_weight, "power": w.power_weight}.get(stat, 0.0)


def goal_ready_value(gain: float, cur: float, floor: float | None, weight: float, escalate: float) -> float:
    """The push for `gain` points toward `floor`, in stat points: the points that close the gap, times the weight,
    times (1 + escalate x the share missing). Old live 11-08: a flat weight lost to Wit's +5 energy every turn,
    37 Wit trainings to 0 Stamina, Derby lost again at Stamina 116."""
    if not weight or floor is None or gain <= 0 or cur >= floor:
        return 0.0
    short = (floor - cur) / floor
    return min(gain, floor - cur) * weight * (1.0 + escalate * short)
