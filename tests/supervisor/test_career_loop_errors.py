"""`umabot loop` supervision gaps (overnight review 2026-11-26):

- the carat-popup wait opens a session outside its try (umabot/cli/main.py, loop_cmd.carat_popup): the game window
  missing there ended the whole loop with exit 1, no notification and no "loop: stopped" line, although the same
  function's comment says "can't see the game: keep waiting";
- a child that never started (Windows 0xC0000142, DLL init failed: 2026-11-24, `run-02.out` empty) stopped the loop
  like a crash: one retry is the proposal here (OWNER DECISION: no ruling on retries yet);
- `umabot watch -- loop` can't work: the watchdog appends --heartbeat and `loop` has no such option.

No real game, lifecycle or child process: every way into the game is a fake."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from umabot.cli import main as cli
from umabot.cli.main import GameNotFound, app
from umabot.navigation import carat_guard
from umabot.platform import checkup
from umabot.supervisor import career_loop
from umabot.supervisor import notify as notify_mod
from umabot.supervisor.career_loop import CareerLoop, RunResult

OK = RunResult(0, "career over: rank S, rating 15135\nbot: exit OK (0)")
DLL_INIT_FAILED = 0xC0000142  # STATUS_DLL_INIT_FAILED as subprocess reports it on Windows (3221225794)
CAREER_OVER_CARAT = "career over: rank S, rating 15135\nbot: paused: carat\nbot: exit PAUSED (3): carat\n"


@pytest.fixture(autouse=True)
def no_real_game(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def reached(*a: object, **k: object) -> object:
        raise AssertionError("a test reached the real game, lifecycle or a real child")

    monkeypatch.setattr(cli, "open_session", reached)
    monkeypatch.setattr(cli, "game_lifecycle", reached)
    monkeypatch.setattr(cli, "RUNS_DIR_OVERRIDE", tmp_path / "runs")
    monkeypatch.setattr(notify_mod.WindowsToast, "notify", lambda self, title, body, level: None)
    monkeypatch.setattr(checkup, "probe", lambda *a, **k: None)
    monkeypatch.setattr(checkup, "findings", lambda s: [])
    monkeypatch.setattr(career_loop, "POPUP_POLL_S", 0.0)
    monkeypatch.setattr(career_loop, "NEW_CAREER_WAIT_S", 0.0)
    monkeypatch.setattr(subprocess, "run", reached)


def live_cfg(tmp_path: Path) -> str:
    p = tmp_path / "umabot.yaml"
    p.write_text("safety:\n  dry_run: false\npackets:\n  enabled: false\n", encoding="utf-8")
    return str(p)


class Children:
    """Fake `umabot run --live` children: each call returns the next (code, output)."""

    def __init__(self, outs: list[tuple[int, str]]) -> None:
        self.outs = outs
        self.argv: list[list[str]] = []

    def __call__(self, argv: list[str], **kw: object) -> subprocess.CompletedProcess[str]:
        self.argv.append(list(argv))
        code, out = self.outs.pop(0)
        return subprocess.CompletedProcess(argv, code, out, "")


def test_a_missing_game_window_during_the_carat_popup_wait_keeps_waiting(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The career ended on a carat Rewards popup; while the loop waits for the owner to close it the game window is
    briefly gone (GameNotFound from open_session). The loop must go on waiting (as it does for GameUnavailable), not
    die with exit 1 and no notification."""
    kids = Children([(3, CAREER_OVER_CARAT), (1, "bot: crashed\n")])
    monkeypatch.setattr(subprocess, "run", kids)
    sessions = iter([GameNotFound("Umamusume window not found."), None])

    def open_session(cfg: object, live: bool) -> object:
        nxt = next(sessions)
        if isinstance(nxt, Exception):
            raise nxt
        return cli.Session(device=FrameOnly(), actor=None, close=lambda: None)  # type: ignore[arg-type]

    monkeypatch.setattr(cli, "open_session", open_session)
    monkeypatch.setattr(carat_guard, "carat_visible", lambda frame, lib: False)  # the owner closed it

    result = CliRunner().invoke(app, ["loop", "--trainee", "Any Card", "--config", live_cfg(tmp_path)])

    assert len(kids.argv) == 2, f"the loop died in the carat wait: exit {result.exit_code}, output {result.output!r}"
    assert result.exit_code == 3  # the loop's own stop (the second child crashed), not a silent exit 1


class FrameOnly:
    def frame(self) -> object:
        return object()


def test_a_child_that_never_started_is_retried_once() -> None:
    """OWNER DECISION (proposed): a child that died at process start (0xC0000142, no output at all) is a transient
    Windows failure, not a bot crash: retry it once with the same start, then stop as before."""
    results = [RunResult(DLL_INIT_FAILED, ""), OK]
    calls: list[bool] = []

    def run(new: bool) -> RunResult:
        calls.append(new)
        return results.pop(0)

    out = CareerLoop(run, sleep=lambda s: None, notify=lambda s: None, log=lambda s: None, careers=1).run()
    assert out.stopped is None and out.finished == 1, out.stopped
    assert calls == [True, True]  # the same start again (a new career), not a resume


def test_two_children_in_a_row_that_never_started_stop_the_loop() -> None:
    """The retry is bounded: the same start failure twice in a row stops and notifies (a guard for the fix)."""
    results = [RunResult(DLL_INIT_FAILED, ""), RunResult(DLL_INIT_FAILED, ""), OK]
    notes: list[str] = []
    out = CareerLoop(
        lambda new: results.pop(0), sleep=lambda s: None, notify=notes.append, log=lambda s: None, careers=1
    ).run()
    assert out.stopped is not None and out.finished == 0 and notes


def test_loop_accepts_the_watchdogs_heartbeat_option(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """`umabot watch -- loop ...` appends `--heartbeat <file>` (main.py watch); loop must take it, not exit 2."""
    monkeypatch.setattr(subprocess, "run", Children([(1, "bot: crashed\n")]))
    hb = tmp_path / "hb.json"
    argv = ["loop", "--trainee", "Any Card", "--config", live_cfg(tmp_path), "--heartbeat", str(hb)]
    result = CliRunner().invoke(app, argv)
    assert result.exit_code != 2, result.output  # 2 = click usage error: "No such option: --heartbeat"


def test_a_child_that_never_started_settles_the_pc_before_the_retry() -> None:
    """E2: 0xC0000142 is a DLL that failed to initialise; on this 12 GB PC, Windows logs "low on virtual memory". The
    retry waits for the PC to settle first (a stuck game exe ended, memory room) instead of starting at once."""
    results = [RunResult(DLL_INIT_FAILED, ""), OK]
    order: list[str] = []

    def run(new: bool) -> RunResult:
        order.append("run")
        return results.pop(0)

    def settle() -> str:
        order.append("settle")
        return "settled after 30 s"

    logs: list[str] = []
    out = CareerLoop(run, sleep=lambda s: None, notify=lambda s: None, log=logs.append, careers=1, settle=settle).run()
    assert out.stopped is None and order == ["run", "settle", "run"]
    assert any("settled after 30 s" in line for line in logs)


def test_a_normal_stop_never_settles() -> None:
    settles: list[int] = []
    out = CareerLoop(
        lambda new: OK,
        sleep=lambda s: None,
        notify=lambda s: None,
        log=lambda s: None,
        careers=2,
        settle=lambda: settles.append(1) or "",
    ).run()
    assert out.finished == 2 and settles == []


def test_each_finished_careers_summary_goes_to_the_phone() -> None:
    """E10: the career's summary line (rank, rating, minutes, SP left) is reported, not only logged."""
    reports: list[str] = []
    out = CareerLoop(
        lambda new: OK,
        sleep=lambda s: None,
        notify=lambda s: None,
        log=lambda s: None,
        careers=1,
        summary=lambda: "career c1: S 15,135; SP left 40; 41 min",
        report=reports.append,
    ).run()
    assert out.finished == 1 and reports == ["career c1: S 15,135; SP left 40; 41 min"]
