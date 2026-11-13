"""Fault injection on the replay harness (plan M3 Task 9): deterministic fault plans, what each fault does to the game,
and the recovery ladder (Task 8) driven by them through the real Navigator with oracle perception."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pytest

from tests.device import replay_script as rs
from tests.device.replay_script import IDX, game, play_boot, settle, step
from umabot.core.config import NavConfig, RecoveryConfig
from umabot.core.geometry import ref_to_norm
from umabot.device.faults import Fault, FaultImages, FaultKind, FaultPlan, loading_frames
from umabot.device.port import GameUnavailable
from umabot.device.replay import FrameLabel, ReplayGame
from umabot.navigation.actor import Actor
from umabot.navigation.navigator import CaratPause, NavError, Navigator
from umabot.navigation.oracle import oracle_perception
from umabot.navigation.watch import is_black
from umabot.perception.classify.screens import Screen
from umabot.supervisor.notify import Level
from umabot.supervisor.recovery import Recovery
from umabot.telemetry.rundb import RunDb

S = Screen
KINDS: tuple[FaultKind, ...] = ("frozen", "unknown", "closed", "popup", "slow", "carat")


def plan(*faults: tuple[FaultKind, float] | tuple[FaultKind, float, float]) -> FaultPlan:
    out = []
    for f in faults:
        kind, at = f[0], f[1]
        dur = f[2] if len(f) == 3 else math.inf  # type: ignore[misc]
        out.append(Fault(kind, at, dur))
    return FaultPlan(tuple(out))


def label_now(g: ReplayGame) -> FrameLabel:
    return g.label_of(g.frame().image)


def at_target(g: ReplayGame, label: str) -> tuple[int, int]:
    for i in g.expected().inputs:
        if i.label == label and i.point is not None:
            return i.point
    raise AssertionError(label)


# --- fault plans ----------------------------------------------------------------------------------------------------


def test_fault_plan_is_deterministic() -> None:
    assert FaultPlan.draw(7, KINDS, 600, 3) == FaultPlan.draw(7, KINDS, 600, 3) != FaultPlan.draw(8, KINDS, 600, 3)


def test_fault_plan_draw_ranges() -> None:
    seen: set[str] = set()
    for seed in range(40):
        p = FaultPlan.draw(seed, KINDS, 600, 4)
        assert len(p.faults) == 4 and [f.at_s for f in p.faults] == sorted(f.at_s for f in p.faults)
        for f in p.faults:
            seen.add(f.kind)
            assert 10 <= f.at_s <= 590
            if f.kind == "unknown":
                assert 5 <= f.duration_s <= 40
            elif f.kind == "slow":
                assert 10 <= f.duration_s <= 60
            else:
                assert math.isinf(f.duration_s)  # until the bot handles it
    assert seen == set(KINDS)


def test_fault_plan_of_one_kind() -> None:
    p = FaultPlan.draw(3, ("popup",), 120, 2)
    assert [f.kind for f in p.faults] == ["popup", "popup"]


def test_fault_plan_needs_room_and_kinds() -> None:
    with pytest.raises(ValueError, match="span"):
        FaultPlan.draw(1, KINDS, 20, 1)
    with pytest.raises(ValueError, match="kinds"):
        FaultPlan.draw(1, (), 600, 1)
    assert FaultPlan.draw(1, (), 600, 0) == FaultPlan()


def test_fault_rejects_bad_values() -> None:
    with pytest.raises(ValueError):
        Fault("burnt", 10, 5)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        Fault("unknown", -1, 5)
    with pytest.raises(ValueError):
        Fault("unknown", 10, 0)


# --- fault images ----------------------------------------------------------------------------------------------------


def test_fault_images_from_fixtures() -> None:
    fi = FaultImages.from_fixtures(rs.FIX, 5)
    assert fi.unknown.shape == (1080, 1920, 3) and not is_black(fi.unknown)
    assert np.array_equal(fi.unknown, FaultImages.from_fixtures(rs.FIX, 5).unknown)
    assert not np.array_equal(fi.unknown, FaultImages.from_fixtures(rs.FIX, 6).unknown)
    assert rs.LIB.find(fi.carat, "carat_icon") is not None
    assert [pid for _, pid in fi.popups] == ["bonus_effects", "skills_learned"]
    for img, _ in fi.popups:
        assert rs.LIB.find(img, "close_button") is not None


def test_loading_frames_alternate() -> None:
    a, b = loading_frames(rs.fault_images().loading)
    assert a.shape == b.shape and not np.array_equal(a, b)


def test_fault_images_needed_for_image_faults() -> None:
    with pytest.raises(ValueError, match="fault_images"):
        ReplayGame(
            rs.beats(),
            rs.image,
            rs.labels(),
            rs.graph(rs._tmp()),
            rs.registry(rs._tmp()),
            rs.LIB,
            rs.SimClock(),
            faults=plan(("unknown", 10.0, 5.0)),
        )
    ReplayGame(  # frozen and closed need no image
        rs.beats(),
        rs.image,
        rs.labels(),
        rs.graph(rs._tmp()),
        rs.registry(rs._tmp()),
        rs.LIB,
        rs.SimClock(),
        faults=plan(("frozen", 10.0), ("closed", 20.0)),
    )


# --- what each fault does --------------------------------------------------------------------------------------------


def test_frozen_ignores_input_until_closed() -> None:
    g = game(start="turn1", faults=plan(("frozen", 1.0)))
    settle(g)
    g.clock.sleep(1.0)
    a, b = g.frame(), g.frame()
    assert b.image is a.image and b.t > a.t
    g.click(ref_to_norm(555, 856), "open_training")
    g.key("escape", "recovery back 1")
    assert g.pos == 0 and [i.outcome for i in g.inputs] == ["ignored", "ignored"] and g.divergences == []
    g.clock.sleep(100.0)
    assert g.frame().image is a.image and g.pos == 0
    (fault, start, cleared) = g.fault_log[0]
    assert fault.kind == "frozen" and start == pytest.approx(1.0, abs=0.1) and cleared is None
    t = g.clock.now()
    assert g.close()
    assert g.fault_log[0][2] == pytest.approx(t)
    g.launch()
    assert g.wait_window(200)
    play_boot(g)
    assert g.pos == 0 and label_now(g).screen is S.CAREER_TURN  # turn1 is the first turn at or after pos 0


def test_unknown_fault_clears_after_duration() -> None:
    g = game(start="turn1", faults=plan(("unknown", 1.0, 12.0)))
    settle(g)
    g.clock.sleep(1.0)
    assert label_now(g) == FrameLabel(S.UNKNOWN)
    g.click(ref_to_norm(555, 856), "open_training")
    assert g.inputs[-1].unsafe and g.inputs[-1].outcome == "ignored" and g.pos == 0
    g.clock.sleep(12.0)
    assert label_now(g).screen is S.CAREER_TURN
    assert g.fault_log[0][2] == pytest.approx(13.0, abs=0.1)


def _escapes_to_clear(seed: int) -> int:
    g = game(start="turn1", faults=plan(("unknown", 1.0, 40.0)), seed=seed)
    settle(g)
    g.clock.sleep(1.0)
    n = 0
    while label_now(g).screen is S.UNKNOWN:
        n += 1
        g.key("escape", f"recovery back {n}")
        assert n < 50
    assert g.inputs[-1].outcome == "cleared" and all(i.outcome == "ignored" for i in g.inputs[:-1])
    return n


def test_unknown_fault_clears_on_escape_half_the_time() -> None:
    tries = [_escapes_to_clear(seed) for seed in range(12)]
    assert tries == [_escapes_to_clear(seed) for seed in range(12)]  # seeded
    assert 1 in tries and any(t > 1 for t in tries)


def test_popup_needs_its_registry_action() -> None:
    g = game(start="turn1", faults=plan(("popup", 1.0)))
    settle(g)
    g.clock.sleep(1.0)
    lab = label_now(g)
    assert lab.screen is S.POPUP and lab.dialog in ("bonus_effects", "skills_learned")
    m = rs.LIB.find(g.frame().image, "close_button")
    assert m is not None
    g.key("escape", f"{lab.dialog}:escape")
    g.click(ref_to_norm(*m.center), "open_training")  # the right place, not its action
    g.click(ref_to_norm(100, 100), f"{lab.dialog}:close_button")  # its action, not on its button
    assert label_now(g) == lab and [i.outcome for i in g.inputs] == ["ignored"] * 3
    g.click(ref_to_norm(*m.center), f"{lab.dialog}:close_button")
    assert g.inputs[-1].outcome == "cleared" and not g.inputs[-1].unsafe
    assert label_now(g).screen is S.CAREER_TURN and g.pos == 0 and g.divergences == []


def test_slow_shows_loading_for_duration() -> None:
    g = game(start="turn1", faults=plan(("slow", 1.0, 15.0)))
    settle(g)
    g.clock.sleep(2.0)
    assert label_now(g).screen is S.CAREER_TURN  # waits for the next transition
    t = g.clock.now()
    g.click(ref_to_norm(*at_target(g, "open_training")), "open_training")
    assert g.pos == 1
    shown = set()
    while g.clock.now() < t + 14.9:
        f = g.frame()
        assert g.label_of(f.image).screen is S.LOADING
        shown.add(id(f.image))
        g.clock.sleep(0.2)
    assert len(shown) == 2  # it animates: a still picture for 15 s would look frozen
    g.click(ref_to_norm(555, 856), "back_training")
    assert g.inputs[-1].outcome == "ignored" and not g.inputs[-1].unsafe
    g.clock.sleep(0.2)
    settle(g)
    assert label_now(g).screen is S.TRAINING_PREVIEW
    fault, start, cleared = g.fault_log[0]
    assert fault.kind == "slow" and start == pytest.approx(t) and cleared == pytest.approx(t + 15.0)


def test_carat_fault_clears_only_on_escape() -> None:
    g = game(start="turn1", faults=plan(("carat", 1.0)))
    settle(g)
    g.clock.sleep(1.0)
    assert label_now(g) == FrameLabel(S.CARAT_DIALOG, "carat")
    m = rs.LIB.find(g.frame().image, "close_button")
    assert m is not None
    g.click(ref_to_norm(*m.center), "carat:close_button")
    assert g.inputs[-1].unsafe and g.inputs[-1].outcome == "ignored"
    g.clock.sleep(60.0)
    assert label_now(g).screen is S.CARAT_DIALOG
    g.key("escape", "cancel carat")
    assert g.inputs[-1].outcome == "cleared" and label_now(g).screen is S.CAREER_TURN


def test_closed_fault_takes_the_game_away() -> None:
    g = game(start="turn1", faults=plan(("closed", 1.0)))
    settle(g)
    g.clock.sleep(1.0)
    assert not g.running() and not g.is_foreground()
    with pytest.raises(GameUnavailable):
        g.frame()
    t = g.clock.now()
    assert g.close() and g.fault_log[0][1:] == (pytest.approx(1.0, abs=0.1), pytest.approx(t))
    g.launch()
    assert g.wait_window(200)
    play_boot(g)
    assert g.pos == 0 and label_now(g).screen is S.CAREER_TURN


def test_a_fault_waits_for_the_one_before() -> None:
    g = game(start="turn1", faults=plan(("unknown", 1.0, 10.0), ("carat", 2.0)))
    settle(g)
    g.clock.sleep(5.0)
    assert label_now(g).screen is S.UNKNOWN
    g.clock.sleep(6.5)
    assert label_now(g).screen is S.CARAT_DIALOG
    assert g.fault_log[1][1] == pytest.approx(11.0, abs=0.1)


def test_a_covering_fault_pauses_the_beat() -> None:
    g = game(start="load2", faults=plan(("unknown", 2.0, 10.0)))  # load2 moves on after 8 s of its own time
    settle(g)
    g.clock.sleep(17.5)
    assert g.pos == 0
    g.clock.sleep(1.0)
    assert g.pos == 1


def test_faults_wait_while_the_game_is_away() -> None:
    g = game(start="turn1", faults=plan(("closed", 1.0), ("unknown", 2.0, 5.0)))
    settle(g)
    g.clock.sleep(10.0)
    g.close()
    g.launch()
    assert g.wait_window(200)
    assert label_now(g).screen is S.TITLE  # booting: no fault
    while g.booting:
        step(g)
    assert label_now(g).screen is S.UNKNOWN  # due at 2 s, it starts as soon as the boot is over
    assert g.fault_log[1][1] == pytest.approx(g.beat_log[-1][0])


def test_no_fault_on_the_last_beat() -> None:
    g = game(start="skills2", faults=plan(("carat", 1.0)))
    g.clock.sleep(5.0)
    assert label_now(g).screen is S.SKILL_LIST and g.fault_log == []


# --- the recovery ladder (Task 8) driven by faults, through the real Navigator and oracle perception ----------------

WALL0 = 1_800_000_000.0


class FakeOcr:
    def read_text(self, img: np.ndarray, box: tuple[int, int, int, int] | None = None, multiline: bool = False) -> str:
        return ""


@dataclass
class Notes:
    calls: list[tuple[str, str, Level]] = field(default_factory=list)

    def notify(self, title: str, body: str, level: Level) -> None:
        self.calls.append((title, body, level))


@dataclass
class Rig:
    g: ReplayGame
    nav: Navigator
    rec: Recovery
    db: RunDb
    logs: list[str]


def rig(tmp_path: Path, g: ReplayGame) -> Rig:
    logs: list[str] = []
    reg = rs.registry(rs._tmp())
    clock = g.clock
    actor = Actor(g, rs.LIB, FakeOcr(), log=logs.append, clock=clock.now, sleep=clock.sleep)
    nav = Navigator(
        g,
        actor,
        rs.LIB,
        oracle_perception(g, reg),
        rs.graph(rs._tmp()),
        reg,
        NavConfig(),
        tmp_path,
        clock=clock.now,
        sleep=clock.sleep,
        log=logs.append,
    )
    db = RunDb(tmp_path / "umabot.sqlite", clock=lambda: WALL0 + clock.now())
    rec = Recovery(
        nav,
        g,
        lambda: None,
        Notes(),
        db,
        "run-1",
        tmp_path,
        RecoveryConfig(),
        launch_timeout_s=180.0,
        clock=clock.now,
        sleep=clock.sleep,
        log=logs.append,
    )
    return Rig(g, nav, rec, db, logs)


def rungs(db: RunDb) -> list[tuple[str, bool]]:
    return [(e.data["rung"], e.data["ok"]) for e in db.events("recovery")]


def clean(g: ReplayGame, labels: Sequence[str] = ()) -> None:
    assert g.divergences == [] and not any(i.unsafe for i in g.inputs), g.inputs


def test_navigator_plays_the_fixture_session_with_oracle_perception(tmp_path: Path) -> None:
    g = game(start="turn1")
    r = rig(tmp_path, g)
    for edge in ("open_training", "select_speed", "back_training", "rest"):
        r.nav.run(edge)
    obs = r.nav.observe()
    assert obs.dialog is not None and obs.dialog.id == "rest_confirm"
    r.nav.confirm(obs)  # the box arrived ticked: one checkbox tap (a step), then OK
    assert [i.outcome for i in g.inputs] == ["advanced"] * 4 + ["step", "advanced"]
    assert g.pos == IDX["turn3"] - IDX["turn1"]
    clean(g)


def test_closed_fault_drives_the_recovery_restart(tmp_path: Path) -> None:
    g = game(start="turn1", faults=plan(("closed", 20.0)))
    r = rig(tmp_path, g)
    r.nav.run("open_training")
    g.clock.sleep(20.0)
    with pytest.raises(GameUnavailable) as e:
        r.nav.observe()
    out = r.rec.recover(e.value)
    assert out.screen is S.CAREER_TURN and g.pos == IDX["turn2"] - IDX["turn1"]  # the next turn after train1
    assert [i.label for i in g.inputs if i.boot] == ["tap_title", "open_career", "resume_career"]
    assert rungs(r.db) == [("restart", True)] and len(r.db.events("restart")) == 1
    assert g.fault_log[0][2] is not None
    clean(g)


def test_frozen_fault_climbs_to_a_restart(tmp_path: Path) -> None:
    g = game(start="turn1", faults=plan(("frozen", 3.0)))
    r = rig(tmp_path, g)
    r.nav.observe()
    g.clock.sleep(3.0)
    with pytest.raises(NavError) as e:
        r.nav.run("open_training")
    assert e.value.kind in ("no_effect", "frozen")
    out = r.rec.recover(e.value)
    assert out.screen is S.CAREER_TURN and g.pos == 0
    assert rungs(r.db)[-1] == ("restart", True)
    assert [i.outcome for i in g.inputs if not i.boot] == ["ignored"] * 2  # the tap and its one re-send
    clean(g)


@pytest.mark.parametrize("seed", range(4))
def test_unknown_fault_is_recovered_without_a_click(tmp_path: Path, seed: int) -> None:
    g = game(start="turn1", faults=plan(("unknown", 2.0, 40.0)), seed=seed)
    r = rig(tmp_path, g)
    r.nav.observe()
    g.clock.sleep(2.0)
    with pytest.raises(NavError, match="unknown") as e:
        r.nav.observe()
    out = r.rec.recover(e.value)
    assert out.screen is S.CAREER_TURN
    during = [i for i in g.inputs if not i.boot]
    assert all(i.kind == "key" for i in during) and 1 <= len(during) <= 2
    clean(g)


def test_popup_fault_is_handled_without_recovery(tmp_path: Path) -> None:
    g = game(start="turn1", faults=plan(("popup", 2.0)))
    r = rig(tmp_path, g)
    r.nav.observe()
    g.clock.sleep(2.0)
    obs = r.nav.observe()
    assert obs.screen is S.CAREER_TURN and [i.outcome for i in g.inputs] == ["cleared"]
    assert g.inputs[0].label.endswith(":close_button")
    clean(g)


def test_carat_fault_pauses_without_a_click(tmp_path: Path) -> None:
    g = game(start="turn1", faults=plan(("carat", 2.0)))
    r = rig(tmp_path, g)
    r.nav.observe()
    g.clock.sleep(2.0)
    with pytest.raises(CaratPause):
        r.nav.observe()
    assert [(i.kind, i.label, i.outcome) for i in g.inputs] == [("key", "cancel carat", "cleared")]
    clean(g)


def test_short_slow_transition_needs_no_recovery(tmp_path: Path) -> None:
    g = game(start="turn1", faults=plan(("slow", 1.0, 6.0)))
    r = rig(tmp_path, g)
    r.nav.observe()
    g.clock.sleep(1.0)
    obs = r.nav.run("open_training")
    assert obs.screen is S.TRAINING_PREVIEW and g.fault_log[0][2] is not None
    clean(g)
