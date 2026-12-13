"""E7: blind event picks (an event the policy couldn't read: choice 1, `EVENT-DEFAULT`) are counted, never silent:
the loop's career summary line names them, so the phone report (E10) and the loop log show them."""

from __future__ import annotations

from pathlib import Path

import pytest

from umabot.cli import main as cli


def test_the_summary_line_names_the_careers_blind_picks(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from umabot.telemetry import career_report

    db = tmp_path / "umabot.sqlite"
    monkeypatch.setattr(career_report, "finished_careers", lambda d: ["c1"])
    monkeypatch.setattr(career_report, "career_summary", lambda d, cid: cid)
    monkeypatch.setattr(career_report, "summary_line", lambda s: f"career {s}: S 15,135")
    monkeypatch.setattr("umabot.supervisor.digest.blind_picks", lambda d, career=None, since_t=None: 3)
    assert cli._last_summary(db) == "career c1: S 15,135; 3 blind event picks"


def test_no_blind_picks_adds_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from umabot.telemetry import career_report

    monkeypatch.setattr(career_report, "finished_careers", lambda d: ["c1"])
    monkeypatch.setattr(career_report, "career_summary", lambda d, cid: cid)
    monkeypatch.setattr(career_report, "summary_line", lambda s: f"career {s}: S 15,135")
    monkeypatch.setattr("umabot.supervisor.digest.blind_picks", lambda d, career=None, since_t=None: 0)
    assert cli._last_summary(tmp_path / "umabot.sqlite") == "career c1: S 15,135"
