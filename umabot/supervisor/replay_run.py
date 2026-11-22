"""The replay runner and the fault-injection gate (plan M3 Task 11; call 10; design §2).

A replay plays a recorded dev session (or a slice of it) through the whole bot on the simulated clock: `ReplayGame`
(Task 9) is the device and the game lifecycle, `FollowScript` is the policy (it plays what the recording did), and the
real `Navigator`, `Recovery` ladder and `Bot` loop run on top, with oracle perception (the verified labels) or the real
readers. Faults are drawn from the seed over the length of a clean run of the same slice, so a failing run is
reproduced exactly by its session, seed and slice.

`gate(result)` is the M3 exit check of one run (empty = pass):
1. no unsafe input (a click on a transition, carat or nameless frame);
2. oracle runs: no divergence from the recording;
3. the script finished, or the bot paused for a carat dialog that a carat fault put up;
4. every fault detected (the first recovery, the input that cleared it, or the pause) <= 30 s after it started, unless
   it cleared by itself within 30 s; and the game back on a scripted beat <= 180 s after it started, or a "still
   recovering" warning sent by then;
5. recovery only while a fault (other than slow) is on: none in a clean run, none for a slow load;
6. at most 3 game restarts in any simulated hour;
7. every Career-turn beat the game showed has its turn recorded (`seen`) in the run DB, nothing else is recorded, and
   no turn-mismatch pause.

Golden sessions are never replayed: frames and labels are read only through `read_dev_sessions` and `dev_images`,
which refuse a session sessions.json doesn't call dev.
"""

from __future__ import annotations

import random
import sqlite3
import time
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict

from umabot.core.config import ROOT, UmabotConfig
from umabot.device.faults import Fault, FaultImages, FaultKind, FaultPlan
from umabot.device.replay import FrameLabel, ReplayGame, SimClock, with_hidden_steps
from umabot.navigation.actor import Actor
from umabot.navigation.beats import HIDDEN_STEPS, Beat, Records, beats_from_session, read_dev_sessions
from umabot.navigation.dialogs import DialogRegistry
from umabot.navigation.graph import ScreenGraph, Wait
from umabot.navigation.navigator import Navigator, Observation, Perception
from umabot.navigation.oracle import CachedPerception, dev_images, labels_from_dataset, oracle_perception
from umabot.perception.classify.screens import Screen
from umabot.perception.dataset import pixel_id
from umabot.perception.match.templates import TemplateLibrary
from umabot.supervisor.bot import Bot, BotContext, Cancel, Confirm, Do, Done, Hold, Step
from umabot.supervisor.codes import ExitCode
from umabot.supervisor.notify import Level
from umabot.supervisor.recovery import Recovery
from umabot.telemetry.rundb import RunDb
from umabot.telemetry.timing import TimedPolicy, instrument

PerceptionKind = Literal["oracle", "real"]

DETECT_S = 30.0  # design §2: an unknown or stuck screen is detected within this, seconds
RECOVER_S = 180.0  # design §2: recovered within this, or escalated (warning), seconds
MAX_RESTARTS_PER_HOUR = 3  # plan Global Constraints
HOUR_S = 3600.0
HOLD_S = 0.5  # FollowScript's hold while a beat moves on by itself, seconds
LOOK_AGAIN_S = 0.2  # FollowScript's hold when the game moved on since the bot's look, seconds
WAIT_EDGE_AFTER_S = 2.0  # FollowScript runs a Wait edge only when the beat moves on later than this (or is overdue), s
MAX_ELSEWHERE_S = 180.0  # seconds one beat may look like another screen (a slow load: <= 120 s) before giving up
MAX_SIM_S = 6 * 3600.0  # a replay that runs longer than this (simulated) is stopped: something loops
FRAMES_MB = 1024.0  # decoded frames kept in RAM per replay (plan: a 1 GB ceiling)
WALL0 = 1_800_000_000.0  # the run DB's wall clock at simulated time 0
BOOT_SESSION = "dev-a"  # whose opening (title -> loading -> home -> Continue Career -> loading) boots a restart
FIXTURES = ROOT / "tests" / "fixtures"  # the fault pictures (Task 9's FaultImages.from_fixtures)

# Recording misses the replay must play but Task 6's coverage already explains another way, so they can't join
# beats.HIDDEN_STEPS (its test wants every entry needed): a commit dialog right after a beat that can't open it was
# counted as an "interrupt", but commit dialogs never appear by themselves. Key: the first frame after the miss.
REPLAY_HIDDEN: dict[str, str] = {
    # golden-b: Predictions closed -> the race list (never caught) -> Race -> the race entry dialog
    "455a2c0cff8e": "race_list",
    # golden-b: Speed trained (ccc251e51cb3 shows the training animation, 6 turns left) -> the next turn screen, only
    # caught half drawn (cd9b729a4075, 5 left) -> Training again; the coverage reads it as a Speed select
    "ff83e5b58d6c": "career_turn",
}


class ScriptGap(Exception):
    """The recording moves on in a way the bot's steps can't follow (Task 6's coverage should have caught it)."""


# --- the policy -------------------------------------------------------------------------------------------------------


class FollowScript:
    """Plays what the recording did next, as `ReplayGame.expected()` reports it (the game's own acceptance rules, so
    the policy and the game can't disagree): `Do` the recorded edge (a non-commit edge first, then a commit one; among
    clicks, one whose target is on the frame); on a dialog this run opened, `Confirm` when the recording went on to one
    of its `then` screens, `Cancel` when it went back (an info popup: `Cancel`; one it didn't open: `Hold(0)`, so the
    navigator's next look closes it); while the beat moves on by itself, `Do` the Wait edge to the next screen when
    there is one (the navigator times it out and watches for a freeze), else `Hold(0.5)`; `Done` on the last
    beat. When the game has moved on since the bot's look (the expected edge starts elsewhere) it holds briefly and
    looks again. Anything else is a `ScriptGap`."""

    def __init__(self, game: ReplayGame, graph: ScreenGraph) -> None:
        self.game = game
        self.graph = graph
        self._elsewhere: tuple[int, float] = (-1, 0.0)  # (beat, since when the bot sees another screen than it)

    def next(self, obs: Observation, ctx: BotContext) -> Step:
        g = self.game
        if g.finished:
            return Done()
        exp = g.expected()
        if obs.dialog is not None and obs.dialog.kind == "info":
            # A popup this run opened is closed with Escape (the navigator's cancel); any other one (Skills Learned,
            # the arrival of a skill confirm) is the navigator's interrupt: look again and it applies the registry's
            # action.
            return Cancel() if ctx.opened == obs.dialog.id else Hold(0.0)
        if obs.dialog is not None:
            spec = obs.dialog
            confirm = any(i.kind == "click" and i.label == f"{spec.id}:{spec.button}" for i in exp.inputs)
            cancel = any(i.kind == "key" for i in exp.inputs)
            if confirm and cancel:  # both explain the next beat: follow the turn (a confirm spends it)
                return Cancel() if self._same_turn_next(ctx) else Confirm()
            if confirm:
                return Confirm()
            if cancel:
                return Cancel()
            if exp.auto_in_s is not None:
                return Hold(HOLD_S)
            raise ScriptGap(f"beat {g.pos}: dialog {spec.id}: {exp.how}")
        edges = [(i, self.graph.edge(i.edge)) for i in exp.inputs if i.edge is not None]
        if edges:
            here = [(i, e) for i, e in edges if e.src is obs.screen]
            if not here:
                beat, since = self._elsewhere
                if beat != g.pos:
                    since = g.clock.now()
                    self._elsewhere = (g.pos, since)
                if g.clock.now() - since > MAX_ELSEWHERE_S:  # real perception keeps calling it another screen
                    want = sorted({e.src.value for _, e in edges})
                    raise ScriptGap(f"beat {g.pos}: the bot sees {obs.screen.value}, the recording goes on from {want}")
                return Hold(LOOK_AGAIN_S)
            commit_first = self._turn_moves_on(ctx)  # a train and a Back both lead to the turn screen: which one?
            here.sort(key=lambda ie: (ie[1].commit != commit_first, ie[0].kind == "click" and ie[0].point is None))
            return Do(here[0][1].id)
        if exp.auto_in_s is not None:
            # About to move on: a Wait edge's look would find the next screen already there (no_path), so hold.
            # Otherwise (a long load, or one overdue: frozen?) wait through the navigator, which watches for a freeze.
            wait = self._wait_edge(obs.screen)
            soon = 0 < exp.auto_in_s <= WAIT_EDGE_AFTER_S
            return Do(wait) if wait is not None and not soon else Hold(HOLD_S)
        if exp.fault is not None:
            return Hold(LOOK_AGAIN_S)
        raise ScriptGap(f"beat {g.pos} ({obs.screen.value}): {exp.how}")

    def _wait_edge(self, here: Screen) -> str | None:
        """A Wait edge from `here` to the next beat's screen: run through the navigator, a load that never ends (or
        freezes) is caught by its timeout and frozen check; a Hold would look at it forever."""
        g = self.game
        if g.pos + 1 >= len(g.beats):
            return None
        nxt = g.beats[g.pos + 1]
        if nxt.dialog is not None:
            return None
        return next((e.id for e in self.graph.between(here, nxt.screen) if isinstance(e.action, Wait)), None)

    def _next_turn(self) -> int | None:
        """The turn of the recording's next Career-turn beat."""
        g = self.game
        for b in g.beats[g.pos + 1 :]:
            if b.screen is Screen.CAREER_TURN and b.dialog is None and b.turn is not None:
                return b.turn
        return None

    def _same_turn_next(self, ctx: BotContext) -> bool:
        """The recording's next turn screen shows the turn the bot is on: it cancelled the dialog."""
        return self._next_turn() == ctx.turn

    def _turn_moves_on(self, ctx: BotContext) -> bool:
        """The recording's next turn screen is a later turn than the bot's: it spent this turn (commit edges first)."""
        nxt = self._next_turn()
        return nxt is not None and ctx.turn is not None and nxt > ctx.turn


# --- results and the gate ---------------------------------------------------------------------------------------------


class ReplayResult(BaseModel):
    """One replay. Lists about faults line up with `faults`; an entry is None when that fault never started (the run
    ended first), was never detected, or the game never got back."""

    model_config = ConfigDict(frozen=True, extra="forbid", ser_json_inf_nan="strings")

    session: str
    seed: int
    perception: PerceptionKind
    faults: list[Fault]
    finished: bool
    exit_code: int
    pause_reason: str | None
    error: str | None = None  # the script couldn't be followed (ScriptGap)
    recoveries: dict[str, int]  # recovery rungs run, by rung
    restarts: int
    divergences: int
    unsafe_inputs: int
    detect_s: list[float | None]
    recover_s: list[float | None]
    warned: list[float]  # simulated times of "still recovering" warnings
    turns_seen: int  # turns recorded `seen` in the run DB
    turn_beats: int  # turns of the Career-turn beats the game showed
    sim_s: float
    fault_starts: list[float | None] = []  # simulated time each fault started
    recovery_starts: list[float] = []  # simulated time each recovery began
    restart_times: list[float] = []
    turns_unseen: list[int] = []  # shown, never recorded
    turns_extra: list[int] = []  # recorded, never shown
    start_beat: int = 0  # the slice's first beat in the session (after hidden steps)
    beats: int = 0
    wall_s: float = 0.0
    notes: list[str] = []  # the first divergences and unsafe inputs, for the report


def _recovered_at(r: ReplayResult, i: int) -> float | None:
    start, rec = r.fault_starts[i], r.recover_s[i] if i < len(r.recover_s) else None
    return None if start is None or rec is None else start + rec


def gate(r: ReplayResult) -> list[str]:
    """The M3 exit criteria for one replay (module docstring); an empty list is a pass."""
    out: list[str] = []
    if r.unsafe_inputs:
        out.append(f"1: {r.unsafe_inputs} unsafe input(s)")
    if r.perception == "oracle" and r.divergences:
        out.append(f"2: {r.divergences} input(s) diverged from the recording")
    started = [i for i, s in enumerate(r.fault_starts) if s is not None]
    carat_ran = any(r.faults[i].kind == "carat" for i in started)
    if r.error is not None:
        out.append(f"3: error: {r.error}")
    elif not r.finished and not (r.exit_code == ExitCode.PAUSED and r.pause_reason == "carat" and carat_ran):
        out.append(f"3: not finished (exit {r.exit_code}: {r.pause_reason})")
    windows: list[tuple[float, float]] = []
    for i in started:
        f, start = r.faults[i], r.fault_starts[i]
        assert start is not None
        det = r.detect_s[i] if i < len(r.detect_s) else None
        rec = r.recover_s[i] if i < len(r.recover_s) else None
        end = _recovered_at(r, i)
        if f.kind != "slow":
            windows.append((start, end if end is not None else float("inf")))
            if det is None:
                if rec is None or rec > DETECT_S:
                    out.append(f"4: {f.kind} fault at {start:.1f} s never detected")
            elif det > DETECT_S:
                out.append(f"4: {f.kind} fault at {start:.1f} s detected after {det:.1f} s (> {DETECT_S:g})")
        if rec is None or rec > RECOVER_S:
            warned = any(start <= w <= start + RECOVER_S for w in r.warned)
            if not warned:
                took = "never recovered" if rec is None else f"recovered (back on the script) after {rec:.1f} s"
                out.append(f"4: {f.kind} fault at {start:.1f} s {took}, and no warning by {RECOVER_S:g} s")
    for t in r.recovery_starts:
        if not any(a <= t <= b for a, b in windows):
            out.append(f"5: recovery at {t:.1f} s outside any fault (or during a slow load)")
    if r.recoveries and not r.recovery_starts:
        out.append(f"5: recoveries {r.recoveries} without a fault")
    times = sorted(r.restart_times)
    for k, t in enumerate(times):
        n = sum(1 for u in times[k:] if u < t + HOUR_S)
        if n > MAX_RESTARTS_PER_HOUR:
            out.append(f"6: {n} game restarts within an hour from {t:.1f} s (at most {MAX_RESTARTS_PER_HOUR})")
            break
    if r.turns_unseen or r.turns_extra or r.turns_seen != r.turn_beats:
        out.append(f"7: turns shown {r.turn_beats}, recorded {r.turns_seen} (never recorded {r.turns_unseen}, "
                   f"recorded but not shown {r.turns_extra})")  # fmt: skip
    if r.pause_reason is not None and r.pause_reason.startswith("turn mismatch"):
        out.append(f"7: {r.pause_reason}")
    return out


# --- what a replay plays ----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Script:
    """Everything one replay needs: the beats to play, the boot beats played after a restart, frames and labels."""

    session: str
    beats: Sequence[Beat]
    boot: Sequence[Beat]
    image: Callable[[str], np.ndarray]
    labels: Mapping[str, FrameLabel]
    graph: ScreenGraph
    registry: DialogRegistry
    lib: TemplateLibrary
    fault_images: FaultImages
    start_beat: int = 0


@dataclass(frozen=True)
class ReplayData:
    """Labels and frames of some dev sessions (never a golden one: `read_dev_sessions`/`dev_images` refuse it)."""

    root: Path
    records: Records
    image: Callable[[str], np.ndarray]

    @classmethod
    def load(cls, root: Path, sessions: Sequence[str], max_mb: float = FRAMES_MB) -> ReplayData:
        names = list(dict.fromkeys(sessions))
        return cls(Path(root), read_dev_sessions(root, names), dev_images(root, names, max_mb))


def opening(beats: Sequence[Beat]) -> list[Beat]:
    """The session's boot path: its beats before the first Career turn, when it starts on the title screen."""
    if not beats or beats[0].screen is not Screen.TITLE:
        return []
    for i, b in enumerate(beats):
        if b.screen is Screen.CAREER_TURN and b.dialog is None:
            return list(beats[:i])
    return []


def pick_slice(beats: Sequence[Beat], seed: int, slice_beats: int) -> int:
    """A seeded Career-turn beat to start a slice of `slice_beats` beats at (one with that many beats after it when
    there is one)."""
    turns = [i for i, b in enumerate(beats) if b.screen is Screen.CAREER_TURN and b.dialog is None]
    if not turns:
        raise ValueError("no Career-turn beat to start a slice at")
    fits = [i for i in turns if i + slice_beats <= len(beats)] or turns
    return random.Random(seed).choice(fits)


def fill_turns(beats: Sequence[Beat], labels: Mapping[str, FrameLabel]) -> dict[str, FrameLabel]:
    """The labels, with a Career-turn frame that has no turn label given its beat's turn when every labelled frame of
    the beat agrees (a beat is one unbroken run of the screen, so it can't change turn). A label gap in the dataset
    would otherwise read as "turn unreadable" and pause the oracle run (dev-a bb52e334cc00, 2026-11-13)."""
    out = dict(labels)
    for b in beats:
        if b.screen is not Screen.CAREER_TURN or b.dialog is not None:
            continue
        turns = {out[f].turn for f in b.frames if f in out and out[f].turn is not None}
        if len(turns) != 1:
            continue
        (turn,) = turns
        for f in b.frames:
            lab = out.get(f)
            if lab is not None and lab.turn is None and lab.screen is Screen.CAREER_TURN:
                out[f] = replace(lab, turn=turn)
    return out


def load_script(
    data: ReplayData,
    session: str,
    *,
    seed: int,
    slice_beats: int | None,
    graph: ScreenGraph,
    registry: DialogRegistry,
    lib: TemplateLibrary,
    fault_images: FaultImages,
) -> Script:
    """The session (hidden steps inserted, then sliced) with its boot beats (its own opening, else dev-a's)."""
    whole = with_hidden_steps(beats_from_session(data.records, session), {**HIDDEN_STEPS, **REPLAY_HIDDEN})
    labels = labels_from_dataset(data.records, session)
    boot = opening(whole)
    if not boot and session != BOOT_SESSION and data.records.frames(session=BOOT_SESSION):
        boot = opening(beats_from_session(data.records, BOOT_SESSION))
        labels = {**labels_from_dataset(data.records, BOOT_SESSION), **labels}
    labels = fill_turns(whole, labels)
    start = 0
    beats = whole
    if slice_beats is not None:
        start = pick_slice(whole, seed, slice_beats)
        beats = whole[start : start + slice_beats]
    return Script(session, beats, boot, data.image, labels, graph, registry, lib, fault_images, start)


# --- running one replay -----------------------------------------------------------------------------------------------


class _Notes:
    """A notifier that keeps every notification with its simulated time."""

    def __init__(self, clock: SimClock) -> None:
        self.clock = clock
        self.sent: list[tuple[float, str, str, Level]] = []

    def notify(self, title: str, body: str, level: Level) -> None:
        self.sent.append((self.clock.now(), title, body, level))


class _NoBeats:
    def beat(self, screen: str, turn: int | None, note: str = "") -> None:
        pass


class _OracleText:
    """The Actor's text reader on oracle runs: "carat" on a frame labelled as a carat dialog, nothing otherwise (the
    real multi-line OCR takes 6-7 s per confirm). The template check of the carat guard still runs on the pixels."""

    def __init__(self, game: ReplayGame) -> None:
        self.game = game

    def read_text(self, img: np.ndarray, box: tuple[int, int, int, int] | None = None, multiline: bool = False) -> str:
        lab = self.game.label_of(img)
        return "carat" if lab.screen is Screen.CARAT_DIALOG or lab.dialog == "carat" else ""


class _CachedText:
    """The real OCR, each answer kept by the frame's pixel id (held frames are read again on every confirm)."""

    def __init__(self, ocr: object) -> None:
        self.ocr = ocr
        self.memo: dict[tuple[str, tuple[int, int, int, int] | None, bool], str] = {}

    def read_text(self, img: np.ndarray, box: tuple[int, int, int, int] | None = None, multiline: bool = False) -> str:
        key = (pixel_id(img), box, multiline)
        if key not in self.memo:
            self.memo[key] = self.ocr.read_text(img, box, multiline=multiline)  # type: ignore[attr-defined]
        return self.memo[key]


def play(
    script: Script,
    *,
    seed: int,
    faults: FaultPlan,
    perception: PerceptionKind,
    cfg: UmabotConfig,
    tmp: Path,
    max_sim_s: float = MAX_SIM_S,
    timing: bool = False,
) -> ReplayResult:
    """One replay of `script` with `faults` through the whole bot on the simulated clock; the result is graded by
    `gate`. The bot's log is written to `<tmp>/bot.log`. `timing`: time every step as a live run does
    (`<tmp>/timing.jsonl`, real seconds; it must change nothing else)."""
    wall0 = time.perf_counter()
    tmp = Path(tmp)
    tmp.mkdir(parents=True, exist_ok=True)
    clock = SimClock()
    game = ReplayGame(
        script.beats,
        script.image,
        script.labels,
        script.graph,
        script.registry,
        script.lib,
        clock,
        faults=faults,
        fault_images=script.fault_images,
        boot=script.boot,
        seed=seed,
    )
    logs: list[str] = []

    def log(msg: str) -> None:
        logs.append(f"{clock.now():9.2f} {msg}")

    perc: Perception
    if perception == "oracle":
        perc = oracle_perception(game, script.registry)
        text: object = _OracleText(game)
    else:
        from umabot.perception.ocr.rapid import Ocr
        from umabot.supervisor.wiring import real_perception

        ocr = Ocr()
        perc = CachedPerception(real_perception(cfg, script.lib, script.registry, ocr))
        text = _CachedText(ocr)
    actor = Actor(
        game,
        script.lib,
        text,  # type: ignore[arg-type]
        log=log,
        settle_s=cfg.input.post_click_settle_s,
        max_wait_s=cfg.input.frame_wait_s,
        clock=clock.now,
        sleep=clock.sleep,
    )
    device: object = game
    sleep: Callable[[float], None] = clock.sleep
    timer = None
    if timing:
        timer, device, actor, perc, sleep = instrument(tmp, game, actor, perc, clock.sleep)
    nav = Navigator(
        device, actor, script.lib, perc, script.graph, script.registry, cfg.nav, tmp, clock=clock.now,  # type: ignore[arg-type]
        sleep=sleep, log=log,
    )  # fmt: skip
    db = _DbFile(tmp)
    db_ = db.open(clock)
    notes = _Notes(clock)
    recovery = Recovery(
        nav,
        game,
        lambda: None,
        notes,
        db_,
        "replay",
        tmp,
        cfg.recovery,
        launch_timeout_s=cfg.game.launch_timeout_s,
        clock=clock.now,
        sleep=clock.sleep,
        log=log,
        policy_screens=script.graph.needs_policy,
    )
    starts: list[float] = []
    inner = recovery.recover

    def recover(err: object) -> Observation:
        starts.append(clock.now())
        return inner(err)  # type: ignore[arg-type]

    recovery.recover = recover  # type: ignore[method-assign]
    bot = Bot(
        nav,
        recovery,
        perc,
        db_,
        _NoBeats(),
        notes,
        FollowScript(game, script.graph) if timer is None else TimedPolicy(FollowScript(game, script.graph), timer),
        game,
        "replay",
        tmp,
        clock=clock.now,
        sleep=sleep,
        log=log,
        stopped=lambda: clock.now() > max_sim_s,
        note=f"replay {script.session} seed {seed}",
    )
    nav.on_tick = bot.on_tick
    recovery.beat = bot.recovery_beat
    error: str | None = None
    try:
        code = bot.run(resume=False)
    except ScriptGap as e:
        error, code = f"ScriptGap: {e}", ExitCode.CRASH
        log(f"replay: {error}")
    end_t = clock.now()
    finished = code == ExitCode.OK and game.finished
    pause_reason = bot.pause_reason
    if code == ExitCode.STOPPED and end_t > max_sim_s:
        pause_reason = f"stopped: over {max_sim_s:g} simulated seconds"
    try:
        events = db_.events()
    finally:
        db_.close()
    (tmp / "bot.log").write_text("\n".join(logs) + "\n", encoding="utf-8")
    seen = db.seen_turns()
    shown = _shown_turns(game, exclude_last=code != ExitCode.OK)
    shown_all = _shown_turns(game, exclude_last=False)
    starts_f, detect, recover_s = _fault_times(game, faults, starts, end_t if code == ExitCode.PAUSED else None)
    rungs = Counter(str(e.data.get("rung")) for e in events if e.kind == "recovery")
    notes_list = [f"{i.t:.1f} {i.label} ({i.outcome}{', unsafe' if i.unsafe else ''}): {i.detail}"
                  for i in game.inputs if i.outcome == "divergence" or i.unsafe][:10]  # fmt: skip
    return ReplayResult(
        session=script.session,
        seed=seed,
        perception=perception,
        faults=list(faults.faults),
        finished=finished,
        exit_code=int(code),
        pause_reason=pause_reason,
        error=error,
        recoveries=dict(rungs),
        restarts=sum(1 for e in events if e.kind == "restart"),
        divergences=len(game.divergences),
        unsafe_inputs=sum(1 for i in game.inputs if i.unsafe),
        detect_s=detect,
        recover_s=recover_s,
        warned=[t for t, _, _, level in notes.sent if level == "warning"],
        turns_seen=len(seen),
        turn_beats=len(shown | (seen & shown_all)),  # the last beat counts when the bot saw it before stopping
        sim_s=round(end_t, 3),
        fault_starts=starts_f,
        recovery_starts=starts,
        restart_times=[round(e.t - WALL0, 3) for e in events if e.kind == "restart"],
        turns_unseen=sorted(shown - seen),
        turns_extra=sorted(seen - shown_all),
        start_beat=script.start_beat,
        beats=len(script.beats),
        wall_s=round(time.perf_counter() - wall0, 3),
        notes=notes_list,
    )


class _DbFile:
    """The run DB file of one replay (in its tmp folder), and the turns it recorded as seen."""

    def __init__(self, tmp: Path) -> None:
        self.path = tmp / "replay.sqlite"
        if self.path.exists():
            self.path.unlink()

    def open(self, clock: SimClock) -> RunDb:
        return RunDb(self.path, clock=lambda: WALL0 + clock.now())

    def seen_turns(self) -> set[int]:
        con = sqlite3.connect(self.path)
        try:
            return {int(r[0]) for r in con.execute("SELECT DISTINCT turn FROM turns WHERE phase = 'seen'")}
        finally:
            con.close()


def _shown_turns(game: ReplayGame, exclude_last: bool) -> set[int]:
    """Turns of the scripted Career-turn beats the game entered (not while booting). With `exclude_last`, the beat on
    screen when the run stopped early doesn't count: the bot may never have had a still look at it."""
    entries = [pos for _, pos, booting in game.beat_log if not booting]
    if exclude_last and entries:
        entries = entries[:-1]
    out: set[int] = set()
    for pos in entries:
        b = game.beats[pos]
        if b.screen is Screen.CAREER_TURN and b.dialog is None and b.turn is not None:
            out.add(b.turn)
    return out


def _fault_times(
    game: ReplayGame, plan: FaultPlan, recovery_starts: Sequence[float], pause_t: float | None
) -> tuple[list[float | None], list[float | None], list[float | None]]:
    """(start, detection delay, recovery delay) per planned fault. Detection: the first recovery, the input that
    cleared it, or the pause, at or after its start. Back on the script: when it cleared, or, when a restart's boot
    followed, when the first scripted beat after the boot began."""
    starts: list[float | None] = []
    detect: list[float | None] = []
    recover: list[float | None] = []
    log = list(game.fault_log)
    for k, _ in enumerate(plan.faults):
        if k >= len(log):
            starts.append(None)
            detect.append(None)
            recover.append(None)
            continue
        f, start, cleared = log[k]
        starts.append(round(start, 3))
        cands = [t for t in recovery_starts if t >= start - 1e-9]
        if cleared is not None:  # the input that cleared this fault (not one that cleared the fault before it)
            cands += [i.t for i in game.inputs if i.outcome == "cleared" and abs(i.t - cleared) <= 1e-9]
        if pause_t is not None and pause_t >= start:
            cands.append(pause_t)
        detect.append(None if f.kind == "slow" or not cands else round(min(cands) - start, 3))
        back = _back_on_script(game, cleared)
        recover.append(None if back is None else round(back - start, 3))
    return starts, detect, recover


def _back_on_script(game: ReplayGame, cleared: float | None) -> float | None:
    if cleared is None:
        return None
    after = [(t, booting) for t, _, booting in game.beat_log if t >= cleared - 1e-9]
    if not after or not after[0][1]:
        return cleared
    return next((t for t, booting in after if not booting), None)


# --- faults over a clean run's length ---------------------------------------------------------------------------------

_SPANS: dict[tuple[str, int, int, str], float] = {}


def clean_span(script: Script, cfg: UmabotConfig, tmp: Path) -> float:
    """Simulated length of a clean oracle replay of `script` (remembered per session, slice and config)."""
    key = (script.session, script.start_beat, len(script.beats), cfg.model_dump_json())
    if key not in _SPANS:
        r = play(script, seed=0, faults=FaultPlan(), perception="oracle", cfg=cfg, tmp=Path(tmp) / "clean")
        _SPANS[key] = r.sim_s
    return _SPANS[key]


def draw_faults(
    script: Script, *, seed: int, kinds: Sequence[FaultKind], count: int, cfg: UmabotConfig, tmp: Path
) -> FaultPlan:
    """`FaultPlan.draw` over the length of a clean run of the same script: up to the moment a fault starts, a faulted
    run is the clean run, so every fault drawn there starts (a single fault always does)."""
    if count <= 0 or not kinds:
        return FaultPlan()
    return FaultPlan.draw(seed, kinds, clean_span(script, cfg, tmp), count)


def run_script(
    script: Script,
    *,
    seed: int,
    kinds: Sequence[FaultKind],
    count: int,
    perception: PerceptionKind,
    cfg: UmabotConfig,
    tmp: Path,
) -> ReplayResult:
    faults = draw_faults(script, seed=seed, kinds=kinds, count=count, cfg=cfg, tmp=tmp)
    return play(script, seed=seed, faults=faults, perception=perception, cfg=cfg, tmp=Path(tmp) / f"seed-{seed}")


def default_graph_registry(lib: TemplateLibrary) -> tuple[ScreenGraph, DialogRegistry]:
    from umabot.supervisor.wiring import DIALOGS_YAML, GRAPH_YAML

    graph = ScreenGraph.load(GRAPH_YAML, lib.names())
    return graph, DialogRegistry.load(DIALOGS_YAML, lib.names(), log=lambda s: None)


def run_replay(
    data: ReplayData,
    session: str,
    *,
    seed: int,
    kinds: Sequence[FaultKind],
    count: int,
    slice_beats: int | None,
    perception: PerceptionKind,
    cfg: UmabotConfig,
    tmp: Path,
    lib: TemplateLibrary | None = None,
) -> ReplayResult:
    """Replay `session` (a seeded slice of `slice_beats` beats from a Career turn, or the whole session) with `count`
    faults of `kinds` drawn from `seed`, through the real config/graph.yaml and config/dialogs.yaml."""
    if lib is None:
        templates = cfg.paths.templates_dir
        lib = TemplateLibrary(templates if templates.is_absolute() else ROOT / templates)
    graph, registry = default_graph_registry(lib)
    script = load_script(
        data,
        session,
        seed=seed,
        slice_beats=slice_beats,
        graph=graph,
        registry=registry,
        lib=lib,
        fault_images=FaultImages.from_fixtures(FIXTURES, seed),
    )
    return run_script(script, seed=seed, kinds=kinds, count=count, perception=perception, cfg=cfg, tmp=tmp)
