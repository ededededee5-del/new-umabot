"""What the dailies flows share: their context, the flow protocol and the pause.

A flow looks at one settled observation and names the next `Step`, or None once its part of the day is done; the
`DailyPolicy` then hands the screen to the next flow. A flow never guesses: a screen or dialog it has no step for, a
read it can't make or a count past its cap saves the frame and pauses (CLAUDE.md: unsure means stop).

The screen order is the owner's live walk-through of 2026-11-21 (datasets/dailies-20261121, summarised in the plan).
No reference bot's code is used (the plan pointed at Umaplay's team_trials.py and daily_race.py; uma_ref was not
restored after the 2026-11-24 wipe, so nothing was read or copied from it).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import NoReturn, Protocol

from umabot.core.config import DailiesConfig
from umabot.device.port import Frame
from umabot.navigation.navigator import Observation, PauseRequested
from umabot.supervisor.bot import BotContext, Step
from umabot.telemetry.anomaly import save_anomaly

MAX_UNSURE = 3  # reads refused in a row (a tab or button mid-animation) before the flow pauses
UNSURE_WAIT_S = 0.5


@dataclass
class DailyContext:
    cfg: DailiesConfig
    has: Callable[[Frame, str], bool]  # is this template on the frame?
    count: Callable[[Frame, str], int]  # how many times (Items Selected's empty item slots)
    runner_name: Callable[[Frame], str]  # Runner Selection's selected veteran (readers/runner.py; Unsure)
    mission_tab: Callable[[Frame], str]  # the selected mission tab (readers/missions.py; Unsure)
    collect_enabled: Callable[[Frame], bool]  # Collect All green, not greyed (readers/missions.py; Unsure)
    run_dir: Path
    log: Callable[[str], None] = print
    ctx: BotContext | None = None  # this look's context (the dialog this run opened), set by the policy


class DailyFlow(Protocol):
    name: str

    def step(self, obs: Observation, dx: DailyContext) -> Step | None: ...


def pause(dx: DailyContext, obs: Observation, reason: str) -> NoReturn:
    """Save the frame and stop: the bot pauses, notifies the owner and exits."""
    raise PauseRequested(reason, save_anomaly(dx.run_dir, obs.frame, "dailies"))


def opened(dx: DailyContext) -> str | None:
    """The dialog this run opened and hasn't closed (only such a dialog ever reaches a flow)."""
    return None if dx.ctx is None else dx.ctx.opened


ITEM_SLOT_EMPTY = "item_slot_empty"
ITEM_SLOTS = 2  # Items Selected shows two item slots; both must be empty (no item is ever used)


def items_left_empty(obs: Observation, dx: DailyContext) -> bool:
    """Items Selected with both item slots empty: the only state the bot confirms it in."""
    return dx.count(obs.frame, ITEM_SLOT_EMPTY) == ITEM_SLOTS
