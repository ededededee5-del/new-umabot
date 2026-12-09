"""The bot loop (plan M3 Task 10; calls 6, 12, 15; Review Focus 3 and 5).

Every test runs the real `Navigator` and the real `Recovery` on a `ScriptDevice` (fixture frames, the real dialog
registry and templates, a small graph whose taps are fixed points) with a fake clock, a run DB in tmp, and capturing
notifier and heartbeat. The screen, dialog and turn of each state come from lookups, not the real readers, so the tests
are fast. No real window, game, process or run DB is touched.
"""

from __future__ import annotations

import itertools
import sqlite3
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

import cv2
import numpy as np
import pytest

from tests.navigation.script_device import FakeClock, ScriptDevice, ScriptLib, ScriptLifecycle
from tests.policy.states import turn_state as make_state
from umabot.cli.main import Session
from umabot.core.config import NavConfig, NotifyConfig, RecoveryConfig, UmabotConfig
from umabot.core.geometry import NormPoint
from umabot.core.state import TurnState
from umabot.device.fake import FakeLifecycle
from umabot.device.port import Frame, GameLifecycle, InputDropped, InputUncertain, OwnerActivity
from umabot.navigation.actor import Actor
from umabot.navigation.dialogs import DialogRegistry, DialogSpec, checkbox_ticked
from umabot.navigation.graph import ScreenGraph
from umabot.navigation.navigator import Navigator, Observation, Perception
from umabot.perception.classify.screens import Screen, ScreenGuess
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.ocr.rapid import Ocr
from umabot.perception.readers.base import Unsure
from umabot.supervisor import wiring
from umabot.supervisor.bot import (
    UNCERTAIN_WAIT_S,
    Bot,
    BotContext,
    Cancel,
    Confirm,
    Do,
    Done,
    Go,
    GoPolicy,
    Hold,
    HoldPolicy,
    LiveFault,
    Step,
    TourPolicy,
)
from umabot.supervisor.codes import ExitCode
from umabot.supervisor.notify import Level
from umabot.supervisor.recovery import Recovery
from umabot.supervisor.wiring import build_bot, real_perception
from umabot.telemetry.log import RunContext
from umabot.telemetry.rundb import RunDb

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures"
TEMPLATES = ROOT / "assets" / "templates"
LIB = TemplateLibrary(TEMPLATES)
REG = DialogRegistry.load(ROOT / "config" / "dialogs.yaml", LIB.names(), log=lambda s: None)
WALL0 = 1_800_000_000.0  # the run DB's wall clock at fake time 0

# Taps at fixed points (the real graph's template taps are tested in Task 6); Back edges press Escape.
BOT_GRAPH = """
needs_policy: [event_choice]
edges:
  - {id: open_training, from: career_turn, tap: {at: [555, 856]}, to: [training_preview], timeout_s: 15}
  - {id: back_training, from: training_preview, back: {}, to: [career_turn], timeout_s: 15}
  - {id: train, from: training_preview, tap: {facility: selected}, to: [career_turn], timeout_s: 30, commit: true,
     confirm: true, guard: facility_selected}
  - {id: open_skills, from: career_turn, tap: {at: [756, 856]}, to: [skill_list], timeout_s: 15}
  - {id: back_skills, from: skill_list, back: {}, to: [career_turn], timeout_s: 15}
  - {id: open_races, from: career_turn, tap: {at: [761, 978]}, to: [race_list], timeout_s: 15,
     guard: unlocked, arg: lock_races}
  - {id: back_races, from: race_list, back: {}, to: [career_turn], timeout_s: 15}
  - {id: open_lessons, from: career_turn, tap: {at: [623, 974]}, to: [lessons], timeout_s: 15,
     guard: unlocked, arg: lock_lessons}
  - {id: back_lessons, from: lessons, back: {}, to: [career_turn], timeout_s: 15}
  - {id: rest, from: career_turn, tap: {at: [343, 856]}, to: [dialog], timeout_s: 15, opens: rest_confirm}
  - {id: recreation, from: career_turn, tap: {at: [450, 856]}, to: [dialog], timeout_s: 15, opens: recreation_confirm}
  - {id: choose_top, from: event_choice, tap: {at: [555, 600]}, to: [career_turn], timeout_s: 15, commit: true}
  - {id: tap_title, from: title, tap: {at: [555, 700]}, to: [loading, home], timeout_s: 30}
  - {id: boot_wait, from: loading, wait: {}, to: [home, career_turn], timeout_s: 120}
  - {id: open_career, from: home, tap: {at: [1500, 1000]}, to: [continue_career], timeout_s: 15}
  - {id: resume_career, from: continue_career, tap: {at: [700, 760]}, to: [loading, career_turn], timeout_s: 30}
"""
BOT_SCREENS = (
    Screen.CAREER_TURN,
    Screen.TRAINING_PREVIEW,
    Screen.SKILL_LIST,
    Screen.RACE_LIST,
    Screen.LESSONS,
    Screen.EVENT_CHOICE,
    Screen.TITLE,
    Screen.LOADING,
    Screen.HOME,
    Screen.CONTINUE_CAREER,
)
BOOT_LABELS = ["tap_title", "open_career", "resume_career"]
TOUR_LABELS = [
    "open_training",
    "back_training",
    "open_skills",
    "back_skills",
    "open_races",
    "back_races",
    "open_lessons",
    "back_lessons",
]


@cache
def image(rel: str) -> np.ndarray:
    out = cv2.imread(str(FIX / rel))
    assert out is not None, rel
    return out


@cache
def unticked(rel: str) -> np.ndarray:
    """The frame with its "Do not show again" tick turned grey (fact D1; as in the navigator's tests)."""
    img = image(rel).copy()
    x0, y0, x1, y1 = 437, 565, 479, 609
    box = img[y0:y1, x0:x1]
    hsv = cv2.cvtColor(box, cv2.COLOR_BGR2HSV)
    green = (hsv[..., 0] >= 35) & (hsv[..., 0] <= 85) & (hsv[..., 1] >= 100)
    grey = cv2.cvtColor(box, cv2.COLOR_BGR2GRAY)
    box[green] = np.repeat(grey[green][:, None], 3, axis=1)
    return img


@cache
def states() -> dict[str, np.ndarray]:
    # A post-debut turn (dev-a turn 14): every button live. The M1 fixtures are all before Make Debut, with Races
    # padlocked, which the open_races guard now refuses (live 2026-11-13).
    turn = image("screens/career_turn/dev-a-c8d96249393a.png")
    loading = image("screens/loading/dev-a-46e9ab28d5f6.png")
    return {
        "turn": turn,
        "turn9": turn.copy(),  # the next turn (its own state: the turn reader says 9)
        "turn5": turn.copy(),  # a turn screen that reads 5
        "turn12": turn.copy(),  # a turn screen that reads 12
        "turn10": turn.copy(),  # a turn screen that reads 10
        "raceday": image("screens/race_day/dev-a-015a79d9a230.png"),
        "paddock": image("screens/paddock/dev-a-2c307c2ba2c0.png"),
        "turn_locked": image("screens/career_turn/dev-m3-turn-locked.png"),  # Races and lessons padlocked
        "turn_m1": image("screens/career_turn/fs-20261112-195119-792.png"),  # the M1 turn fixture (reads turn 8)
        "turnx": turn.copy(),  # a turn screen whose turn can't be read
        "training": image("screens/training_preview/fs-20261112-195143-760.png"),
        "skills": image("screens/skill_list/fs-20261112-195157-368.png"),
        "races": image("screens/race_list/dev-a-864c3dbbe5eb.png"),
        "lessons": image("screens/lessons/fs-20261112-195207-831.png"),
        "rest": image("dialogs/rest_confirm/golden-b-f5af51ef2ada.png"),  # "Do not show again" ticked
        "rest_off": unticked("dialogs/rest_confirm/golden-b-f5af51ef2ada.png"),
        "rec": image("dialogs/recreation_confirm/dev-a-39b19a3cf03b.png"),  # unticked
        "carat": image("screens/carat_dialog/20261112-163559-023.png"),
        "choice": image("screens/event_choice/dev-a-13e50cbd826e.png"),
        "session": image("dialogs/session_error/golden-c-ba91f04f3c5c.png"),
        "stop": image("dialogs/session_error/golden-c-ba91f04f3c5c.png"),  # identified as `update` (a stop dialog)
        "odd": image("screens/transition/dev-a-c758cb3c6bb2.png"),
        "title": image("screens/title/dev-a-7b20a2f6ec16.png"),
        "loading": loading,
        "loading2": loading.copy(),
        "home": image("screens/home/golden-c-5e5d4b1b3318.png"),
        "cont": image("screens/continue_career/dev-a-5cbccb14131f.png"),
    }


SCREENS = {
    "turn": Screen.CAREER_TURN,
    "turn9": Screen.CAREER_TURN,
    "turn5": Screen.CAREER_TURN,
    "turn12": Screen.CAREER_TURN,
    "turn10": Screen.CAREER_TURN,
    "raceday": Screen.RACE_DAY,
    "paddock": Screen.PADDOCK,
    "turn_locked": Screen.CAREER_TURN,
    "turnx": Screen.CAREER_TURN,
    "training": Screen.TRAINING_PREVIEW,
    "skills": Screen.SKILL_LIST,
    "races": Screen.RACE_LIST,
    "lessons": Screen.LESSONS,
    "rest": Screen.DIALOG,
    "rest_off": Screen.DIALOG,
    "rec": Screen.DIALOG,
    "carat": Screen.CARAT_DIALOG,
    "choice": Screen.EVENT_CHOICE,
    "title": Screen.TITLE,
    "loading": Screen.LOADING,
    "loading2": Screen.LOADING,
    "home": Screen.HOME,
    "cont": Screen.CONTINUE_CAREER,
}
DIALOGS = {
    "rest": "rest_confirm",
    "rest_off": "rest_confirm",
    "rec": "recreation_confirm",
    "carat": "carat",
    "session": "session_error",
    "stop": "update",
}
TURNS = {"turn": 8, "turn9": 9, "turn5": 5, "turn12": 12, "turn10": 10, "turn_locked": 1}
MOVES: dict[tuple[str, str], str] = {
    ("turn", "open_training"): "training",
    ("training", "back_training"): "turn",
    ("turn", "open_skills"): "skills",
    ("skills", "back_skills"): "turn",
    ("turn", "open_races"): "races",
    ("races", "back_races"): "turn",
    ("turn", "open_lessons"): "lessons",
    ("lessons", "back_lessons"): "turn",
    ("turn", "rest"): "rest",
    ("rest", "rest_confirm:checkbox"): "rest_off",
    ("rest", "cancel rest_confirm"): "turn",
    ("rest_off", "cancel rest_confirm"): "turn",
    ("rest_off", "rest_confirm:ok_button"): "turn9",
    ("turn", "recreation"): "rec",
    ("rec", "cancel recreation_confirm"): "turn",
    ("training", "train"): "turn9",
    # the boot path after a relaunch: title -> loading -> home -> Continue Career -> Resume -> loading -> turn
    ("title", "tap_title"): "loading",
    ("home", "open_career"): "cont",
    ("cont", "resume_career"): "loading2",
}
AFTER = {"loading": (3.0, "home"), "loading2": (2.0, "turn")}


class Notes:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, Level]] = []

    def notify(self, title: str, body: str, level: Level) -> None:
        self.calls.append((title, body, level))

    def levels(self) -> list[Level]:
        return [c[2] for c in self.calls]


class Beats:
    """A heartbeat that remembers each main-loop beat: (clock time, screen, turn, note)."""

    def __init__(self, clock: FakeClock) -> None:
        self.clock = clock
        self.beats: list[tuple[float, str, int | None, str]] = []

    def beat(self, screen: str, turn: int | None, note: str = "") -> None:
        self.beats.append((self.clock.now(), screen, turn, note))

    def times(self) -> list[float]:
        return [b[0] for b in self.beats]


class Scripted:
    """A policy that returns `steps` in order, then Done; it remembers what it was shown."""

    def __init__(self, steps: Sequence[Step] = ()) -> None:
        self.steps = list(steps)
        self.seen: list[tuple[Screen, str | None, BotContext]] = []

    def next(self, obs: Observation, ctx: BotContext) -> Step:
        self.seen.append((obs.screen, obs.dialog.id if obs.dialog else None, ctx))
        return self.steps.pop(0) if self.steps else Done()


class OwnerDevice(ScriptDevice):
    """The owner grabs the mouse: every click raises OwnerActivity (as SendInputMouse does)."""

    def click(self, p: object, label: str) -> None:  # type: ignore[override]
        raise OwnerActivity("the mouse moved: you are using it, so the bot paused")


@dataclass
class Rig:
    dev: ScriptDevice
    nav: Navigator
    rec: Recovery
    db: RunDb
    clock: FakeClock
    notes: Notes
    hb: Beats
    lc: GameLifecycle
    tmp: Path
    logs: list[str] = field(default_factory=list)
    stop_at: float | None = None
    paused_until: float = -1.0

    def bot(self, policy: object = None, fault: LiveFault | None = None) -> Bot:
        b = Bot(
            self.nav,
            self.rec,
            self.nav.perception,
            self.db,
            self.hb,
            self.notes,
            policy if policy is not None else Scripted(),  # type: ignore[arg-type]
            self.lc,
            "run-1",
            self.tmp,
            clock=self.clock.now,
            sleep=self.clock.sleep,
            log=self.logs.append,
            fault=fault,
            stopped=lambda: self.stop_at is not None and self.clock.now() >= self.stop_at,
            paused=lambda: self.clock.now() < self.paused_until,
        )
        self.nav.on_tick = b.on_tick
        self.rec.beat = b.recovery_beat
        return b

    def rows(self, career: str | None = None) -> list[tuple[int, str, str | None, float]]:
        """(turn, phase, action, fake time) of every turn row, in order."""
        con = sqlite3.connect(self.db.path)
        try:
            sql = "SELECT turn, phase, action, t FROM turns" + (" WHERE career_id = ?" if career else "")
            got = con.execute(sql + " ORDER BY rowid", (career,) if career else ()).fetchall()
        finally:
            con.close()
        return [(int(r[0]), str(r[1]), r[2], float(r[3]) - WALL0) for r in got]

    def careers(self) -> list[str]:
        con = sqlite3.connect(self.db.path)
        try:
            return [str(r[0]) for r in con.execute("SELECT career_id FROM careers ORDER BY rowid")]
        finally:
            con.close()


_GRAPHS: dict[str, ScreenGraph] = {}


def graph(tmp_path: Path) -> ScreenGraph:
    if "g" not in _GRAPHS:
        p = tmp_path / "graph.yaml"
        p.write_text(BOT_GRAPH, encoding="utf-8")
        _GRAPHS["g"] = ScreenGraph.load(p, screens=BOT_SCREENS)
    return _GRAPHS["g"]


def rig(
    tmp_path: Path,
    start: str,
    moves: Mapping[tuple[str, str], str] | None = None,
    *,
    lifecycle: str = "fake",
    placed: Mapping[str, Mapping[str, tuple[int, int]]] | None = None,
    device: type[ScriptDevice] = ScriptDevice,
    turns: Mapping[str, int] | None = None,
    turn_state: Callable[[Frame], TurnState] | None = None,
    selected: Callable[[Frame], str] = lambda f: "speed",
    db: RunDb | None = None,
    cfg: RecoveryConfig | None = None,
    **dev_kw: object,
) -> Rig:
    clock = FakeClock()
    dev = device(
        states(),  # type: ignore[arg-type]
        start,
        {**MOVES, **(moves or {})},
        clock=clock,
        after={**AFTER, **dev_kw.pop("after", {})},  # type: ignore[dict-item]
        **dev_kw,  # type: ignore[arg-type]
    )
    lib = ScriptLib(TEMPLATES, dev, placed or {})  # type: ignore[arg-type]
    turn_of = {**TURNS, **(turns or {})}

    def classify(f: Frame) -> ScreenGuess:
        st = dev.state_of(f.image)
        screen = SCREENS.get(st, Screen.UNKNOWN) if st is not None else Screen.UNKNOWN
        return ScreenGuess(screen, 0.0 if screen is Screen.UNKNOWN else 1.0)

    def identify(f: Frame, g: ScreenGuess) -> DialogSpec | None:
        st = dev.state_of(f.image)
        did = DIALOGS.get(st) if st is not None else None
        return REG.get(did) if did else None

    def turn(f: Frame) -> int:
        st = dev.state_of(f.image)
        if st not in turn_of:
            raise Unsure("turn", f"not readable on {st}")
        return turn_of[st]

    logs: list[str] = []
    actor = Actor(dev, lib, NoOcr(), log=logs.append, clock=clock.now, sleep=clock.sleep)
    nav = Navigator(
        dev,
        actor,
        lib,
        Perception(classify=classify, identify=identify, selected=selected, turn=turn, turn_state=turn_state),
        graph(tmp_path),
        REG,
        NavConfig(),
        tmp_path,
        clock=clock.now,
        sleep=clock.sleep,
        log=logs.append,
    )
    the_db = db if db is not None else RunDb(tmp_path / "umabot.sqlite", clock=lambda: WALL0 + clock.now())
    notes = Notes()
    hb = Beats(clock)
    lc: GameLifecycle
    if lifecycle == "script":
        slc = ScriptLifecycle(dev)
        lc, reconnect = slc, slc.reconnect
    else:
        lc, reconnect = CloseTimes(clock), (lambda: None)
    recovery = Recovery(
        nav,
        lc,
        reconnect,
        notes,
        the_db,
        "run-1",
        tmp_path,
        cfg or RecoveryConfig(),
        launch_timeout_s=180.0,
        clock=clock.now,
        sleep=clock.sleep,
        beat=lambda: hb.beat("recovering", None),
        log=logs.append,
    )
    return Rig(
        dev=dev, nav=nav, rec=recovery, db=the_db, clock=clock, notes=notes, hb=hb, lc=lc, tmp=tmp_path, logs=logs
    )


class NoOcr:
    def read_text(self, img: np.ndarray, box: tuple[int, int, int, int] | None = None, multiline: bool = False) -> str:
        return ""


class CloseTimes(FakeLifecycle):
    """A FakeLifecycle that remembers when it was asked to close the game (and leaves the scripted game alone)."""

    def __init__(self, clock: FakeClock) -> None:
        super().__init__()
        self.clock = clock
        self.close_times: list[float] = []

    def close(self) -> bool:
        self.close_times.append(self.clock.now())
        return super().close()


def anomalies(run_dir: Path, kind: str) -> list[Path]:
    return sorted((run_dir / "anomalies").glob(f"*-{kind}.png"))


# --- the test frames are what the tests say they are -------------------------------------------------------------


def test_fixture_frames_show_what_the_tests_rely_on() -> None:
    s = states()
    vp = ScriptDevice(s, "turn").viewport  # type: ignore[arg-type]
    assert checkbox_ticked(Frame(s["rest"], 0.0, vp), LIB) is True
    assert checkbox_ticked(Frame(s["rest_off"], 0.0, vp), LIB) is False
    assert checkbox_ticked(Frame(s["rec"], 0.0, vp), LIB) is False
    assert LIB.find(s["rest_off"], "ok_button") is not None
    for name in ("turn", "training", "skills", "races", "lessons", "rest", "rec", "title", "home", "cont", "choice"):
        assert LIB.find(s[name], "carat_icon") is None, name
    assert LIB.find(s["carat"], "carat_icon") is not None


# --- persistence: seen -> intended -> done, resume and reconcile (Review Focus 3 and 5) ------------------------------


def test_turn_mismatch_pauses(tmp_path: Path) -> None:  # Review Focus 5: stored 5, the screen shows 8
    r = rig(tmp_path, "turn")
    career = r.db.open_career()
    r.db.seen(career, 5, None, "career_turn")
    assert r.bot(HoldPolicy()).run(resume=True) == ExitCode.PAUSED
    assert r.notes.calls[-1][2] == "pause" and "turn mismatch" in r.notes.calls[-1][1]
    assert r.rows(career) == [(5, "seen", None, 0.0)]  # nothing overwritten
    assert r.careers() == [career] and r.dev.labels == []
    assert anomalies(tmp_path, "pause")


def test_resume_after_intent_cancels_commit_dialog(tmp_path: Path) -> None:  # Review Focus 3
    r = rig(tmp_path, "rest")  # the bot died with the Rest dialog open; the new run didn't open it
    career = r.db.open_career()
    r.db.seen(career, 8, None, "career_turn")
    r.db.intend(career, 8, "rest")
    policy = Scripted()
    assert r.bot(policy).run(resume=True) == ExitCode.OK
    assert ("escape", "cancel rest_confirm") in r.dev.keys
    assert not any(label.endswith(":ok_button") for label in r.dev.labels) and r.dev.clicks == []
    assert policy.seen[-1][2] == BotContext(career_id=career, turn=8, resume="redecide", opened=None)
    assert [row[1] for row in r.rows(career)] == ["seen", "intended"]  # the intent is not marked done


def test_intent_written_before_commit_input(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")
    assert r.bot(Scripted([Do("rest"), Confirm()])).run(resume=False) == ExitCode.OK
    (career,) = r.careers()
    rows = r.rows(career)
    assert [(t, p, a) for t, p, a, _ in rows] == [
        (8, "seen", None),
        (8, "intended", "rest"),
        (8, "done", "rest"),
        (9, "seen", None),
    ]
    ok_t = r.dev.input_times["rest_confirm:ok_button"]
    assert rows[1][3] < r.dev.input_times["rest"] < ok_t < rows[2][3]
    # "Do not show again" was unticked before OK, and OK was sent once
    assert r.dev.labels == ["rest", "rest_confirm:checkbox", "rest_confirm:ok_button"]


def test_commit_edge_intent_then_done_on_arrival(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")
    assert r.bot(Scripted([Go(Screen.TRAINING_PREVIEW), Do("train")])).run(resume=False) == ExitCode.OK
    (career,) = r.careers()
    rows = r.rows(career)
    assert [(t, p, a) for t, p, a, _ in rows] == [
        (8, "seen", None),
        (8, "intended", "train"),
        (8, "done", "train"),
        (9, "seen", None),
    ]
    assert rows[1][3] < r.dev.input_times["train"] < rows[2][3]


def test_commit_done_on_arrival_when_the_turn_stays(tmp_path: Path) -> None:
    # A commit that doesn't spend the turn (a skill buy, say): `done` comes from the verified arrival itself.
    r = rig(tmp_path, "turn", {("training", "train"): "turn"})
    assert r.bot(Scripted([Go(Screen.TRAINING_PREVIEW), Do("train"), Hold(1.0)])).run(resume=False) == ExitCode.OK
    (career,) = r.careers()
    assert [(t, p, a) for t, p, a, _ in r.rows(career)] == [
        (8, "seen", None),
        (8, "intended", "train"),
        (8, "done", "train"),
    ]


def test_cancel_withdraws_the_intent(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")
    assert r.bot(Scripted([Do("recreation"), Cancel(), Hold(1.0)])).run(resume=False) == ExitCode.OK
    (career,) = r.careers()
    assert [(t, p, a) for t, p, a, _ in r.rows(career)] == [
        (8, "seen", None),
        (8, "intended", "recreation"),
        (8, "seen", None),  # back on the turn screen, deciding afresh: a resume continues instead of re-deciding
    ]
    assert r.dev.keys == [("escape", "cancel recreation_confirm")]


def test_hold_policy_persists_turn_once_per_turn(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", after={"turn": (20.0, "turn9")})  # the owner plays a turn while the bot holds
    r.stop_at = 40.0
    policy = HoldPolicy(poll_s=2.0)
    assert r.bot(policy).run(resume=False) == ExitCode.STOPPED
    (career,) = r.careers()
    assert [(t, p) for t, p, _, _ in r.rows(career)] == [(8, "seen"), (9, "seen")]
    assert r.dev.labels == []  # holding sends nothing


def test_resume_continues_same_career(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")
    r.stop_at = 5.0
    assert r.bot(HoldPolicy()).run(resume=False) == ExitCode.STOPPED
    (career,) = r.careers()
    r.stop_at = r.clock.now() + 5.0
    policy = Scripted([Hold(1.0)])
    assert r.bot(policy).run(resume=True) == ExitCode.OK
    assert r.careers() == [career]  # no new career row
    assert [(t, p) for t, p, _, _ in r.rows(career)] == [(8, "seen")]  # turn 8 is not recorded twice
    assert policy.seen[0][2] == BotContext(career_id=career, turn=8, resume="continue", opened=None)
    assert "resume continue turn 8" in r.logs


def test_resume_without_a_career_opens_one(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")
    policy = Scripted()
    assert r.bot(policy).run(resume=True) == ExitCode.OK
    (career,) = r.careers()
    assert policy.seen[0][2] == BotContext(career_id=career, turn=8, resume="fresh", opened=None)


def test_next_turn_marks_intent_done(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn9")  # the bot died after OK; the game moved on to turn 9
    career = r.db.open_career()
    r.db.seen(career, 8, None, "career_turn")
    r.db.intend(career, 8, "rest")
    policy = Scripted()
    assert r.bot(policy).run(resume=True) == ExitCode.OK
    assert [(t, p, a) for t, p, a, _ in r.rows(career)] == [
        (8, "seen", None),
        (8, "intended", "rest"),
        (8, "done", "rest"),
        (9, "seen", None),
    ]
    assert policy.seen[0][2].resume == "next_turn" and r.dev.labels == []


def test_turn_unreadable_three_times_pauses(tmp_path: Path) -> None:
    r = rig(tmp_path, "turnx")
    assert r.bot(HoldPolicy()).run(resume=False) == ExitCode.PAUSED
    assert r.notes.levels() == ["pause"] and "turn unreadable" in r.notes.calls[0][1]
    assert sum("turn unreadable" in s or "turn unsure" in s for s in r.logs) >= 3
    assert r.dev.labels == [] and r.rows() == [] and anomalies(tmp_path, "pause")


def test_turn_never_goes_back(tmp_path: Path) -> None:  # a misread lower turn is not stored; three of them pause
    r = rig(tmp_path, "turn", after={"turn": (5.0, "turn5")})
    assert r.bot(HoldPolicy()).run(resume=False) == ExitCode.PAUSED
    (career,) = r.careers()
    assert [(t, p) for t, p, _, _ in r.rows(career)] == [(8, "seen")]
    assert "turn unreadable" in r.notes.calls[-1][1]


def test_unreadable_turn_then_read_resets_the_count(tmp_path: Path) -> None:
    r = rig(tmp_path, "turnx", after={"turnx": (0.9, "turn")})  # two unsure reads, then the turn reads
    r.stop_at = 10.0
    assert r.bot(HoldPolicy()).run(resume=False) == ExitCode.STOPPED
    assert r.notes.calls == []


# --- exits (call 6) ---------------------------------------------------------------------------------------------------


def test_carat_exits_paused(tmp_path: Path) -> None:
    r = rig(tmp_path, "carat")
    b = r.bot(HoldPolicy())
    assert b.run(resume=False) == ExitCode.PAUSED
    assert r.dev.clicks == [] and r.dev.keys == [("escape", "cancel carat")]
    assert r.notes.levels() == ["pause"] and "carat" in r.notes.calls[0][1].lower()
    assert b.pause_reason == "carat"
    assert [e.data["reason"] for e in r.db.events("pause")] == ["carat"]
    assert anomalies(tmp_path, "carat")


def test_carat_while_unticking_is_escaped_never_tapped(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", placed={"carat_icon": {"rest": (700, 300)}})  # a carat icon shows on the dialog
    b = r.bot(Scripted([Do("rest"), Cancel()]))
    assert b.run(resume=False) == ExitCode.PAUSED
    assert r.dev.labels == ["rest", "cancel carat"] and r.dev.keys == [("escape", "cancel carat")]
    assert b.pause_reason == "carat" and r.notes.levels() == ["pause"]


def test_stop_dialog_pauses_and_notifies_once(tmp_path: Path) -> None:
    r = rig(tmp_path, "stop")  # a stop dialog (Session Error taps its Title Screen button since 2026-11-14)
    b = r.bot(HoldPolicy())
    assert b.run(resume=False) == ExitCode.PAUSED
    assert r.notes.levels() == ["pause"] and r.dev.clicks == []
    assert b.pause_reason is not None and "update" in b.pause_reason


def test_recovery_pause_is_not_notified_twice(tmp_path: Path) -> None:
    # An unknown screen that never answers: BACK x2 -> HOME -> RESTART (refused: the dry-run lifecycle) -> PAUSE.
    r = rig(tmp_path, "odd")
    r.lc.close = lambda: False  # type: ignore[method-assign]
    b = r.bot(HoldPolicy())
    assert b.run(resume=False) == ExitCode.PAUSED
    assert r.notes.levels() == ["pause"]  # Recovery's own notification only
    assert r.dev.clicks == [] and all(k == "escape" for k, _ in r.dev.keys)
    assert b.pause_reason is not None and "would not close" in b.pause_reason


def test_owner_activity_exits_owner(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", device=OwnerDevice)
    assert r.bot(Scripted([Do("open_training")])).run(resume=False) == ExitCode.OWNER
    assert r.notes.calls == [] and r.db.events("recovery") == []  # the owner is there: no recovery, no toast


def test_stop_key_exits_stopped(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")
    r.stop_at = 5.0
    assert r.bot(HoldPolicy()).run(resume=False) == ExitCode.STOPPED
    assert r.clock.now() < 6.5


def test_stop_key_ends_a_long_wait(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", lead_in={"training": 25.0})  # the training screen takes 25 s to settle
    r.stop_at = 3.0
    assert r.bot(Scripted([Go(Screen.TRAINING_PREVIEW)])).run(resume=False) == ExitCode.STOPPED
    assert r.clock.now() < 4.0 and r.db.events("recovery") == []


def test_pause_key_holds_without_input(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")
    r.paused_until = 12.0
    assert r.bot(Scripted([Do("open_training")])).run(resume=False) == ExitCode.OK
    assert r.dev.input_times["open_training"] >= 12.0


def test_needs_policy_screen_pauses_without_input(tmp_path: Path) -> None:
    r = rig(tmp_path, "choice")  # an event choice: M3 has no policy for it, and no way round it
    b = r.bot(HoldPolicy())
    assert b.run(resume=False) == ExitCode.PAUSED
    assert r.dev.labels == [] and r.db.events("recovery") == []
    assert b.pause_reason is not None and "event_choice" in b.pause_reason


# --- tour (call 15) --------------------------------------------------------------------------------------------------


def test_tour_visits_each_stop_and_never_commits(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", moves={("rest", "cancel rest_confirm"): "turn"})
    assert r.bot(TourPolicy()).run(resume=False) == ExitCode.OK
    assert r.dev.labels == [
        *TOUR_LABELS,
        "rest",
        "rest_confirm:checkbox",
        "cancel rest_confirm",
        "recreation",
        "cancel recreation_confirm",
    ]
    assert not any(label.endswith(":ok_button") for label in r.dev.labels)
    assert not any(r.nav.graph.edge(label).commit for label in r.dev.labels if label in ("train", "choose_top"))
    (career,) = r.careers()
    assert {t for t, _, _, _ in r.rows(career)} == {8}  # the turn never moved


def test_tour_unticks_a_ticked_box_then_cancels(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")
    assert r.bot(TourPolicy(stops=(), dialogs=("rest", "recreation"))).run(resume=False) == ExitCode.OK
    assert r.dev.labels == [
        "rest",
        "rest_confirm:checkbox",
        "cancel rest_confirm",
        "recreation",
        "cancel recreation_confirm",
    ]
    reads = [(e.data["dialog"], e.data["ticked"]) for e in r.db.events("checkbox")]
    assert reads == [("rest_confirm", True), ("recreation_confirm", False)]
    assert any("rest_confirm" in s and "unticked" in s for s in r.logs)


def test_tour_rounds(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")
    assert r.bot(TourPolicy(stops=(Screen.SKILL_LIST,), dialogs=(), rounds=2)).run(resume=False) == ExitCode.OK
    assert r.dev.labels == ["open_skills", "back_skills"] * 2


def test_tour_rounds_zero_runs_until_stopped(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")
    r.stop_at = 60.0
    assert r.bot(TourPolicy(stops=(Screen.SKILL_LIST,), dialogs=(), rounds=0)).run(resume=False) == ExitCode.STOPPED
    assert r.dev.labels.count("open_skills") >= 3


def test_tour_skips_a_dialog_that_did_not_open(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", ignore={"recreation": 9})  # Recreation does nothing (no_effect -> recovery)
    r.stop_at = 300.0
    code = r.bot(TourPolicy(stops=(), dialogs=("recreation",))).run(resume=False)
    assert code in (ExitCode.OK, ExitCode.PAUSED)
    assert not any(label.endswith(":ok_button") for label in r.dev.labels)
    assert "cancel recreation_confirm" not in r.dev.labels


def test_a_run_that_is_not_a_career_leaves_the_careers_alone(tmp_path: Path) -> None:
    # M7 dailies (review S1): `umabot dailies` between careers must not end a career left open mid-way, and must not
    # leave a row of its own open for `run --resume` to take for a career.
    r = rig(tmp_path, "turn")
    open_career = r.db.open_career("run")
    b = r.bot(Scripted())
    b.career_run = False
    b.note = "dailies"
    assert b.run(resume=True) == ExitCode.OK  # even with --resume: it never resumes a career
    assert b.career != open_career
    assert r.db.current_career() == open_career  # still open, still the one --resume finds
    con = sqlite3.connect(r.db.path)
    try:
        ended = con.execute("SELECT ended FROM careers WHERE career_id = ?", (b.career,)).fetchone()[0]
    finally:
        con.close()
    assert ended is not None  # its own row is closed on exit


def test_go_policy_arrives_then_done(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")
    assert r.bot(GoPolicy(Screen.LESSONS)).run(resume=False) == ExitCode.OK
    assert r.dev.labels == ["open_lessons"] and r.dev.state == "lessons"


# --- heartbeat, recovery and faults ------------------------------------------------------------------------------


def test_heartbeat_progress_each_tick(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", lead_in={"training": 12.0})  # a long wait inside one navigator call
    assert r.bot(Scripted([Go(Screen.TRAINING_PREVIEW)])).run(resume=False) == ExitCode.OK
    times = r.hb.times()
    assert times[0] <= 1.0 and times[-1] >= 12.0
    assert max(b - a for a, b in itertools.pairwise(times)) <= 1.2  # at least one beat a second
    assert any(b[2] == 8 for b in r.hb.beats)  # the turn goes along once read


def test_live_fault_closed_calls_lifecycle_at_its_times(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")
    r.stop_at = 105.0
    assert r.bot(HoldPolicy(), fault=LiveFault("closed", 40.0, 30.0)).run(resume=False) == ExitCode.STOPPED
    times = r.lc.close_times  # type: ignore[attr-defined]
    assert len(times) == 3
    for got, want in zip(times, (40.0, 70.0, 100.0), strict=True):
        assert want <= got <= want + 1.5
    assert [e.data["kind"] for e in r.db.events("fault")] == ["closed"] * 3


def test_closed_game_restarts_and_reconciles_the_turn(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", lifecycle="script")
    r.stop_at = 200.0
    assert r.bot(HoldPolicy(), fault=LiveFault("closed", 10.0)).run(resume=False) == ExitCode.STOPPED
    lc: ScriptLifecycle = r.lc  # type: ignore[assignment]
    assert lc.launches == 1 and 10.0 <= lc.close_times[0] <= 11.5
    assert r.dev.labels == BOOT_LABELS and r.dev.keys == []  # only the boot path's taps
    assert len(r.db.events("restart")) == 1
    assert [e.data["kind"] for e in r.db.events("resume")] == ["fresh", "continue"]
    (career,) = r.careers()
    assert [(t, p) for t, p, _, _ in r.rows(career)] == [(8, "seen")]
    assert r.notes.calls == []  # recovered within 180 s: nothing to tell


def test_turn_mismatch_after_a_restart_pauses(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", lifecycle="script", after={"loading2": (2.0, "turn12")})  # the game came back elsewhere
    r.stop_at = 300.0
    b = r.bot(HoldPolicy(), fault=LiveFault("closed", 10.0))
    assert b.run(resume=False) == ExitCode.PAUSED
    assert b.pause_reason is not None and "turn mismatch" in b.pause_reason
    (career,) = r.careers()
    assert [(t, p) for t, p, _, _ in r.rows(career)] == [(8, "seen")]  # nothing overwritten


class HoldAnywhere:
    """Holds on whatever screen it is shown (a race day included): only the bot's own bookkeeping runs."""

    def next(self, obs: Observation, ctx: BotContext) -> Step:
        return Hold(1.0)


def test_a_restart_after_a_race_day_resumes_on_the_turn_after_it(tmp_path: Path) -> None:
    # Replay gate (Task 11): turn 8 was seen, turn 9 was a goal race (race-day screen, no turn screen), the game was
    # closed and came back on turn 10. The race day the bot logged accounts for the skipped turn: no "turn mismatch".
    r = rig(tmp_path, "turn", lifecycle="script", after={"turn": (3.0, "raceday"), "loading2": (2.0, "turn10")})
    r.stop_at = 200.0
    b = r.bot(HoldAnywhere(), fault=LiveFault("closed", 10.0))
    assert b.run(resume=False) == ExitCode.STOPPED, b.pause_reason
    assert [e.data["kind"] for e in r.db.events("resume")] == ["fresh", "next_turn"]
    assert len(r.db.events("race_day")) == 1  # held on the race day for several looks: logged once
    (career,) = r.careers()
    assert [(t, p) for t, p, _, _ in r.rows(career)] == [(8, "seen"), (10, "seen")]


def test_a_race_reached_without_its_race_day_screen_still_counts(tmp_path: Path) -> None:
    # live 2026-11-14 turn 48: a restart came back on the race list, so the race-day screen was never seen; the race
    # was run (paddock) and the next start read turn 49 against a stored 47: "turn mismatch". The paddock counts too.
    r = rig(tmp_path, "turn", lifecycle="script", after={"turn": (3.0, "paddock"), "loading2": (2.0, "turn10")})
    r.stop_at = 200.0
    b = r.bot(HoldAnywhere(), fault=LiveFault("closed", 10.0))
    assert b.run(resume=False) == ExitCode.STOPPED, b.pause_reason
    assert [e.data["kind"] for e in r.db.events("resume")] == ["fresh", "next_turn"]
    assert len(r.db.events("race_day")) == 1


def test_a_race_day_before_the_first_turn_read_counts_after_the_stored_turn(tmp_path: Path) -> None:
    # live 2026-11-16 (Maruzensky): a resume landed on the training screen (turn 67 stored), trained before any turn
    # was read, ran turn 68's goal race and logged it "after turn None"; turn 69 then read as a turn mismatch
    first = rig(tmp_path, "turn")
    first.stop_at = 20.0
    first.bot(HoldPolicy()).run(resume=False)  # stores turn 8
    r = rig(tmp_path, "raceday", lifecycle="script", after={"raceday": (3.0, "turn10")}, db=first.db)
    r.stop_at = 60.0
    b = r.bot(HoldAnywhere())
    assert b.run(resume=True) == ExitCode.STOPPED, b.pause_reason
    assert [e.data.get("after_turn") for e in r.db.events("race_day")] == [8]
    assert [e.data["kind"] for e in r.db.events("resume")][-1] == "next_turn"


def test_a_restart_two_turns_on_without_a_race_day_still_pauses(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", lifecycle="script", after={"loading2": (2.0, "turn10")})
    r.stop_at = 300.0
    b = r.bot(HoldAnywhere(), fault=LiveFault("closed", 10.0))
    assert b.run(resume=False) == ExitCode.PAUSED
    assert b.pause_reason is not None and "turn mismatch" in b.pause_reason


def test_tour_skips_a_locked_stop_without_recovery(tmp_path: Path) -> None:
    # Live 2026-11-13: before Make Debut, Races and the Grand Concert lessons button are padlocked. The tour skips
    # them (logged) instead of tapping a dead button until recovery restarts the game.
    moves = {
        ("turn_locked", "open_training"): "training",
        ("training", "back_training"): "turn_locked",
        ("turn_locked", "open_skills"): "skills",
        ("skills", "back_skills"): "turn_locked",
    }
    r = rig(tmp_path, "turn_locked", moves)
    logs: list[str] = []
    b = r.bot(TourPolicy(dialogs=(), rounds=1, log=logs.append))
    assert b.run(resume=False) == ExitCode.OK, b.pause_reason
    assert r.dev.labels == ["open_training", "back_training", "open_skills", "back_skills"]
    assert r.db.events("restart") == [] and r.db.events("recovery") == []
    assert any("race_list is locked" in s for s in logs) and any("lessons is locked" in s for s in logs)


def test_fault_not_fired_while_recovering(tmp_path: Path) -> None:
    # A close every 4 s falls due while the game boots after the previous one (a boot takes ~8 s). It waits for the
    # recovery to end: a close inside the boot would fail that restart ("closed again while booting"). The second
    # close comes within repeat_window_s, so its recovery backs off first; the third pauses (the same trouble again).
    r = rig(tmp_path, "turn", lifecycle="script")
    r.stop_at = 400.0
    assert r.bot(HoldPolicy(), fault=LiveFault("closed", 5.0, 4.0)).run(resume=False) == ExitCode.PAUSED
    restarts = [e.data for e in r.db.events("recovery") if e.data["rung"] == "restart"]
    assert len(restarts) == 2 and all(d["ok"] for d in restarts), [d["detail"] for d in restarts]
    assert len(r.db.events("fault")) == 3


def test_stop_key_ends_a_backoff(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", lifecycle="script")
    r.stop_at = 40.0  # the second close's recovery is in its 120 s backoff by then
    assert r.bot(HoldPolicy(), fault=LiveFault("closed", 5.0, 4.0)).run(resume=False) == ExitCode.STOPPED
    assert r.clock.now() <= 40.0 + RecoveryConfig().beat_every_s + 0.5  # recovery beats every 5 s while it waits
    assert any(e.data["rung"] == "backoff" for e in r.db.events("recovery"))


def test_hang_fault_stops_main_loop_progress(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")
    r.stop_at = 200.0
    assert r.bot(HoldPolicy(), fault=LiveFault("hang", 10.0)).run(resume=False) == ExitCode.STOPPED
    assert r.hb.times()[-1] <= 11.0  # no main-loop progress after the hang (the watchdog's cue)
    assert r.clock.now() >= 200.0 and r.dev.labels == []


def test_live_fault_parse() -> None:
    assert LiveFault.parse("closed@40") == LiveFault("closed", 40.0, None)
    assert LiveFault.parse("closed@1800/1800") == LiveFault("closed", 1800.0, 1800.0)
    assert LiveFault.parse("hang@30") == LiveFault("hang", 30.0, None)
    for bad in ("boom@3", "closed", "closed@", "closed@-1", "closed@40/0", "hang@30/30", "closed@x"):
        with pytest.raises(ValueError):
            LiveFault.parse(bad)


def test_steps_are_values() -> None:
    assert Go(Screen.HOME) == Go(Screen.HOME) and Do("rest") != Do("recreation")
    assert Hold(2.0).seconds == 2.0 and Confirm() == Confirm() and Cancel() == Cancel() and Done() == Done()
    with pytest.raises(ValueError):
        Hold(-1.0)


# --- wiring -----------------------------------------------------------------------------------------------------


class NoOcrCalls(Ocr):
    """The real Ocr type, but any OCR call fails the test (glyph reads only)."""

    def read_scored(self, img: np.ndarray, box: tuple[int, int, int, int] | None) -> tuple[str, float]:
        raise AssertionError("OCR call")

    def read_lines_scored(self, crops: Sequence[np.ndarray]) -> list[tuple[str, float]]:
        raise AssertionError("OCR call")


def frame_of(name: str) -> Frame:
    return Frame(states()[name], 0.0, ScriptDevice(states(), "turn").viewport)  # type: ignore[arg-type]


def test_real_perception_classifies_and_reads_the_selected_facility() -> None:
    p = real_perception(UmabotConfig(), LIB, REG, NoOcrCalls())
    assert p.classify(frame_of("turn")).screen is Screen.CAREER_TURN
    assert p.classify(frame_of("training")).screen is Screen.TRAINING_PREVIEW
    assert p.selected(frame_of("training")) == "speed"  # the facility name only (read_selected(...)[0])


def test_real_perception_turn_that_fails_its_checks_is_unsure(monkeypatch: pytest.MonkeyPatch) -> None:
    def impossible(frame: Frame, ocr: Ocr, lib: TemplateLibrary) -> object:
        raise ValueError("speed 1900 over its cap 1200")  # what pydantic's ValidationError is

    monkeypatch.setattr(wiring, "read_turn", impossible)
    with pytest.raises(Unsure, match="turn"):
        real_perception(UmabotConfig(), LIB, REG, NoOcrCalls()).turn(frame_of("turn"))


@pytest.mark.parametrize("scenario", ["ura", "unity", "trackblazer"])
def test_real_perception_pauses_on_another_scenarios_unverified_turn_screen(scenario: str) -> None:  # M8
    cfg = UmabotConfig.model_validate({"career": {"scenario": scenario}})
    with pytest.raises(Unsure, match="unverified"):
        real_perception(cfg, LIB, REG, NoOcrCalls()).turn(frame_of("turn"))


@pytest.mark.slow
def test_real_perception_reads_the_turn_and_names_the_dialog() -> None:
    p = real_perception(UmabotConfig(), LIB, REG, Ocr())
    assert p.turn(frame_of("turn_m1")) == 8
    rest = frame_of("rest")
    spec = p.identify(rest, p.classify(rest))
    assert spec is not None and spec.id == "rest_confirm"


def test_build_bot_wires_ticks_beats_and_drops_a_fault_on_resume(tmp_path: Path) -> None:
    dev = ScriptDevice(states(), "turn", MOVES)  # type: ignore[arg-type]
    actor = Actor(dev, LIB, NoOcr())
    lc = FakeLifecycle()
    session = Session(device=dev, actor=actor, close=lambda: None, lifecycle=lc, reconnect=lambda: None)
    cfg = UmabotConfig(notify=NotifyConfig(windows=False))
    run = RunContext("run-x", tmp_path)
    for resume in (True, False):
        logs: list[str] = []
        bot = build_bot(
            cfg,
            session,
            HoldPolicy(),
            run,
            resume,
            LiveFault("hang", 5.0),
            db_path=tmp_path / "db.sqlite",
            log=logs.append,
        )
        try:
            assert bot.nav.on_tick == bot.on_tick and bot.recovery.beat == bot.recovery_beat
            assert bot.nav.device is dev and bot.nav.actor is actor and bot.nav.clock is actor.clock
            assert bot.lifecycle is lc and bot.recovery.lifecycle is lc
            assert bot.db.path == tmp_path / "db.sqlite"
            if resume:
                assert bot.fault is None and any("not injected" in s for s in logs)
            else:
                assert bot.fault == LiveFault("hang", 5.0)
        finally:
            bot.db.close()
    with pytest.raises(ValueError, match="lifecycle"):
        build_bot(cfg, Session(device=dev, actor=actor, close=lambda: None), HoldPolicy(), run, False, None)


# --- Task 5: the bot hands the policy the turn state it read, and says what recovery just did ---------------------


def test_bot_hands_the_state_and_writes_it(tmp_path: Path) -> None:
    state = make_state(turn=8)
    r = rig(tmp_path, "turn", turn_state=lambda f: state)
    policy = Scripted()
    assert r.bot(policy).run(resume=False) == ExitCode.OK
    assert policy.seen[0][2].state == state
    (career,) = r.careers()
    assert r.db.last(career).state_json == state.model_dump_json()  # type: ignore[union-attr]


def test_state_is_only_handed_over_on_the_turn_screen(tmp_path: Path) -> None:
    state = make_state(turn=8)
    r = rig(tmp_path, "turn", turn_state=lambda f: state)
    policy = Scripted([Go(Screen.SKILL_LIST)])
    assert r.bot(policy).run(resume=False) == ExitCode.OK
    assert [(s, c.state) for s, _, c in policy.seen] == [(Screen.CAREER_TURN, state), (Screen.SKILL_LIST, None)]


def test_unreadable_state_counts_as_an_unreadable_turn(tmp_path: Path) -> None:
    def unreadable(f: Frame) -> TurnState:
        raise Unsure("turn", "not readable")

    r = rig(tmp_path, "turn", turn_state=unreadable)
    assert r.bot(Scripted()).run(resume=False) == ExitCode.PAUSED
    assert "turn unreadable" in (r.notes.calls[-1][1])


def test_bot_without_a_state_reader_hands_none(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")
    policy = Scripted()
    r.bot(policy).run(resume=False)
    assert policy.seen[0][2].state is None and policy.seen[0][2].recovered is None


def test_bot_recovered_names_edge(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", ignore={"recreation": 9})  # Recreation does nothing (no_effect -> recovery)
    r.stop_at = 300.0
    policy = Scripted([Do("recreation")])
    r.bot(policy).run(resume=False)
    recovered = [c.recovered for _, _, c in policy.seen]
    assert recovered[0] is None and (recovered[1] or "").endswith(":recreation")
    assert all(x is None for x in recovered[2:])  # said once: only for the step that ended in recovery


def test_an_edge_whose_screen_moved_on_is_decided_again_not_recovered(tmp_path: Path) -> None:
    # live 2026-11-14: advance_event met the event's choices (Skip x2 jumped there); recovery restarted the game and
    # the second time paused the run. Nothing was sent, so the policy just looks again.
    r = rig(tmp_path, "choice")
    policy = Scripted([Do("back_training")])  # an edge from another screen (this rig's graph has no event edges)
    assert r.bot(policy).run(resume=False) == ExitCode.OK
    assert r.dev.clicks == [] and r.dev.keys == []
    assert [s for s, _, _ in policy.seen] == [Screen.EVENT_CHOICE, Screen.EVENT_CHOICE]
    assert policy.seen[1][2].recovered is None


# --- r-hp-skills 2026-11-19: the skill shop's simulator follows kb.hp_skills ------------------------------------------


def test_the_skill_sim_follows_the_hp_skills_switch(tmp_path: Path) -> None:
    from umabot.policy.scenarios.kb import HpSkillsConfig, KbConfig

    (tmp_path / "node_modules").mkdir()
    on = wiring.skill_sim(True, KbConfig(hp_skills=HpSkillsConfig(enabled=True)), root=tmp_path)
    assert on is not None and on.hp and on.stamina_bonus == 400
    off = wiring.skill_sim(True, KbConfig(), root=tmp_path)
    assert off is not None and not off.hp and off.stamina_bonus == 0
    assert wiring.skill_sim(False, KbConfig(), root=tmp_path) is None  # career.sim_skills off
    assert wiring.skill_sim(True, KbConfig(), root=tmp_path / "missing") is None  # the tool isn't installed


def test_hp_skills_is_off_by_default() -> None:
    from umabot.policy.scenarios.kb import KbConfig

    assert not KbConfig().hp_skills.enabled


def test_build_bot_times_every_step_when_telemetry_timing_is_on(tmp_path: Path) -> None:
    from umabot.core.config import TelemetryConfig
    from umabot.telemetry.timing import TimedDevice, TimedPolicy

    dev = ScriptDevice(states(), "turn", MOVES)  # type: ignore[arg-type]
    actor = Actor(dev, LIB, NoOcr())
    session = Session(device=dev, actor=actor, close=lambda: None, lifecycle=FakeLifecycle(), reconnect=lambda: None)
    cfg = UmabotConfig(notify=NotifyConfig(windows=False), telemetry=TelemetryConfig(timing=True))
    bot = build_bot(cfg, session, HoldPolicy(), RunContext("run-x", tmp_path), False, None, db_path=tmp_path / "db")
    try:
        assert isinstance(bot.nav.device, TimedDevice) and bot.nav.device._inner is dev
        assert bot.nav.actor.device is bot.nav.device and actor.device is dev  # the session's actor is untouched
        assert isinstance(bot.policy, TimedPolicy)
        assert bot.nav.clock is actor.clock
    finally:
        bot.db.close()


# --- roadmap S8: a loop between screens with nothing changing is caught (the 11-08 home <-> training and race list) --


class Looping:
    """A policy stuck between two screens: on the turn screen it opens `there`, there it goes back, forever."""

    def __init__(self, there: str, back: str) -> None:
        self.there, self.back = there, back
        self.asked = 0

    def next(self, obs: Observation, ctx: BotContext) -> Step:
        self.asked += 1
        if self.asked > 60:
            return Done()  # the test's own stop, far past the loop rule
        return Do(self.there) if obs.screen is Screen.CAREER_TURN else Do(self.back)


@pytest.mark.parametrize(("there", "back"), [("open_training", "back_training"), ("open_races", "back_races")])
def test_a_two_screen_loop_is_backed_out_of_once_then_pauses(tmp_path: Path, there: str, back: str) -> None:
    r = rig(tmp_path, "turn")
    pol = Looping(there, back)
    b = r.bot(pol)
    assert b.run(resume=False) == ExitCode.PAUSED
    assert b.pause_reason is not None and "loop" in b.pause_reason
    loops = [x for x in r.logs if x.startswith("bot: loop")]
    assert len(loops) == 2, loops  # once recovered, the second time paused
    assert pol.asked < 30  # caught within a few cycles, not at the test's own stop


def test_one_screen_repeats_are_not_a_loop(tmp_path: Path) -> None:
    """Paging event text or scrolling a list repeats one edge on one screen: never a loop."""
    r = rig(tmp_path, "turn")
    steps: list[Step] = [Do("open_training"), Do("back_training")] + [Hold(0.5)] * 10 + [Do("open_skills")]
    b = r.bot(Scripted([*steps, Do("back_skills")]))
    assert b.run(resume=False) == ExitCode.OK
    assert not any(x.startswith("bot: loop") for x in r.logs)


def test_a_turn_that_moves_on_resets_the_loop_count(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")
    cycle: list[Step] = [Do("open_training"), Do("back_training")]
    b = r.bot(Scripted([*cycle, *cycle, Do("open_training"), Do("train"), *cycle, *cycle]))
    assert b.run(resume=False) == ExitCode.OK
    assert not any(x.startswith("bot: loop") for x in r.logs)


def test_the_loop_watch_never_fails_on_an_edge_the_graph_lacks(tmp_path: Path) -> None:
    """Live 2026-11-22: Do("borrow_row_5") crashed the bot inside the loop watch (KeyError) before the step's own
    handling. The watch treats an unknown edge as no commit; what the step does with it is the step's business."""
    r = rig(tmp_path, "turn")
    b = r.bot(HoldPolicy())
    o = r.nav.observe()
    assert b._loop_caught(Do("no_such_edge"), o) is False


class UncertainOnce(ScriptDevice):
    """The first `train` reaches the plugin and lands, but no reply comes back (InputUncertain)."""

    def click(self, p: NormPoint, label: str) -> None:
        super().click(p, label)
        if label == "train" and self.labels.count("train") == 1:
            raise InputUncertain("train was sent but no reply came back")


class DroppedOnce(ScriptDevice):
    """The first `train` waited out a pause: nothing was sent (InputDropped)."""

    def click(self, p: NormPoint, label: str) -> None:
        if label == "train" and not getattr(self, "_dropped", False):
            self._dropped = True
            raise InputDropped("train was decided before a pause")
        super().click(p, label)


def test_an_uncertain_input_is_never_sent_again_and_the_bot_looks_again(tmp_path: Path) -> None:
    # Overnight review 2026-11-26: a plugin tap with no reply may still land; resending (or clicking with the mouse)
    # makes two inputs for one decision. The bot waits out the plugin's longest delay, then looks again.
    r = rig(tmp_path, "turn", device=UncertainOnce)
    t0 = r.clock.now()
    assert r.bot(Scripted([Go(Screen.TRAINING_PREVIEW), Do("train")])).run(resume=False) == ExitCode.OK
    assert r.dev.labels.count("train") == 1
    assert any("may or may not have happened" in s or "no reply came back" in s for s in r.logs)
    assert r.clock.now() - t0 >= UNCERTAIN_WAIT_S


def test_an_input_dropped_by_a_pause_is_not_sent_and_the_bot_looks_again(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", device=DroppedOnce)
    assert r.bot(Scripted([Go(Screen.TRAINING_PREVIEW), Do("train")])).run(resume=False) == ExitCode.OK
    assert r.dev.labels.count("train") == 0
    assert any("decided before a pause" in s for s in r.logs)
