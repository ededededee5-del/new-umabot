"""What every flow shares: the per-turn scratch, the context a flow is handed, and the pause helpers.

A flow is stateless between calls; what it must remember within a turn lives in `TurnScratch`, what it must remember
across turns in the `MemoryStore`. A flow never guesses: when the screen isn't what it expects it calls `pause`.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import NoReturn, Protocol

from umabot.core.config import CareerConfig
from umabot.core.state import FacilityRead, TurnState
from umabot.navigation.graph import ScreenGraph, Tap
from umabot.navigation.navigator import Observation, PauseRequested
from umabot.policy.decisions import DecisionLog
from umabot.policy.memory import MemoryStore
from umabot.policy.readers import CareerReaders
from umabot.policy.scenarios.base import ScenarioPolicy
from umabot.policy.trainees.plan import TraineePlan
from umabot.policy.types import TurnDecision
from umabot.supervisor.bot import BotContext, Step
from umabot.telemetry.anomaly import save_anomaly


@dataclass
class TurnScratch:
    """What the flows know about the turn in progress; a new one starts whenever the turn changes."""

    turn: int
    state: TurnState | None = None
    scans: dict[str, FacilityRead] = field(default_factory=dict)
    decision: TurnDecision | None = None
    failures: Counter[str] = field(default_factory=Counter)  # recoveries per edge this turn
    race_entered: bool = False
    fan_checked: bool = False
    race_backouts: int = 0  # Back taps on the race list this turn (a second one would loop: the flow pauses)
    race_names: dict[int, str] = field(default_factory=dict)  # race row (1-based) -> its banner title, as read
    name_unsure: int = 0  # banner title reads refused in a row
    no_recreation: bool = False
    expect: str | None = None  # the facility just selected (the reader checks the banner says so)
    unsure: int = 0  # facility reads refused in a row
    unreadable: set[str] = field(default_factory=set)  # facilities whose screen read failed; packets crossed them
    effects_shown: bool = False  # the event's Effects button was tapped this turn (Task 10)
    skip_taps: int = 0  # Skip taps this turn (off -> x1 -> x2; two at most)
    quick_tapped: bool = False
    default_choices: int = 0  # event choices taken by default this turn (repeats alternate top and last row)
    steps: int = 0  # policy steps this turn (too many = stuck: MAX_STEPS_PER_TURN)
    # M4.1 Task 12: concerts and the end of the career
    concert: bool = False  # a concert was started this turn: the next result screen may be its banner
    concert_counted: bool = False  # that banner has been read and counted
    end_logged: bool = False  # the Career complete gate decision is written
    rank_unsure: int = 0  # Career Rank reads refused in a row
    rewards_holds: int = 0  # looks at a REWARDS page with no Next yet, held, since the last tap
    # M4.2: Grand Concert lessons
    lessons_opened: set[str] = field(default_factory=set)  # where Lessons was opened this turn: turn, concert, end
    lesson_pick: PendingLesson | None = None  # the card tapped, until its Learn confirm is answered
    lesson_learning: PendingLesson | None = None  # the card confirmed: the next Lessons screen must show its `left`
    lesson_abort: str | None = None  # a Learn confirm was cancelled for this: pause on the next look
    lessons_learned: int = 0  # Learns confirmed this turn
    lesson_unsure: int = 0  # Lessons reads refused (or totals not yet as expected) in a row
    # M4.3: skills
    skills_opened: set[str] = field(default_factory=set)  # where the skill list was opened this turn: turn, end
    skill_visit: SkillVisit | None = None  # the visit in progress (None: the list wasn't opened by a flow)
    # the lost-goal-race retry (old UmaBot decide/races.py race_result): alarm clocks spent on this turn's race
    goal_retries: int = 0
    retry_noted: int = 0  # retries whose next placing screen was kept (race.py note_retry_outcome)
    # Recreation's partner picker: taps per row this turn (a row that ignores two is given up), reads refused in a row
    picker_taps: Counter[int] = field(default_factory=Counter)
    picker_unsure: int = 0


@dataclass(frozen=True)
class PendingTick:
    """The '+' SkillsFlow tapped: the points must drop by `cost` and the row show as ticked."""

    name: str
    cost: int
    points: int  # the points before the tap


@dataclass
class SkillVisit:
    """One visit to the skill list (SkillsFlow): read it all going down, plan, tick going up, Learn, verify, Back."""

    where: str  # turn | end: who opened it
    phase: str = "rewind"  # rewind | scan | buy | confirming | learning | done
    offers: dict[str, int] = field(default_factory=dict)  # name -> the cost its row showed
    owned: set[str] = field(default_factory=set)  # names shown learned
    scrolls: int = 0  # drags down while scanning
    ups: int = 0  # drags up while rewinding, then while buying
    want: dict[str, float] = field(default_factory=dict)  # the plan: name -> value (rating points)
    ticked: dict[str, int] = field(default_factory=dict)  # ticked this round and verified: name -> cost
    round_points: int | None = None  # the points before this round's first tick
    pending: PendingTick | None = None
    tick_misses: Counter[str] = field(default_factory=Counter)
    confirm_points: int | None = None  # the points the list showed when Confirm was tapped (the Learn's result)
    points: int | None = None  # the last points read this visit (a scroll leaves them as they are)
    bought: list[str] = field(default_factory=list)  # learned this visit (verified)
    unsure: int = 0  # list reads refused (or a Learn not yet shown) in a row
    abort: str | None = None  # a confirm was cancelled for this: pause on the next look


@dataclass(frozen=True)
class PendingLesson:
    """The card LessonsFlow tapped: its confirm must name it and show these points left over."""

    index: int
    name: str
    song: bool
    left: dict[str, int]


@dataclass
class FlowContext:
    ctx: BotContext
    store: MemoryStore
    scratch: TurnScratch
    readers: CareerReaders
    decisions: DecisionLog
    plan: TraineePlan
    scenario: ScenarioPolicy
    cfg: CareerConfig
    graph: ScreenGraph
    run_dir: Path
    log: Callable[[str], None]


class Flow(Protocol):
    def step(self, obs: Observation, fx: FlowContext) -> Step: ...


def pause_at(run_dir: Path, obs: Observation, reason: str) -> NoReturn:
    """Save the frame and stop: the bot pauses, notifies the owner and exits."""
    raise PauseRequested(reason, save_anomaly(run_dir, obs.frame, "policy"))


def pause(fx: FlowContext, obs: Observation, reason: str) -> NoReturn:
    pause_at(fx.run_dir, obs, reason)


def first_present(fx: FlowContext, obs: Observation, edge_ids: Sequence[str]) -> str:
    """The first of these graph edges whose tapped template is on the frame; none -> pause."""
    for edge_id in edge_ids:
        action = fx.graph.edge(edge_id).action
        if isinstance(action, Tap) and action.template is not None and fx.readers.has(obs.frame, action.template):
            return edge_id
    pause(fx, obs, f"none of {', '.join(edge_ids)} is on screen")
