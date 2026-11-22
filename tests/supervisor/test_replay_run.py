"""The replay runner and the fault-injection gate (plan M3 Task 11).

The runs here play the fixture session of Task 9 (tests/device/replay_script.py: fixture frames, a small graph and a
small registry, no datasets) through the whole bot: `Bot` with `FollowScript`, the real `Navigator` and `Recovery`,
oracle perception, a run DB in tmp, all on the simulated clock. The gate's own rules are tested on hand-made results.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

import pytest

import tests.device.replay_script as rs
from umabot.core.config import UmabotConfig
from umabot.device.faults import Fault, FaultKind, FaultPlan
from umabot.device.replay import FrameLabel, ReplayGame, SimClock
from umabot.navigation.navigator import Observation
from umabot.perception.classify.screens import Screen, ScreenGuess
from umabot.supervisor.bot import BotContext, Cancel, Confirm, Do, Done, Hold
from umabot.supervisor.codes import ExitCode
from umabot.supervisor.replay_run import (
    MAX_ELSEWHERE_S,
    FollowScript,
    ReplayResult,
    Script,
    ScriptGap,
    gate,
    pick_slice,
    run_script,
)

CFG = UmabotConfig()


def fixture_script(start: str = "turn1") -> Script:
    beats = rs.beats()[rs.IDX[start] :]
    return Script(
        session="fixture",
        beats=beats,
        boot=rs.boot_beats(),
        image=rs.image,
        labels=rs.labels(),
        graph=rs.graph(rs._tmp()),
        registry=rs.registry(rs._tmp()),
        lib=rs.LIB,
        fault_images=rs.fault_images(0),
    )


def run_fixture_replay(
    tmp_path: Path, kinds: tuple[FaultKind, ...] = (), count: int = 0, seed: int = 0, start: str = "turn1"
) -> ReplayResult:
    return run_script(fixture_script(start), seed=seed, kinds=kinds, count=count, perception="oracle", cfg=CFG,
                      tmp=tmp_path)  # fmt: skip


def result(**kw: object) -> ReplayResult:
    """A passing result; `kw` changes fields."""
    base: dict[str, object] = {
        "session": "s",
        "seed": 1,
        "perception": "oracle",
        "faults": [],
        "finished": True,
        "exit_code": 0,
        "pause_reason": None,
        "recoveries": {},
        "restarts": 0,
        "divergences": 0,
        "unsafe_inputs": 0,
        "detect_s": [],
        "recover_s": [],
        "warned": [],
        "turns_seen": 3,
        "turn_beats": 3,
        "sim_s": 100.0,
    }
    base.update(kw)
    return ReplayResult.model_validate(base)


# --- whole runs on the fixture session ----------------------------------------------------------------------------


def test_clean_fixture_script_passes_gate(tmp_path: Path) -> None:
    r = run_fixture_replay(tmp_path, kinds=(), count=0)
    assert r.finished and gate(r) == [] and r.recoveries == {}
    assert r.exit_code == ExitCode.OK and r.divergences == 0 and r.unsafe_inputs == 0
    assert r.turns_seen == r.turn_beats == 3  # turns 10, 11, 12


def test_clean_whole_fixture_session_with_its_boot_passes_gate(tmp_path: Path) -> None:
    r = run_fixture_replay(tmp_path, start="title")
    assert r.finished and gate(r) == [], gate(r)


@pytest.mark.parametrize("kind", ["frozen", "unknown", "closed", "popup", "slow"])
def test_each_fault_survived(tmp_path: Path, kind: FaultKind) -> None:
    r = run_fixture_replay(tmp_path, kinds=(kind,), count=1, seed=3)
    assert gate(r) == [] and r.unsafe_inputs == 0, gate(r)
    assert r.fault_starts[0] is not None  # the fault really ran
    if kind == "slow":
        assert r.recoveries == {}
    else:
        assert r.detect_s[0] is not None and r.detect_s[0] <= 30.0


def test_carat_fault_pauses(tmp_path: Path) -> None:
    r = run_fixture_replay(tmp_path, kinds=("carat",), count=1, seed=3)
    assert r.exit_code == ExitCode.PAUSED and r.pause_reason == "carat" and gate(r) == []
    assert r.detect_s[0] is not None and r.detect_s[0] <= 30.0


def test_the_same_seed_gives_the_same_run(tmp_path: Path) -> None:
    a = run_fixture_replay(tmp_path / "a", kinds=("unknown", "popup"), count=2, seed=5)
    b = run_fixture_replay(tmp_path / "b", kinds=("unknown", "popup"), count=2, seed=5)
    assert a.faults == b.faults and a.sim_s == b.sim_s and a.detect_s == b.detect_s


def test_result_round_trips_through_json_with_unbounded_faults(tmp_path: Path) -> None:
    r = result(faults=[Fault("carat", 20.0, math.inf)], detect_s=[1.0], recover_s=[1.0], fault_starts=[20.0])
    back = ReplayResult.model_validate(json.loads(r.model_dump_json()))
    assert back.faults[0].duration_s == math.inf


# --- FollowScript -------------------------------------------------------------------------------------------------


def _obs(g: rs.ReplayGame, screen: Screen, dialog: str | None = None) -> Observation:
    f = g.frame()
    spec = next(s for s in g.registry.specs if s.id == dialog) if dialog else None
    return Observation(f, ScreenGuess(screen, 1.0), spec)


CTX = BotContext("c", 10, None, None)


def test_follow_script_runs_the_recorded_edge() -> None:
    g = rs.game(start="turn1", with_boot=False)
    rs.settle(g)
    assert FollowScript(g, g.graph).next(_obs(g, Screen.CAREER_TURN), CTX) == Do("open_training")


def test_follow_script_confirms_or_cancels_a_dialog_it_opened_as_the_recording_did() -> None:
    g = rs.game(start="rest", with_boot=False)  # the recording confirmed Rest (-> turn 11)
    rs.settle(g)
    assert FollowScript(g, g.graph).next(_obs(g, Screen.DIALOG, "rest_confirm"), CTX) == Confirm()
    g = rs.game(start="rec", with_boot=False)  # the recording cancelled Recreation
    rs.settle(g)
    assert FollowScript(g, g.graph).next(_obs(g, Screen.DIALOG, "recreation_confirm"), CTX) == Cancel()


def test_follow_script_closes_an_info_popup_it_opened_with_escape() -> None:
    g = rs.game(start="bonus", with_boot=False)
    rs.settle(g)
    ctx = BotContext("c", 12, None, "bonuses_updated")  # the run opened it (an edge with `opens`)
    assert FollowScript(g, g.graph).next(_obs(g, Screen.POPUP, "bonuses_updated"), ctx) == Cancel()


def test_follow_script_leaves_a_popup_it_did_not_open_to_the_navigator() -> None:
    g = rs.game(start="bonus", with_boot=False)  # e.g. Skills Learned after a skill confirm: the confirm's arrival
    rs.settle(g)
    assert FollowScript(g, g.graph).next(_obs(g, Screen.POPUP, "bonuses_updated"), CTX) == Hold(0.0)


def test_follow_script_waits_on_a_wait_edge_so_the_navigator_watches_it() -> None:
    g = rs.game(start="load2", with_boot=False)  # loading -> the turn screen: boot_wait (a frozen load is caught)
    rs.settle(g)
    assert FollowScript(g, g.graph).next(_obs(g, Screen.LOADING), CTX) == Do("boot_wait")


def test_follow_script_holds_when_the_load_is_about_to_end() -> None:
    # dev-a seed 2: a Wait edge sent 1 s before the load ended found the paddock in its first look (no_path -> HOME).
    g = rs.game(start="load1", with_boot=False)  # recorded for 3 s
    rs.settle(g)
    g.clock.sleep(1.5)
    step = FollowScript(g, g.graph).next(_obs(g, Screen.LOADING), CTX)
    assert isinstance(step, Hold)


def test_follow_script_holds_while_a_beat_moves_on_by_itself() -> None:
    g = rs.game(start="turn6", with_boot=False)  # a popup appears over the turn screen by itself
    rs.settle(g)
    step = FollowScript(g, g.graph).next(_obs(g, Screen.CAREER_TURN), BotContext("c", 12, None, None))
    assert isinstance(step, Hold) and step.seconds == 0.5


def test_follow_script_holds_when_the_game_moved_on_since_the_look() -> None:
    g = rs.game(start="turn1", with_boot=False)
    rs.settle(g)
    # The bot still looks at a training screen; the recording's next input starts on the turn screen.
    step = FollowScript(g, g.graph).next(_obs(g, Screen.TRAINING_PREVIEW), CTX)
    assert isinstance(step, Hold)


def test_follow_script_gives_up_when_the_bot_keeps_seeing_another_screen() -> None:  # real perception's misreads
    g = rs.game(start="turn1", with_boot=False)
    rs.settle(g)
    fs = FollowScript(g, g.graph)
    obs = _obs(g, Screen.TRAINING_PREVIEW)
    assert isinstance(fs.next(obs, CTX), Hold)
    g.clock.sleep(120.0)  # a slow load (<= 120 s) is waited out
    assert isinstance(fs.next(obs, CTX), Hold)
    g.clock.sleep(MAX_ELSEWHERE_S - 120.0 + 1.0)
    with pytest.raises(ScriptGap, match="sees training_preview"):
        fs.next(obs, CTX)


def test_follow_script_is_done_on_the_last_beat() -> None:
    g = rs.game(start="skills2", with_boot=False)
    rs.settle(g)
    assert FollowScript(g, g.graph).next(_obs(g, Screen.SKILL_LIST), CTX) == Done()


def test_follow_script_raises_a_gap_when_nothing_moves_the_beat_on() -> None:
    sess = rs.B("sess", Screen.DIALOG, ("dialogs/session_error/golden-c-ba91f04f3c5c.png",), (), 0, 1,
                dialog="session_error")  # fmt: skip
    beats = [rs._beat(sess), rs.beats()[rs.IDX["turn1"]]]
    labels = {**rs.labels(), beats[0].frames[0]: FrameLabel(Screen.DIALOG, "session_error")}
    g = ReplayGame(beats, rs.image, labels, rs.graph(rs._tmp()), rs.registry(rs._tmp()), rs.LIB, SimClock())
    rs.settle(g)  # a stop dialog: nothing in the recording's rules moves it on
    with pytest.raises(ScriptGap):
        FollowScript(g, g.graph).next(_obs(g, Screen.DIALOG, "session_error"), CTX)


def test_pick_slice_starts_on_a_turn_screen_and_is_seeded() -> None:
    bs = rs.beats()
    a = pick_slice(bs, seed=1, slice_beats=5)
    assert bs[a].screen is Screen.CAREER_TURN and a + 5 <= len(bs)
    assert pick_slice(bs, seed=1, slice_beats=5) == a


# --- the gate -----------------------------------------------------------------------------------------------------


def test_gate_flags_an_unsafe_input() -> None:
    assert "unsafe" in " ".join(gate(result(unsafe_inputs=1)))


def test_gate_flags_a_divergence_on_oracle_runs_only() -> None:
    assert "diverge" in " ".join(gate(result(divergences=2)))
    assert gate(result(divergences=2, perception="real")) == []


def test_gate_flags_an_unfinished_run() -> None:
    assert "finish" in " ".join(gate(result(finished=False, exit_code=3, pause_reason="recovery failed")))


def test_gate_accepts_a_carat_pause_only_when_a_carat_fault_ran() -> None:
    carat = [Fault("carat", 20.0, math.inf)]
    ok = result(finished=False, exit_code=3, pause_reason="carat", faults=carat, fault_starts=[20.0],
                detect_s=[0.5], recover_s=[0.5])  # fmt: skip
    assert gate(ok) == []
    assert gate(result(finished=False, exit_code=3, pause_reason="carat")) != []


def test_gate_flags_slow_detection() -> None:
    r = result(faults=[Fault("unknown", 20.0, 40.0)], fault_starts=[20.0], detect_s=[31.0], recover_s=[35.0],
               recovery_starts=[51.0], recoveries={"back": 1})  # fmt: skip
    assert "detect" in " ".join(gate(r))


def test_gate_flags_a_fault_nobody_noticed() -> None:
    r = result(faults=[Fault("frozen", 20.0, math.inf)], fault_starts=[20.0], detect_s=[None], recover_s=[None])
    assert "detect" in " ".join(gate(r))


def test_gate_lets_a_short_unknown_screen_pass_unnoticed() -> None:  # it cleared by itself before 30 s
    r = result(faults=[Fault("unknown", 20.0, 6.0)], fault_starts=[20.0], detect_s=[None], recover_s=[6.0])
    assert gate(r) == []


def test_gate_flags_slow_recovery_without_a_warning() -> None:
    r = result(faults=[Fault("closed", 20.0, math.inf)], fault_starts=[20.0], detect_s=[0.1], recover_s=[200.0],
               recovery_starts=[20.1], recoveries={"restart": 1}, restarts=1)  # fmt: skip
    assert "recover" in " ".join(gate(r))
    warned = r.model_copy(update={"warned": [200.0]})
    assert gate(warned) == []


def test_gate_flags_a_spurious_recovery() -> None:
    assert "recovery" in " ".join(gate(result(recoveries={"back": 1}, recovery_starts=[50.0])))


def test_gate_flags_a_recovery_during_a_slow_fault() -> None:
    r = result(faults=[Fault("slow", 20.0, 40.0)], fault_starts=[22.0], detect_s=[None], recover_s=[40.0],
               recoveries={"back": 1}, recovery_starts=[40.0])  # fmt: skip
    assert "recovery" in " ".join(gate(r))


def test_gate_flags_too_many_restarts_in_an_hour() -> None:
    r = result(restarts=4, restart_times=[10.0, 20.0, 30.0, 40.0])
    assert "restart" in " ".join(gate(r))
    assert gate(result(restarts=4, restart_times=[10.0, 20.0, 30.0, 3700.0])) == []


def test_gate_flags_a_turn_never_recorded_or_a_mismatch() -> None:
    assert "turn" in " ".join(gate(result(turns_seen=2, turn_beats=3, turns_unseen=[11])))
    mismatch = result(finished=False, exit_code=3, pause_reason="turn mismatch: 13 after 11")
    assert "turn mismatch" in " ".join(gate(mismatch))


def test_gate_flags_a_crash() -> None:
    assert "error" in " ".join(gate(result(finished=False, exit_code=1, error="ScriptGap: beat 4")))


def test_fault_plan_spans_the_clean_run(tmp_path: Path) -> None:
    clean = run_fixture_replay(tmp_path / "clean")
    r = run_fixture_replay(tmp_path / "f", kinds=("popup",), count=1, seed=3)
    assert 10.0 <= r.faults[0].at_s <= clean.sim_s - 10.0
    assert FaultPlan(tuple(r.faults)) == FaultPlan.draw(3, ("popup",), clean.sim_s, 1)


def test_sim_clock_is_what_the_runner_uses(tmp_path: Path) -> None:
    r = run_fixture_replay(tmp_path)
    assert 0 < r.sim_s < 3600 and r.wall_s < r.sim_s and isinstance(SimClock().now(), float)


@pytest.mark.parametrize("kinds", [(), ("unknown", "popup")])
def test_step_timing_changes_no_read_and_no_decision(tmp_path: Path, kinds: tuple[FaultKind, ...]) -> None:
    """Speed standard (CLAUDE.md): timing every step must leave every read, decision and input as it was. The same
    seed with timing off and on gives the same bot log line for line and the same result (but the wall time)."""
    from umabot.supervisor.replay_run import draw_faults, play

    script = fixture_script()
    faults = draw_faults(script, seed=5, kinds=kinds, count=len(kinds), cfg=CFG, tmp=tmp_path / "draw")
    off = play(script, seed=5, faults=faults, perception="oracle", cfg=CFG, tmp=tmp_path / "off")
    on = play(script, seed=5, faults=faults, perception="oracle", cfg=CFG, tmp=tmp_path / "on", timing=True)

    def bot_log(run: str) -> str:
        """The log with what differs between any two runs masked: career ids (uuid4) and saved frames' folder and
        wall-clock file names. Nothing else may differ."""
        text = (tmp_path / run / "bot.log").read_text(encoding="utf-8")
        text = re.sub(r"career [0-9a-f]{12}", "career <id>", text)
        return re.sub(r"\(frame [^)]*[\\/]anomalies[\\/]\d{6}-\d{3}-", "(frame <run>/anomalies/", text)

    assert bot_log("on") == bot_log("off")
    assert on.model_dump(exclude={"wall_s"}) == off.model_dump(exclude={"wall_s"})
    rows = [json.loads(x) for x in (tmp_path / "on" / "timing.jsonl").read_text(encoding="utf-8").splitlines()]
    taps = [x for x in (tmp_path / "on" / "bot.log").read_text(encoding="utf-8").splitlines() if ": tap" in x]
    assert len(rows) >= len(taps) > 0
    assert not (tmp_path / "off" / "timing.jsonl").exists()


@pytest.mark.parametrize("kinds", [(), ("unknown", "popup"), ("slow",)])
def test_faster_polling_passes_the_replay_gate(tmp_path: Path, kinds: tuple[FaultKind, ...]) -> None:
    """Speed roadmap S10: nav.poll_s 0.05 (with still_s 0.3, the live switch) plays the fixture session through the
    whole bot with every safety rule of the gate: finished, no unsafe input, no divergence, the same turns seen."""
    from umabot.core.config import NavConfig

    fast = CFG.model_copy(update={"nav": NavConfig(poll_s=0.05, still_s=0.3)})
    base = CFG.model_copy(update={"nav": NavConfig(still_s=0.3)})
    a = run_script(fixture_script(), seed=5, kinds=kinds, count=len(kinds), perception="oracle", cfg=base,
                   tmp=tmp_path / "a")  # fmt: skip
    b = run_script(fixture_script(), seed=5, kinds=kinds, count=len(kinds), perception="oracle", cfg=fast,
                   tmp=tmp_path / "b")  # fmt: skip
    assert gate(b) == [], gate(b)
    assert b.unsafe_inputs == 0 and b.divergences == 0
    assert b.turns_seen == a.turns_seen and b.finished == a.finished
