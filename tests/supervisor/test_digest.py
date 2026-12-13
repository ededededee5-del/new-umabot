"""E10: the morning digest of the night's runs, from the run DB only (read-only); sent through the notifiers."""

from __future__ import annotations

from pathlib import Path

from umabot.supervisor.digest import blind_picks, night_digest
from umabot.telemetry.rundb import RunDb

T0 = 1_800_000_000.0


class Clock:
    def __init__(self) -> None:
        self.t = T0

    def __call__(self) -> float:
        return self.t


def blind(db: RunDb, career: str, turn: int, rule: str = "EVENT-DEFAULT") -> None:
    """An event choice the policy couldn't read: choice 1, written as a `default` decision (flows/event.py)."""
    db.decision(
        career,
        turn,
        "event_choice",
        "default",
        {},
        [],
        [rule],
        "choice:1",
        config_hash="h",
        playbook_commit="c",
        shadow=False,
    )


def test_blind_picks_are_counted_per_career_and_since(tmp_path: Path) -> None:
    clk = Clock()
    db = RunDb(tmp_path / "umabot.sqlite", clock=clk)
    a, b = db.open_career(), db.open_career()
    blind(db, a, 3)
    clk.t += 100
    blind(db, a, 9)
    blind(db, b, 4)
    blind(db, b, 5, rule="EVENT-OVERRIDE")  # a fixed rule is no blind pick
    db.close()
    assert blind_picks(tmp_path / "umabot.sqlite", career=a) == 2
    assert blind_picks(tmp_path / "umabot.sqlite", since_t=T0 + 50) == 2  # a's turn 9 and b's turn 4
    assert blind_picks(tmp_path / "missing.sqlite") == 0


def test_the_digest_counts_careers_pauses_and_restarts_since(tmp_path: Path) -> None:
    clk = Clock()
    path = tmp_path / "umabot.sqlite"
    db = RunDb(path, clock=clk)
    db.event("r1", "pause", {"reason": "old pause, before the window"})
    clk.t += 3600
    cid = db.open_career()
    clk.t += 1800
    db.end_career(cid)
    db.event("r2", "restart", {"reason": "game unavailable", "n": 1})
    db.event("r2", "pause", {"reason": "restart budget: 3 game restarts", "frame": None})
    blind(db, cid, 30)
    blind(db, cid, 31)
    db.close()
    text = night_digest(path, since_t=T0 + 1, now=clk.t, summaries=lambda ids: [f"line for {i}" for i in ids])
    assert "1 career" in text and f"line for {cid}" in text
    assert "1 game restart" in text and "restart budget" in text and "old pause" not in text
    assert "2 blind event picks" in text


def test_a_quiet_night_says_so(tmp_path: Path) -> None:
    path = tmp_path / "umabot.sqlite"
    RunDb(path, clock=Clock()).close()
    text = night_digest(path, since_t=T0 - 10, now=T0 + 10, summaries=lambda ids: [])
    assert "no careers finished" in text and "no pauses" in text
