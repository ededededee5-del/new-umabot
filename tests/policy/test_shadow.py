"""Shadow mode: the policy decides on live frames or a recorded session and never sends input."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from tests.policy.states import turn_state
from tests.policy.test_career import GRAPH, REST_CONFIRM, STATE_8, VP, make_policy, readers
from umabot.core.config import ROOT, NavConfig
from umabot.core.state import FacilityRead, TurnState
from umabot.device.port import Frame, Key
from umabot.navigation.dialogs import DialogRegistry, DialogSpec
from umabot.navigation.navigator import Perception
from umabot.perception.classify.screens import Screen, ScreenGuess
from umabot.perception.dataset import FrameRecord
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.readers.base import Unsure
from umabot.policy.readers import CareerReaders
from umabot.policy.shadow import ShadowLoop, shadow_session
from umabot.telemetry.rundb import RunDb

LIB = TemplateLibrary(ROOT / "assets" / "templates")
REG = DialogRegistry.load(ROOT / "config" / "dialogs.yaml", LIB.names(), log=lambda s: None)
TURN_IMG = np.full((1080, 1920, 3), 60, np.uint8)
TRAIN_IMG = np.full((1080, 1920, 3), 200, np.uint8)


@pytest.fixture
def db(tmp_path: Path) -> RunDb:
    return RunDb(tmp_path / "shadow.sqlite")


class Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def now(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:
        self.t += s


class FakeDevice:
    """Shows `script(t)` at time t, and records any input it is sent (a shadow loop must send none)."""

    def __init__(self, clock: Clock, script) -> None:  # type: ignore[no-untyped-def]
        self.clock = clock
        self.script = script
        self.clicks: list[object] = []
        self.keys: list[Key] = []
        self.last_click_t: float | None = None

    def frame(self) -> Frame:
        return Frame(self.script(self.clock.t), self.clock.t, VP)

    def click(self, p: object, label: str) -> None:
        self.clicks.append(p)

    def key(self, key: Key, label: str) -> None:
        self.keys.append(key)

    def is_foreground(self) -> bool:
        return True


def perception() -> Perception:
    def classify(f: Frame) -> ScreenGuess:
        return ScreenGuess(Screen.CAREER_TURN if f.image[0, 0, 0] == 60 else Screen.TRAINING_PREVIEW, 1.0)

    def no(f: Frame) -> str:
        raise Unsure("x", "not used")

    return Perception(
        classify=classify,
        identify=lambda f, g: None,
        selected=no,
        turn=lambda f: 8,
        turn_state=lambda f: STATE_8,
    )


def make_loop(tmp_path: Path, db: RunDb, script, career: str) -> tuple[ShadowLoop, FakeDevice, Clock, list[str]]:  # type: ignore[no-untyped-def]
    clock = Clock()
    dev = FakeDevice(clock, script)
    logs: list[str] = []
    policy = make_policy(tmp_path, db, shadow=True)
    loop = ShadowLoop(
        dev, perception(), policy, career, NavConfig(), clock.now, clock.sleep, lambda: False, logs.append
    )
    return loop, dev, clock, logs


def test_shadow_loop_never_sends_input(tmp_path: Path, db: RunDb) -> None:
    script = lambda t: TURN_IMG if t < 4 or t > 8 else TRAIN_IMG  # noqa: E731  turn -> training -> turn
    career = db.open_career("shadow")
    loop, dev, _, logs = make_loop(tmp_path, db, script, career)
    n = loop.run(max_s=20)
    assert dev.clicks == [] and dev.keys == []
    assert n >= 2  # the turn screen twice, and the training screen (TrainScanFlow since Task 9)
    assert any(line.startswith("shadow: do open_training on career_turn") for line in logs)
    assert any("on training_preview" in line for line in logs)
    assert not any("refused on training_preview" in line for line in logs)
    assert all(d.shadow for d in db.decisions(career))


def test_shadow_waits_for_a_change_before_deciding_again(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career("shadow")
    loop, _, _, logs = make_loop(tmp_path, db, lambda t: TURN_IMG, career)
    assert loop.run(max_s=30) == 1
    assert len([line for line in logs if line.startswith("shadow:")]) == 1


# --- over a recorded session ------------------------------------------------------------------------------------------


def rec(fid: str, t: float, screen: str, **fields: str | int) -> FrameRecord:
    return FrameRecord(id=fid, session="s", split="dev", t=t, screen=screen, fields=dict(fields), verified=True)


class Records:
    def __init__(self, *recs: FrameRecord) -> None:
        self.recs = list(recs)

    def frames(self, split: str | None = None, screen: str | None = None, session: str | None = None):  # type: ignore[no-untyped-def]
        return sorted(self.recs, key=lambda r: r.t)


IMAGES = {"a": TURN_IMG, "b": TRAIN_IMG, "c": TURN_IMG, "d": TURN_IMG}


def test_shadow_session_decides_on_every_turn_beat(tmp_path: Path, db: RunDb) -> None:
    ds = Records(
        rec("a", 0, "career_turn", turn=8),
        rec("b", 1, "training_preview", facility="speed"),
        rec("c", 2, "career_turn", turn=8),
        rec("x", 2.5, "transition"),
        rec("d", 3, "unknown"),
    )
    career = db.open_career("shadow")
    policy = make_policy(tmp_path, db, shadow=True)
    steps = shadow_session(ds, "s", IMAGES.__getitem__, policy, readers(), REG, career)
    assert [s.screen for s in steps] == ["career_turn", "training_preview", "career_turn", "unknown"][:3]
    turn_steps = [s for s in steps if s.screen == "career_turn"]
    assert turn_steps and all(s.decision_seq is not None for s in turn_steps)
    assert steps[1].refused is None  # the training screen has TrainScanFlow (Task 9)
    assert turn_steps[0].step == "do open_training" and turn_steps[0].frame == "a" and turn_steps[0].turn == 8


def test_refusal_does_not_stop_the_session(tmp_path: Path, db: RunDb) -> None:
    calls = [0]

    def turn_read(f: Frame) -> TurnState:
        calls[0] += 1
        if calls[0] == 1:
            raise Unsure("turn", "unreadable")
        return STATE_8

    def facility(f: Frame, expect: str | None) -> FacilityRead:
        raise Unsure("facility", "unused")

    ds = Records(rec("a", 0, "career_turn", turn=8), rec("x", 1, "transition"), rec("c", 2, "career_turn", turn=8))
    career = db.open_career("shadow")
    policy = make_policy(tmp_path, db, shadow=True)
    rd = CareerReaders(turn_state=turn_read, facility=facility, has=lambda f, n: False)
    steps = shadow_session(ds, "s", IMAGES.__getitem__, policy, rd, REG, career)
    assert [s.refused is not None for s in steps] == [True, False]
    assert steps[0].refused == "unreadable" or "unreadable" in str(steps[0].refused)


def test_a_dialog_beat_is_looked_at_with_its_dialog(tmp_path: Path, db: RunDb) -> None:
    ds = Records(rec("a", 0, "dialog", dialog=REST_CONFIRM.id))
    career = db.open_career("shadow")
    policy = make_policy(tmp_path, db, shadow=True)
    (step,) = shadow_session(ds, "s", IMAGES.__getitem__, policy, readers(), REG, career)
    assert step.dialog == REST_CONFIRM.id and step.refused is None  # ConfirmFlow (Task 9) looks at it
    assert step.step == "cancel"  # a Rest dialog the policy didn't ask for is cancelled, never confirmed
    assert isinstance(REST_CONFIRM, DialogSpec) and GRAPH is not None
    assert turn_state(turn=8) == STATE_8


# --- watch runs that keep being refused (live 2026-11-18: 84 frames, 118 MB, in four minutes) -------------------------


def opening_loop(tmp_path: Path, db: RunDb, career: str) -> tuple[ShadowLoop, list[str]]:
    """Support Formation (no career flow: every look is refused), its picture changing every 5 s."""
    clock = Clock()
    dev = FakeDevice(clock, lambda t: np.full((1080, 1920, 3), 10 + 10 * (int(t // 5) % 2), np.uint8))
    logs: list[str] = []
    opening = Perception(
        classify=lambda f: ScreenGuess(Screen.SUPPORT_FORMATION, 1.0),
        identify=lambda f, g: None,
        selected=lambda f: "",
        turn=lambda f: None,
        turn_state=None,
    )
    policy = make_policy(tmp_path, db, shadow=True)
    loop = ShadowLoop(dev, opening, policy, career, NavConfig(), clock.now, clock.sleep, lambda: False, logs.append)
    return loop, logs


def test_a_repeated_refusal_keeps_one_frame(tmp_path: Path, db: RunDb) -> None:
    loop, _ = opening_loop(tmp_path, db, db.open_career("shadow"))
    loop.run(max_s=29)  # six pictures, six refusals for the same reason
    assert len(list((tmp_path / "run" / "anomalies").glob("*.png"))) == 1


def test_a_repeated_log_line_is_written_once_with_a_count(tmp_path: Path, db: RunDb) -> None:
    loop, logs = opening_loop(tmp_path, db, db.open_career("shadow"))
    loop.run(max_s=29)
    shadow = [line for line in logs if line.startswith("shadow:")]
    assert shadow == [
        "shadow: refused on support_formation: no flow for support_formation",
        "shadow: (the line above came 5 more times)",
    ]


def test_lines_that_differ_only_in_numbers_count_as_the_same(tmp_path: Path, db: RunDb) -> None:
    logs: list[str] = []
    loop = ShadowLoop(None, None, None, "c", NavConfig(), lambda: 0.0, lambda s: None, lambda: True, logs.append)  # type: ignore[arg-type]
    for n in (3, 4, 5):
        loop._say(f"shadow: refused on training_preview: unreadable {n} times")
    loop._say("shadow: do train on training_preview")
    assert logs == [
        "shadow: refused on training_preview: unreadable 3 times",
        "shadow: (the line above came 2 more times)",
        "shadow: do train on training_preview",
    ]
