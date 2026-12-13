"""E5 (question O2): a misread may get ONE retry after a fresh capture and a settle, behind a switch that is off.

Misreads are the most common stop (gain digits, skill points, Lessons cost, rank badge). With
`safety.misread_retry_once` on, a policy stop for a misread on a screen with no dialog is looked at once more on a
fresh frame; the same misread again stops as today. Never on a dialog (a confirm) and never near a carat. With the
switch off (the default) nothing changes. Rig: the real navigator and recovery on fixture frames (test_bot.py).
"""

from __future__ import annotations

from pathlib import Path

from tests.supervisor.test_bot import rig
from umabot.navigation.navigator import Observation, PauseRequested
from umabot.supervisor.bot import BotContext, Do, Done, Step, is_misread
from umabot.supervisor.codes import ExitCode

MISREAD = "turn 12: gain digits read '1?' could not be read"


class Misreads:
    """A policy that stops for a misread `times` times (saving no frame), then is done."""

    def __init__(self, reason: str = MISREAD, times: int = 1) -> None:
        self.reason = reason
        self.times = times
        self.seen: list[Observation] = []

    def next(self, obs: Observation, ctx: BotContext) -> Step:
        self.seen.append(obs)
        if len(self.seen) <= self.times:
            raise PauseRequested(self.reason, None)
        return Done()


def test_with_the_switch_off_a_misread_pauses_as_today(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")
    p = Misreads()
    assert r.bot(p).run(resume=False) == ExitCode.PAUSED
    assert len(p.seen) == 1 and r.notes.levels() == ["pause"] and r.db.events("misread_retry") == []


def test_with_the_switch_on_a_misread_is_read_again_once_on_a_fresh_frame(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")
    p = Misreads()
    b = r.bot(p)
    b.misread_retry = True
    t0 = r.clock.now()
    assert b.run(resume=False) == ExitCode.OK
    assert len(p.seen) == 2 and p.seen[1] is not p.seen[0]  # a fresh observation, not the old one
    assert r.clock.now() - t0 >= b.misread_settle_s
    (ev,) = r.db.events("misread_retry")
    assert ev.data["reason"] == MISREAD and r.notes.calls == []
    assert r.dev.clicks == [] and r.dev.keys == []  # a retry sends no input


def test_the_same_misread_twice_stops(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")
    p = Misreads(times=2)
    b = r.bot(p)
    b.misread_retry = True
    assert b.run(resume=False) == ExitCode.PAUSED
    assert len(p.seen) == 2 and len(r.db.events("misread_retry")) == 1


class MisreadOnTheConfirm:
    """Opens the Rest confirm, then stops for a misread while it is on screen."""

    def __init__(self) -> None:
        self.seen: list[Observation] = []

    def next(self, obs: Observation, ctx: BotContext) -> Step:
        self.seen.append(obs)
        if len(self.seen) == 1:
            return Do("rest")
        raise PauseRequested(MISREAD, None)


def test_never_on_a_dialog(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")
    p = MisreadOnTheConfirm()
    b = r.bot(p)
    b.misread_retry = True
    assert b.run(resume=False) == ExitCode.PAUSED
    assert p.seen[-1].dialog is not None  # the confirm was on screen when the misread came
    assert len(p.seen) == 2 and r.db.events("misread_retry") == []


def test_never_near_a_carat(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")
    p = Misreads(reason="the carat cost could not be read")
    b = r.bot(p)
    b.misread_retry = True
    assert b.run(resume=False) == ExitCode.PAUSED
    assert len(p.seen) == 1


def test_a_stop_that_is_no_misread_is_never_retried(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")
    p = Misreads(reason="none of race_a, race_b is on screen")
    b = r.bot(p)
    b.misread_retry = True
    assert b.run(resume=False) == ExitCode.PAUSED
    assert len(p.seen) == 1


def test_is_misread_names_the_misread_stops() -> None:
    for reason in (
        "the skill list could not be read: points (3 looks)",
        "Lessons: cost unreadable",
        "rank badge read 'S?' not understood",
        "turn 30: the training screen was unreadable 3 times: x",
    ):
        assert is_misread(reason), reason
    for reason in ("carat", "learn confirm: 3 ticks, read '120' SP", "none of a is on screen", "confirm_commits"):
        assert not is_misread(reason), reason


def test_the_switch_is_off_in_the_shipped_config() -> None:
    from umabot.core.config import load_config

    root = Path(__file__).resolve().parents[2]
    assert load_config(root / "config" / "umabot.yaml").safety.misread_retry_once is False
