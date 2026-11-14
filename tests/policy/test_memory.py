from pathlib import Path

import pytest
from pydantic import ValidationError

from umabot.policy.memory import CareerMemory, MemoryMismatch, MemoryStore
from umabot.telemetry.rundb import RunDb

KITASAN = "[Gilded Shrine to Glory] Kitasan Black"


def make(tmp_path: Path) -> tuple[RunDb, str]:
    db = RunDb(tmp_path / "r.sqlite")
    return db, db.open_career()


def test_memory_round_trips_and_refuses_another_trainee(tmp_path: Path) -> None:
    db, c = make(tmp_path)
    s = MemoryStore(db, c)
    s.open(KITASAN, "grand_concert")
    s.bump("rests_used")
    assert MemoryStore(db, c).open(KITASAN, "grand_concert").rests_used == 1
    with pytest.raises(MemoryMismatch):
        MemoryStore(db, c).open("[Crane's Ambition] Kitasan Black", "grand_concert")
    with pytest.raises(MemoryMismatch):
        MemoryStore(db, c).open(KITASAN, "ura")


def test_update_and_bump(tmp_path: Path) -> None:
    db, c = make(tmp_path)
    s = MemoryStore(db, c)
    assert s.open(KITASAN, "grand_concert").turn is None
    s.update(turn=12, trainings=3)
    m = s.bump("trainings", 2)
    assert (m.turn, m.trainings) == (12, 5) and s.memory == m
    assert MemoryStore(db, c).open(KITASAN, "grand_concert").trainings == 5


def test_memory_unknown_field_rejected(tmp_path: Path) -> None:
    db, c = make(tmp_path)
    s = MemoryStore(db, c)
    s.open(KITASAN, "grand_concert")
    with pytest.raises(ValidationError):
        s.update(bogus=1)
    with pytest.raises(ValidationError):
        CareerMemory.model_validate({"career_id": c, "trainee": "t", "scenario": "s", "bogus": 1})
    with pytest.raises(ValueError):
        s.bump("trainee")  # not a counter


def test_memory_before_open_is_an_error(tmp_path: Path) -> None:
    db, c = make(tmp_path)
    with pytest.raises(RuntimeError):
        _ = MemoryStore(db, c).memory
