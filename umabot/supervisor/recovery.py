"""The recovery ladder (plan M3 Task 8; calls 5 and 6; design §2: detect <= 30 s, recover <= 180 s or escalate).

When navigation fails (`NavError`) or the game is gone (`GameUnavailable`), `Recovery.recover` climbs

    BACK (Escape, up to back_tries) -> HOME (go to the turn screen) -> RESTART (close the game, relaunch it through
    Steam, boot back to the turn screen) -> BACKOFF (120 / 240 / 480 s) + RESTART -> PAUSE (frame saved, owner
    notified, `Paused` raised: the bot exits 3 and the watchdog leaves it paused)

starting at `first_rung(err)`. A rung counts only when the game visibly responded to it, so a frozen game climbs to
RESTART instead of "recovering" on the picture it is stuck on:
- BACK: the frame after the Escape differs from the one the error was raised on, and is a known still screen. Skipped
  when the error was raised on the Career turn or Home screen (an Escape there may open the quit prompt; call 2).
- HOME: `go(home)` arrives, and the screen it started from was elsewhere (an edge ran) or has changed since the error.
  On the turn screen, unchanged, with nothing to run, it fails; except after a refusal (below).
  A policy screen (`policy_screens`, the graph's needs_policy: an event choice, a concert, Career complete, a race
  day) is home too: the turn screen can't be reached from it (on a race day the turn IS the race; live 2026-11-14,
  turn 47: HOME bounced race day -> race list -> race day for 12 edges, then restarted the game), and the policy has
  a flow for it, so HOME hands it back instead of walking. BACK is skipped there (an Escape on a race day only opens
  the career menu), the walk home stops on one, and so does the boot after a restart. Only `no_effect` on one,
  unchanged since, fails: the game didn't answer. Trouble that keeps coming back still climbs (repeats, below).
- RESTART: the relaunched game reaches `home` within boot_timeout_s of its window appearing. Black, unknown, frozen
  and timed-out boot screens are retried until then (unknown screens and unregistered popups get the navigator's
  Escape, at most twice until a known screen shows); an error dialog or a game that closes again fails it at once.
  "Closes again" means no game window for boot_gone_grace_s: Unity re-creates the window when it goes full screen
  (E2, 11-24: each boot "closed" ~17 s in, right after the plugin saw 1291x726 and then 1920x1080), so a window that
  comes back is the same game and the boot goes on.
- BOOT LOOP (E2): after settle_after_boot_deaths restarts in a row whose game closed while booting, the backoff before
  the next restart also calls `settle` (end a game exe left without a window, wait for memory room; settle.py).
A recovery that starts within repeat_window_s of the previous one's end, at the same first rung, starts one rung above
where that one started, so trouble that keeps coming back climbs to a restart, and a game that keeps dying backs off.

Refusals (`guard` anywhere, `no_target`/`no_path` on the turn screen) are the navigator declining before any input,
or after cancelling a dialog it won't confirm: nothing is wrong with the game and the bot is on a known screen. They
recover at HOME without needing an edge, and a repeated one pauses: restarting the game can't change what was refused.

Budgets: at most max_restarts game restarts per restart_window_s, counted from the run DB's `restart` events on the
DB's own clock (`within_s`), so a bot restarted by the watchdog keeps the count. Each `restart` event is written before
the game is closed. A backoff whose restart the budget would refuse anyway is not waited out: the bot pauses at once.
While recovering, `beat()` is called at least every beat_every_s (every wait is sliced, the window wait too), and one
"still recovering" warning goes out once a recovery passes escalate_after_s (`tick()`; the bot also calls it from the
navigator's on_tick so a long `go()` can't hold the warning up).

Safety: the only inputs are the navigator's (Escape for BACK, graph edges for HOME and the boot path); the game is
closed only through `GameLifecycle` (the verified game process; a dry-run lifecycle refuses, which pauses). A carat
dialog, a stop dialog or the owner taking the mouse (`CaratPause`, `PauseRequested`, `StopRequested`) is logged and
passed through unchanged for the bot to handle. Every rung that runs writes `db.event(run_id, "recovery", {rung,
reason, ok, seconds, detail})`; `ok` is true only for the rung that ended the recovery on a known screen.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Collection
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import NoReturn, Protocol

from umabot.core.config import RecoveryConfig
from umabot.device.port import GameHung, GameLifecycle, GameUnavailable, OwnerActivity, StopRequested
from umabot.navigation.navigator import NO_BACK, NavError, NavErrorKind, Observation, PauseRequested
from umabot.navigation.watch import diff, thumb
from umabot.perception.classify.screens import Screen
from umabot.supervisor.notify import Notifier
from umabot.telemetry.anomaly import save_anomaly
from umabot.telemetry.rundb import RunDb

BOOT_RETRY_S = 1.0  # seconds between attempts to reach `home` while a restarted game boots
CLOSED_WHILE_BOOTING = "the game closed again while booting"


class RecoveryNav(Protocol):
    """What recovery needs from the navigator (the `Navigator` satisfies it)."""

    def observe(self, timeout_s: float | None = None) -> Observation: ...

    def go(self, target: Screen, stop: Collection[Screen] = ()) -> Observation: ...

    def back(self, label: str) -> Observation | None: ...


class Rung(StrEnum):
    BACK = "back"
    HOME = "home"
    RESTART = "restart"
    BACKOFF = "backoff"
    PAUSE = "pause"


LADDER = tuple(Rung)
# Where a failed rung goes next (unless it says otherwise). PAUSE is the end.
AFTER = {Rung.BACK: Rung.HOME, Rung.HOME: Rung.RESTART, Rung.RESTART: Rung.BACKOFF, Rung.BACKOFF: Rung.RESTART}
FIRST_RUNG: dict[NavErrorKind, Rung] = {
    "unknown": Rung.BACK,
    "timeout": Rung.BACK,
    "no_effect": Rung.BACK,
    "no_target": Rung.BACK,
    "unregistered_dialog": Rung.BACK,
    "checkbox": Rung.BACK,
    "no_path": Rung.HOME,
    "guard": Rung.HOME,
    "frozen": Rung.RESTART,
    "black": Rung.RESTART,
    "error_dialog": Rung.RESTART,
    "no_career": Rung.PAUSE,
    "locked": Rung.PAUSE,  # a padlocked button: the bot asks its policy first (Bot._go); only a policy that can't
    # do without it gets here  # nothing to recover: Home shows no career to continue; starting one is the owner's
}
# Screens of the boot itself: a restart that stops on any other screen with no path home is back in the career.
BOOT_SCREENS = frozenset(
    {Screen.TITLE, Screen.HOME, Screen.LOADING, Screen.CONTINUE_CAREER, Screen.UNKNOWN, Screen.TRANSITION}
)
REFUSALS_ON_HOME = frozenset({"no_target", "no_path"})  # refusals only when raised on the turn screen itself


def first_rung(err: NavError | GameUnavailable) -> Rung:
    """Where the ladder starts for this failure (pure). An error kind this table doesn't know pauses: never guess."""
    if isinstance(err, GameUnavailable):
        return Rung.RESTART
    return FIRST_RUNG.get(err.kind, Rung.PAUSE)


def above(rung: Rung) -> Rung:
    """The next rung up the ladder (PAUSE stays PAUSE)."""
    return LADDER[min(LADDER.index(rung) + 1, len(LADDER) - 1)]


class Paused(Exception):
    """Recovery gave up: the frame is saved, the owner notified, a `pause` event written. The bot exits 3."""

    def __init__(self, reason: str, frame: Path | None = None) -> None:
        super().__init__(reason)
        self.reason = reason
        self.frame = frame


@dataclass(frozen=True)
class Outcome:
    """How the last successful recovery went (the bot reconciles the turn after a restart)."""

    first: Rung  # the rung it started at
    rung: Rung  # the rung that brought the game back
    restarted: bool  # the game was closed and relaunched
    seconds: float


@dataclass(frozen=True)
class _Step:
    obs: Observation | None  # the known observation the rung ended on; None = the rung failed
    detail: str
    next: Rung | None = None  # where to go after a failure (None: AFTER); PAUSE pauses with `detail` as the reason


@dataclass(frozen=True)
class _Prev:
    natural: Rung  # first_rung of the previous recovery's error
    start: Rung  # where it actually started
    end: float  # clock time it ended


def _describe(err: NavError | GameUnavailable) -> str:
    return str(err) if isinstance(err, NavError) else f"game unavailable: {err}"


class Recovery:
    def __init__(
        self,
        nav: RecoveryNav,
        lifecycle: GameLifecycle,
        reconnect: Callable[[], None],
        notifier: Notifier,
        db: RunDb,
        run_id: str,
        run_dir: Path,
        cfg: RecoveryConfig,
        launch_timeout_s: float,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        beat: Callable[[], None] = lambda: None,
        log: Callable[[str], None] = print,
        in_front: Callable[[], bool] | None = None,  # the game window is the foreground window (None: not checked)
        policy_screens: Collection[Screen] = (),  # in-career screens the policy goes on from (graph.needs_policy)
        # E2: settle the PC after boots that died (settle.PcSettle.settle, given recovery's beat)
        settle: Callable[[Callable[[], None]], str] | None = None,
    ) -> None:
        self.settle = settle
        self._boot_deaths = 0  # restarts in a row (this recovery) whose game closed while booting
        self.nav = nav
        self.lifecycle = lifecycle
        self.reconnect = reconnect  # re-opens capture and input on the relaunched game; GameUnavailable = not yet
        self.notifier = notifier
        self.db = db
        self.run_id = run_id
        self.run_dir = Path(run_dir)
        self.cfg = cfg
        self.launch_timeout_s = launch_timeout_s
        self.clock = clock
        self.sleep = sleep
        self.beat = beat
        self.log = log
        self.in_front = in_front
        self.home = Screen(cfg.home)
        self.policy_screens = frozenset(policy_screens) - {self.home}
        self.last: Outcome | None = None
        self._prev: _Prev | None = None
        self._t0: float | None = None  # when the current recovery started; None = not recovering
        self._warned = False
        self._reason = ""
        self._rung: Rung | None = None
        self._restarted = False
        self._last_obs: Observation | None = None  # the latest frame seen while recovering (saved on a pause)
        self._last_saved: Path | None = None  # the latest frame the navigator saved

    # --- public ------------------------------------------------------------------------------------------------------

    def recover(self, err: NavError | GameUnavailable) -> Observation:
        """Climb the ladder until the game is back on a known still screen (returned), or raise `Paused`."""
        # a hung game's "(Not Responding)" ghost window is in front of it: that is not the owner's screen (GameHung)
        if isinstance(err, GameUnavailable) and not isinstance(err, GameHung) and self._covered():
            # Live 2026-11-14: the owner opened Discord over the game, the capture went stale and recovery restarted
            # the game under them. A running game whose window isn't in front is someone else's screen.
            raise OwnerActivity(
                f"another window is in front and the game can't be seen ({err}); "
                "the bot paused instead of restarting the game under you"
            )
        natural = first_rung(err)
        t0 = self.clock()
        self._t0, self._warned, self._rung, self._restarted = t0, False, None, False
        self._boot_deaths = 0
        self._reason = _describe(err)
        self._last_obs = err.obs if isinstance(err, NavError) else None
        self._last_saved = err.frame if isinstance(err, NavError) else None
        refusal = self._refusal(err)
        prev = self._prev
        repeat = prev is not None and prev.natural is natural and t0 - prev.end <= self.cfg.repeat_window_s
        start = natural
        pause_reason = f"recovery failed: {self._reason}"
        if repeat and refusal:
            start = Rung.PAUSE
            pause_reason = (
                f"refused again within {self.cfg.repeat_window_s:g} s ({self._reason}); "
                "restarting the game can't change what was refused"
            )
        elif repeat and prev is not None:
            start = above(prev.start)
            if start is Rung.PAUSE:
                pause_reason = f"the same trouble again within {self.cfg.repeat_window_s:g} s ({self._reason})"
        self.log(f"recovery: {self._reason}; starting at {start.value}" + (" (a repeat)" if repeat else ""))
        try:
            obs, rung = self._climb(start, err, refusal, pause_reason)
        finally:
            self._prev = _Prev(natural, start, self.clock())
            self._t0 = None
        self.last = Outcome(first=start, rung=rung, restarted=self._restarted, seconds=self.clock() - t0)
        return obs

    def tick(self) -> None:
        """Sends the one "still recovering" warning once a recovery passes escalate_after_s; nothing otherwise. Cheap:
        the bot calls it on every navigator tick."""
        t0 = self._t0
        if t0 is None or self._warned:
            return
        elapsed = self.clock() - t0
        if elapsed < self.cfg.escalate_after_s:
            return
        self._warned = True
        rung = self._rung.value if self._rung is not None else "starting"
        self.log(f"recovery: still recovering after {elapsed:.0f} s ({rung})")
        self.notifier.notify(
            "Umabot still recovering", f"{elapsed:.0f} s so far, now at {rung}: {self._reason}", "warning"
        )

    # --- the ladder --------------------------------------------------------------------------------------------------

    def _climb(
        self, rung: Rung, err: NavError | GameUnavailable, refusal: bool, pause_reason: str
    ) -> tuple[Observation, Rung]:
        backoffs = 0
        while True:
            self.tick()
            if rung is Rung.BACK and self._on_home(err):
                self.log("recovery: back skipped: the error was raised on the turn or Home screen (no Escape there)")
                rung = Rung.HOME
                continue
            if rung is Rung.BACK and self._on_policy(err):
                self.log("recovery: back skipped: the error was raised on a screen the policy goes on from")
                rung = Rung.HOME
                continue
            if rung is Rung.BACKOFF:
                if backoffs >= len(self.cfg.backoff_s):
                    rung = Rung.PAUSE
                    continue
                refused = self._budget_refuses_after(self.cfg.backoff_s[backoffs])
                if refused is not None:
                    pause_reason, rung = refused, Rung.PAUSE
                    continue
            if rung is Rung.PAUSE:
                self._pause(pause_reason)
            self._rung = rung
            t = self.clock()
            try:
                step = self._run(rung, err, refusal, backoffs)
            except (StopRequested, PauseRequested) as e:  # carat, stop dialog, owner: the bot handles these
                self._event(rung, False, t, f"stopped: {type(e).__name__}: {e}")
                raise
            self._event(rung, step.obs is not None, t, step.detail)
            if step.obs is not None:
                return step.obs, rung
            if rung is Rung.BACKOFF:
                backoffs += 1
            nxt = step.next if step.next is not None else AFTER[rung]
            pause_reason = step.detail if nxt is Rung.PAUSE else f"recovery failed ({self._reason}): {step.detail}"
            rung = nxt

    def _run(self, rung: Rung, err: NavError | GameUnavailable, refusal: bool, backoffs: int) -> _Step:
        if rung is Rung.BACK:
            return self._back(err)
        if rung is Rung.HOME:
            return self._home(err, refusal)
        if rung is Rung.RESTART:
            return self._restart()
        assert rung is Rung.BACKOFF
        s = self.cfg.backoff_s[backoffs]
        self.log(f"recovery: backing off {s:g} s before restarting again")
        self._wait(s)
        detail = f"waited {s:g} s"
        if self.settle is not None and self._boot_deaths >= self.cfg.settle_after_boot_deaths:
            self.log(f"recovery: {self._boot_deaths} boots in a row closed: settling the PC before the next restart")
            detail += f"; {self.settle(self._beat)}"
        return _Step(None, detail, Rung.RESTART)

    # --- rungs -------------------------------------------------------------------------------------------------------

    def _back(self, err: NavError | GameUnavailable) -> _Step:
        ref = err.obs if isinstance(err, NavError) else None
        notes: list[str] = []
        for i in range(1, self.cfg.back_tries + 1):
            try:
                out = self.nav.back(f"recovery back {i}")
            except GameUnavailable as e:
                return _Step(None, f"back {i}: game unavailable: {e}", Rung.RESTART)
            except NavError as e:  # error_dialog, black, frozen: a restart; unregistered_dialog: Escape again
                self._saw(e)
                if first_rung(e) is Rung.RESTART:
                    return _Step(None, f"back {i}: {e}", Rung.RESTART)
                notes.append(f"back {i}: {e}")
                continue
            if out is None:
                notes.append(f"back {i}: no known still screen after it (or the Escape was refused)")
                continue
            self._last_obs = out
            if ref is not None and not self._changed(ref, out):
                notes.append(f"back {i}: {out.screen.value}, unchanged since the failure")
                continue
            return _Step(out, f"back {i}: {out.screen.value}")
        return _Step(None, "; ".join(notes) or "no Escape tried (back_tries 0)")

    def _home(self, err: NavError | GameUnavailable, refusal: bool) -> _Step:
        ref = err.obs if isinstance(err, NavError) else None
        try:
            before = self.nav.observe()
            self._last_obs = before
            if self._is_policy(before):
                return self._policy_home(err, ref, before)
            out = self.nav.go(self.home, stop=self.policy_screens)
        except GameUnavailable as e:
            return _Step(None, f"game unavailable: {e}", Rung.RESTART)
        except NavError as e:
            self._saw(e)
            return _Step(None, str(e))
        self._last_obs = out
        if self._is_policy(out):
            return _Step(out, f"{before.screen.value} -> {out.screen.value}: the policy goes on from there")
        if before.dialog is not None or before.screen is not self.home:
            return _Step(out, f"{before.screen.value} -> {out.screen.value}")
        if ref is None or self._changed(ref, before):
            return _Step(out, f"on {out.screen.value}, changed since the failure")
        if refusal:
            return _Step(out, f"on {out.screen.value}; a refusal, nothing wrong with the game")
        return _Step(None, f"already on {self.home.value}, unchanged since the failure, nothing to run: no response")

    def _policy_home(self, err: NavError | GameUnavailable, ref: Observation | None, here: Observation) -> _Step:
        """HOME on a policy screen: hand it back, unless the input sent there had no effect and nothing has moved."""
        name = here.screen.value
        if isinstance(err, NavError) and err.kind == "no_effect" and ref is not None and not self._changed(ref, here):
            return _Step(None, f"on {name}, unchanged since the input there had no effect: no response")
        return _Step(here, f"on {name}: {self.home.value} can't be reached from it; the policy goes on from here")

    def _restart(self) -> _Step:
        cfg = self.cfg
        n = len(self.db.events("restart", within_s=cfg.restart_window_s))
        if n >= cfg.max_restarts:
            budget = f"restart budget: {n} game restarts in the last {cfg.restart_window_s:g} s"
            return _Step(None, f"{budget} (at most {cfg.max_restarts})", Rung.PAUSE)
        self.db.event(self.run_id, "restart", {"reason": self._reason, "n": n + 1})  # before the close: it counts
        self.log(f"recovery: restarting the game ({n + 1} in the last {cfg.restart_window_s:g} s)")
        try:
            closed = self.lifecycle.close()
        except Exception as e:  # the window went away mid-close, ...: what matters is whether the game is gone
            self.log(f"recovery: closing the game raised {e!r}")
            closed = not self.lifecycle.running()
        if not closed:
            return _Step(None, "the game would not close (or this is a dry run): nothing was restarted", Rung.PAUSE)
        self._restarted = True
        try:
            self.lifecycle.launch()
        except Exception as e:  # no Steam handler, ...: like a window that never appears
            return _Step(None, f"launch failed: {e!r}")
        if not self._wait_window():
            return _Step(None, f"no game window within {self.launch_timeout_s:g} s of the launch")
        step = self._boot()
        self._boot_deaths = self._boot_deaths + 1 if step.detail.startswith(CLOSED_WHILE_BOOTING) else 0
        return step

    def _boot(self) -> _Step:
        """Reconnect to the relaunched game and walk it to `home`, tolerating boot screens until boot_timeout_s."""
        deadline = self.clock() + self.cfg.boot_timeout_s
        connected = False
        last = "nothing tried"
        while True:
            try:
                if not connected:
                    self.reconnect()
                    connected = True
                out = self.nav.go(self.home, stop=self.policy_screens)
                self._last_obs = out
                if self._is_policy(out):
                    return _Step(out, f"the restarted game is back in the career, on {out.screen.value}")
                return _Step(out, f"the restarted game is back on {out.screen.value}")
            except GameUnavailable as e:
                connected = False
                last = f"game unavailable: {e}"
                if not self._still_running():
                    return _Step(None, f"{CLOSED_WHILE_BOOTING} ({e})")
            except NavError as e:
                self._saw(e)
                last = str(e)
                if (
                    e.kind == "no_path"
                    and e.obs is not None
                    and e.obs.dialog is None
                    and e.obs.screen not in BOOT_SCREENS
                ):
                    # the resumed career opened on a screen with no way to `home` (an event, a race day): the
                    # policy takes it from there (live 2026-11-14: retrying spent the whole restart budget)
                    self._last_obs = e.obs
                    return _Step(e.obs, f"the restarted game is back in the career, on {e.obs.screen.value}")
                if e.kind == "no_career" and e.obs is not None:
                    # Home with no career in progress (a new-career run that lost the game before Start Career!,
                    # live 2026-11-15): the policy decides; walking on to the turn screen can only fail again
                    self._last_obs = e.obs
                    return _Step(e.obs, f"the restarted game is on {e.obs.screen.value} with no career in progress")
                if e.kind == "error_dialog":
                    return _Step(None, f"while booting: {e}")
                if e.kind in ("unknown", "unregistered_dialog"):
                    self._boot_back()
            if self.clock() >= deadline:
                late = f"{self.home.value} not reached {self.cfg.boot_timeout_s:g} s after the window"
                return _Step(None, f"{late}: {last}")
            self._wait(BOOT_RETRY_S)

    def _still_running(self) -> bool:
        """The game is running, or its window is back within boot_gone_grace_s (re-created, not closed)."""
        end = self.clock() + self.cfg.boot_gone_grace_s
        while not self.lifecycle.running():
            left = end - self.clock()
            if left <= 0:
                return False
            self.sleep(min(BOOT_RETRY_S, left))
            self._beat()
        return True

    def _boot_back(self) -> None:
        """An Escape for an unknown boot screen or popup (the navigator vetoes it on turn/Home and caps it at two)."""
        try:
            out = self.nav.back("recovery boot back")
        except GameUnavailable:
            return
        except NavError as e:
            self._saw(e)
            return
        if out is not None:
            self._last_obs = out

    def _pause(self, reason: str) -> NoReturn:
        path = self._save_frame()
        self.db.event(self.run_id, "pause", {"reason": reason, "frame": str(path) if path else None})
        self._event(Rung.PAUSE, False, self.clock(), reason)
        self.notifier.notify("Umabot paused", reason + (f"\nframe: {path}" if path else ""), "pause")
        raise Paused(reason, path)

    # --- helpers -----------------------------------------------------------------------------------------------------

    def _covered(self) -> bool:
        """The game is running but another window is in front (so its frames can't be trusted to mean it's gone)."""
        if self.in_front is None or not self.lifecycle.running():
            return False
        try:
            return not self.in_front()
        except GameUnavailable:
            return False

    def _refusal(self, err: NavError | GameUnavailable) -> bool:
        if not isinstance(err, NavError):
            return False
        if err.kind == "guard":
            return True
        o = err.obs
        return err.kind in REFUSALS_ON_HOME and o is not None and o.dialog is None and o.screen is self.home

    def _on_home(self, err: NavError | GameUnavailable) -> bool:
        o = err.obs if isinstance(err, NavError) else None
        return o is not None and o.dialog is None and o.screen in NO_BACK

    def _is_policy(self, o: Observation) -> bool:
        return o.dialog is None and o.screen in self.policy_screens

    def _on_policy(self, err: NavError | GameUnavailable) -> bool:
        o = err.obs if isinstance(err, NavError) else None
        return o is not None and self._is_policy(o)

    def _changed(self, a: Observation, b: Observation) -> bool:
        return diff(thumb(a.frame.image), thumb(b.frame.image)) > self.cfg.changed_diff

    def _budget_refuses_after(self, wait_s: float) -> str | None:
        """The pause reason when the restart after a `wait_s` backoff would be over budget anyway, else None."""
        cfg = self.cfg
        if wait_s >= cfg.restart_window_s:
            return None
        n = len(self.db.events("restart", within_s=cfg.restart_window_s - wait_s))
        if n < cfg.max_restarts:
            return None
        return (
            f"restart budget: {n} game restarts in the last {cfg.restart_window_s:g} s, still {n} after a "
            f"{wait_s:g} s backoff (at most {cfg.max_restarts})"
        )

    def _wait_window(self) -> bool:
        """`lifecycle.wait_window` in slices of beat_every_s, beating in between, up to launch_timeout_s."""
        deadline = self.clock() + self.launch_timeout_s
        while True:
            t = self.clock()
            step = min(self.cfg.beat_every_s, max(0.0, deadline - t))
            if self.lifecycle.wait_window(step):
                return True
            rest = step - (self.clock() - t)
            if rest > 0:  # it returned before its timeout: don't spin
                self.sleep(rest)
            self._beat()
            if self.clock() >= deadline:
                return False

    def _wait(self, seconds: float) -> None:
        end = self.clock() + seconds
        while (left := end - self.clock()) > 0:
            self.sleep(min(self.cfg.beat_every_s, left))
            self._beat()

    def _beat(self) -> None:
        self.beat()
        self.tick()

    def _saw(self, e: NavError) -> None:
        if e.obs is not None:
            self._last_obs = e.obs
        if e.frame is not None:
            self._last_saved = e.frame

    def _save_frame(self) -> Path | None:
        if self._last_obs is not None:
            path = save_anomaly(self.run_dir, self._last_obs.frame, "pause")
            if path is not None:
                return path
        return self._last_saved

    def _event(self, rung: Rung, ok: bool, t0: float, detail: str) -> None:
        seconds = round(self.clock() - t0, 3)
        data = {"rung": rung.value, "reason": self._reason, "ok": ok, "seconds": seconds, "detail": detail}
        self.db.event(self.run_id, "recovery", data)
        self.log(f"recovery: {rung.value} {'ok' if ok else 'failed'} in {seconds:g} s: {detail}")
