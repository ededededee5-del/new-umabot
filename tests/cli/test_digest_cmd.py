"""E10: `umabot digest` prints the night's digest from the run DB, and with --send hands it to the notifiers."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from umabot.cli import main as cli
from umabot.cli.main import app
from umabot.supervisor import notify as notify_mod
from umabot.telemetry.rundb import RunDb


def test_digest_prints_and_sends(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "RUNS_DIR_OVERRIDE", tmp_path / "runs")
    sent: list[tuple[str, str]] = []
    monkeypatch.setattr(notify_mod.WindowsToast, "notify", lambda self, t, b, lv: sent.append((t, b)))
    db = RunDb(tmp_path / "runs" / "umabot.sqlite")
    db.event("r1", "pause", {"reason": "carat confirm cancelled"})
    db.close()
    cfg = tmp_path / "umabot.yaml"
    cfg.write_text("notify:\n  windows: true\n", encoding="utf-8")
    result = CliRunner().invoke(app, ["digest", "--hours", "2", "--send", "--config", str(cfg)])
    assert result.exit_code == 0, result.output
    assert "carat confirm cancelled" in result.output and "no careers finished" in result.output
    assert sent and sent[0][0] == "Umabot morning digest"
