"""One live bot at a time, for every command that sends input (live 2026-11-15: two bots on one game fought over the
training screen). Only `run --live` took the lock (umabot/cli/main.py, run_cmd); `dailies`, `tour`, `nav`, `tap`
with --live and `loop` drove the game without it. With the lock held, each must refuse before it reaches the game.

No real game, lifecycle, child process or run folder is touched: every way into the game raises REACHED."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from umabot.cli import main as cli
from umabot.cli.main import app
from umabot.platform import checkup
from umabot.supervisor import notify as notify_mod
from umabot.supervisor.instance import single_instance


class Reached(Exception):
    """The command went past the lock and reached the game (or started a bot child)."""


@pytest.fixture(autouse=True)
def no_real_game(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def reached(*a: object, **k: object) -> object:
        raise Reached("reached the game")

    monkeypatch.setattr(cli, "open_session", reached)
    monkeypatch.setattr(cli, "game_lifecycle", reached)
    monkeypatch.setattr(cli, "RUNS_DIR_OVERRIDE", tmp_path / "runs")
    monkeypatch.setattr(notify_mod.WindowsToast, "notify", lambda self, title, body, level: None)
    monkeypatch.setattr(checkup, "raise_own_priority", lambda: None)
    monkeypatch.setattr(checkup, "probe", reached)  # the loop's read-only checkup reads the real window
    monkeypatch.setattr(subprocess, "run", reached)  # the loop's `umabot run --live` child


def live_cfg(tmp_path: Path) -> str:
    p = tmp_path / "umabot.yaml"
    p.write_text("safety:\n  dry_run: false\npackets:\n  enabled: false\ndailies:\n  collect: true\n", encoding="utf-8")
    return str(p)


def commands(cfg: str) -> dict[str, list[str]]:
    return {
        "run": ["run", "--live", "--config", cfg],  # the control: already takes the lock
        "dailies": ["dailies", "--live", "--config", cfg],
        "tour": ["tour", "--live", "--config", cfg],
        "nav": ["nav", "career_turn", "--live", "--config", cfg],
        "tap": ["tap", "--ref", "10", "10", "--label", "x", "--live", "--config", cfg],
        "loop": ["loop", "--trainee", "Any Card", "--config", cfg],
    }


@pytest.mark.parametrize("name", ["run", "dailies", "tour", "nav", "tap", "loop"])
def test_a_live_command_is_refused_while_another_bot_holds_the_lock(name: str, tmp_path: Path) -> None:
    argv = commands(live_cfg(tmp_path))[name]
    lock = tmp_path / "runs" / "bot.lock"  # the lock tests use (RUNS_DIR_OVERRIDE / "bot.lock")
    with single_instance(lock):
        result = CliRunner().invoke(app, argv)
    assert not isinstance(result.exception, Reached), f"`{name}` drove the game while another bot held the lock"
    assert result.exit_code == 1, result.output
    assert "one live bot at a time" in result.output


# --- the loop's own children (it holds the lock for them) -------------------------------------------------------------


@pytest.mark.parametrize("name", ["run", "dailies"])
def test_the_loops_own_child_is_not_refused(name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """`umabot loop` holds the lock for its whole run and starts `run --live` / `dailies --live` children with
    UMABOT_LOCK_OWNER=<its pid>. A child whose parent is that pid goes on without the lock (here: on to the game)."""
    import os

    monkeypatch.setenv(cli.LOCK_OWNER_ENV, str(os.getppid()))  # in-process: this test's parent plays the loop
    argv = commands(live_cfg(tmp_path))[name]
    with single_instance(tmp_path / "runs" / "bot.lock"):
        result = CliRunner().invoke(app, argv)
    assert "one live bot at a time" not in result.output
    assert isinstance(result.exception, Reached), result.output  # went past the lock, to the game


@pytest.mark.parametrize("owner", ["self", "unrelated", "junk", ""])
def test_a_child_with_a_wrong_or_forged_owner_is_refused(
    owner: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only the loop that started this process may vouch for it: any other pid, or junk, takes the lock as usual."""
    import os

    value = {"self": str(os.getpid()), "unrelated": "4", "junk": "not-a-pid", "": ""}[owner]
    monkeypatch.setenv(cli.LOCK_OWNER_ENV, value)
    argv = commands(live_cfg(tmp_path))["run"]
    with single_instance(tmp_path / "runs" / "bot.lock"):
        result = CliRunner().invoke(app, argv)
    assert not isinstance(result.exception, Reached), f"owner {value!r} let a second bot past the lock"
    assert result.exit_code == 1 and "one live bot at a time" in result.output


def test_the_owner_check_sees_through_a_venv_launcher(tmp_path: Path) -> None:
    """On Windows a venv's python.exe is a launcher that starts the real interpreter as its own child, so the loop's
    child sees the launcher as its parent, not the loop (checked 2026-11-26). The owner check must still accept the
    loop: a real child process, started the way the loop starts it (sys.executable)."""
    import os
    import sys

    from umabot.supervisor.instance import LOCK_OWNER_ENV

    code = "import sys; from umabot.supervisor.instance import held_for_me; sys.exit(0 if held_for_me() else 7)"
    env = {**os.environ, LOCK_OWNER_ENV: str(os.getpid())}
    root = Path(__file__).resolve().parents[2]
    p = subprocess.Popen([sys.executable, "-c", code], cwd=root, env=env)  # subprocess.run is faked above
    assert p.wait(timeout=60) == 0, "the loop's own child was not recognised as the loop's"
    env[LOCK_OWNER_ENV] = "4"  # the System process: never our parent
    p = subprocess.Popen([sys.executable, "-c", code], cwd=root, env=env)
    assert p.wait(timeout=60) == 7
