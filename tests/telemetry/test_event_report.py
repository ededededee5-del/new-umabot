"""M5 Task 3: each career's unknown-event rate (event_choice decisions that fell to the top-choice default)."""

from __future__ import annotations

from pathlib import Path

from umabot.telemetry.event_report import event_stats
from umabot.telemetry.rundb import RunDb


def write(db: RunDb, career: str, layer: str, why: str | None = None) -> None:
    inputs: dict[str, object] = {"why": why} if why else {}
    db.decision(
        career,
        5,
        "event_choice",
        layer,
        inputs,
        [],
        [],
        "choose_1",  # type: ignore[arg-type]
        config_hash="h",
        playbook_commit="c",
        shadow=False,
    )


def test_the_rate_is_defaults_over_event_decisions(tmp_path: Path) -> None:
    db = RunDb(tmp_path / "run.sqlite")
    career = db.open_career()
    for _ in range(49):
        write(db, career, "value")
    write(db, career, "default", "a choice was not understood")
    db.decision(
        career, 5, "career_turn", "value", {}, [], [], "train", config_hash="h", playbook_commit="c", shadow=False
    )  # not an event: not counted
    db.close()
    (s,) = event_stats(tmp_path / "run.sqlite")
    assert (s.career_id, s.total, s.default, s.rate) == (career, 50, 1, 0.02)
    assert s.by_layer == {"value": 49, "default": 1}
    assert s.defaults == ("a choice was not understood",)


def test_one_career_and_newest_first(tmp_path: Path) -> None:
    clock = iter(range(100)).__next__
    db = RunDb(tmp_path / "run.sqlite", clock=lambda: float(clock()))
    old = db.open_career()
    write(db, old, "default", "no read")
    db.end_career(old)
    new = db.open_career()
    write(db, new, "value")
    db.close()
    assert [s.career_id for s in event_stats(tmp_path / "run.sqlite")] == [new, old]
    (only,) = event_stats(tmp_path / "run.sqlite", old)
    assert only.rate == 1.0


def test_an_empty_db_has_no_careers(tmp_path: Path) -> None:
    RunDb(tmp_path / "run.sqlite").close()
    assert event_stats(tmp_path / "run.sqlite") == []
