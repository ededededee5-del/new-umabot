"""E9: every live command refuses without the owner's one-run approval token, before it reaches the game; a token
works once; `umabot loop` (and `umabot watch`) consume one for their whole run and their own children go on under it;
`umabot approve-live` needs a person at a terminal. No real game, child process or key folder is touched."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from umabot.cli import main as cli
from umabot.cli.main import app
from umabot.platform import checkup
from umabot.supervisor import approval
from umabot.supervisor import notify as notify_mod

pytestmark = pytest.mark.real_approval  # these tests use the real gate (conftest bypasses it for older tests)


class Reached(Exception):
    """The command went past the gate and reached the game (or started a bot child)."""


@pytest.fixture(autouse=True)
def no_real_game(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def reached(*a: object, **k: object) -> object:
        raise Reached("reached the game")

    monkeypatch.setattr(cli, "open_session", reached)
    monkeypatch.setattr(cli, "game_lifecycle", reached)
    monkeypatch.setattr(cli, "spawn_bot", reached)
    monkeypatch.setattr(cli, "RUNS_DIR_OVERRIDE", tmp_path / "runs")
    monkeypatch.setattr(cli, "APPROVAL_TOKEN", tmp_path / "config" / "live_approval.json")
    monkeypatch.setattr(cli, "APPROVAL_KEYS", tmp_path / "keys")
    monkeypatch.delenv(approval.APPROVAL_OWNER_ENV, raising=False)
    monkeypatch.delenv(cli.LOCK_OWNER_ENV, raising=False)
    monkeypatch.setattr(notify_mod.WindowsToast, "notify", lambda self, title, body, level: None)
    monkeypatch.setattr(checkup, "raise_own_priority", lambda: None)
    monkeypatch.setattr(checkup, "probe", reached)
    monkeypatch.setattr(subprocess, "run", reached)


def live_cfg(tmp_path: Path) -> str:
    p = tmp_path / "umabot.yaml"
    p.write_text("safety:\n  dry_run: false\npackets:\n  enabled: false\ndailies:\n  collect: true\n", encoding="utf-8")
    return str(p)


def commands(cfg: str) -> dict[str, list[str]]:
    return {
        "run": ["run", "--live", "--config", cfg],
        "dailies": ["dailies", "--live", "--config", cfg],
        "tour": ["tour", "--live", "--config", cfg],
        "nav": ["nav", "career_turn", "--live", "--config", cfg],
        "tap": ["tap", "--ref", "10", "10", "--label", "x", "--live", "--config", cfg],
        "loop": ["loop", "--trainee", "Any Card", "--config", cfg],
        "watch": ["watch", "--config", cfg, "--", "run", "--live"],
    }


def approve(tmp_path: Path) -> Path:
    token = tmp_path / "config" / "live_approval.json"
    approval.issue(token, tmp_path / "keys", hours=1, now=approval.now())
    return token


NAMES = ["run", "dailies", "tour", "nav", "tap", "loop", "watch"]


@pytest.mark.parametrize("name", NAMES)
def test_a_live_command_without_approval_is_refused(name: str, tmp_path: Path) -> None:
    result = CliRunner().invoke(app, commands(live_cfg(tmp_path))[name])
    assert not isinstance(result.exception, Reached), f"`{name}` drove the game with no approval"
    assert result.exit_code == 1 and "approve-live" in result.output, result.output


@pytest.mark.parametrize("name", NAMES)
def test_an_approved_live_command_goes_on_and_uses_the_token_up(name: str, tmp_path: Path) -> None:
    token = approve(tmp_path)
    result = CliRunner().invoke(app, commands(live_cfg(tmp_path))[name])
    assert "approve-live" not in result.output, result.output
    assert isinstance(result.exception, Reached), result.output
    assert not token.exists()


def test_a_second_live_run_needs_a_second_approval(tmp_path: Path) -> None:
    approve(tmp_path)
    argv = commands(live_cfg(tmp_path))["run"]
    assert isinstance(CliRunner().invoke(app, argv).exception, Reached)
    os.environ.pop(approval.APPROVAL_OWNER_ENV, None)  # in-process runs: forget the first run's own pid
    second = CliRunner().invoke(app, argv)
    assert second.exit_code == 1 and "approve-live" in second.output


def test_a_dry_run_needs_no_approval(tmp_path: Path) -> None:
    result = CliRunner().invoke(app, ["tour", "--config", live_cfg(tmp_path)])
    assert "approve-live" not in result.output
    assert isinstance(result.exception, Reached), result.output  # on to the (fake) game, dry


def test_the_loops_children_go_on_under_its_approval(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The loop consumes the token once and names itself in UMABOT_APPROVAL_OWNER for its children."""
    approve(tmp_path)
    envs: list[dict[str, str]] = []

    def child(argv: list[str], **kw: object) -> subprocess.CompletedProcess[str]:
        envs.append(dict(kw["env"]))  # type: ignore[arg-type]
        raise Reached("the loop's first child")

    monkeypatch.setattr(subprocess, "run", child)
    monkeypatch.setattr(checkup, "probe", lambda *a, **k: None)
    monkeypatch.setattr(checkup, "findings", lambda s: [])
    CliRunner().invoke(app, commands(live_cfg(tmp_path))["loop"])
    assert envs and envs[0][approval.APPROVAL_OWNER_ENV] == str(os.getpid())


def test_a_child_named_by_its_parent_needs_no_token(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(approval.APPROVAL_OWNER_ENV, str(os.getppid()))  # in-process: the test's parent plays the loop
    result = CliRunner().invoke(app, commands(live_cfg(tmp_path))["run"])
    assert isinstance(result.exception, Reached), result.output


@pytest.mark.parametrize("value", ["self", "4", "junk"])
def test_a_forged_owner_still_needs_a_token(value: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(approval.APPROVAL_OWNER_ENV, str(os.getpid()) if value == "self" else value)
    result = CliRunner().invoke(app, commands(live_cfg(tmp_path))["run"])
    assert not isinstance(result.exception, Reached) and "approve-live" in result.output


def test_approve_live_refuses_without_a_terminal(tmp_path: Path) -> None:
    result = CliRunner().invoke(app, ["approve-live"], input="yes\n")  # CliRunner's stdin is not a terminal
    assert result.exit_code == 1 and "terminal" in result.output
    assert not (tmp_path / "config" / "live_approval.json").exists()


def test_approve_live_at_a_terminal_writes_one_token(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "_stdin_is_terminal", lambda: True)
    result = CliRunner().invoke(app, ["approve-live", "--hours", "2"], input="yes\n")
    assert result.exit_code == 0, result.output
    got = approval.consume(tmp_path / "config" / "live_approval.json", tmp_path / "keys", now=approval.now())
    assert got["expires"] - got["issued"] == pytest.approx(7200)


def test_approve_live_needs_the_word_yes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "_stdin_is_terminal", lambda: True)
    result = CliRunner().invoke(app, ["approve-live"], input="y\n")
    assert result.exit_code == 1 and not (tmp_path / "config" / "live_approval.json").exists()


def test_the_token_file_is_git_ignored() -> None:
    root = Path(__file__).resolve().parents[2]
    ignored = (root / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "config/live_approval.json" in ignored
