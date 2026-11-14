from __future__ import annotations

import json
from pathlib import Path

import pytest

from umabot.policy.trainees.plan import PLANS_JSON, TraineeError, find_plan, load_plans


def test_ambiguous_card_lists_both() -> None:
    with pytest.raises(TraineeError, match=r"Gilded Shrine to Glory.*Crane's Ambition|Crane's Ambition.*Gilded"):
        find_plan(load_plans(), "Kitasan Black")


def test_full_card_name() -> None:
    p = find_plan(load_plans(), "[Gilded Shrine to Glory] Kitasan Black")
    assert (p.style, p.distance, p.aptitude("Long"), p.priority[0]) == ("Front", "Long", "A", "speed")
    assert p.targets["speed"] == 1500
    assert "by Classic Late Mar: 5,000 fans" in p.career_goals


def test_all_plans_load() -> None:
    plans = load_plans()
    assert len(plans) == 115
    assert all(set(p.aptitudes) >= {"Turf", "Long", "Front", "End"} for p in plans)


def test_extra_races_parse() -> None:
    p = find_plan(load_plans(), "[Crane's Ambition] Kitasan Black")
    assert p.extra_races
    assert p.extra_races[0].race and p.extra_races[0].when


def test_unique_substring_matches() -> None:
    p = find_plan(load_plans(), "crane's ambition")
    assert p.card == "[Crane's Ambition] Kitasan Black"


def test_unknown_card_is_an_error() -> None:
    with pytest.raises(TraineeError, match="no trainee"):
        find_plan(load_plans(), "Nobody At All")


def test_unused_trainee_is_an_error(tmp_path: Path) -> None:
    data = json.loads(PLANS_JSON.read_text(encoding="utf-8"))
    row = data["trainees"][0]
    row["use"] = False
    path = tmp_path / "plans.json"
    path.write_text(json.dumps({"trainees": [row]}), encoding="utf-8")
    with pytest.raises(TraineeError, match="not in use"):
        find_plan(load_plans(path), row["card"])


def test_unknown_aptitude_key_raises() -> None:
    p = find_plan(load_plans(), "[Gilded Shrine to Glory] Kitasan Black")
    with pytest.raises(KeyError):
        p.aptitude("Swim")
