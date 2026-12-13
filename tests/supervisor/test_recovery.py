"""The recovery ladder (plan M3 Task 8; calls 5 and 6): BACK -> HOME -> RESTART -> BACKOFF + RESTART -> PAUSE.

Two kinds of test. Most drive `Recovery` with `FakeNav`, a scripted `RecoveryNav` on a fake clock, so each rule of
the ladder is pinned on its own. The `live_*` tests run the real `Navigator` on a `ScriptDevice` (fixture frames, the
real dialog registry, a small graph with the boot path title -> loading -> home -> continue_career -> career_turn)
with a `FakeLifecycle`, so what reaches the game (keys, clicks, restarts) is the navigator's real behaviour. No real
process, window or game is touched.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import get_args

import cv2
import numpy as np
import pytest

from tests.navigation.script_device import VP, FakeClock, ScriptDevice
from umabot.core.config import ConfigError, NavConfig, RecoveryConfig, load_config
from umabot.device.fake import FakeLifecycle
from umabot.device.port import Frame, GameHung, GameUnavailable, OwnerActivity
from umabot.navigation.actor import Actor
from umabot.navigation.dialogs import DialogRegistry, DialogSpec
from umabot.navigation.graph import ScreenGraph
from umabot.navigation.navigator import (
    CaratPause,
    NavError,
    NavErrorKind,
    Navigator,
    Observation,
    PauseRequested,
    Perception,
)
from umabot.perception.classify.screens import Screen, ScreenGuess
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.readers.base import Unsure
from umabot.supervisor.notify import Level
from umabot.supervisor.recovery import FIRST_RUNG, Paused, Recovery, Rung, first_rung
from umabot.telemetry.rundb import RunDb

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures"
TEMPLATES = ROOT / "assets" / "templates"
LIB = TemplateLibrary(TEMPLATES)
REG = DialogRegistry.load(ROOT / "config" / "dialogs.yaml", LIB.names(), log=lambda s: None)
CFG = RecoveryConfig()
WALL0 = 1_800_000_000.0  # the run DB's wall clock at fake time 0
LAUNCH_S = 180.0  # game.launch_timeout_s

# --- scripted navigator -------------------------------------------------------------------------------------------


@cache
def _img(level: int) -> np.ndarray:
    return np.full((108, 192, 3), level, np.uint8)


def obs(screen: Screen, level: int = 100, dialog: str | None = None) -> Observation:
    """An observation of `screen`; frames with the same `level` are the same picture."""
    spec = REG.get(dialog) if dialog else None
    return Observation(Frame(_img(level), 0.0, VP), ScreenGuess(screen, 1.0), spec)


Item = Observation | None | BaseException | Callable[[], Observation | None]


class FakeNav:
    """A `RecoveryNav` that answers from scripts, one per method: each call takes the next item (the last one
    repeats), and costs `cost_s` on the fake clock. An exception item is raised; a callable is called."""

    def __init__(
        self,
        clock: FakeClock,
        *,
        observe: Sequence[Item] = (),
        go: Sequence[Item] = (),
        back: Sequence[Item] = (),
        cost_s: float = 1.0,
    ) -> None:
        self.clock = clock
        self.cost_s = cost_s
        self.script: dict[str, list[Item]] = {"observe": list(observe), "go": list(go), "back": list(back)}
        self.calls: list[str] = []
        self.targets: list[Screen] = []
        self.stops: list[frozenset[Screen]] = []
        self.labels: list[str] = []

    def _next(self, name: str) -> Observation | None:
        self.calls.append(name)
        self.clock.sleep(self.cost_s)
        items = self.script[name]
        if not items:
            raise AssertionError(f"unexpected nav.{name}()")
        item = items.pop(0) if len(items) > 1 else items[0]
        if isinstance(item, BaseException):
            raise item
        if callable(item):
            return item()
        return item

    def observe(self, timeout_s: float | None = None) -> Observation:
        out = self._next("observe")
        assert out is not None
        return out

    def go(self, target: Screen, stop: Collection[Screen] = ()) -> Observation:
        self.targets.append(target)
        self.stops.append(frozenset(stop))
        out = self._next("go")
        assert out is not None
        return out

    def back(self, label: str) -> Observation | None:
        self.labels.append(label)
        return self._next("back")


class Notes:
    def __init__(self, clock: FakeClock) -> None:
        self.clock = clock
        self.calls: list[tuple[str, str, Level]] = []
        self.times: list[float] = []

    def notify(self, title: str, body: str, level: Level) -> None:
        self.calls.append((title, body, level))
        self.times.append(self.clock.now())

    def levels(self) -> list[Level]:
        return [c[2] for c in self.calls]


class ScriptLifecycle(FakeLifecycle):
    """FakeLifecycle with knobs: a close that fails or raises, a launch that raises, a window that takes `window_s`
    of (blocking) waiting to appear, a game that is gone again right after its launch."""

    def __init__(
        self,
        clock: FakeClock,
        *,
        launch_ok: bool = True,
        close_ok: bool = True,
        close_raises: bool = False,
        launch_raises: bool = False,
        window_s: float = 0.0,
        dies_after_launch: bool = False,
    ) -> None:
        super().__init__(running=True, launch_ok=launch_ok)
        self.clock = clock
        self.close_ok = close_ok
        self.close_raises = close_raises
        self.launch_raises = launch_raises
        self.window_s = window_s
        self.dies_after_launch = dies_after_launch
        self.window_at: float | None = None
        self.waits: list[float] = []

    def close(self) -> bool:
        self.closes += 1
        if self.close_raises:
            self._running = False
            raise OSError("the window went away between the checks")
        if not self.close_ok:
            return False
        self._running = False
        return True

    def launch(self) -> None:
        if self.launch_raises:
            self.launches += 1
            raise OSError("no handler for steam://")
        super().launch()
        self.window_at = self.clock.now() + self.window_s
        if self.dies_after_launch:
            self._running = False

    def wait_window(self, timeout_s: float) -> bool:
        self.waits.append(timeout_s)
        if self.window_at is None or not self.launch_ok:
            self.clock.sleep(timeout_s)
            return False
        if self.clock.now() + timeout_s < self.window_at:
            self.clock.sleep(timeout_s)
            return False
        self.clock.sleep(max(0.0, self.window_at - self.clock.now()))
        return True


@dataclass
class Rig:
    rec: Recovery
    nav: FakeNav
    lc: FakeLifecycle
    db: RunDb
    clock: FakeClock
    notes: Notes
    beats: list[float] = field(default_factory=list)
    reconnects: list[float] = field(default_factory=list)
    logs: list[str] = field(default_factory=list)


def make(
    tmp_path: Path,
    clock: FakeClock,
    nav: FakeNav,
    *,
    lc: FakeLifecycle | None = None,
    cfg: RecoveryConfig = CFG,
    db: RunDb | None = None,
    reconnect: Callable[[], None] | None = None,
    run_id: str = "run-1",
    in_front: Callable[[], bool] | None = None,
    policy_screens: Collection[Screen] = (),
    settle: Callable[[Callable[[], None]], str] | None = None,
) -> Rig:
    lifecycle = lc if lc is not None else FakeLifecycle()
    rundb = db if db is not None else RunDb(tmp_path / "umabot.sqlite", clock=lambda: WALL0 + clock.now())
    notes = Notes(clock)
    r = Rig(rec=None, nav=nav, lc=lifecycle, db=rundb, clock=clock, notes=notes)  # type: ignore[arg-type]

    def default_reconnect() -> None:
        r.reconnects.append(clock.now())

    r.rec = Recovery(
        nav,
        lifecycle,
        reconnect if reconnect is not None else default_reconnect,
        notes,
        rundb,
        run_id,
        tmp_path,
        cfg,
        launch_timeout_s=LAUNCH_S,
        clock=clock.now,
        sleep=clock.sleep,
        beat=lambda: r.beats.append(clock.now()),
        log=r.logs.append,
        in_front=in_front,
        policy_screens=policy_screens,
        settle=settle,
    )
    return r


def rung_events(db: RunDb) -> list[dict[str, object]]:
    return [e.data for e in db.events("recovery")]


def rungs(db: RunDb) -> list[tuple[str, bool]]:
    return [(str(d["rung"]), bool(d["ok"])) for d in rung_events(db)]


def nav_error(kind: NavErrorKind, o: Observation | None) -> NavError:
    return NavError(kind, o, f"test {kind}")


TURN = obs(Screen.CAREER_TURN, 50)
TURN2 = obs(Screen.CAREER_TURN, 60)  # the turn screen again, a visibly different picture
SKILLS = obs(Screen.SKILL_LIST, 100)
SKILLS2 = obs(Screen.SKILL_LIST, 150)
ODD = obs(Screen.UNKNOWN, 20)

# --- config -------------------------------------------------------------------------------------------------------


def test_recovery_config_defaults() -> None:  # plan call 5
    c = RecoveryConfig()
    assert (c.back_tries, c.home, c.max_restarts, c.restart_window_s) == (2, "career_turn", 3, 3600.0)
    assert c.backoff_s == (120.0, 240.0, 480.0)
    assert (c.escalate_after_s, c.boot_timeout_s, c.beat_every_s, c.repeat_window_s) == (180.0, 300.0, 5.0, 300.0)
    assert c.changed_diff == 1.5


def test_shipped_config_has_the_recovery_section() -> None:
    text = (ROOT / "config" / "umabot.yaml").read_text(encoding="utf-8")
    assert "\nrecovery:" in text
    assert load_config(ROOT / "config" / "umabot.yaml").recovery == RecoveryConfig()


@pytest.mark.parametrize(
    "body",
    [
        "recovery: {back_tries: 3}",  # call 2: Escape at most twice
        "recovery: {back_tries: -1}",
        "recovery: {home: title}",  # only the turn screen or Home
        "recovery: {backoff_s: [120, 0]}",
        "recovery: {max_restarts: -1}",
        "recovery: {beat_every_s: 0}",
        "recovery: {boot_timeout_s: 0}",
        "recovery: {changed_diff: 0}",
        "recovery: {restarts: 3}",  # a typo is an error
    ],
)
def test_recovery_config_rejects_bad_values(tmp_path: Path, body: str) -> None:
    p = tmp_path / "umabot.yaml"
    p.write_text(body + "\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(p)


# --- first rung (pure) --------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("kind", "rung"),
    [
        ("unknown", Rung.BACK),
        ("timeout", Rung.BACK),
        ("no_effect", Rung.BACK),
        ("no_target", Rung.BACK),
        ("unregistered_dialog", Rung.BACK),
        ("checkbox", Rung.BACK),
        ("no_path", Rung.HOME),
        ("guard", Rung.HOME),
        ("frozen", Rung.RESTART),
        ("black", Rung.RESTART),
        ("error_dialog", Rung.RESTART),
    ],
)
def test_first_rung_table(kind: NavErrorKind, rung: Rung) -> None:
    assert first_rung(NavError(kind, None)) is rung


def test_first_rung_of_a_closed_game_is_restart() -> None:
    assert first_rung(GameUnavailable("gone")) is Rung.RESTART


def test_first_rung_covers_every_nav_error_kind() -> None:
    assert set(FIRST_RUNG) == set(get_args(NavErrorKind))


def test_no_career_pauses_at_once() -> None:  # nothing to recover: starting a career is the owner's (M5)
    assert first_rung(NavError("no_career", None)) is Rung.PAUSE


def test_first_rung_of_an_unknown_kind_pauses() -> None:  # never guess
    assert first_rung(NavError("something_new", None)) is Rung.PAUSE  # type: ignore[arg-type]


# --- BACK ---------------------------------------------------------------------------------------------------------


def test_back_rung_recovers_unknown(tmp_path: Path) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, back=[SKILLS]))
    out = r.rec.recover(nav_error("unknown", ODD))
    assert out is SKILLS and r.nav.calls == ["back"] and r.nav.labels == ["recovery back 1"]
    assert rungs(r.db) == [("back", True)] and r.lc.closes == 0


def test_back_counts_only_if_the_screen_changed(tmp_path: Path) -> None:
    clock = FakeClock()
    same = obs(Screen.SKILL_LIST, 100)  # the picture the error was raised on: the Escape did nothing visible
    r = make(tmp_path, clock, FakeNav(clock, back=[same, same], observe=[SKILLS], go=[TURN]))
    out = r.rec.recover(nav_error("timeout", SKILLS))
    assert r.nav.calls == ["back", "back", "observe", "go"] and out is TURN
    assert rungs(r.db) == [("back", False), ("home", True)]


def test_back_needs_a_known_screen_after_the_escape(tmp_path: Path) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, back=[None, None], observe=[SKILLS], go=[TURN]))
    r.rec.recover(nav_error("unknown", ODD))
    assert r.nav.labels == ["recovery back 1", "recovery back 2"] and rungs(r.db) == [("back", False), ("home", True)]


@pytest.mark.parametrize("screen", [Screen.CAREER_TURN, Screen.HOME])
def test_back_never_on_known_home(tmp_path: Path, screen: Screen) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, observe=[obs(Screen.SKILL_LIST, 90)], go=[TURN2]))
    r.rec.recover(nav_error("timeout", obs(screen, 50)))
    assert "back" not in r.nav.calls and r.nav.labels == []
    assert rungs(r.db) == [("home", True)]


@pytest.mark.parametrize("kind", ["error_dialog", "black", "frozen"])
def test_back_rung_climbs_to_restart_on_what_back_raises(tmp_path: Path, kind: NavErrorKind) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, back=[nav_error(kind, ODD)], go=[TURN]))
    out = r.rec.recover(nav_error("unknown", ODD))
    assert r.nav.calls == ["back", "go"] and out is TURN  # no second Escape, no HOME: straight to a restart
    assert rungs(r.db) == [("back", False), ("restart", True)] and r.lc.closes == 1


def test_back_rung_tries_again_after_an_unregistered_dialog(tmp_path: Path) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, back=[nav_error("unregistered_dialog", obs(Screen.POPUP, 70)), SKILLS]))
    out = r.rec.recover(nav_error("unknown", ODD))
    assert out is SKILLS and r.nav.calls == ["back", "back"] and r.lc.closes == 0


def test_back_rung_restarts_when_the_game_is_gone(tmp_path: Path) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, back=[GameUnavailable("gone")], go=[TURN]))
    r.rec.recover(nav_error("unknown", ODD))
    assert r.nav.calls == ["back", "go"] and r.lc.closes == 1 and r.lc.launches == 1


# --- HOME ---------------------------------------------------------------------------------------------------------


def test_home_after_back_fails(tmp_path: Path) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, back=[None], observe=[SKILLS2], go=[TURN]))
    out = r.rec.recover(nav_error("unknown", ODD))
    assert out is TURN and r.nav.targets == [Screen.CAREER_TURN] and r.lc.closes == 0
    assert rungs(r.db) == [("back", False), ("home", True)]


def test_home_goes_to_the_configured_screen(tmp_path: Path) -> None:
    clock = FakeClock()
    home = obs(Screen.HOME, 30)
    r = make(tmp_path, clock, FakeNav(clock, observe=[SKILLS], go=[home]), cfg=RecoveryConfig(home="home"))
    assert r.rec.recover(nav_error("no_path", SKILLS)) is home and r.nav.targets == [Screen.HOME]


def test_home_without_an_edge_is_not_success(tmp_path: Path) -> None:
    # A frozen game on the turn screen: the tap had no effect, the turn screen is all HOME sees, nothing to run.
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, observe=[TURN], go=[TURN, TURN2]))
    out = r.rec.recover(nav_error("no_effect", TURN))
    assert rungs(r.db) == [("home", False), ("restart", True)] and out is TURN2
    assert r.lc.closes == 1 and r.lc.launches == 1


def test_home_counts_a_screen_that_changed_since_the_failure(tmp_path: Path) -> None:
    # The Escape took longer than BACK waited: the game came back to the turn screen by itself. That is a response.
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, back=[None], observe=[TURN], go=[TURN]))
    assert r.rec.recover(nav_error("unknown", ODD)) is TURN
    assert rungs(r.db) == [("back", False), ("home", True)] and r.lc.closes == 0


def test_dead_end_restarts(tmp_path: Path) -> None:  # no way from this screen to the turn screen
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, observe=[SKILLS], go=[nav_error("no_path", SKILLS), TURN]))
    assert r.rec.recover(nav_error("no_path", SKILLS)) is TURN
    assert rungs(r.db) == [("home", False), ("restart", True)]


@pytest.mark.parametrize("kind", ["guard", "no_target", "no_path"])
def test_refusal_on_the_turn_screen_never_restarts(tmp_path: Path, kind: NavErrorKind) -> None:
    # Nothing was sent (or a dialog was cancelled): the bot is already home. Twice in a row: pause, never restart.
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, observe=[TURN], go=[TURN]))
    assert r.rec.recover(nav_error(kind, TURN)) is TURN
    assert rungs(r.db) == [("home", True)] and r.lc.closes == 0
    clock.sleep(60)
    with pytest.raises(Paused, match="refus"):
        r.rec.recover(nav_error(kind, TURN))
    assert r.lc.closes == 0 and r.lc.launches == 0 and r.notes.levels()[-1] == "pause"


def test_confirm_refusal_on_a_dialog_is_a_refusal(tmp_path: Path) -> None:  # the brief: guard after a cancel
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, observe=[TURN], go=[TURN]))
    assert r.rec.recover(nav_error("guard", obs(Screen.DIALOG, 70, "rest_confirm"))) is TURN
    assert r.lc.closes == 0


def test_refusals_far_apart_both_recover(tmp_path: Path) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, observe=[TURN], go=[TURN]))
    r.rec.recover(nav_error("guard", TURN))
    clock.sleep(CFG.repeat_window_s + 1)
    assert r.rec.recover(nav_error("guard", TURN)) is TURN and r.lc.closes == 0


# --- in-career screens the turn screen can't be reached from (live 2026-11-14, turn 47) -----------------------------
# An event choice led straight to the race day; the edge timed out there. BACK pressed Escape twice (the career menu,
# closed again), HOME walked race day -> race list -> Back -> race day six times, and the restart that followed was
# stopped by the failsafe. On a race day the turn IS the race: the policy's race-day flow takes it from there.

POLICY = frozenset({Screen.EVENT_CHOICE, Screen.CONCERT, Screen.CAREER_COMPLETE, Screen.RACE_DAY})
RACE_DAY = obs(Screen.RACE_DAY, 80)


def test_race_day_timeout_hands_back_to_the_policy(tmp_path: Path) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, observe=[RACE_DAY]), policy_screens=POLICY)
    out = r.rec.recover(NavError("timeout", RACE_DAY, "edge choose_top: race_day after 15 s"))
    assert out is RACE_DAY and r.nav.calls == ["observe"]  # no Escape, no walk, no restart
    assert rungs(r.db) == [("home", True)] and r.lc.closes == 0
    assert "race_day" in str(rung_events(r.db)[0]["detail"])


@pytest.mark.parametrize("screen", sorted(POLICY))
def test_every_policy_screen_is_home(tmp_path: Path, screen: Screen) -> None:
    clock = FakeClock()
    here = obs(screen, 80)
    r = make(tmp_path, clock, FakeNav(clock, observe=[here]), policy_screens=POLICY)
    assert r.rec.recover(nav_error("timeout", here)) is here
    assert r.nav.labels == [] and r.nav.targets == [] and r.lc.closes == 0


def test_a_dialog_over_a_policy_screen_is_still_walked(tmp_path: Path) -> None:
    clock = FakeClock()
    menu = obs(Screen.POPUP, 70, "career_menu")
    r = make(tmp_path, clock, FakeNav(clock, back=[None], observe=[menu], go=[RACE_DAY]), policy_screens=POLICY)
    assert r.rec.recover(nav_error("unknown", ODD)) is RACE_DAY
    assert r.nav.stops == [POLICY] and rungs(r.db) == [("back", False), ("home", True)]


def test_a_walk_home_stops_on_a_policy_screen(tmp_path: Path) -> None:
    # e.g. the event dialogue's next page is the race day: go() stops there instead of bouncing through the race list
    clock = FakeClock()
    talk = obs(Screen.EVENT_DIALOGUE, 40)
    r = make(tmp_path, clock, FakeNav(clock, observe=[talk], go=[RACE_DAY]), policy_screens=POLICY)
    assert r.rec.recover(nav_error("no_path", talk)) is RACE_DAY
    assert r.nav.targets == [Screen.CAREER_TURN] and r.nav.stops == [POLICY] and r.lc.closes == 0


def test_no_effect_on_a_policy_screen_still_needs_a_response(tmp_path: Path) -> None:
    # The race-day tap did nothing, twice, and the screen hasn't moved since: like the turn screen, that's no answer.
    clock = FakeClock()
    raced = obs(Screen.RACE_DAY, 90)
    r = make(tmp_path, clock, FakeNav(clock, observe=[RACE_DAY], go=[raced]), policy_screens=POLICY)
    assert r.rec.recover(nav_error("no_effect", RACE_DAY)) is raced
    assert rungs(r.db) == [("home", False), ("restart", True)] and r.lc.closes == 1


def test_a_policy_screen_that_keeps_failing_climbs_to_a_restart(tmp_path: Path) -> None:
    clock = FakeClock()
    nav = FakeNav(clock, observe=[RACE_DAY], go=[RACE_DAY])
    r = make(tmp_path, clock, nav, policy_screens=POLICY)
    for _ in range(3):
        r.rec.recover(nav_error("timeout", RACE_DAY))
        clock.sleep(10)
    assert [d["rung"] for d in rung_events(r.db)] == ["home", "home", "restart"] and r.lc.closes == 1


def test_the_restarted_game_stops_on_a_race_day(tmp_path: Path) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, go=[RACE_DAY]), policy_screens=POLICY)
    assert r.rec.recover(GameUnavailable("gone")) is RACE_DAY
    assert r.nav.stops == [POLICY] and r.lc.launches == 1


def test_without_policy_screens_a_race_day_is_walked(tmp_path: Path) -> None:  # the old behaviour, by config
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, observe=[RACE_DAY], go=[TURN]))
    assert r.rec.recover(nav_error("no_path", RACE_DAY)) is TURN and r.nav.stops == [frozenset()]


# --- repeats climb ------------------------------------------------------------------------------------------------


def test_repeat_failure_climbs_a_rung(tmp_path: Path) -> None:
    clock = FakeClock()
    nav = FakeNav(clock, back=[SKILLS, SKILLS], observe=[SKILLS2], go=[TURN, TURN2])
    r = make(tmp_path, clock, nav)
    r.rec.recover(nav_error("unknown", ODD))  # 1: BACK works
    assert nav.calls == ["back"]
    clock.sleep(10)
    r.rec.recover(nav_error("unknown", ODD))  # 2: within repeat_window_s at the same first rung: starts at HOME
    assert nav.calls == ["back", "observe", "go"]
    clock.sleep(10)
    r.rec.recover(nav_error("unknown", ODD))  # 3: and again: starts at RESTART
    assert nav.calls == ["back", "observe", "go", "go"] and r.lc.closes == 1
    clock.sleep(CFG.repeat_window_s + 1)
    r.rec.recover(nav_error("unknown", ODD))  # 4: long after: BACK again
    assert nav.calls[-1] == "back"
    assert [d["rung"] for d in rung_events(r.db)] == ["back", "home", "restart", "back"]


def test_a_different_first_rung_is_not_a_repeat(tmp_path: Path) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, back=[SKILLS], go=[TURN]))
    r.rec.recover(nav_error("unknown", ODD))
    clock.sleep(10)
    r.rec.recover(GameUnavailable("gone"))  # RESTART, its own first rung
    assert [d["rung"] for d in rung_events(r.db)] == ["back", "restart"]


def test_a_game_that_keeps_dying_backs_off_first(tmp_path: Path) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, go=[TURN]))
    r.rec.recover(GameUnavailable("gone"))
    clock.sleep(10)
    r.rec.recover(GameUnavailable("gone again"))  # one rung above RESTART: wait backoff_s[0], then restart
    assert [d["rung"] for d in rung_events(r.db)] == ["restart", "backoff", "restart"]
    assert rung_events(r.db)[1]["seconds"] == 120.0


# --- RESTART ------------------------------------------------------------------------------------------------------


def test_restart_after_home_fails(tmp_path: Path) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, back=[None], observe=[nav_error("unknown", ODD)], go=[TURN]))
    out = r.rec.recover(nav_error("unknown", ODD))
    assert out is TURN and r.lc.closes == 1 and r.lc.launches == 1 and len(r.reconnects) == 1
    assert r.nav.targets == [Screen.CAREER_TURN] and len(r.db.events("restart")) == 1
    assert r.rec.last is not None and r.rec.last.restarted and r.rec.last.rung is Rung.RESTART


def test_restart_order_is_close_launch_window_reconnect_then_home(tmp_path: Path) -> None:
    clock = FakeClock()
    order: list[str] = []

    class Spy(FakeLifecycle):
        def close(self) -> bool:
            order.append("close")
            return super().close()

        def launch(self) -> None:
            order.append("launch")
            super().launch()

        def wait_window(self, timeout_s: float) -> bool:
            order.append("window")
            return super().wait_window(timeout_s)

    nav = FakeNav(clock, go=[lambda: order.append("go") or TURN])  # type: ignore[func-returns-value]
    r = make(tmp_path, clock, nav, lc=Spy(), reconnect=lambda: order.append("reconnect"))
    r.rec.recover(GameUnavailable("gone"))
    assert order == ["close", "launch", "window", "reconnect", "go"]


def test_a_covered_game_pauses_as_owner_activity_instead_of_restarting(tmp_path: Path) -> None:
    # Live 2026-11-14: the owner opened Discord over the game; the capture went stale ("no fresh frame from either
    # capture method") and recovery restarted the game under them. A running game whose window isn't in front is
    # someone else's screen: pause as owner activity, never restart.
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, go=[TURN]), in_front=lambda: False)
    with pytest.raises(OwnerActivity, match="another window is in front"):
        r.rec.recover(GameUnavailable("no fresh frame from either capture method"))
    assert r.lc.closes == 0 and r.lc.launches == 0 and r.db.events("restart") == []


def test_a_hung_game_restarts_although_its_ghost_window_is_in_front(tmp_path: Path) -> None:
    # live 2026-11-17 18:53: the game stopped responding. Windows shows a "(Not Responding)" ghost window in front of
    # it, which is not the owner's screen: a hung game is what a restart is for.
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, go=[TURN]), in_front=lambda: False)
    assert r.rec.recover(GameHung("the game is not responding")) is TURN
    assert r.lc.closes == 1 and r.lc.launches == 1


def test_a_closed_game_still_restarts_whatever_is_in_front(tmp_path: Path) -> None:
    clock = FakeClock()
    lc = FakeLifecycle(running=False)
    r = make(tmp_path, clock, FakeNav(clock, go=[TURN]), lc=lc, in_front=lambda: False)
    assert r.rec.recover(GameUnavailable("the game window is gone")) is TURN and lc.launches == 1


def test_game_closed_starts_at_restart(tmp_path: Path) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, go=[TURN]))
    assert r.rec.recover(GameUnavailable("no frame")) is TURN
    assert r.nav.calls == ["go"] and r.lc.closes == 1 and r.lc.launches == 1 and len(r.reconnects) == 1


@pytest.mark.parametrize("kind", ["frozen", "black", "error_dialog"])
def test_frozen_starts_at_restart(tmp_path: Path, kind: NavErrorKind) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, go=[TURN]))
    r.rec.recover(nav_error(kind, TURN))
    assert r.nav.calls == ["go"] and r.lc.closes == 1 and rungs(r.db) == [("restart", True)]


def test_restart_event_written_before_the_game_is_closed(tmp_path: Path) -> None:
    clock = FakeClock()
    seen: list[int] = []

    class Spy(FakeLifecycle):
        def close(self) -> bool:
            seen.append(len(r.db.events("restart")))
            return super().close()

    r = make(tmp_path, clock, FakeNav(clock, go=[TURN]), lc=Spy())
    r.rec.recover(GameUnavailable("gone"))
    assert seen == [1]  # a bot that dies mid-restart has still used up one restart


def test_restart_budget_pauses(tmp_path: Path) -> None:  # Review Focus 4: three restart events in the last hour
    clock = FakeClock(5000.0)
    r = make(tmp_path, clock, FakeNav(clock, go=[TURN]))
    for _ in range(3):
        r.db.event("earlier-run", "restart", {"reason": "test"})
    with pytest.raises(Paused, match="restart") as e:
        r.rec.recover(GameUnavailable("gone"))
    assert r.lc.launches == 0 and r.lc.closes == 0 and r.notes.calls[-1][2] == "pause"
    assert e.value.reason.startswith("restart budget") and len(r.db.events("pause")) == 1
    assert r.nav.calls == []


def test_restart_budget_counts_only_the_window(tmp_path: Path) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, go=[TURN]))
    for _ in range(3):
        r.db.event("earlier-run", "restart", {"reason": "test"})
    clock.sleep(CFG.restart_window_s + 1)
    assert r.rec.recover(GameUnavailable("gone")) is TURN and r.lc.launches == 1


def test_restart_budget_survives_bot_restart(tmp_path: Path) -> None:
    # events written by an earlier Recovery on the same RunDb file count toward the budget
    clock = FakeClock()
    first = make(tmp_path, clock, FakeNav(clock, go=[TURN]), run_id="run-1")
    for _ in range(3):
        first.rec.recover(GameUnavailable("gone"))
        clock.sleep(CFG.repeat_window_s + 1)  # far enough apart that each starts at RESTART
    assert first.lc.launches == 3
    first.db.close()
    db = RunDb(tmp_path / "umabot.sqlite", clock=lambda: WALL0 + clock.now())  # the watchdog's restarted bot
    fresh = make(tmp_path, clock, FakeNav(clock, go=[TURN]), db=db, run_id="run-2")
    with pytest.raises(Paused, match="restart"):
        fresh.rec.recover(GameUnavailable("gone"))
    assert fresh.lc.launches == 0 and fresh.lc.closes == 0


def test_close_refused_pauses(tmp_path: Path) -> None:  # e.g. anti-cheat blocks the kill, or a dry-run lifecycle
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, go=[TURN]), lc=ScriptLifecycle(clock, close_ok=False))
    with pytest.raises(Paused, match="would not close"):
        r.rec.recover(GameUnavailable("gone"))
    assert r.lc.closes == 1 and r.lc.launches == 0 and r.notes.levels()[-1] == "pause"


def test_close_that_raises_but_left_no_game_goes_on(tmp_path: Path) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, go=[TURN]), lc=ScriptLifecycle(clock, close_raises=True))
    assert r.rec.recover(GameUnavailable("gone")) is TURN and r.lc.launches == 1


def test_window_never_appears_backs_off_then_pauses(tmp_path: Path) -> None:  # launch_ok False
    clock = FakeClock()
    cfg = RecoveryConfig(max_restarts=4)  # room for the restart after every backoff
    r = make(tmp_path, clock, FakeNav(clock, go=[TURN]), lc=FakeLifecycle(launch_ok=False), cfg=cfg)
    with pytest.raises(Paused):
        r.rec.recover(GameUnavailable("gone"))
    waits = [d["seconds"] for d in rung_events(r.db) if d["rung"] == "backoff"]
    gaps = np.diff(r.beats)
    assert waits == [120.0, 240.0, 480.0] and max(gaps) <= CFG.beat_every_s
    assert r.lc.launches == 4 and r.nav.calls == [] and r.notes.levels()[-1] == "pause"


def test_backoff_skipped_when_the_budget_would_refuse_the_restart(tmp_path: Path) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, go=[TURN]), lc=FakeLifecycle(launch_ok=False))
    with pytest.raises(Paused, match="restart budget"):
        r.rec.recover(GameUnavailable("gone"))
    waits = [d["seconds"] for d in rung_events(r.db) if d["rung"] == "backoff"]
    assert waits == [120.0, 240.0] and r.lc.launches == 3  # no 480 s wait for a restart that can't happen


def test_launch_that_raises_is_a_failed_restart(tmp_path: Path) -> None:
    clock = FakeClock()
    lc = ScriptLifecycle(clock, launch_raises=True)
    r = make(tmp_path, clock, FakeNav(clock, go=[TURN]), lc=lc, cfg=RecoveryConfig(max_restarts=1))
    with pytest.raises(Paused, match="restart budget"):
        r.rec.recover(GameUnavailable("gone"))
    assert rungs(r.db)[0] == ("restart", False) and any("launch" in s for s in r.logs)


def test_window_wait_is_sliced_so_the_heartbeat_keeps_going(tmp_path: Path) -> None:
    clock = FakeClock()
    lc = ScriptLifecycle(clock, window_s=42.0)
    r = make(tmp_path, clock, FakeNav(clock, go=[TURN]), lc=lc)
    assert r.rec.recover(GameUnavailable("gone")) is TURN
    assert max(lc.waits) <= CFG.beat_every_s and max(np.diff(r.beats)) <= CFG.beat_every_s
    assert len(r.beats) >= 42 // CFG.beat_every_s


def test_restart_tolerates_black_and_unknown_while_booting(tmp_path: Path) -> None:
    clock = FakeClock()
    black = obs(Screen.UNKNOWN, 0)
    nav = FakeNav(clock, go=[nav_error("black", black), nav_error("unknown", ODD), TURN], back=[None])
    r = make(tmp_path, clock, nav)
    assert r.rec.recover(GameUnavailable("gone")) is TURN
    assert nav.calls == ["go", "go", "back", "go"] and nav.labels == ["recovery boot back"]
    assert len(r.reconnects) == 1 and r.lc.launches == 1


def test_restart_ok_when_the_resumed_career_opens_on_an_event(tmp_path: Path) -> None:
    # live 2026-11-14 (M4 Task 13): the career resumed on an event choice, which has no path to the turn screen; the
    # boot retried "no_path" until boot_timeout_s, restarted again and spent the restart budget. An in-career screen
    # the policy can take from is a finished restart.
    clock = FakeClock()
    choice = obs(Screen.EVENT_CHOICE, 90)
    nav = FakeNav(clock, go=[nav_error("no_path", choice)])
    r = make(tmp_path, clock, nav)
    assert r.rec.recover(GameUnavailable("gone")) is choice
    assert r.lc.launches == 1 and len(r.db.events("restart")) == 1


def test_boot_timeout_fails_the_restart(tmp_path: Path) -> None:
    clock = FakeClock()
    cfg = RecoveryConfig(boot_timeout_s=60.0, max_restarts=1)
    r = make(tmp_path, clock, FakeNav(clock, go=[nav_error("timeout", obs(Screen.LOADING, 40))], cost_s=10.0), cfg=cfg)
    with pytest.raises(Paused):
        r.rec.recover(GameUnavailable("gone"))
    restart = rung_events(r.db)[0]
    assert restart["rung"] == "restart" and restart["ok"] is False
    assert 60.0 <= float(restart["seconds"]) <= 60.0 + 10.0 + 1.0  # one go past the deadline at most


def test_error_dialog_while_booting_fails_the_restart_at_once(tmp_path: Path) -> None:
    clock = FakeClock()
    nav = FakeNav(clock, go=[nav_error("error_dialog", obs(Screen.DIALOG, 70, "connection_error")), TURN])
    r = make(tmp_path, clock, nav)
    assert r.rec.recover(GameUnavailable("gone")) is TURN
    assert [d["rung"] for d in rung_events(r.db)] == ["restart", "backoff", "restart"] and r.lc.launches == 2


def test_game_that_dies_while_booting_fails_the_restart_at_once(tmp_path: Path) -> None:
    clock = FakeClock()
    lc = ScriptLifecycle(clock, dies_after_launch=True)
    nav = FakeNav(clock, go=[GameUnavailable("window gone")])
    r = make(tmp_path, clock, nav, lc=lc, cfg=RecoveryConfig(max_restarts=1))
    with pytest.raises(Paused):
        r.rec.recover(GameUnavailable("gone"))
    restart = rung_events(r.db)[0]
    assert restart["ok"] is False and float(restart["seconds"]) < 10.0  # not boot_timeout_s of retries


def test_reconnect_is_retried_while_the_new_window_settles(tmp_path: Path) -> None:
    clock = FakeClock()
    tries: list[float] = []

    def reconnect() -> None:
        tries.append(clock.now())
        if len(tries) == 1:
            raise GameUnavailable("the capture can't open the new window yet")

    r = make(tmp_path, clock, FakeNav(clock, go=[TURN]), reconnect=reconnect)
    assert r.rec.recover(GameUnavailable("gone")) is TURN and len(tries) == 2


def test_capture_lost_while_booting_reconnects_again(tmp_path: Path) -> None:
    # The relaunched game is up, but its first window went away (windowed -> full screen): reconnect once more.
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, go=[GameUnavailable("capture lost"), TURN]))
    assert r.rec.recover(GameUnavailable("gone")) is TURN and len(r.reconnects) == 2 and r.lc.launches == 1


# --- pause, notify, log -------------------------------------------------------------------------------------------


def test_pause_saves_the_frame_and_notifies(tmp_path: Path) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, observe=[TURN], go=[TURN]))
    r.rec.recover(nav_error("guard", TURN))
    with pytest.raises(Paused) as e:
        r.rec.recover(nav_error("guard", TURN))
    assert e.value.frame is not None and e.value.frame.exists() and e.value.frame.parent.name == "anomalies"
    pause = r.db.events("pause")
    assert len(pause) == 1 and pause[0].data["reason"] == e.value.reason
    _title, body, level = r.notes.calls[-1]
    assert level == "pause" and e.value.reason in body
    assert rungs(r.db)[-1] == ("pause", False)


def test_escalation_notice_after_180s(tmp_path: Path) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, go=[TURN]), lc=FakeLifecycle(launch_ok=False))
    with pytest.raises(Paused):
        r.rec.recover(GameUnavailable("gone"))
    warnings = [t for (title, body, level), t in zip(r.notes.calls, r.notes.times, strict=True) if level == "warning"]
    assert len(warnings) == 1  # once per recovery
    assert CFG.escalate_after_s <= warnings[0] <= CFG.escalate_after_s + CFG.beat_every_s


def test_no_escalation_for_a_quick_recovery(tmp_path: Path) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, back=[SKILLS]))
    r.rec.recover(nav_error("unknown", ODD))
    clock.sleep(1000)
    r.rec.tick()  # outside a recovery: nothing
    assert r.notes.calls == []


def test_tick_escalates_inside_a_long_nav_call(tmp_path: Path) -> None:
    # Task 10 calls tick() from the navigator's on_tick, so a warning isn't held up by a long go().
    clock = FakeClock()
    holder: dict[str, Recovery] = {}

    def slow_go() -> Observation:
        for _ in range(50):
            clock.sleep(5)
            holder["rec"].tick()
        return TURN

    r = make(tmp_path, clock, FakeNav(clock, observe=[SKILLS], go=[slow_go]))
    holder["rec"] = r.rec
    r.rec.recover(nav_error("no_path", SKILLS))
    assert r.notes.levels() == ["warning"] and r.notes.times[0] <= CFG.escalate_after_s + 5 + 1


def test_every_rung_logged(tmp_path: Path) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, back=[None], observe=[nav_error("unknown", ODD)], go=[TURN]))
    err = nav_error("unknown", ODD)
    r.rec.recover(err)
    events = rung_events(r.db)
    assert [(d["rung"], d["ok"]) for d in events] == [("back", False), ("home", False), ("restart", True)]
    for d in events:
        assert {"rung", "reason", "ok", "seconds"} <= set(d) and d["reason"] == str(err)
        assert float(d["seconds"]) >= 0
    assert all(e.run_id == "run-1" for e in r.db.events())
    assert len(r.db.events("restart")) == 1


@pytest.mark.parametrize(
    "stop",
    [CaratPause("carat dialog"), PauseRequested("session error"), OwnerActivity("the mouse moved")],
    ids=["carat", "pause", "owner"],
)
def test_stops_from_the_navigator_pass_through_and_are_logged(tmp_path: Path, stop: Exception) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, back=[stop]))
    with pytest.raises(type(stop)):
        r.rec.recover(nav_error("unknown", ODD))
    assert rungs(r.db) == [("back", False)] and r.lc.closes == 0 and r.lc.launches == 0
    assert str(stop) in str(rung_events(r.db)[0]["detail"])


def test_recover_reports_whether_it_restarted(tmp_path: Path) -> None:
    clock = FakeClock()
    r = make(tmp_path, clock, FakeNav(clock, back=[SKILLS], go=[TURN]))
    r.rec.recover(nav_error("unknown", ODD))
    assert r.rec.last is not None and not r.rec.last.restarted and r.rec.last.first is Rung.BACK
    clock.sleep(CFG.repeat_window_s + 1)
    r.rec.recover(GameUnavailable("gone"))
    assert r.rec.last is not None and r.rec.last.restarted and r.rec.last.first is Rung.RESTART


# --- the real navigator on a scripted game ------------------------------------------------------------------------

BOOT_GRAPH = """
edges:
  - id: open_skills
    from: career_turn
    tap: {at: [555, 960]}
    to: [skill_list]
    timeout_s: 10
  - id: back_skills
    from: skill_list
    back: {}
    to: [career_turn]
    timeout_s: 10
  - id: title_tap
    from: title
    tap: {at: [960, 900]}
    to: [loading, home]
    timeout_s: 30
  - id: boot_wait
    from: loading
    wait: {}
    to: [home, career_turn]
    timeout_s: 120
  - id: open_career
    from: home
    tap: {at: [1500, 1000]}
    to: [continue_career]
    timeout_s: 10
  - id: resume_career
    from: continue_career
    tap: {at: [700, 760]}
    to: [loading, career_turn]
    timeout_s: 30
"""
BOOT_SCREENS = (
    Screen.CAREER_TURN,
    Screen.SKILL_LIST,
    Screen.TITLE,
    Screen.LOADING,
    Screen.HOME,
    Screen.CONTINUE_CAREER,
)
BOOT_LABELS = ["title_tap", "open_career", "resume_career"]


@cache
def image(rel: str) -> np.ndarray:
    out = cv2.imread(str(FIX / rel))
    assert out is not None, rel
    return out


@cache
def live_states() -> dict[str, np.ndarray]:
    loading = image("screens/loading/dev-a-46e9ab28d5f6.png")
    session = image("dialogs/session_error/golden-c-ba91f04f3c5c.png")
    return {
        "turn": image("screens/career_turn/fs-20261112-195119-792.png"),
        "skills": image("screens/skill_list/fs-20261112-195157-368.png"),
        "odd": image("screens/transition/dev-a-c758cb3c6bb2.png"),
        "title": image("screens/title/dev-a-7b20a2f6ec16.png"),
        "loading": loading,
        "loading2": loading.copy(),  # the loading after Resume: a second state needs its own image
        "home": image("screens/home/golden-c-5e5d4b1b3318.png"),
        "cont": image("screens/continue_career/dev-a-5cbccb14131f.png"),
        "rest": image("dialogs/rest_confirm/golden-b-f5af51ef2ada.png"),
        "session": session,
        "newday": session.copy(),  # stands in for "Date Changed" (no frame of it exists): identified as date_changed
        "carat": image("screens/carat_dialog/20261112-163559-023.png"),
        "bonus_page": np.full((1080, 1920, 3), 120, np.uint8),  # a Login Bonus page: unknown, needs a tap
        "raceday": image("screens/race_day/dev-a-015a79d9a230.png"),
        "racelist": image("screens/race_list/dev-a-864c3dbbe5eb.png"),
        "menu": image("dialogs/career_menu/20261112-163238-621.png"),
    }


LIVE_SCREENS = {
    "turn": Screen.CAREER_TURN,
    "skills": Screen.SKILL_LIST,
    "title": Screen.TITLE,
    "loading": Screen.LOADING,
    "loading2": Screen.LOADING,
    "home": Screen.HOME,
    "cont": Screen.CONTINUE_CAREER,
    "rest": Screen.DIALOG,
    "newday": Screen.DIALOG,
    "carat": Screen.CARAT_DIALOG,
    "raceday": Screen.RACE_DAY,
    "racelist": Screen.RACE_LIST,
    "menu": Screen.POPUP,
}
LIVE_DIALOGS = {
    "menu": "career_menu",
    "rest": "rest_confirm",
    "newday": "date_changed",
    "session": "session_error",
    "carat": "carat",
}
BOOT_MOVES = {
    ("title", "title_tap"): "loading",
    ("home", "open_career"): "cont",
    ("cont", "resume_career"): "loading2",
}
BOOT_AFTER = {"loading": (3.0, "home"), "loading2": (2.0, "turn")}


class FakeOcr:
    def read_text(self, img: np.ndarray, box: tuple[int, int, int, int] | None = None, multiline: bool = False) -> str:
        return ""


@dataclass
class Live:
    nav: Navigator
    dev: ScriptDevice
    rec: Recovery
    lc: FakeLifecycle
    db: RunDb
    clock: FakeClock
    notes: Notes
    reconnects: list[float] = field(default_factory=list)
    beats: list[float] = field(default_factory=list)
    logs: list[str] = field(default_factory=list)


_GRAPHS: dict[str, ScreenGraph] = {}


def boot_graph(tmp_path: Path) -> ScreenGraph:
    if "g" not in _GRAPHS:
        p = tmp_path / "graph.yaml"
        p.write_text(BOOT_GRAPH, encoding="utf-8")
        _GRAPHS["g"] = ScreenGraph.load(p, screens=BOOT_SCREENS)
    return _GRAPHS["g"]


def live(
    tmp_path: Path,
    start: str,
    moves: Mapping[tuple[str, str], str] | None = None,
    *,
    cfg: RecoveryConfig = CFG,
    lc: FakeLifecycle | None = None,
    graph: ScreenGraph | None = None,
    **dev_kw: object,
) -> Live:
    clock = FakeClock()
    dev = ScriptDevice(
        live_states(),  # type: ignore[arg-type]
        start,
        {**BOOT_MOVES, **(moves or {})},
        clock=clock,
        after={**BOOT_AFTER, **dev_kw.pop("after", {})},  # type: ignore[dict-item]
        **dev_kw,  # type: ignore[arg-type]
    )

    def classify(f: Frame) -> ScreenGuess:
        st = dev.state_of(f.image)
        screen = LIVE_SCREENS.get(st, Screen.UNKNOWN) if st is not None else Screen.UNKNOWN
        return ScreenGuess(screen, 0.0 if screen is Screen.UNKNOWN else 1.0)

    def identify(f: Frame, g: ScreenGuess) -> DialogSpec | None:
        st = dev.state_of(f.image)
        did = LIVE_DIALOGS.get(st) if st is not None else None
        return REG.get(did) if did else None

    def unsure(f: Frame) -> str:
        raise Unsure("test", "not read here")

    def no_turn(f: Frame) -> int:
        raise Unsure("turn", "not read here")

    logs: list[str] = []
    actor = Actor(dev, LIB, FakeOcr(), log=logs.append, clock=clock.now, sleep=clock.sleep)
    nav = Navigator(
        dev,
        actor,
        LIB,
        Perception(classify=classify, identify=identify, selected=unsure, turn=no_turn),
        graph if graph is not None else boot_graph(tmp_path),
        REG,
        NavConfig(),
        tmp_path,
        clock=clock.now,
        sleep=clock.sleep,
        log=logs.append,
    )
    lifecycle = lc if lc is not None else FakeLifecycle()
    db = RunDb(tmp_path / "umabot.sqlite", clock=lambda: WALL0 + clock.now())
    notes = Notes(clock)
    out = Live(nav=nav, dev=dev, rec=None, lc=lifecycle, db=db, clock=clock, notes=notes, logs=logs)  # type: ignore[arg-type]

    def reconnect() -> None:  # the relaunched game shows its title screen
        out.reconnects.append(clock.now())
        dev.force("title")

    out.rec = Recovery(
        nav,
        lifecycle,
        reconnect,
        notes,
        db,
        "run-1",
        tmp_path,
        cfg,
        launch_timeout_s=LAUNCH_S,
        clock=clock.now,
        sleep=clock.sleep,
        beat=lambda: out.beats.append(clock.now()),
        log=logs.append,
        policy_screens=graph.needs_policy if graph is not None else (),
    )
    return out


def test_live_fixture_frames_show_no_carat() -> None:  # the Actor would refuse every tap on them
    s = live_states()
    for name in ("turn", "skills", "title", "home", "cont", "loading", "bonus_page"):
        assert LIB.find(s[name], "carat_icon") is None, name
    assert LIB.find(s["carat"], "carat_icon") is not None


def test_live_back_rung_recovers_unknown(tmp_path: Path) -> None:
    g = live(tmp_path, "odd", {("odd", "escape"): "skills"})
    with pytest.raises(NavError, match="unknown") as e:
        g.nav.observe()
    out = g.rec.recover(e.value)
    assert out.screen is Screen.SKILL_LIST
    assert g.dev.keys == [("escape", "recovery back 1")] and g.dev.clicks == [] and g.lc.closes == 0


def test_live_frozen_turn_screen_restarts_and_boots_back_to_the_career(tmp_path: Path) -> None:
    # The tap does nothing (frozen game) -> no_effect on the turn screen -> no Escape there, HOME has nothing to run
    # and sees no change -> RESTART -> title -> loading -> home -> Continue Career -> Resume -> turn.
    g = live(tmp_path, "turn", ignore={"open_skills": 99})
    with pytest.raises(NavError, match="no_effect") as e:
        g.nav.run("open_skills")
    out = g.rec.recover(e.value)
    assert out.screen is Screen.CAREER_TURN
    assert g.dev.labels == ["open_skills", "open_skills", *BOOT_LABELS] and g.dev.keys == []
    assert g.lc.closes == 1 and g.lc.launches == 1 and len(g.reconnects) == 1
    assert rungs(g.db) == [("home", False), ("restart", True)]


def test_live_daily_reset_restarts_back_to_the_career(tmp_path: Path) -> None:
    # "Date Changed" (registry: error, restart, unverified): never tapped; the restart goes title -> ... -> turn.
    g = live(tmp_path, "newday")
    with pytest.raises(NavError, match="error_dialog") as e:
        g.nav.observe()
    out = g.rec.recover(e.value)
    assert out.screen is Screen.CAREER_TURN and g.dev.labels == BOOT_LABELS and g.dev.keys == []
    assert g.lc.closes == 1 and g.lc.launches == 1


def test_live_unknown_boot_page_gets_only_escapes_then_pauses(tmp_path: Path) -> None:
    # A Login Bonus page after the restart (unknown, needs a tap): never clicked; Escape at most twice; the restart
    # fails at boot_timeout_s and, with the budget used up, the bot pauses with the frame saved.
    cfg = RecoveryConfig(boot_timeout_s=60.0, max_restarts=1)
    g = live(tmp_path, "newday", {("title", "title_tap"): "bonus_page"}, cfg=cfg)
    with pytest.raises(NavError) as e:
        g.nav.observe()
    with pytest.raises(Paused) as p:
        g.rec.recover(e.value)
    assert [c[1] for c in g.dev.clicks] == ["title_tap"]
    assert 1 <= len(g.dev.keys) <= 2 and all(k == ("escape", "recovery boot back") for k in g.dev.keys)
    assert p.value.frame is not None and p.value.frame.exists()
    assert g.notes.levels()[-1] == "pause"


def test_live_confirm_refusal_on_the_turn_screen_never_restarts(tmp_path: Path) -> None:  # the brief
    g = live(tmp_path, "rest", {("rest", "escape"): "turn"})
    dialog = Observation(g.dev.frame(), ScreenGuess(Screen.DIALOG, 1.0), REG.get("rest_confirm"))
    with pytest.raises(NavError, match="guard") as e:
        g.nav.confirm(dialog)  # this run didn't open it: cancelled, refused
    out = g.rec.recover(e.value)
    assert out.screen is Screen.CAREER_TURN and g.lc.closes == 0 and g.lc.launches == 0
    assert g.dev.keys == [("escape", "cancel rest_confirm")] and g.dev.clicks == []
    turn = g.nav.observe()
    with pytest.raises(NavError, match="guard") as e2:
        g.nav.confirm(turn)  # refused again within repeat_window_s: pause, not a game restart
    with pytest.raises(Paused):
        g.rec.recover(e2.value)
    assert g.lc.closes == 0 and g.dev.clicks == []


def test_live_carat_dialog_during_recovery_is_escaped_never_clicked(tmp_path: Path) -> None:
    g = live(tmp_path, "odd", {("odd", "escape"): "carat"})
    with pytest.raises(NavError) as e:
        g.nav.observe()
    with pytest.raises(CaratPause):
        g.rec.recover(e.value)
    assert g.dev.clicks == [] and g.dev.keys == [("escape", "recovery back 1"), ("escape", "cancel carat")]
    assert g.lc.closes == 0 and g.lc.launches == 0
    assert rungs(g.db) == [("back", False)]


def test_live_session_error_during_recovery_taps_title_screen(tmp_path: Path) -> None:
    # live 2026-11-14: session_error taps its one button (Title Screen) instead of pausing; recovery goes on from there
    g = live(tmp_path, "odd", {("odd", "escape"): "session", ("session", "session_error:title_screen_button"): "title"})
    with pytest.raises(NavError) as e:
        g.nav.observe()
    g.rec.recover(e.value)
    assert ("session_error:title_screen_button" in [label for _, label in g.dev.clicks]) and g.lc.closes == 0


# The race list's Back returns to where the list was opened from (config/graph.yaml back_races), so the graph has a
# path race day -> race list -> turn screen that a race day never takes.
RACE_EDGES = """
  - {id: race_day, from: race_day, tap: {at: [546, 933]}, to: [race_list], timeout_s: 15}
  - {id: back_races, from: race_list, tap: {at: [223, 1037]}, to: [career_turn, race_day], timeout_s: 15}
"""
RACE_LIVE_MOVES = {
    ("raceday", "race_day"): "racelist",
    ("racelist", "back_races"): "raceday",
    ("raceday", "escape"): "menu",  # an Escape on a race day opens the career menu (live 2026-11-14)
    ("menu", "escape"): "raceday",
}


def race_graph(tmp_path: Path, needs_policy: str) -> ScreenGraph:
    p = tmp_path / f"race-graph-{needs_policy or 'none'}.yaml"
    p.write_text(f"needs_policy: [{needs_policy}]" + BOOT_GRAPH + RACE_EDGES, encoding="utf-8")
    return ScreenGraph.load(p, screens=(*BOOT_SCREENS, Screen.RACE_DAY, Screen.RACE_LIST))


def test_live_race_day_timeout_goes_back_to_the_policy_without_input(tmp_path: Path) -> None:
    # live 2026-11-14, turn 47: choose_top timed out on the race day. The bot pressed Escape twice, ran race_day /
    # back_races six times and restarted the game. Now: nothing is sent; the race-day flow takes it from there.
    g = live(tmp_path, "raceday", RACE_LIVE_MOVES, graph=race_graph(tmp_path, "race_day"))
    err = NavError("timeout", g.nav.observe(), "edge choose_top: race_day after 15 s")
    out = g.rec.recover(err)
    assert out.screen is Screen.RACE_DAY
    assert g.dev.clicks == [] and g.dev.keys == [] and g.lc.closes == 0
    assert rungs(g.db) == [("home", True)]


def test_live_race_day_walk_without_policy_screens_fails_fast(tmp_path: Path) -> None:
    # Without the race day as a policy screen, HOME's walk is still cut short: one round trip, not six.
    g = live(tmp_path, "raceday", RACE_LIVE_MOVES, graph=race_graph(tmp_path, ""), lc=FakeLifecycle(launch_ok=False))
    err = NavError("no_path", g.nav.observe(), "test")
    with pytest.raises(Paused):
        g.rec.recover(err)
    assert g.dev.labels[:2] == ["race_day", "back_races"] and "race_day" not in g.dev.labels[2:]


def test_a_restart_with_no_career_in_progress_hands_home_to_the_policy(tmp_path: Path) -> None:
    # live 2026-11-15: a new-career run lost the game before Start Career!; every restart walked Home -> Continue
    # Career, found no career and restarted again until the restart budget ran out
    clock = FakeClock()
    home = obs(Screen.HOME, 30)
    r = make(tmp_path, clock, FakeNav(clock, go=[nav_error("no_career", home)]), policy_screens=POLICY)
    assert r.rec.recover(GameUnavailable("gone")) is home and r.lc.launches == 1


# --- E2: the 11-24 boot loop ----------------------------------------------------------------------------------------


class FlickerLifecycle(ScriptLifecycle):
    """A booting game whose window goes away for `gone_s` and comes back (Unity re-creating it when it switches from
    windowed to full screen; 11-24: the plugin saw 1291x726, then 1920x1080)."""

    def __init__(self, clock: FakeClock, gone_s: float) -> None:
        super().__init__(clock)
        self.gone_s = gone_s
        self.gone_at: float | None = None

    def running(self) -> bool:
        if self.gone_at is None:
            return self._running
        return self.clock.now() >= self.gone_at + self.gone_s

    def flicker(self) -> GameUnavailable:
        self.gone_at = self.clock.now()
        return GameUnavailable("the game window is gone (1400, 'GetClientRect', 'Invalid window handle.')")


def test_a_window_that_comes_back_while_booting_is_not_a_closed_game(tmp_path: Path) -> None:
    # 2026-11-24: each boot "closed again while booting" ~17 s in, right where the game switches to full screen. A
    # window that is back within boot_gone_grace_s is the same game: reconnect and boot on, no second restart.
    clock = FakeClock()
    lc = FlickerLifecycle(clock, gone_s=3.0)
    nav = FakeNav(clock, go=[lambda: (_ for _ in ()).throw(lc.flicker()), TURN])
    r = make(tmp_path, clock, nav, lc=lc)
    assert r.rec.recover(GameUnavailable("gone")) is TURN
    assert lc.launches == 1 and len(r.reconnects) == 2 and len(r.db.events("restart")) == 1


def test_boot_deaths_settle_the_pc_before_the_next_restart(tmp_path: Path) -> None:
    # After settle_after_boot_deaths games in a row closed while booting, the next restart waits for the PC to settle
    # (a stuck game exe ended, memory room) instead of only the fixed backoff.
    clock = FakeClock()
    lc = ScriptLifecycle(clock, dies_after_launch=True)
    settles: list[float] = []

    def settle(beat: Callable[[], None]) -> str:
        settles.append(clock.now())
        n = len(r.beats)
        beat()  # a settle that waits minutes beats the heartbeat (and the stop key) through recovery's own beat
        assert len(r.beats) == n + 1
        return "settled: 4096 MB commit free"

    r: Rig = make(tmp_path, clock, FakeNav(clock, go=[GameUnavailable("window gone")]), lc=lc, settle=settle)
    with pytest.raises(Paused):
        r.rec.recover(GameUnavailable("gone"))
    restarts = [e for e in rung_events(r.db) if e["rung"] == "restart"]
    assert len(restarts) == CFG.max_restarts and len(settles) == 1  # before the third restart only
    backoffs = [e for e in rung_events(r.db) if e["rung"] == "backoff"]
    assert "settled" in str(backoffs[-1]["detail"])


def test_other_restart_failures_never_settle(tmp_path: Path) -> None:
    clock = FakeClock()
    settles: list[float] = []
    err = nav_error("error_dialog", obs(Screen.DIALOG, 70, "connection_error"))
    r = make(tmp_path, clock, FakeNav(clock, go=[err]), settle=lambda beat: settles.append(clock.now()) or "")
    with pytest.raises(Paused):
        r.rec.recover(GameUnavailable("gone"))
    assert settles == []
