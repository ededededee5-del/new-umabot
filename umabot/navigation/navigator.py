"""The navigator (plan M3 Task 7, ADR 0008): moves between Career screens only by declared, verified inputs.

What it acts on: a frame that is still (the same screen, thumbnails within `still_diff` for `still_s`), captured at
least the Actor's `settle_s` after the bot's last input, classified as a known screen with confidence at least
`min_confidence`, and not black; or a dialog the registry identifies on such a frame. Nothing else is ever clicked.
The only input allowed on an unsure frame is Escape: the recovery ladder's BACK (`back`) and a carat dialog's dismissal.

`run(edge)`: one input labelled with the edge id (MaaFramework's `next`), then wait for a still screen in the edge's
`to`. The input is re-sent (at most `retries` times) only when the edge's timeout passed with the screen still the
source and unchanged; a tap that seems lost is never repeated while the screen is changing (a second tap would fall
through to the next screen's button, Review Focus 1). Facility taps are guarded: the training screen opens with the
last facility selected and tapping it trains (Review Focus 2).

Interrupts are handled inside every wait, in registry order (MaaFramework's `on_error`, then JumpBack to the wait):
- carat: Escape (never a click), save the frame, raise `CaratPause`. Also when the Actor refuses a tap because it sees
  a carat. Nothing is ever tapped while a carat shows.
- stop (update, data download, session error), or any action `pause`: save the frame, raise `PauseRequested`.
- error (connection, network, date change, maintenance): save the frame, `NavError("error_dialog")`; recovery restarts.
- commit (rest, race entry, lesson, ...) the bot didn't open in this run: Escape. Commit dialogs are confirmed only by
  `confirm`, on a policy's request, after the "Do not show again" box is unticked (fact D1).
- info: its action (tap its button, Escape, or wait).
- a dialog or popup nobody identifies: save the frame, `NavError("unregistered_dialog")`.
A dialog that is still there, unchanged, after its input gets `dialog_timeout_s`, then one re-send, then `no_effect`.

`go(target)` follows `ScreenGraph.path`, which never uses commit edges (call 7), re-planning when it lands elsewhere.
`confirm(obs)` only for a commit dialog this run opened: "Do not show again" is unticked (`ensure_unticked`, at most
two taps) and read again on the frame the button is tapped on; still ticked or unreadable → cancel and pause (the
owner's settings must not change). A dialog's `option` (Race Playback: Portrait) is selected the same way
(`ensure_option`) and read again on that frame; unselected or unreadable → cancel and pause. The button is sent once,
never re-sent. Any other dialog is cancelled and refused. A commit dialog whose confirm `opens` another (the Grand
Concert's Start opens Confirm Playback) arrives on that one, which is then this run's `opened`, for the policy to
confirm in turn.
An info dialog with `checkbox: untick` (the Epithet after a career) gets its box unticked and read again on a settled
frame before its button is tapped; still ticked or unreadable → save the frame and pause, nothing else sent.
A reward popup (TROPHY WON!) met while waiting gets its Close through `Actor.tap` with its reward row as the one area
where a carat icon may show (umabot/navigation/dialogs.py, step 0).
`back(label)`: Escape only; never while a confident career_turn or Home frame shows; at most twice until a known screen
shows again.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Collection
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Literal, NoReturn

import numpy as np

from umabot.core.config import NavConfig
from umabot.core.geometry import NormPoint, ref_to_norm
from umabot.core.state import TurnState
from umabot.device.port import Device, Frame, GameUnavailable, StopRequested
from umabot.navigation.actor import Actor
from umabot.navigation.carat_guard import CaratBlocked
from umabot.navigation.dialogs import (
    DialogRegistry,
    DialogSpec,
    checkbox_ticked,
    ensure_checkbox,
    ensure_option,
    ensure_unticked,
    is_item,
    item_target,
    no_checkbox_ok,
    option_selected,
    reward_area,
)
from umabot.navigation.graph import LABEL_ONLY, REGISTRY_SCREENS, Back, Drag, Edge, ScreenGraph, Tap, Wait
from umabot.navigation.watch import (
    ANIMATED,
    STEADY_DIFF,
    Frozen,
    Stillness,
    diff,
    is_black,
    masked_diff,
    region_thumb,
    thumb,
)
from umabot.perception.classify.screens import Screen, ScreenGuess
from umabot.perception.match.templates import Match, TemplateLibrary
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.training import FACILITY_PTS
from umabot.telemetry.anomaly import save_anomaly

NavErrorKind = Literal[
    "unknown",
    "timeout",
    "no_effect",
    "frozen",
    "black",
    "no_path",
    "no_target",
    "guard",
    "checkbox",
    "unregistered_dialog",
    "error_dialog",
    "no_career",
    "locked",
]

NO_BACK = frozenset({Screen.CAREER_TURN, Screen.HOME})  # Escape there may open the quit prompt (call 2)
MAX_BLIND_BACKS = 2  # Escapes on unsure screens before a known screen shows again (the BACK rung's "twice")
NAV_FRAME_GAP_S = 30.0  # one saved frame per navigation failure kind per this many seconds
CARAT_CONFIRM_S = 1.5  # a carat dialog must stay this long before it is Escaped (a fading-in reward isn't one)
MAX_DIALOG_INPUTS = 3  # inputs to one dialog within one wait (it keeps coming back): then no_effect
ERROR_RETRIES = 2  # an error dialog with a Retry (Connection Error): taps within one wait before restarting the game
MAX_RECHECKS = 3  # times the screen may move between the observation and the input before giving up
GREYED_INFIRMARY = ("infirmary_off", "infirmary_off_summer")  # templates of the greyed (inactive) Infirmary button
LOADING_WAIT_S = 120.0  # seconds an edge keeps waiting while the game shows its loading screen (call 14: Wait <= 120)


@dataclass(frozen=True)
class Perception:
    """What the navigator reads from a frame. `selected` and `turn` raise `Unsure`; they never guess."""

    classify: Callable[[Frame], ScreenGuess]
    identify: Callable[[Frame, ScreenGuess], DialogSpec | None]
    selected: Callable[[Frame], str]  # the selected training facility (speed, stamina, power, guts, wit)
    turn: Callable[[Frame], int]
    # The whole turn-screen read (M4): when set, the bot takes the turn from it and hands it to the policy.
    turn_state: Callable[[Frame], TurnState] | None = None
    # The game says "Connecting" (R17): the frame is never acted on, isn't still, and doesn't count toward
    # `unknown_still_s`; the wait goes on until the badge is gone or the edge's own timeout.
    busy: Callable[[Frame], bool] = lambda f: False


@dataclass(frozen=True)
class Observation:
    frame: Frame
    guess: ScreenGuess
    dialog: DialogSpec | None = None

    @property
    def screen(self) -> Screen:
        return self.guess.screen


class NavError(Exception):
    """Navigation failed; `kind` picks the recovery rung (Task 8). `frame` is the saved frame, if any."""

    def __init__(self, kind: NavErrorKind, obs: Observation | None, detail: str = "", frame: Path | None = None):
        super().__init__(f"{kind}: {detail}" if detail else kind)
        self.kind: NavErrorKind = kind
        self.obs = obs
        self.detail = detail
        self.frame = frame
        # Nothing was sent: the edge's screen had already moved on to another known one before its input (live
        # 2026-11-14, Skip x2 jumping an event to its choices). The caller may just decide again on `obs`.
        self.unsent = False


class CaratPause(StopRequested):
    """A carat dialog was on screen: it got Escape (never a click), its frame was saved; the bot pauses."""

    def __init__(self, reason: str, frame: Path | None = None) -> None:
        super().__init__(reason)
        self.reason = reason
        self.frame = frame


class PauseRequested(Exception):
    """Something the bot must not handle alone (a stop dialog, a checkbox that won't untick): pause and notify."""

    def __init__(self, reason: str, frame: Path | None = None) -> None:
        super().__init__(reason)
        self.reason = reason
        self.frame = frame


class _TimedOut(Exception):
    def __init__(self, obs: Observation | None) -> None:
        super().__init__("timed out")
        self.obs = obs


@dataclass(frozen=True)
class _Sent:
    """The last input a wait sent to a dialog: which dialog, the frame's thumbnail then, and when (clock)."""

    dialog: str
    th: np.ndarray
    t: float


Ours = Callable[[Observation], bool]


def _never(o: Observation) -> bool:
    return False


class Navigator:
    def __init__(
        self,
        device: Device,
        actor: Actor,
        lib: TemplateLibrary,
        perception: Perception,
        graph: ScreenGraph,
        registry: DialogRegistry,
        cfg: NavConfig,
        run_dir: Path,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        on_tick: Callable[[Observation | None], None] = lambda o: None,
        log: Callable[[str], None] = print,
    ) -> None:
        self.device = device
        self.actor = actor
        self.lib = lib
        self.perception = perception
        self.graph = graph
        self.registry = registry
        self.cfg = cfg
        self.run_dir = Path(run_dir)
        self.clock = clock
        self.sleep = sleep
        self.on_tick = on_tick
        self.log = log
        self.opened: str | None = None  # the dialog this run opened (by an edge's `opens`) and hasn't closed
        self._blind_backs = 0
        self._ambient: np.ndarray | None = None  # ambient cells of the last still observation
        self._steady = False  # the last still observation was steady (idle motion), not unchanged
        self._id_cache: tuple[Screen, np.ndarray, DialogSpec | None] | None = None
        self._edge_id: str | None = None  # the graph edge running now (a `during` dialog belongs to one)
        self._thumb_cache: tuple[np.ndarray, np.ndarray] | None = None

    # --- public ------------------------------------------------------------------------------------------------------

    def observe(self, timeout_s: float | None = None) -> Observation:
        """A still, known screen, or a dialog this run opened; interrupts on the way are handled."""
        wait_s = self.cfg.stuck_after_s if timeout_s is None else timeout_s
        try:
            return self._wait(lambda o: True, wait_s)
        except _TimedOut as t:
            raise self._fail("timeout", t.obs, f"no still known screen within {wait_s:g} s") from None

    def run(self, edge_id: str, seen: Observation | None = None) -> Observation:
        """Send the edge's one input and return the still screen it arrived at. `seen`: the observation the caller
        decided on; with `reuse_obs_s` it stands in for a fresh one while it is that young and not a dialog (speed: one
        stillness wait less per input). The screen is compared with it just before the input either way."""
        edge = self.graph.edge(edge_id)
        fresh = (
            seen is not None
            and self.cfg.reuse_obs_s > 0
            and seen.dialog is None
            and self.clock() - seen.frame.t <= self.cfg.reuse_obs_s
        )
        return self._run(edge, seen if fresh and seen is not None else self.observe())

    def go(self, target: Screen, stop: Collection[Screen] = ()) -> Observation:
        """Walk the graph to `target` over non-commit edges, re-planning when a step lands elsewhere. Stops early on
        any screen in `stop` (no dialog): recovery's in-career screens, where the policy goes on.

        A walk that comes back to a screen it left, by edges that each arrived where they said, and would leave it by
        the same edge again is a bounce: the graph's way out doesn't work in this state, so it fails at once
        (`no_path`) instead of running max_edges_per_go edges. Live 2026-11-14, turn 47: race day -> race list ->
        Back -> race day, six times, because the list's Back returns to wherever it was opened from."""
        obs = self.observe()
        ran = 0
        steps: list[tuple[Screen, str]] = []  # (screen, edge) of each arrived edge since the last re-plan
        while True:
            if obs.dialog is not None:  # only a dialog this run opened gets here: go() never confirms, it closes
                obs = self.cancel(obs)
                continue
            if obs.screen == target or obs.screen in stop:
                return obs
            plan = self.graph.path(obs.screen, target)
            if not plan:
                raise self._fail("no_path", obs, f"no way from {obs.screen.value} to {target.value}", save=False)
            edge = self._shown(plan[0], obs, target)
            if edge.commit:  # path() never returns one; a second lock on call 7
                raise self._fail("no_path", obs, f"path step {edge.id} is a commit edge", save=False)
            step = (obs.screen, edge.id)
            if step in steps and steps[-1][0] != obs.screen:  # a self-loop (an event's next page) is progress
                loop = " -> ".join(f"{s.value} ({e})" for s, e in steps[steps.index(step) :])
                raise self._fail(
                    "no_path", obs, f"{target.value} not reached: back and forth: {loop} -> {obs.screen.value}"
                )
            if ran >= self.cfg.max_edges_per_go:
                raise self._fail("no_path", obs, f"{target.value} not reached in {ran} edges", save=False)
            ran += 1
            try:
                obs = self._run(edge, obs)
            except NavError as e:
                if e.kind == "timeout" and e.obs is not None and self._known_obs(e.obs) and e.obs.dialog is None:
                    self.log(f"nav: {edge.id} ended on {e.obs.screen.value}; re-planning")
                    steps.clear()  # an arrival the graph didn't expect: the next try is not a repeat
                    obs = self.observe()
                    continue
                raise
            steps.append(step)

    def _shown(self, edge: Edge, obs: Observation, target: Screen) -> Edge:
        """The planned edge, or, when its button isn't on screen, another non-commit edge from here whose button is and
        that still leads to `target` (live 2026-11-16: the plain Next planned on a result showing only the chibi Next;
        no_target every 1.5 s for 20 minutes)."""
        a = edge.action
        if not isinstance(a, Tap) or a.template is None or self.lib.find(obs.frame.image, a.template) is not None:
            return edge
        for e in self.graph.edges_from(obs.screen):
            b = e.action
            if e is edge or e.commit or not isinstance(b, Tap) or b.template is None:
                continue
            leads = any(d == target or self.graph.path(d, target) for d in e.dst if d != obs.screen)
            if leads and self.lib.find(obs.frame.image, b.template) is not None:
                self.log(f"nav: {edge.id}: no {a.template} on {obs.screen.value}; {e.id} instead")
                return e
        return edge

    def confirm(self, obs: Observation, tick: bool = False) -> Observation:
        """Confirm a commit dialog this run opened: untick its checkbox ("Do not show again"; ticked instead with
        `tick`), tap its button (Actor.confirm), wait for one of the screens it leads to. Any other dialog is
        cancelled and refused."""
        spec = obs.dialog
        if spec is None or spec.kind != "commit" or spec.id != self.opened or spec.button is None:
            what = "no dialog" if spec is None else spec.id
            if spec is not None:
                self.cancel(obs)
            raise self._fail(
                "guard", obs, f"confirm refused: {what} is not a commit dialog this run opened", save=False
            )
        if not spec.verified:  # call 8 at the click: a dialog with no real frame yet is never confirmed
            raise self._pause(f"{spec.id} is unverified (no real frame yet): never clicked; frame saved for one", obs)
        cur = self.observe()
        if cur.dialog is None or cur.dialog.id != spec.id:
            self.opened = None
            raise self._fail("guard", cur, f"confirm refused: {spec.id} is no longer on screen", save=False)
        if tick and spec.checkbox is None:
            self.cancel(cur)
            raise self._fail("guard", cur, f"confirm refused: {spec.id} has no checkbox to tick", save=False)
        want = tick or spec.checkbox == "tick"  # `tick` boxes are always ticked (the Grand Concert's cutscene skip)
        # no box at all, and its stand-in found (Final Confirmation's selected Normal Career tab, live 2026-11-23)
        no_box = spec.checkbox is not None and no_checkbox_ok(cur.frame, self.lib, spec)
        if spec.checkbox is not None and not no_box:
            try:
                ok = ensure_checkbox(self.actor, self._settled_frame, self.lib, want, f"{spec.id}:checkbox")
            except CaratBlocked:
                self._carat(None)
            if not ok:
                state = "unticked" if want else "ticked"
                self._checkbox_pause(cur, f"still {state} or unreadable after 2 taps on {spec.id}")
        if spec.option is not None:
            try:
                chosen = ensure_option(self.actor, self._settled_frame, self.lib, spec.option, f"{spec.id}:option")
            except CaratBlocked:
                self._carat(None)
            if not chosen:
                self._option_pause(cur, f"{spec.option} still not selected (or unreadable) after 2 taps on {spec.id}")
        f = self._settled_frame()
        guess = self.perception.classify(f)
        if guess.screen is Screen.CARAT_DIALOG:
            self._carat(Observation(f, guess))
        now = Observation(f, guess, self.perception.identify(f, guess))
        if now.dialog is None or now.dialog.id != spec.id:
            self.opened = None
            raise self._fail("guard", now, f"confirm refused: {spec.id} is no longer on screen")
        box_ok = no_checkbox_ok(f, self.lib, spec) if no_box else checkbox_ticked(f, self.lib) is want
        if spec.checkbox is not None and not box_ok:
            # Read again on the frame the button is tapped on: a late tap can flip it again after it read right.
            self._checkbox_pause(now, f"checkbox flipped (or unreadable) on {spec.id} just before its button")
        if spec.option is not None and option_selected(f, self.lib, spec.option) is not True:
            self._option_pause(now, f"{spec.option} not selected (or unreadable) on {spec.id} just before its button")
        m = self.lib.find(f.image, spec.button)
        if m is None:
            self.cancel(now)
            raise self._fail("no_target", now, f"{spec.id}: no {spec.button} to confirm with")
        self._tap(ref_to_norm(*m.center), f"{spec.id}:{spec.button}", confirm=True)
        then = frozenset(spec.then)
        follow = spec.opens  # the commit dialog this confirm opens over it (Grand Concert: Confirm Playback)

        def arrived(o: Observation) -> bool:
            if follow is not None and o.dialog is not None and o.dialog.id == follow:
                return True
            gone = o.dialog is None or o.dialog.id != spec.id
            return gone and (o.screen in then if then else o.dialog is None)

        def ours(o: Observation) -> bool:  # an info popup the confirm leads to (Skills Learned) is an arrival
            if o.dialog is None:
                return False
            return o.dialog.id == follow or (o.dialog.kind == "info" and o.screen in then)

        try:
            out = self._wait(arrived, self.cfg.stuck_after_s, ours=ours)
        except _TimedOut as t:
            last = t.obs
            stuck = last is not None and last.dialog is not None and last.dialog.id == spec.id
            raise self._fail(
                "no_effect" if stuck else "timeout", last, f"{spec.id} confirmed, none of {sorted(then)} reached"
            ) from None
        finally:
            self.opened = None
        if follow is not None and out.dialog is not None and out.dialog.id == follow:
            self.opened = follow  # opened by this run's confirm: the policy confirms it next (or cancels it)
        return out

    def _checkbox_pause(self, obs: Observation, what: str) -> NoReturn:
        """The owner's "Do not show again" setting must not change: cancel the dialog, save the frame, pause."""
        path = save_anomaly(self.run_dir, self.device.frame(), "checkbox")
        self.cancel(obs)
        reason = f"checkbox: 'Do not show again' {what}"
        self.log(f"nav: {reason}; cancelled, pausing")
        raise PauseRequested(reason, path)

    def _option_pause(self, obs: Observation, what: str) -> NoReturn:
        """The dialog's option (Race Playback: Portrait) didn't read selected: cancel it, save the frame, pause."""
        path = save_anomaly(self.run_dir, self.device.frame(), "option")
        self.cancel(obs)
        reason = f"option: {what}"
        self.log(f"nav: {reason}; cancelled, pausing")
        raise PauseRequested(reason, path)

    def cancel(self, obs: Observation) -> Observation:
        """Escape the dialog and wait until it is gone. Forgets the dialog this run opened.

        An info dialog whose registry answer is a tap (M7 dailies: "Not enough RP" -> No, "Purchase tickets?" ->
        Cancel, opened by Race Again so the flow sees the day's runs are spent) gets that tap instead, through the
        Actor's carat check: Escape was never verified on those, and the registry names the safe button. Commit
        dialogs and info dialogs answered by Escape (`action: back`) get Escape as before."""
        spec = obs.dialog
        self.opened = None
        if spec is None:
            return self.observe()
        th = self._thumb(obs.frame.image)
        if not self._unchanged(th):  # it moved since: whatever is there now is handled by observe
            return self.observe()
        if spec.kind == "info" and spec.action == "tap" and spec.button is not None:
            m = self.lib.find(obs.frame.image, spec.button)
            if m is None:
                raise self._fail("no_target", obs, f"{spec.id}: no {spec.button} to answer it with")
            self.log(f"nav: cancel {spec.id} (info): tap {spec.button}")
            self._tap(ref_to_norm(*m.center), f"{spec.id}:{spec.button}")
        else:
            self._key(f"cancel {spec.id}")
        sent = _Sent(spec.id, th, self.clock())
        try:
            return self._wait(lambda o: o.dialog is None or o.dialog.id != spec.id, self.cfg.stuck_after_s, sent=sent)
        except _TimedOut as t:
            raise self._fail("timeout", t.obs, f"{spec.id} not gone after Escape") from None

    def back(self, label: str) -> Observation | None:
        """The recovery ladder's BACK: one Escape, then a known still screen within `unknown_still_s`, or None.
        Never on a known Career turn or Home screen, and at most MAX_BLIND_BACKS times until a known screen shows."""
        deadline = self.clock() + self.cfg.still_s
        while True:  # look for a moment first: a single confident turn or Home frame vetoes the Escape
            f = self.device.frame()
            guess = self.perception.classify(f)
            self.on_tick(Observation(f, guess))
            if guess.screen is Screen.CARAT_DIALOG:
                self._carat(Observation(f, guess))
            if guess.screen in NO_BACK and self._known(guess) and not is_black(f.image, th=self._thumb(f.image)):
                self.log(f"nav: back '{label}' refused on {guess.screen.value}")
                return None
            if self.clock() >= deadline:
                break
            self.sleep(self.cfg.poll_s)
        if self._blind_backs >= MAX_BLIND_BACKS:
            self.log(f"nav: back '{label}' refused: {MAX_BLIND_BACKS} Escapes already without a known screen")
            return None
        self._blind_backs += 1
        self.opened = None
        self._key(label)
        try:
            return self.observe(self.cfg.unknown_still_s)
        except NavError as e:
            if e.kind in ("unknown", "timeout"):
                return None
            raise

    # --- the wait ----------------------------------------------------------------------------------------------------

    def _wait(
        self,
        arrived: Callable[[Observation], bool],
        timeout_s: float,
        ours: Ours = _never,
        sent: _Sent | None = None,
        keep: Ours | None = None,
        keep_max_s: float = 0.0,
        frozen: Frozen | None = None,
        pause_unknown: str | None = None,
        unmoved: tuple[Screen, np.ndarray] | None = None,
    ) -> Observation:
        """Poll until a still observation satisfies `arrived`, handling interrupts; `_TimedOut` at `timeout_s`.
        `ours` marks extra dialogs (besides the one this run opened) that are arrivals, not interrupts. `sent` is a
        dialog input the caller just sent (cancel), so the same dialog isn't hit again too soon. A frame `keep` accepts
        starts the timeout again from that frame, up to `keep_max_s` after the wait began. `frozen` carries the frozen
        check over from an earlier wait (an edge's re-send). `pause_unknown` names an edge whose `on_unknown` is
        "pause": an unknown or unnamed dialog frame then raises `PauseRequested` (frame saved, nothing sent).
        `unmoved` is an edge's source screen and its frame before the input: that screen unchanged since the input
        for `no_effect_s` ends the wait (`_TimedOut`), so the edge can re-send before the frozen check calls the game
        frozen (replay golden-b since 588cb1b: a dropped Next waited out result_next's 25 s and was restarted)."""
        cfg = self.cfg
        begun = self.clock()
        deadline = begun + timeout_s
        settle = Stillness(cfg.still_diff, cfg.still_s)
        stuck = Stillness(cfg.still_diff, cfg.unknown_still_s)
        if frozen is None:
            frozen = Frozen(cfg.frozen_after_s, cfg.frozen_diff)
        inputs: dict[str, int] = {} if sent is None else {sent.dialog: 1}
        last: Observation | None = None
        carat_since: float | None = None  # when the carat dialog was first seen in this wait
        unmoved_since: float | None = None  # since when the source screen has shown its pre-input frame (`unmoved`)
        while True:
            f = self.device.frame()
            if self._before_settle(f):  # captured before the last input could show: never decide on it
                self.on_tick(last)
            elif self.perception.busy(f):  # "Connecting": not still, not unknown, not frozen; the timeout bounds it
                self._id_cache = None
                last = None  # nothing to judge the edge by (not a still source: no re-send)
                unmoved_since = None
                settle.reset()
                stuck.reset()
                frozen.reset()
                self.on_tick(None)
            else:
                guess = self.perception.classify(f)
                obs = last = Observation(f, guess)
                self.on_tick(obs)
                if guess.screen is Screen.CARAT_DIALOG and not self._item_list(obs):
                    # Only a carat dialog that stays CARAT_CONFIRM_S is Escaped: a reward popup fading in reads as one
                    # for a moment (live 2026-11-16: TROPHY WON! under its sparkles). Nothing is tapped meanwhile.
                    carat_since = self.clock() if carat_since is None else carat_since
                    if self.clock() - carat_since >= CARAT_CONFIRM_S:
                        self._carat(obs)
                    # a carat frame breaks any stillness built so far: a dialog read between carat frames (a
                    # flicker) needs still_s of carat-free frames before anything is tapped (cloud review, 2026-11-17)
                    settle.reset()
                    stuck.reset()
                    self._id_cache = None
                    self.sleep(cfg.poll_s)
                    continue
                carat_since = None
                if keep is not None and keep(obs):
                    deadline = max(deadline, min(self.clock() + timeout_s, begun + keep_max_s))
                th = self._thumb(f.image)
                black = is_black(f.image, th=th)
                known = self._known(guess) and not black
                still = settle.update(f, guess.screen, th)
                if not still:
                    self._id_cache = None
                else:
                    self._ambient = settle.ambient  # the pre-input check leaves out the same cells
                    self._steady = settle.steady
                spec: DialogSpec | None = None
                if still and not black and (guess.screen in REGISTRY_SCREENS or not known):
                    spec = self._identify(obs, th)
                    if spec is not None:
                        obs = last = Observation(f, guess, spec)
                        if spec.kind in ("commit", "info") and (spec.id == self.opened or ours(obs)):
                            if arrived(obs):
                                return self._arrive(obs)
                        else:
                            new = self._interrupt(obs, th, sent, inputs)
                            if new is not None:
                                sent = new
                                settle.reset()
                                stuck.reset()
                                frozen.reset()
                    elif guess.screen in REGISTRY_SCREENS:
                        if pause_unknown is not None:
                            raise self._pause(f"{pause_unknown}: uncatalogued screen (never Escape here)", obs)
                        raise self._fail("unregistered_dialog", obs, f"a {guess.screen.value} the registry can't name")
                if known or spec is not None:
                    stuck.reset()
                    if still and spec is None and guess.screen not in REGISTRY_SCREENS:
                        self.opened = None  # a still screen with no dialog on it: whatever this run opened is gone
                        if arrived(obs):
                            return self._arrive(obs)
                elif stuck.update(f, Screen.UNKNOWN, th):
                    if pause_unknown is not None and not black:
                        raise self._pause(f"{pause_unknown}: uncatalogued screen (never Escape here)", obs)
                    what: NavErrorKind = "black" if black else "unknown"
                    raise self._fail(what, obs, f"{what} screen, still for {cfg.unknown_still_s:g} s")
                if unmoved is not None and guess.screen is unmoved[0] and diff(th, unmoved[1]) <= cfg.still_diff:
                    unmoved_since = self.clock() if unmoved_since is None else unmoved_since
                    if self.clock() - unmoved_since >= cfg.no_effect_s:
                        raise _TimedOut(obs)
                else:
                    unmoved_since = None
                if frozen.update(f, th):
                    raise self._fail("frozen", obs, f"pixels unchanged for {cfg.frozen_after_s:g} s")
            if self.clock() >= deadline:
                raise _TimedOut(last)
            self.sleep(cfg.poll_s)

    def _interrupt(self, obs: Observation, th: np.ndarray, sent: _Sent | None, inputs: dict[str, int]) -> _Sent | None:
        """Handle a dialog met while waiting (module docstring). Returns the input it sent, or None (no input)."""
        spec = obs.dialog
        assert spec is not None
        if spec.kind == "carat":
            self._carat(obs)
        if spec.during is not None and self._edge_id != spec.during:
            raise self._pause(f"dialog {spec.id}: shown outside {spec.during} (not the bot's own)", obs)
        if spec.kind == "stop" or spec.action == "pause":
            raise self._pause(f"dialog {spec.id} ({spec.kind}): the owner has to look", obs)
        if spec.action == "restart" or (spec.kind == "error" and inputs.get(spec.id, 0) >= ERROR_RETRIES):
            raise self._fail("error_dialog", obs, f"dialog {spec.id}: the game needs a restart")
        if spec.kind != "commit" and spec.action == "wait":
            return None
        n = inputs.get(spec.id, 0)
        if sent is not None and sent.dialog == spec.id and diff(th, sent.th) <= self.cfg.still_diff:
            # Still there, unchanged, since our input: the game may just be slow. A second input now could land on
            # whatever is under the dialog once it closes, so wait dialog_timeout_s, then re-send once.
            if self.clock() - sent.t < self.cfg.dialog_timeout_s:
                return None
            if n >= 2:
                raise self._fail("no_effect", obs, f"dialog {spec.id} still there after {n} inputs")
        if n >= MAX_DIALOG_INPUTS:
            raise self._fail("no_effect", obs, f"dialog {spec.id} keeps coming back after {n} inputs")
        if not self._unchanged(th):
            return None
        if spec.kind == "commit" or spec.action == "back":
            self.log(f"nav: interrupt {spec.id} ({spec.kind}): Escape")
            self._key(f"cancel {spec.id}" if spec.kind == "commit" else f"{spec.id}:escape")
        elif spec.kind == "item":  # Recover TP's list: its item row's Use, the Carats row's icon allowed (dialogs.py)
            target = item_target(obs.frame.image, spec, self.lib)
            pressed = sent is not None and sent.dialog == spec.id and self.clock() - sent.t < self.cfg.dialog_timeout_s
            if target is None:
                if pressed:
                    return None
                raise self._fail("no_target", obs, f"dialog {spec.id}: its item row is not where it was")
            (x, y), area = target
            fresh = self.device.frame()  # the list again, just before the tap (security review 2026-11-16)
            again = item_target(fresh.image, spec, self.lib)
            moved = again is None or max(abs(again[0][0] - x), abs(again[0][1] - y)) > 6
            if moved or not is_item(fresh, spec, self.lib):
                return None  # moved or gone: the wait looks again
            self.log(f"nav: interrupt {spec.id} ({spec.kind}): tap its item's Use")
            self._tap(ref_to_norm(x, y), f"{spec.id}:use", carats_allowed_in=area)
        else:
            button = spec.button
            m = self.lib.find(obs.frame.image, button) if button is not None else None
            pressed = sent is not None and sent.dialog == spec.id and self.clock() - sent.t < self.cfg.dialog_timeout_s
            if m is None and pressed:
                return None  # just tapped: the button being pressed (sparkles over it) while the dialog closes
            if button is None or m is None:
                raise self._fail("no_target", obs, f"dialog {spec.id}: no {button} to tap")
            allowed = None
            if spec.kind == "reward":  # its carat icon is a reward: the Actor looks at all of the frame but that row
                allowed = reward_area(obs.frame.image, spec, self.lib)
                if allowed is None:
                    raise self._fail("no_target", obs, f"dialog {spec.id}: its reward row is not where it was")
            if spec.checkbox == "untick":  # the Epithet dialog: its box unticked first, read again before the tap
                ready = self._untick_before_tap(obs, spec, button)
                if ready is None:
                    return None  # it moved on after the box was unticked: the wait looks again
                m, th = ready
            self.log(f"nav: interrupt {spec.id} ({spec.kind}): tap {button}")
            self._tap(
                ref_to_norm(*m.center), f"{spec.id}:{button}", confirm=spec.ocr_confirm, carats_allowed_in=allowed
            )
        inputs[spec.id] = n + 1
        return _Sent(spec.id, th, self.clock())

    def _untick_before_tap(self, obs: Observation, spec: DialogSpec, button: str) -> tuple[Match, np.ndarray] | None:
        """An info dialog with "Do not show again" (Epithet): untick the box (`ensure_unticked`, at most two taps),
        then read it again on a settled frame. Returns the button's match on that frame and its thumbnail, or None
        when the dialog is gone by then. Still ticked or unreadable: save the frame and pause, sending nothing else
        (no Escape: this dialog has no Cancel, and the owner's setting must not change)."""
        try:
            unticked = ensure_unticked(self.actor, self._settled_frame, self.lib, f"{spec.id}:checkbox")
        except CaratBlocked:
            self._carat(None)
        if not unticked:
            raise self._pause(
                f"checkbox: 'Do not show again' still ticked or unreadable after 2 taps on {spec.id}", obs
            )
        f = self._settled_frame()
        guess = self.perception.classify(f)
        if guess.screen is Screen.CARAT_DIALOG:
            self._carat(Observation(f, guess))
        now = Observation(f, guess, self.perception.identify(f, guess))
        if now.dialog is None or now.dialog.id != spec.id:
            return None
        if checkbox_ticked(f, self.lib) is not False:  # a late tap can tick it again after it read grey
            raise self._pause(f"checkbox: 'Do not show again' ticked again (or unreadable) on {spec.id}", now)
        m = self.lib.find(f.image, button)
        if m is None:
            raise self._fail("no_target", now, f"dialog {spec.id}: no {button} to tap after its box was unticked")
        return m, self._thumb(f.image)

    # --- edges -------------------------------------------------------------------------------------------------------

    def _run(self, edge: Edge, obs: Observation) -> Observation:
        """One edge (`_run_edge`), remembering which is running: a dialog that belongs to an edge (`during`) is acted on
        only while that edge runs."""
        self._edge_id = edge.id
        try:
            return self._run_edge(edge, obs)
        finally:
            self._edge_id = None

    def _run_edge(self, edge: Edge, obs: Observation) -> Observation:
        def ours(o: Observation) -> bool:  # the dialog this edge opens is its arrival, not an interrupt
            return o.dialog is not None and o.dialog.id == edge.opens

        sent = 0
        rechecks = 0
        frozen = Frozen(self.cfg.frozen_after_s, self.cfg.frozen_diff)  # one clock over the input and its re-send
        while True:
            if obs.dialog is not None or obs.screen != edge.src:
                where = obs.dialog.id if obs.dialog is not None else obs.screen.value
                err = self._fail("no_path", obs, f"edge {edge.id} starts on {edge.src.value}, not {where}", save=False)
                err.unsent = sent == 0 and obs.dialog is None and self._known(obs.guess)
                raise err
            target = self._target(edge, obs)
            pre = self._thumb(obs.frame.image)
            pre_region = region_thumb(obs.frame.image, edge.change_region) if edge.change_region else None
            if not self._unchanged(pre) and not self._still_animated(edge.src):
                rechecks += 1
                if rechecks > MAX_RECHECKS:
                    raise self._fail("timeout", obs, f"edge {edge.id}: the screen kept moving before the input")
                obs = self.observe()
                continue
            self._send(edge, target)
            sent += 1
            try:
                out = self._wait_arrival(edge, pre, pre_region, ours, frozen)
            except _TimedOut as t:
                last = t.obs
                if (
                    edge.on_unknown == "pause"
                    and last is not None
                    and last.dialog is None
                    and not self._known_obs(last)
                ):
                    raise self._pause(f"{edge.id}: uncatalogued screen (never Escape here)", last) from None
                same = (
                    last is not None
                    and last.dialog is None
                    and last.screen == edge.src
                    and not self._changed(edge, last, pre, pre_region)
                )
                if same and not isinstance(edge.action, Wait) and sent <= edge.retries:
                    assert last is not None
                    self.log(f"nav: {edge.id} had no effect; sending it again")
                    obs = last
                    continue
                kind: NavErrorKind = "no_effect" if same and not isinstance(edge.action, Wait) else "timeout"
                arrived_at = "nothing still" if last is None else (last.dialog.id if last.dialog else last.screen.value)
                raise self._fail(kind, last, f"edge {edge.id}: {arrived_at} after {edge.timeout_s:g} s") from None
            if out.dialog is not None and out.dialog.id == edge.opens:
                self.opened = out.dialog.id
            return out

    def _wait_arrival(
        self, edge: Edge, pre: np.ndarray, pre_region: np.ndarray | None, ours: Ours, frozen: Frozen
    ) -> Observation:
        """Wait for the edge's arrival: up to its timeout, counted again from the last frame of the game's loading
        screen (when loading isn't one of its destinations), and at most LOADING_WAIT_S in all (call 14: loading waits
        <= 120 s). A slow load is the game working, not a lost input. The frozen check runs on across the re-send: a
        frozen game is caught frozen_after_s after its pixels stopped, not after two edge timeouts."""

        def loading(o: Observation) -> bool:
            return o.screen is Screen.LOADING and Screen.LOADING not in edge.dst and self._known(o.guess)

        return self._wait(
            partial(self._arrived, edge, pre, pre_region),
            edge.timeout_s,
            ours=ours,
            keep=loading,
            keep_max_s=LOADING_WAIT_S,
            frozen=frozen,
            pause_unknown=edge.id if edge.on_unknown == "pause" else None,
            # never for a commit edge: a commit is sent once, and a game that doesn't take it is a frozen game
            unmoved=None if isinstance(edge.action, Wait) or edge.commit else (edge.src, pre),
        )

    def _arrived(self, edge: Edge, pre: np.ndarray, pre_region: np.ndarray | None, o: Observation) -> bool:
        if o.screen not in edge.dst:
            return False
        if o.dialog is not None:
            return o.dialog.id == edge.opens
        if o.screen == edge.src:  # still (or back) on the source: only a changed frame shows the input worked
            return self._changed(edge, o, pre, pre_region)
        # Another screen from the edge's list is proof the input worked, `change` or not (live 2026-11-20: an event's
        # text box over the turn screen ended; next to nothing moved, the edge timed out and the game was restarted)
        return True

    def _changed(self, edge: Edge, o: Observation, pre: np.ndarray, pre_region: np.ndarray | None) -> bool:
        """The frame moved past still_diff, or the edge's change_region moved past region_change_diff."""
        if diff(self._thumb(o.frame.image), pre) > self.cfg.still_diff:
            return True
        if edge.change_region is None or pre_region is None:
            return False
        bar = self.cfg.region_change_diff if edge.change_diff is None else edge.change_diff
        return diff(region_thumb(o.frame.image, edge.change_region), pre_region) > bar

    def _target(self, edge: Edge, obs: Observation) -> NormPoint | None:
        selected = self._guard(edge, obs)
        a = edge.action
        if not isinstance(a, Tap):
            return None
        if a.at is not None:
            return ref_to_norm(*a.at)
        if a.facility is not None:
            name: str = a.facility
            if name == "selected":
                name = selected if selected is not None else self._read_selected(edge, obs)
            return FACILITY_PTS[name]
        assert a.template is not None
        if a.pick in ("top", "bottom"):
            hits = self.lib.find_all(obs.frame.image, a.template)
            pick = min if a.pick == "top" else max
            m = pick(hits, key=lambda h: h.box[1]) if hits else None
        elif a.index is not None:
            rows = sorted(self.lib.find_all(obs.frame.image, a.template), key=lambda h: h.box[1])
            if len(rows) < a.index:
                raise self._fail(
                    "no_target",
                    obs,
                    f"edge {edge.id}: {len(rows)} {a.template} match(es) on {obs.screen.value}, not {a.index}",
                )
            m = rows[a.index - 1]
        else:
            m = self.lib.find(obs.frame.image, a.template)
        if m is None:
            raise self._fail("no_target", obs, f"edge {edge.id}: {a.template} not found on {obs.screen.value}")
        (cx, cy), (dx, dy) = m.center, a.offset
        return ref_to_norm(cx + dx, cy + dy)

    def _guard(self, edge: Edge, obs: Observation) -> str | None:
        """Raise NavError("guard") unless the edge's guard holds; returns the selected facility when it read it."""
        g = edge.guard
        if g is None:
            return None
        if g in ("facility_selected", "facility_not_selected"):
            selected = self._read_selected(edge, obs)
            if g == "facility_not_selected" and (edge.arg is None or selected == edge.arg):
                raise self._fail("guard", obs, f"edge {edge.id}: {selected} is already selected; a tap trains", False)
            if g == "facility_selected" and edge.arg is not None and selected != edge.arg:
                raise self._fail("guard", obs, f"edge {edge.id}: {selected} selected, not {edge.arg}", save=False)
            return selected
        if g == "infirmary_active":
            names = [n for n in GREYED_INFIRMARY if n in self.lib.meta]
            if not names or any(self.lib.find(obs.frame.image, n) is not None for n in names):
                raise self._fail("guard", obs, f"edge {edge.id}: the Infirmary button is not active", save=False)
            return None
        if g == "unlocked":
            # A padlocked button (Races before Make Debut, Grand Concert lessons before turn 5) ignores taps; tapping
            # it looked like a hung game and recovery restarted it (live 2026-11-13). "locked" is a refusal.
            assert edge.arg is not None  # the graph checks it
            if self.lib.find(obs.frame.image, edge.arg) is not None:
                raise self._fail("locked", obs, f"edge {edge.id}: the button is locked ({edge.arg})", save=False)
            return None
        if g == "career_in_progress":
            # Home's plain CAREER button (no trainee, no date bubble) means no career is in progress: nothing to
            # continue, and starting one is the owner's (M5). Live 2026-11-13: without this the bot restarted the game.
            if "career_idle" in self.lib.meta and self.lib.find(obs.frame.image, "career_idle") is not None:
                raise self._fail("no_career", obs, f"edge {edge.id}: no career in progress (start one first)")
            return None
        if g == "career_idle":
            # The opposite (umabot run --new-career): a new career starts only from the plain CAREER button. With a
            # career in progress the same button resumes it, and a second career is never started over it.
            if "career_idle" not in self.lib.meta or self.lib.find(obs.frame.image, "career_idle") is None:
                raise self._fail("guard", obs, f"edge {edge.id}: a career is in progress (never start a second one)")
            return None
        raise self._fail("guard", obs, f"edge {edge.id}: unknown guard {g}", save=False)

    def _read_selected(self, edge: Edge, obs: Observation) -> str:
        try:
            selected = self.perception.selected(obs.frame)
        except Unsure as e:
            raise self._fail("guard", obs, f"edge {edge.id}: selected facility unsure ({e})") from None
        if selected not in FACILITY_PTS:
            raise self._fail("guard", obs, f"edge {edge.id}: selected facility {selected!r} unknown")
        return selected

    def _send(self, edge: Edge, target: NormPoint | None) -> None:
        a = edge.action
        if isinstance(a, Back):
            self.log(f"nav: {edge.id}: Escape")
            self._key(edge.id)
        elif isinstance(a, Tap):
            assert target is not None
            self.log(f"nav: {edge.id}: tap{' (confirm)' if edge.confirm else ''}{' COMMIT' if edge.commit else ''}")
            self._tap(target, edge.id, confirm=edge.confirm)
        elif isinstance(a, Drag):
            self.log(f"nav: {edge.id}: drag {a.start} -> {a.end}")
            self._id_cache = None
            try:
                self.actor.drag(ref_to_norm(*a.start), ref_to_norm(*a.end), edge.id)
            except CaratBlocked:
                self._carat(None)
        else:
            self.log(f"nav: {edge.id}: wait")

    # --- inputs ------------------------------------------------------------------------------------------------------

    def _tap(
        self,
        p: NormPoint,
        label: str,
        confirm: bool = False,
        carats_allowed_in: tuple[int, int, int, int] | None = None,
    ) -> None:
        self._id_cache = None
        try:
            if confirm:
                self.actor.confirm(p, label)
            else:
                self.actor.tap(p, label, carats_allowed_in=carats_allowed_in)
        except CaratBlocked:
            self._carat(None)

    def _key(self, label: str) -> None:
        self._id_cache = None
        self.actor.back(label)

    def _carat(self, obs: Observation | None) -> NoReturn:
        """Escape (never a click), save the frame, pause (call 3). Pauses even when the Escape couldn't be sent."""
        frame: Frame | None = obs.frame if obs is not None else None
        try:
            if frame is None:
                frame = self.device.frame()
            self.actor.back("cancel carat")
        except GameUnavailable as e:
            self.log(f"nav: carat dialog, Escape not sent: {e}")
        path = save_anomaly(self.run_dir, frame, "carat") if frame is not None else None
        self.log(f"nav: carat dialog on screen: Escape sent, never tapped; frame {path}; pausing")
        raise CaratPause("a carat dialog was on screen: dismissed with Escape, never tapped", path)

    # --- helpers -----------------------------------------------------------------------------------------------------

    def _known(self, guess: ScreenGuess) -> bool:
        """A screen the navigator may act on. A frame that two undeclared rules both match (`ambiguous_with:` in the
        guess's scores) is unsure, whatever the anchors' margin: it never acts on a guess (CLAUDE.md; overnight review
        2026-11-26). Declared overlaps (screens.yaml `overlaps`) are not ambiguous."""
        return (
            guess.screen not in LABEL_ONLY
            and guess.screen is not Screen.CARAT_DIALOG
            and guess.confidence >= self.cfg.min_confidence
            and not any(k.startswith("ambiguous_with:") for k in guess.scores)
        )

    def _known_obs(self, obs: Observation) -> bool:
        return self._known(obs.guess) and not is_black(obs.frame.image, th=self._thumb(obs.frame.image))

    def _thumb(self, img: np.ndarray) -> np.ndarray:
        """`watch.thumb`, remembered for the last image (a frame's image is never changed after capture; the
        reference held here keeps its id from being reused)."""
        c = self._thumb_cache
        if c is not None and c[0] is img:
            return c[1]
        th = thumb(img)
        self._thumb_cache = (img, th)
        return th

    def _before_settle(self, f: Frame) -> bool:
        last = self.device.last_click_t
        return last is not None and f.t < last + self.actor.settle_s

    def _unchanged(self, th: np.ndarray) -> bool:
        """The screen still looks like the observation the input was decided on (checked just before the input),
        leaving out the ambient cells (an idling character) the stillness check left out (live 2026-11-13)."""
        now = self._thumb(self.device.frame().image)
        if self._steady:  # settled by idle motion: the same bound that settled it (watch.STEADY_DIFF)
            return diff(now, th) <= STEADY_DIFF
        return masked_diff(now, th, self._ambient) <= self.cfg.still_diff

    def _still_animated(self, screen: Screen) -> bool:
        """For an ANIMATED screen (the title's video, the race), whose pixels never hold: the check just before an
        input is that a fresh frame is still that screen, known and not black."""
        if screen not in ANIMATED:
            return False
        f = self.device.frame()
        guess = self.perception.classify(f)
        return guess.screen is screen and self._known(guess) and not is_black(f.image, th=self._thumb(f.image))

    def _item_list(self, obs: Observation) -> bool:
        """A carat_dialog frame that is the Recover TP list (the registry's item entry: its item row, no Cancel/OK,
        every carat icon inside the Carats row's icon): its Use is tapped (Actor.tap still checks the rest of the
        frame). Anything else the classifier calls carat_dialog is Escaped and paused on (the module doc)."""
        spec = self.perception.identify(obs.frame, obs.guess)
        return spec is not None and spec.kind == "item"

    def _identify(self, obs: Observation, th: np.ndarray) -> DialogSpec | None:
        """`perception.identify`, once per still run of frames (it may read text)."""
        c = self._id_cache
        if c is not None and c[0] is obs.screen and diff(c[1], th) <= self.cfg.still_diff:
            return c[2]
        spec = self.perception.identify(obs.frame, obs.guess)
        self._id_cache = (obs.screen, th, spec)
        return spec

    def _settled_frame(self) -> Frame:
        """A still frame captured after the last input had time to show (for the checkbox and the confirm)."""
        still = Stillness(self.cfg.still_diff, self.cfg.still_s)
        deadline = self.clock() + self.cfg.dialog_timeout_s
        while True:
            f = self.device.frame()
            self.on_tick(None)
            if not self._before_settle(f) and still.update(f, Screen.DIALOG, self._thumb(f.image)):
                return f
            if self.clock() >= deadline:
                raise self._fail("timeout", None, f"the dialog didn't settle within {self.cfg.dialog_timeout_s:g} s")
            self.sleep(self.cfg.poll_s)

    def _arrive(self, obs: Observation) -> Observation:
        self._blind_backs = 0
        return obs

    def _fail(self, kind: NavErrorKind, obs: Observation | None, detail: str, save: bool = True) -> NavError:
        # a repeating failure (no_target every 1.5 s) keeps one frame per kind per NAV_FRAME_GAP_S
        path = (
            save_anomaly(self.run_dir, obs.frame, kind, min_gap_s=NAV_FRAME_GAP_S) if save and obs is not None else None
        )
        self.log(f"nav: {kind}: {detail}" + (f" (frame {path})" if path else ""))
        return NavError(kind, obs, detail, path)

    def _pause(self, reason: str, obs: Observation) -> PauseRequested:
        path = save_anomaly(self.run_dir, obs.frame, "pause")
        self.log(f"nav: pause: {reason} (frame {path})")
        return PauseRequested(reason, path)
