"""tools/tune_weights.py: the coordinate search's pure parts (lookup, scaling, the accept rule, pooled pairs)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from tune_weights import accept, lookup, paired, scaled  # noqa: E402

TREE = {"scorer": {"sp_rating": 2.6, "old_bot": {"stat_weight": {"wit": 1.9318}, "rank_from_turn": 48}}}


def test_lookup_follows_the_dotted_path() -> None:
    assert lookup(TREE, "scorer.sp_rating") == 2.6
    assert lookup(TREE, "scorer.old_bot.stat_weight.wit") == 1.9318


def test_lookup_refuses_a_missing_or_non_numeric_key() -> None:
    with pytest.raises(KeyError):
        lookup(TREE, "scorer.nope")
    with pytest.raises(TypeError):
        lookup(TREE, "scorer.old_bot.stat_weight")


def test_scaled_keeps_integers_integers() -> None:
    assert scaled(48, 1.3) == 62 and isinstance(scaled(48, 1.3), int)
    assert scaled(2.6, 0.7) == pytest.approx(1.82)


def _r(seed: int, rating: float, complete: bool = True) -> dict:
    return {"seed": seed, "rating": rating, "complete": complete}


def test_paired_pools_trainees_seed_by_seed() -> None:
    a = {"x": [_r(1, 100), _r(2, 200)], "y": [_r(1, 300), _r(2, 400)]}
    b = {"x": [_r(1, 110), _r(2, 230)], "y": [_r(1, 290), _r(2, 440)]}
    p = paired(a, b)
    assert p["n"] == 4
    assert p["diff"] == pytest.approx((10 + 30 - 10 + 40) / 4)
    assert p["se"] > 0 and p["complete_diff"] == 0


def test_paired_counts_lost_completions() -> None:
    p = paired({"x": [_r(1, 100), _r(2, 100)]}, {"x": [_r(1, 120), _r(2, 90, complete=False)]})
    assert p["complete_diff"] == pytest.approx(-0.5)


def test_accept_needs_two_standard_errors_and_no_lost_completions() -> None:
    assert accept({"diff": 50.0, "se": 20.0, "complete_diff": 0.0})
    assert not accept({"diff": 39.0, "se": 20.0, "complete_diff": 0.0})  # under 2 s.e.
    assert not accept({"diff": 500.0, "se": 20.0, "complete_diff": -0.01})  # a career it no longer finishes
    assert not accept({"diff": -50.0, "se": 10.0, "complete_diff": 0.0})
