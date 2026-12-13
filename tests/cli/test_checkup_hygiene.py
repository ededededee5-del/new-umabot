"""E12: `umabot checkup` and the start of `umabot loop` report the long-run hygiene findings (locked PC, sleep,
Windows Update, disk, Discord) beside the speed checkup. The probe is faked here."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from umabot.cli import main as cli
from umabot.cli.main import app
from umabot.platform import checkup
from umabot.supervisor import hygiene


def test_checkup_prints_the_hygiene_findings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "RUNS_DIR_OVERRIDE", tmp_path / "runs")
    monkeypatch.setattr(checkup, "probe", lambda *a, **k: checkup.MachineStatus(None, None, None, None, None))
    seen: list[Path] = []

    def fake(runs_dir: Path, *a: object, **k: object) -> hygiene.HygieneStatus:
        seen.append(runs_dir)
        return hygiene.HygieneStatus(locked=True, discord_front=True)

    monkeypatch.setattr(hygiene, "probe", fake)
    result = CliRunner().invoke(app, ["checkup"])
    assert result.exit_code == 0, result.output
    assert "checkup: the PC is locked" in result.output and "Discord is in front" in result.output
    assert seen == [tmp_path / "runs"]


def test_checkup_with_nothing_to_change_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(checkup, "probe", lambda *a, **k: checkup.MachineStatus(None, None, None, None, None))
    result = CliRunner().invoke(app, ["checkup"])
    assert result.exit_code == 0 and "checkup: nothing to change" in result.output
