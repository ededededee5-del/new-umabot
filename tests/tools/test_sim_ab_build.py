import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import sim_ab  # noqa: E402

from umabot.legacy.store import Legacy  # noqa: E402


def leg(key: str, own: bool, rank_score: int, pinks=None) -> Legacy:
    return Legacy(key, own, 100101, rank_score, dict(pinks or {}), ({}, {}))


LEGS = [
    leg("own:1", True, 18000),
    leg("own:2", True, 9000, {"dirt": 3}),
    leg("guest:5:5", False, 19000),
    leg("guest:6:6", False, 12000, {"dirt": 3}),
]


def test_auto_pair_takes_the_top_rank_scores() -> None:
    assert [x.key for x in sim_ab.auto_pair(LEGS)] == ["own:1", "guest:5:5"]


def test_build_sides_differ_and_both_have_two_legacies() -> None:
    a, b = sim_ab.build_sides(LEGS, ["dirt"])
    assert [x.key for x in a] == ["own:1", "guest:5:5"]
    assert [x.key for x in b] == ["own:2", "guest:6:6"]
