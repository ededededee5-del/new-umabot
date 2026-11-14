"""The decision log: what a TurnDecision becomes in the run DB, and the two stamps on every row."""

from __future__ import annotations

from pathlib import Path

import pytest

from umabot.policy.decisions import DecisionLog, config_hash, playbook_commit
from umabot.policy.types import Candidate, Removed, TurnDecision
from umabot.telemetry.rundb import RunDb


@pytest.fixture
def db(tmp_path: Path) -> RunDb:
    return RunDb(tmp_path / "umabot.sqlite")


def log_for(db: RunDb, career: str, shadow: bool = False) -> DecisionLog:
    return DecisionLog(db, career, config_hash="abc123def456", playbook_commit="1a2b3c4", shadow=shadow)


def test_decision_log_flattens_removed_candidates(db: RunDb) -> None:
    career = db.open_career()
    speed = Candidate(kind="train", facility="speed", value=31.5, terms={"gain": 30.0, "bond": 1.5}, rules=("GC-X",))
    guts = Candidate(kind="train", facility="guts", value=10.0)
    decision = TurnDecision(
        chosen=speed,
        layer="value",
        candidates=(speed, guts),
        removed=(Removed(key="train:power", rule="GC-TRAIN-09", why="no rainbow"),),
        rules=("GC-TRAIN-09",),
    )
    row = log_for(db, career).write(12, "training_preview", decision, inputs={"energy": 70})
    assert row.layer == "value" and row.chosen == "train:speed" and row.rules == ["GC-TRAIN-09"]
    assert row.inputs == {"energy": 70}
    assert row.candidates == [
        {"key": "train:speed", "value": 31.5, "terms": {"gain": 30.0, "bond": 1.5}, "rules": ["GC-X"]},
        {"key": "train:guts", "value": 10.0, "terms": {}, "rules": []},
        {"key": "train:power", "removed": "GC-TRAIN-09", "why": "no rainbow"},
    ]
    assert db.decisions(career) == [row]


def test_write_without_a_decision_needs_layer_and_chosen(db: RunDb) -> None:
    career = db.open_career()
    log = log_for(db, career)
    row = log.write(8, "career_turn", layer="gate", chosen="scan", rules=["R1"], inputs={"mood": 3})
    assert (row.layer, row.chosen, row.rules, row.candidates, row.turn) == ("gate", "scan", ["R1"], [], 8)
    with pytest.raises(ValueError, match="layer"):
        log.write(8, "career_turn", chosen="scan")
    with pytest.raises(ValueError, match="chosen"):
        log.write(8, "career_turn", layer="gate")


def test_rows_carry_the_stamps_and_count_per_turn(db: RunDb) -> None:
    career = db.open_career()
    log = log_for(db, career, shadow=True)
    a = log.write(8, "career_turn", layer="gate", chosen="scan")
    b = log.write(8, "career_turn", layer="gate", chosen="scan")
    c = log.write(9, "career_turn", layer="gate", chosen="scan")
    assert [a.seq, b.seq, c.seq] == [1, 2, 1]
    assert (a.config_hash, a.playbook_commit, a.shadow) == ("abc123def456", "1a2b3c4", True)
    assert log.last == c


def test_config_hash_changes_with_the_file(tmp_path: Path) -> None:
    a, b = tmp_path / "a.yaml", tmp_path / "b.yaml"
    a.write_text("x: 1\n", encoding="utf-8")
    b.write_text("y: 2\n", encoding="utf-8")
    first = config_hash([a, b])
    assert len(first) == 12 and int(first, 16) >= 0 and config_hash([a, b]) == first
    a.write_text("x: 2\n", encoding="utf-8")
    assert config_hash([a, b]) != first


def test_playbook_commit_unknown_without_git(tmp_path: Path) -> None:
    assert playbook_commit(tmp_path) == "unknown"


def test_playbook_commit_of_this_repo_is_short_or_unknown() -> None:
    got = playbook_commit()
    assert got == "unknown" or (4 <= len(got) <= 12 and int(got, 16) >= 0)
