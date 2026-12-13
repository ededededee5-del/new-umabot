"""The bot loop (plan M3 Task 10; calls 6, 12 and 15; Review Focus 3 and 5).

A `Policy` looks at each settled observation and names the next `Step`: go to a screen, run one graph edge, confirm or
cancel the dialog this run opened, hold, or finish. The `Bot` carries each step out through the navigator only, sends
every navigation failure and every lost game to the recovery ladder, and keeps the run DB and the heartbeat:

- Per-turn records (call 12). On the Career turn screen the turn is read, and `seen` is written once per turn. A `Do`
  of a commit edge, or of an edge that opens a commit dialog, writes `intended` before its input; `done` follows once
  the input verifiably landed (the commit edge arrived, the confirm reached one of its screens, or the game moved on to
  the next turn). A `Cancel` withdraws the intent: the turn is `seen` again. The first turn after a start, and after a
  game restart, goes through `reconcile`: a turn that is neither the stored one nor the next pauses ("turn mismatch",
  Review Focus 5) with nothing written. A turn that can't be read MAX_TURN_UNSURE times running, or reads lower than
  one already seen this run (a turn never goes back), pauses ("turn unreadable"). Never a guess.
- Exits (call 6): the policy is done -> OK. A pause -> PAUSED, with the frame saved and the owner notified: recovery
  gave up (`Paused`, already notified by Recovery), a carat dialog (`CaratPause`), a stop dialog or a checkbox that
  won't untick (`PauseRequested`), an unreadable or mismatched turn, or a screen with no way on that this policy can
  take (an event choice in M3). The owner moved the mouse -> OWNER; the stop key -> STOPPED. The watchdog restarts
  none of these.
- The heartbeat moves with the main loop: from every navigator tick and every hold slice, at most once a second
  (BEAT_EVERY_S; the watchdog's hang_s is 90 s). The stop key is checked on every tick; the pause key holds the bot
  between steps and nothing is sent until it is pressed again.
- `LiveFault` (Task 12's live checks): `closed` closes the game through the lifecycle at its times (never while
  recovering); `hang` stops the main loop for good, so the heartbeat thread keeps reporting alive but never progress,
  which is the watchdog's cue.

Safety: no input but the navigator's, plus `ensure_unticked`'s tap on the "Do not show again" box through the same
Actor (a carat on screen refuses it: Escape, frame saved, pause). Commits run only on a policy's explicit `Do` or
`Confirm`; `Go` never commits (call 7). A dialog this run didn't open is the navigator's to cancel.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, NoReturn, Protocol, assert_never

from umabot.core.state import TurnState
from umabot.device.port import (
    Frame,
    GameLifecycle,
    GameUnavailable,
    InputDropped,
    InputInterrupted,
    InputUncertain,
    OwnerActivity,
    StopRequested,
)
from umabot.navigation.carat_guard import CaratBlocked
from umabot.navigation.dialogs import checkbox_ticked, ensure_unticked
from umabot.navigation.graph import Edge
from umabot.navigation.navigator import CaratPause, NavError, Navigator, Observation, PauseRequested, Perception
from umabot.perception.classify.screens import Screen
from umabot.perception.readers.base import Unsure
from umabot.supervisor.codes import ExitCode
from umabot.supervisor.loopwatch import LoopWatch
from umabot.supervisor.notify import Notifier
from umabot.supervisor.recovery import Paused, Recovery
from umabot.telemetry.anomaly import save_anomaly
from umabot.telemetry.rundb import RACE_DAY, ResumeKind, RunDb, reconcile

MAX_TURN_UNSURE = 3  # unreadable turn-screen reads in a row before the bot pauses
# E5: what a policy's misread stop says (the loop's NEVER_RESUME misread words), and what it must never be near
MISREAD_WORDS = ("unreadable", "could not be read", "not understood", "unsure", "read '", "misread")
NEVER_RETRY_WORDS = ("carat", "confirm", "learn", "spend", "price")


def is_misread(reason: str) -> bool:
    """A policy stop for a number or label it couldn't read (E5), and nothing near a confirm or a carat."""
    low = reason.lower()
    return any(w in low for w in MISREAD_WORDS) and not any(w in low for w in NEVER_RETRY_WORDS)


BEAT_EVERY_S = 1.0  # main-loop progress is written at most this often, seconds
SLICE_S = 1.0  # longest sleep (hold, pause key, hang) between checks of the stop key, the fault clock and the beat, s
TURN_RANGE = (1, 78)  # a Career has at most 78 turns
# An input that reached the input plugin with no reply may still run: mainthread.rs gives a tap up to 4 s to start,
# its release another 4 s, and a virtual-mouse tap up to 3 s more. Wait that out before looking again, so a
# decision is never made on a screen the late input is about to change (overnight review 2026-11-26).
UNCERTAIN_WAIT_S = 12.0
CARAT_BODY = "A carat dialog was on screen. It was dismissed with Escape; nothing was tapped."

# --- steps ------------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Go:
    """Walk the graph to `target` over non-commit edges."""

    target: Screen


@dataclass(frozen=True)
class Do:
    """Run one graph edge (commit edges included: the policy asked for it explicitly)."""

    edge_id: str


@dataclass(frozen=True)
class Confirm:
    """Confirm the commit dialog this run opened. `tick`: its checkbox ticked instead of unticked (only a dialog whose
    registry entry has a checkbox; the Auto-Select "Include guests" when borrowing a guest legacy, 2026-11-16)."""

    tick: bool = False


@dataclass(frozen=True)
class Cancel:
    """Cancel the dialog on screen (Escape)."""


@dataclass(frozen=True)
class Hold:
    """Send nothing for `seconds`, then look again."""

    seconds: float

    def __post_init__(self) -> None:
        if not 0 <= self.seconds < float("inf"):
            raise ValueError(f"hold needs 0 or more seconds, not {self.seconds}")


@dataclass(frozen=True)
class Done:
    """The policy has nothing left to do: the bot exits OK."""


Step = Go | Do | Confirm | Cancel | Hold | Done


@dataclass(frozen=True)
class BotContext:
    career_id: str
    turn: int | None  # the last turn read (None before the first)
    resume: ResumeKind | None  # how the first turn reconciled with the run DB (None before it was read)
    opened: str | None  # the dialog this run opened and hasn't closed (the navigator's `opened`)
    state: TurnState | None = None  # the turn screen read on this observation's frame (None: not a turn screen)
    recovered: str | None = None  # "<NavError kind>:<edge id or step>" when the previous step ended in recovery


class Policy(Protocol):
    def next(self, obs: Observation, ctx: BotContext) -> Step: ...


# --- M3's policies ----------------------------------------------------------------------------------------------------


class HoldPolicy:
    """`umabot run` in M3: go to the Career turn screen and hold there (M4 replaces it with the career policy)."""

    def __init__(self, poll_s: float = 2.0) -> None:
        self.poll_s = poll_s

    def next(self, obs: Observation, ctx: BotContext) -> Step:
        if obs.dialog is None and obs.screen is Screen.CAREER_TURN:
            return Hold(self.poll_s)
        return Go(Screen.CAREER_TURN)


class GoPolicy:
    """`umabot nav SCREEN`: go there, then finish."""

    def __init__(self, target: Screen) -> None:
        self.target = target

    def next(self, obs: Observation, ctx: BotContext) -> Step:
        if obs.dialog is None and obs.screen is self.target:
            return Done()
        return Go(self.target)


TOUR_STOPS = (Screen.TRAINING_PREVIEW, Screen.SKILL_LIST, Screen.RACE_LIST, Screen.LESSONS)


class TourPolicy:
    """`umabot tour` (call 15): exercises navigation live without spending a turn. Each round goes to each stop and
    back to the turn screen, then runs each dialog edge (Rest, Recreation) and cancels the dialog it opened; the bot
    reads (and, when ticked, unticks) the "Do not show again" box on arrival and logs it. Never a commit. Done after
    `rounds` rounds; 0 = until stopped."""

    repeats_by_design = True  # its rounds go back and forth between the same screens on purpose: not a loop (S8)

    def __init__(
        self,
        stops: tuple[Screen, ...] = TOUR_STOPS,
        dialogs: tuple[str, ...] = ("rest", "recreation"),
        rounds: int = 1,
        log: Callable[[str], None] = print,
    ) -> None:
        if rounds < 0:
            raise ValueError("rounds must be 0 (until stopped) or more")
        self.stops = stops
        self.dialogs = dialogs
        self.rounds = rounds
        self.log = log
        self.done_rounds = 0
        self._plan: list[Step] = []
        for s in stops:
            self._plan += [Go(s), Go(Screen.CAREER_TURN)]
        for d in dialogs:
            self._plan += [Do(d), Cancel()]
        self._i = 0
        self._sent: str | None = None  # the dialog edge just sent: the next look decides its Cancel

    def locked(self, target: Screen) -> None:
        """The way to this stop is padlocked (Races before Make Debut, lessons before turn 5): skip it this round."""
        item = self._plan[self._i] if self._i < len(self._plan) else None
        if isinstance(item, Go) and item.target is target:
            self._i += 2  # the stop and the way back to the turn screen
        self.log(f"tour: {target.value} is locked; skipped this round")

    def next(self, obs: Observation, ctx: BotContext) -> Step:
        while True:
            if self._i >= len(self._plan):
                self.done_rounds += 1
                self.log(f"tour: round {self.done_rounds} done")
                if not self._plan or (self.rounds and self.done_rounds >= self.rounds):
                    return Done()
                self._i = 0
            item = self._plan[self._i]
            if isinstance(item, Go):
                if obs.dialog is None and obs.screen is item.target:
                    self._i += 1
                    continue
                return item
            if isinstance(item, Do):
                if self._sent is not None:  # sent; whatever came of it, its Cancel is next
                    self._i += 1
                    continue
                if obs.dialog is not None or obs.screen is not Screen.CAREER_TURN:
                    return Go(Screen.CAREER_TURN)
                self._sent = item.edge_id
                return item
            self._i += 1  # Cancel
            sent, self._sent = self._sent, None
            if ctx.opened is not None:
                return Cancel()
            self.log(f"tour: {sent} opened no dialog; nothing to cancel")


# --- live faults ------------------------------------------------------------------------------------------------------

FaultKind = Literal["closed", "hang"]
_FAULT = re.compile(r"(closed|hang)@(\d+(?:\.\d+)?)(?:/(\d+(?:\.\d+)?))?")


@dataclass(frozen=True)
class LiveFault:
    """A fault injected into a live run (Task 12): `closed` closes the game at `at_s` (then every `every_s`), `hang`
    stops the main loop at `at_s`. Seconds count from the bot's start."""

    kind: FaultKind
    at_s: float
    every_s: float | None = None

    def __post_init__(self) -> None:
        if self.kind not in ("closed", "hang"):
            raise ValueError(f"fault kind must be closed or hang, not {self.kind!r}")
        if not 0 <= self.at_s < float("inf"):
            raise ValueError(f"fault time must be 0 s or later, not {self.at_s}")
        if self.every_s is not None and not 0 < self.every_s < float("inf"):
            raise ValueError(f"fault repeat must be more than 0 s, not {self.every_s}")
        if self.kind == "hang" and self.every_s is not None:
            raise ValueError("a hang never returns, so it can't repeat")

    @classmethod
    def parse(cls, text: str) -> LiveFault:
        """`closed@40`, `closed@1800/1800`, `hang@30`."""
        m = _FAULT.fullmatch(text.strip())
        if m is None:
            raise ValueError(f"expected KIND@SECONDS[/REPEAT_SECONDS] with KIND closed or hang, not {text!r}")
        kind: FaultKind = "closed" if m.group(1) == "closed" else "hang"
        return cls(kind, float(m.group(2)), float(m.group(3)) if m.group(3) else None)


# --- the bot ----------------------------------------------------------------------------------------------------------


class Beats(Protocol):
    """The main-loop side of the heartbeat (`Heartbeat.beat`)."""

    def beat(self, screen: str, turn: int | None, note: str = "") -> None: ...


def _where(obs: Observation) -> str:
    return obs.dialog.id if obs.dialog is not None else obs.screen.value


def _describe(step: Step) -> str:
    if isinstance(step, Go):
        return f"go {step.target.value}"
    if isinstance(step, Do):
        return f"do {step.edge_id}"
    if isinstance(step, Hold):
        return f"hold {step.seconds:g} s"
    return type(step).__name__.lower()


class Bot:
    def __init__(
        self,
        nav: Navigator,
        recovery: Recovery,
        perception: Perception,
        db: RunDb,
        heartbeat: Beats,
        notifier: Notifier,
        policy: Policy,
        lifecycle: GameLifecycle,
        run_id: str,
        run_dir: Path,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        log: Callable[[str], None] = print,
        fault: LiveFault | None = None,
        stopped: Callable[[], bool] = lambda: False,
        paused: Callable[[], bool] = lambda: False,
        note: str = "",
        career_run: bool = True,
    ) -> None:
        self.nav = nav
        self.recovery = recovery
        self.perception = perception
        self.db = db
        self.heartbeat = heartbeat
        self.notifier = notifier
        self.policy = policy
        self.lifecycle = lifecycle
        self.run_id = run_id
        self.run_dir = Path(run_dir)
        self.clock = clock
        self.sleep = sleep
        self.log = log
        self.fault = fault
        self.stopped = stopped  # the stop key (F9)
        self.paused = paused  # the pause key (F8)
        self.note = note  # written on a new career row (which command started it)
        # False for a run that is no career (the dailies): it keeps a row of its own for its events, never resumes or
        # ends a career, and ends its own row on exit, so `run --resume` never takes it for one (M7 review S1)
        self.career_run = career_run
        self.career = ""
        self.turn: int | None = None
        self.resume: ResumeKind | None = None
        self.pause_reason: str | None = None  # why the bot exited PAUSED ("carat" for a carat dialog)
        self._seen_turn: int | None = None  # the turn this run last wrote `seen` for (or found already written)
        self._reseen = False  # an intent was cancelled: write `seen` again for the turn
        self._reconcile = True  # the next turn read goes through reconcile (start, game restart)
        self._race_armed = True  # the next race-day screen is a new race day (re-armed by a turn or race result)
        self._unsure = 0
        self._state: TurnState | None = None  # the turn screen read on the current observation
        self._recovered: str | None = None  # how the last step ended in recovery, for the next policy call
        self._intent: tuple[int, str] | None = None  # (turn, action) written `intended`, not yet done or cancelled
        self._screen = ""
        self._beat_t: float | None = None
        self._recovering = False
        self._t0 = 0.0
        self._next_fault: float | None = None
        self._faults = 0
        self._dialog_obs: Observation | None = None
        self._loops = LoopWatch()  # S8: the same cycle of steps between screens, nothing changing
        self._looped = 0  # loops caught since the last real change (the first is backed out of)
        self._loop_turn: int | None = None  # the turn the loop watch was last reset on
        self.misread_retry = False  # E5 (safety.misread_retry_once): one fresh look before a misread stop
        self.misread_settle_s = 1.0  # E5: the settle before that look, seconds
        self._misread_retried: str | None = None  # the misread retried since the last real change (once each)

    # --- public ------------------------------------------------------------------------------------------------------

    def run(self, resume: bool) -> ExitCode:
        """Play the policy until it is done or the bot must stop; the exit code says why (call 6)."""
        self._t0 = self.clock()
        self._next_fault = None if self.fault is None else self._t0 + self.fault.at_s
        career = self.db.current_career() if resume and self.career_run else None
        if not self.career_run:
            career = self.db.open_career(self.note)
            self.log(f"bot: {self.note or 'this'} run is no career: row {career} (open careers left as they are)")
        elif career is None:
            career = self.db.open_career(self.note)
            self.log(f"bot: career {career}: new" + (" (nothing to resume)" if resume else ""))
            stale = self.db.close_other_careers(career)
            if stale:  # left open by starts that paused before turn 1 (live 2026-11-17: they blocked loop --resume)
                self.log(f"bot: ended {len(stale)} stale open career(s): {', '.join(stale)}")
        else:
            self.log(f"bot: career {career}: resuming")
        self.career = career
        policy = type(self.policy).__name__
        fault = None if self.fault is None else f"{self.fault.kind}@{self.fault.at_s:g}"
        self.db.event(self.run_id, "start", {"career": career, "resume": resume, "policy": policy, "fault": fault})
        try:
            code = self._exits()
        finally:
            if not self.career_run:
                self.db.end_career(career)
        self.db.event(self.run_id, "exit", {"code": code.name, "reason": self.pause_reason})
        self.log(f"bot: exit {code.name} ({int(code)})" + (f": {self.pause_reason}" if self.pause_reason else ""))
        return code

    def on_tick(self, obs: Observation | None) -> None:
        """The navigator's tick (every poll, also while recovering): stop key, heartbeat, recovery's warning clock and
        the live fault."""
        self._check_stop()
        if obs is not None:
            self._screen = obs.screen.value
        self._beat()
        self.recovery.tick()
        self._fault_tick()

    def recovery_beat(self) -> None:
        """Recovery's `beat` (at least every beat_every_s through its waits: the game window, a backoff of up to
        480 s, a boot): the stop key, and the heartbeat ("recovering")."""
        self._check_stop()
        self.heartbeat.beat("recovering", None)

    # --- exits -------------------------------------------------------------------------------------------------------

    def _exits(self) -> ExitCode:
        try:
            self._loop()
            return ExitCode.OK
        except Paused as e:  # recovery gave up: it saved the frame, wrote the event and notified
            self.pause_reason = e.reason
            return ExitCode.PAUSED
        except (CaratPause, CaratBlocked) as e:  # before StopRequested: both are stops
            frame = e.frame if isinstance(e, CaratPause) else None
            self._notify_pause("carat", CARAT_BODY, frame, str(e))
            return ExitCode.PAUSED
        except PauseRequested as e:
            self._notify_pause(e.reason, e.reason, e.frame, "")
            return ExitCode.PAUSED
        except OwnerActivity as e:
            self.log(f"bot: {e}")
            return ExitCode.OWNER
        except StopRequested as e:
            self.log(f"bot: stopped ({e})")
            return ExitCode.STOPPED

    def _notify_pause(self, reason: str, body: str, frame: Path | None, detail: str) -> None:
        self.pause_reason = reason
        self.db.event(
            self.run_id, "pause", {"reason": reason, "detail": detail, "frame": str(frame) if frame else None}
        )
        resume = "\nResume with: umabot run --resume"
        self.notifier.notify("Umabot paused", body + (f"\nframe: {frame}" if frame else "") + resume, "pause")
        self.log(f"bot: paused: {body}" + (f" (frame {frame})" if frame else ""))

    def _pause_now(self, reason: str, obs: Observation | None) -> NoReturn:
        path = save_anomaly(self.run_dir, obs.frame, "pause") if obs is not None else None
        raise PauseRequested(reason, path)

    # --- the loop ----------------------------------------------------------------------------------------------------

    def _loop(self) -> None:
        obs: Observation | None = None
        while True:
            self._between_steps()
            if obs is None:
                obs = self._safely(self.nav.observe)
            self._screen = obs.screen.value
            self._note_race_day(obs)
            if not self._record(obs):
                obs = None  # the turn couldn't be read: look again
                continue
            recovered, self._recovered = self._recovered, None  # said once: to the policy that sent the step
            ctx = BotContext(self.career, self.turn, self.resume, self.nav.opened, self._state, recovered)
            try:
                step = self.policy.next(obs, ctx)
            except PauseRequested as e:
                if not self._retry_misread(e, obs):
                    raise
                obs = None  # look again on a fresh frame
                continue
            if isinstance(step, Done):
                self.log("bot: the policy is done")
                return
            if self._loop_caught(step, obs):
                obs = self._recover(
                    NavError("no_effect", obs, "the same steps between screens, nothing changing"), "loop"
                )
                continue
            self.log(f"bot: {_describe(step)} (on {_where(obs)})")
            obs = self._step(step, obs)

    def _progress(self) -> None:
        """Something changed for real (a commit, a new turn): any cycle so far was not a loop."""
        self._loops.reset()
        self._looped = 0
        self._misread_retried = None

    def _retry_misread(self, e: PauseRequested, obs: Observation) -> bool:
        """E5, behind `safety.misread_retry_once` (off by default): True when this misread stop gets its one more look
        (logged, written to the run DB, the settle slept); False = stop as before. Never on a dialog (a confirm or a
        carat cost is on screen), never for a stop near carats, and once per misread until something really changes."""
        if not self.misread_retry or obs.dialog is not None or not is_misread(e.reason):
            return False
        key = re.sub(r"\d+", "#", e.reason)
        if self._misread_retried == key:
            return False
        self._misread_retried = key
        self.db.event(self.run_id, "misread_retry", {"reason": e.reason, "screen": obs.screen.value})
        self.log(f"bot: misread ({e.reason}): one more look after {self.misread_settle_s:g} s")
        self._hold(self.misread_settle_s)
        return True

    def _loop_caught(self, step: Step, obs: Observation) -> bool:
        """S8: True when `step` completes a loop for the first time since the last real change (recovery backs out of
        it); the second time it pauses. A new turn, a commit or a confirm is a real change."""
        if self.turn != self._loop_turn:
            self._loop_turn = self.turn
            self._progress()
        if isinstance(step, Hold) or getattr(self.policy, "repeats_by_design", False):
            return False
        if isinstance(step, Confirm) or (isinstance(step, Do) and self._commits_edge(step.edge_id)):
            self._progress()
            return False
        cycle = self._loops.add((_where(obs), _describe(step)))
        if cycle is None:
            return False
        self._looped += 1
        self._loops.reset()
        what = " -> ".join(f"{screen}: {asked}" for screen, asked in cycle)
        if self._looped == 1:
            self.log(f"bot: loop: {what}, {self._loops.repeats} times with nothing changing; backing out once")
            return True
        self.log(f"bot: loop again: {what}; pausing")
        self._pause_now(f"loop: {what} keeps repeating after backing out", obs)

    def _step(self, step: Go | Do | Confirm | Cancel | Hold, obs: Observation) -> Observation | None:
        """One step. An input that did not go out as decided (InputInterrupted) is never sent again another way: the
        bot looks at the screen again (after the plugin's longest delay, if it may still land) and decides again."""
        try:
            return self._step_once(step, obs)
        except InputUncertain as e:
            self.log(f"bot: {e}; waiting {UNCERTAIN_WAIT_S:g} s, then looking again (never sent twice)")
            self._hold(UNCERTAIN_WAIT_S)
            return None
        except InputDropped as e:
            self.log(f"bot: {e} (not sent); looking again")
            return None
        except InputInterrupted as e:
            self.log(f"bot: {e}; looking again")
            return None

    def _step_once(self, step: Go | Do | Confirm | Cancel | Hold, obs: Observation) -> Observation | None:
        if isinstance(step, Hold):
            self._hold(step.seconds)
            return None
        if isinstance(step, Go):
            return self._go(step.target, obs)
        if isinstance(step, Do):
            return self._do(step.edge_id, obs)
        if isinstance(step, Confirm):
            return self._confirm(obs, step.tick)
        if isinstance(step, Cancel):
            return self._cancel(obs)
        assert_never(step)

    def _go(self, target: Screen, obs: Observation) -> Observation | None:
        """A Go. A padlocked button on the way is the game's rule, not a fault: a policy with `locked(target)` is told
        and decides again on a fresh look; any other policy gets recovery's answer (a pause)."""
        self._check_way(obs, target)
        try:
            return self._arrived(self.nav.go(target))
        except NavError as e:
            locked = getattr(self.policy, "locked", None)
            if e.kind == "locked" and callable(locked):
                self.log(f"bot: {e}; the policy is told")
                locked(target)
                return None
            return self._recover(e, f"go_{target.value}")
        except GameUnavailable as e:
            return self._recover(e, f"go_{target.value}")

    def _arrived(self, obs: Observation) -> Observation:
        self.log(f"bot: on {_where(obs)}")
        return obs

    def _safely(self, fn: Callable[[], Observation]) -> Observation:
        try:
            return fn()
        except (NavError, GameUnavailable) as e:
            return self._recover(e, "observe")

    def _recover(self, err: NavError | GameUnavailable, where: str) -> Observation:
        """Recovery's answer to a failed step. `where` (the edge id, or the step) is kept for the policy's next look."""
        self._recovered = f"{err.kind if isinstance(err, NavError) else 'game_unavailable'}:{where}"
        self._recovering = True
        try:
            obs = self.recovery.recover(err)
        finally:
            self._recovering = False
        last = self.recovery.last
        if last is not None and last.restarted:
            self._reconcile = True
            self.log("bot: the game was restarted: the next turn screen is checked against the run DB")
        self.log(f"bot: recovered; on {_where(obs)}")
        return obs

    def _check_way(self, obs: Observation, target: Screen) -> None:
        """A Go from a screen with no way to the target (an event choice: only a commit leaves it) pauses at once:
        recovery can't change it, and climbing to a game restart would only come back to it."""
        graph = self.nav.graph
        if obs.dialog is not None or obs.screen is target or graph.path(obs.screen, target) is not None:
            return
        why = "needs a decision this policy can't make" if obs.screen in graph.needs_policy else "has no way there"
        self._pause_now(f"no way from {obs.screen.value} to {target.value}: {obs.screen.value} {why}", obs)

    # --- edges, confirm, cancel --------------------------------------------------------------------------------------

    def _commits_edge(self, edge_id: str) -> bool:
        """`_commits` by id; an edge the graph doesn't have is no commit here (the step's own handling reports it)."""
        try:
            return self._commits(self.nav.graph.edge(edge_id))
        except KeyError:
            return False

    def _commits(self, edge: Edge) -> bool:
        if edge.commit:
            return True
        if edge.opens is None:
            return False
        try:
            return self.nav.registry.get(edge.opens).kind == "commit"
        except KeyError:
            return True  # a dialog the registry doesn't know: keep the record as if it commits

    def _do(self, edge_id: str, seen: Observation | None = None) -> Observation:
        edge = self.nav.graph.edge(edge_id)
        if self._commits(edge):
            if self.turn is None:
                self.log(f"bot: {edge_id}: no turn read yet, so no intent row (a resume decides again from the screen)")
            else:
                self.db.intend(self.career, self.turn, edge_id)
                self._intent = (self.turn, edge_id)
                self.log(f"bot: turn {self.turn}: {edge_id} intended")
        try:
            out = self.nav.run(edge_id, seen)
        except NavError as e:
            if e.unsent and e.obs is not None:  # the screen moved on before the input: look again, nothing to recover
                self.log(f"bot: {edge_id} not sent: the screen is already {_where(e.obs)}")
                return e.obs
            return self._recover(e, edge_id)
        except GameUnavailable as e:
            return self._recover(e, edge_id)
        self.log(f"bot: {edge_id} arrived on {_where(out)}")
        if edge.commit:
            self._mark_done()
        spec = out.dialog
        if edge.opens is not None and spec is not None and spec.id == edge.opens and spec.checkbox == "untick":
            return self._untick(out)
        return out

    def _confirm(self, obs: Observation, tick: bool = False) -> Observation:
        try:
            out = self.nav.confirm(obs, tick=tick)
        except (NavError, GameUnavailable) as e:
            return self._recover(e, "confirm")
        self.log(f"bot: confirmed; on {_where(out)}")
        self._mark_done()
        return out

    def _cancel(self, obs: Observation) -> Observation:
        try:
            out = self.nav.cancel(obs)
        except (NavError, GameUnavailable) as e:
            return self._recover(e, "cancel")
        if self._intent is not None:
            turn, action = self._intent
            self.log(f"bot: turn {turn}: {action} cancelled; the turn is seen afresh")
            self._intent = None
            self._reseen = True
        return self._arrived(out)

    def _mark_done(self) -> None:
        if self._intent is None:
            return
        turn, action = self._intent
        self.db.done(self.career, turn, action)
        self.log(f"bot: turn {turn}: {action} done")
        self._intent = None

    # --- "Do not show again" -----------------------------------------------------------------------------------------

    def _untick(self, obs: Observation) -> Observation:
        """A dialog this run opened with a "Do not show again" box (fact D1): read it, log it, untick it when ticked.
        Still ticked or unreadable after two taps -> cancel and pause (the owner's settings must not change)."""
        spec = obs.dialog
        assert spec is not None
        state = checkbox_ticked(obs.frame, self.nav.lib)
        word = {True: "ticked", False: "unticked", None: "unreadable"}[state]
        self.db.event(self.run_id, "checkbox", {"dialog": spec.id, "ticked": state})
        self.log(f"bot: {spec.id}: 'Do not show again' is {word}")
        if state is not True:
            return obs
        self._dialog_obs = obs
        try:
            ok = ensure_unticked(self.nav.actor, self._dialog_frame, self.nav.lib, f"{spec.id}:checkbox")
        except CaratBlocked:
            self._carat(spec.id)
        except (NavError, GameUnavailable) as e:
            return self._recover(e, f"{spec.id}:checkbox")
        if not ok:
            self._checkbox_pause(spec.id)
        self.log(f"bot: {spec.id}: 'Do not show again' unticked")
        return self._dialog_obs

    def _dialog_frame(self) -> Frame:
        self._dialog_obs = self.nav.observe()
        return self._dialog_obs.frame

    def _carat(self, where: str) -> NoReturn:
        """A carat showed while the box was being unticked: Escape (never a click), save the frame, pause (call 3)."""
        frame = self._dialog_obs.frame if self._dialog_obs is not None else None
        try:
            if frame is None:
                frame = self.nav.device.frame()
            self.nav.actor.back("cancel carat")
        except GameUnavailable as e:
            self.log(f"bot: carat on {where}, Escape not sent: {e}")
        path = save_anomaly(self.run_dir, frame, "carat") if frame is not None else None
        raise CaratPause(f"a carat showed on {where}: dismissed with Escape, never tapped", path)

    def _checkbox_pause(self, where: str) -> NoReturn:
        path = save_anomaly(self.run_dir, self._dialog_obs.frame, "checkbox") if self._dialog_obs else None
        try:
            cur = self.nav.observe()
            if cur.dialog is not None:
                self.nav.cancel(cur)
        except (NavError, GameUnavailable) as e:
            self.log(f"bot: {where}: could not cancel it ({e})")
        raise PauseRequested(f"checkbox: 'Do not show again' still ticked or unreadable on {where} after 2 taps", path)

    # --- turns -------------------------------------------------------------------------------------------------------

    def _record(self, obs: Observation) -> bool:
        """On the Career turn screen: read the turn (the whole `TurnState` when the perception reads it) and keep the
        run DB. False when it couldn't be read."""
        self._state = None
        if obs.dialog is not None or obs.screen is not Screen.CAREER_TURN:
            return True
        lo, hi = TURN_RANGE
        state: TurnState | None = None
        try:
            if self.perception.turn_state is not None:
                state = self.perception.turn_state(obs.frame)
                turn = state.turn
            else:
                turn = self.perception.turn(obs.frame)
            if not lo <= turn <= hi:
                raise Unsure("turn", f"read {turn}, outside {lo}..{hi}")
            if not self._reconcile and self._seen_turn is not None and turn < self._seen_turn:
                raise Unsure("turn", f"read {turn} after turn {self._seen_turn}: a turn never goes back")
        except Unsure as e:
            self._unsure += 1
            self.log(f"bot: turn unsure ({self._unsure}/{MAX_TURN_UNSURE}): {e}")
            if self._unsure >= MAX_TURN_UNSURE:
                self._pause_now(f"turn unreadable: {e}", obs)
            return False
        self._unsure = 0
        self._note_turn(turn, obs, state)
        self._state = state
        return True

    def _note_race_day(self, obs: Observation) -> None:
        """Log each race day once: a goal-race turn shows no turn screen, so reconcile needs to know a turn went by.
        A visit to the race list and back is the same race day; a turn screen or a race result re-arms it."""
        if obs.dialog is not None:
            return
        # The paddock counts too: it is only ever reached to race, and a restart can come back past the race-day
        # screen (live 2026-11-14 turn 48: back on the race list, the race run, then "turn mismatch").
        if obs.screen in (Screen.RACE_DAY, Screen.PADDOCK):
            if self._race_armed:
                # before this run read a turn (a resume that landed past the turn screen, live 2026-11-16), the race
                # day follows the run DB's last stored turn: "after None" would count for none and read as a mismatch
                after = self.turn
                if after is None and (last := self.db.last(self.career)) is not None:
                    after = last.turn
                self.db.event(self.run_id, RACE_DAY, {"career": self.career, "after_turn": after})
                self._race_armed = False
                self.log(f"bot: race day after turn {after}")
        elif obs.screen in (Screen.CAREER_TURN, Screen.RACE_PLACING, Screen.RESULT):
            self._race_armed = True

    def _note_turn(self, turn: int, obs: Observation, state: TurnState | None) -> None:
        last = self.db.last(self.career)
        if self._reconcile:
            try:
                race_days = 0 if last is None else self.db.race_days_after(self.career, last.turn)
                kind = reconcile(last, turn, race_days)
            except Unsure as e:
                self._pause_now(f"turn mismatch: {e} (run DB career {self.career}; nothing written)", obs)
            self._reconcile = False
            self.resume = kind
            self.log(f"resume {kind} turn {turn}")
            stored = None if last is None else last.turn
            phase = None if last is None else last.phase
            self.db.event(self.run_id, "resume", {"kind": kind, "turn": turn, "stored": stored, "phase": phase})
            if kind in ("continue", "redecide"):
                self._seen_turn = turn  # already recorded
        if last is not None and last.phase == "intended" and last.action is not None and turn > last.turn:
            self.db.done(self.career, last.turn, last.action)  # the game moved on: the intended input landed
            self.log(f"bot: turn {last.turn}: {last.action} done (the game is on turn {turn})")
            if self._intent == (last.turn, last.action):
                self._intent = None
        if turn != self._seen_turn or self._reseen:
            self.db.seen(self.career, turn, state, obs.screen.value)
            self._seen_turn = turn
            self._reseen = False
            self.log(f"bot: turn {turn} seen")
        self.turn = turn

    # --- time: holds, keys, heartbeat, faults ------------------------------------------------------------------------

    def _between_steps(self) -> None:
        self._check_stop()
        if self.paused():
            self.log("bot: paused with the pause key; nothing is sent until it is pressed again")
            while self.paused():
                self._check_stop()
                self._beat("paused")
                self.sleep(SLICE_S)
            self.log("bot: resumed")
        self._fault_tick()
        self._beat()

    def _hold(self, seconds: float) -> None:
        end = self.clock() + seconds
        while (left := end - self.clock()) > 0:
            self.sleep(min(SLICE_S, left))
            self._check_stop()
            self._fault_tick()
            self._beat()

    def _check_stop(self) -> None:
        if self.stopped():
            raise StopRequested("stop key")

    def _beat(self, note: str = "") -> None:
        now = self.clock()
        if self._beat_t is not None and now - self._beat_t < BEAT_EVERY_S:
            return
        self._beat_t = now
        self.heartbeat.beat(self._screen, self.turn, note)

    def _fault_tick(self) -> None:
        f, due = self.fault, self._next_fault
        if f is None or due is None or self._recovering:
            return
        now = self.clock()
        if now < due:
            return
        if f.every_s is None:
            self._next_fault = None
        else:
            nxt = due + f.every_s
            while nxt <= now:
                nxt += f.every_s
            self._next_fault = nxt
        self._faults += 1
        at = round(now - self._t0, 3)
        self.db.event(self.run_id, "fault", {"kind": f.kind, "n": self._faults, "at_s": at})
        if f.kind == "hang":
            self.log(f"fault: hang at {at:g} s: the main loop stops here; the heartbeat thread keeps reporting alive")
            self._hang()
        self.log(f"fault: closing the game at {at:g} s (fault {self._faults})")
        try:
            closed = self.lifecycle.close()
        except Exception as e:  # the window went away mid-close, ...: recovery sees what is left
            self.log(f"fault: closing the game raised {e!r}")
            closed = False
        self.log("fault: the game is closed" if closed else "fault: the game did not close")

    def _hang(self) -> NoReturn:
        while True:  # no beat: progress stops; only the stop key (or the watchdog's kill) ends this
            self._check_stop()
            self.sleep(SLICE_S)
