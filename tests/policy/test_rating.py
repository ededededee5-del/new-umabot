from __future__ import annotations

import pytest

from umabot.policy.value.rating import RatingTables


def test_stat_score_matches_the_playbook_example() -> None:  # playbook 3.2: 1200/400/900/400/900 = 9,413
    t = RatingTables.load()
    assert t.stat_score({"speed": 1200, "stamina": 400, "power": 900, "guts": 400, "wit": 900}) == 9413
    assert (t.sst(1200), t.sst(1600)) == (3841, 8013)


def test_rank_edges() -> None:
    t = RatingTables.load()
    assert (t.rank(14499), t.rank(14500), t.rank(15899), t.rank(15900)) == ("A+", "S", "S", "S+")


def test_rank_low_and_top() -> None:
    t = RatingTables.load()
    assert (t.rank(0), t.rank(299), t.rank(300)) == ("G", "G", "G+")
    assert t.rank(10**6) == "LS24"


def test_sst_out_of_range_raises() -> None:
    t = RatingTables.load()
    with pytest.raises(ValueError):
        t.sst(-1)
    with pytest.raises(ValueError):
        t.sst(2501)
    assert t.sst(2500) == 23905


def test_stat_score_needs_the_five_stats() -> None:
    with pytest.raises(ValueError):
        RatingTables.load().stat_score({"speed": 1})
