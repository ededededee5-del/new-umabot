import pytest

from umabot.legacy.rank import pick_pair, rank, stars_for
from umabot.legacy.store import Legacy


def leg(key: str, own: bool = True, rank_score: int = 10000, pinks=None, p1=None, p2=None) -> Legacy:
    return Legacy(key, own, 100101, rank_score, dict(pinks or {}), (dict(p1 or {}), dict(p2 or {})))


def test_stars_sum_legacy_and_parents() -> None:
    assert stars_for(leg("a", pinks={"dirt": 3}, p1={"dirt": 3}, p2={"dirt": 2, "mile": 1}), "dirt") == 8
    assert stars_for(leg("a"), "dirt") == 0


def test_rank_is_lexicographic_by_priority() -> None:
    a = leg("a", pinks={"dirt": 3}, p1={"dirt": 3}, p2={"dirt": 3})  # Dirt 9, Mile 0
    b = leg("b", pinks={"dirt": 3, "mile": 3}, p1={"dirt": 3, "mile": 3}, p2={"mile": 3})  # Dirt 6, Mile 9
    assert rank([b, a], ["dirt", "mile"]) == [a, b]


def test_ties_by_total_then_rank_score() -> None:
    a = leg("a", rank_score=12000, pinks={"dirt": 3})
    b = leg("b", rank_score=11000, pinks={"dirt": 3, "mile": 2})  # same Dirt, more Mile: total wins
    c = leg("c", rank_score=13000, pinks={"dirt": 3})  # same as a, higher rank score
    assert rank([a, b, c], ["dirt", "mile"]) == [b, c, a]


def test_pair_is_best_own_plus_best_guest() -> None:
    o1, o2 = leg("own:1", pinks={"dirt": 2}), leg("own:2", pinks={"dirt": 3})
    g1, g2 = (
        leg("guest:1:1", own=False, pinks={"dirt": 1}),
        leg("guest:2:2", own=False, pinks={"dirt": 3}, p1={"dirt": 3}),
    )
    assert pick_pair([o1, o2, g1, g2], ["dirt"]) == (o2, g2)


def test_no_guest_gives_two_own() -> None:
    o1, o2, o3 = leg("own:1", pinks={"dirt": 1}), leg("own:2", pinks={"dirt": 3}), leg("own:3")
    assert pick_pair([o1, o2, o3, leg("guest:9:9", own=False)], ["dirt"]) == (o2, o1)  # the guest scores 0


def test_a_legacy_without_pinks_ranks_last() -> None:
    empty, some = leg("e", rank_score=19000), leg("s", rank_score=1000, p1={"dirt": 1})
    assert rank([empty, some], ["dirt"])[-1] is empty


def test_a_pin_wins_and_a_missing_pin_falls_back() -> None:
    o1, o2 = leg("own:1", pinks={"dirt": 3}), leg("own:2", pinks={"dirt": 1})
    g = leg("guest:5:5", own=False, pinks={"dirt": 2})
    assert pick_pair([o1, o2, g], ["dirt"], {"own": "own:2"}) == (o2, g)
    assert pick_pair([o1, o2, g], ["dirt"], {"own": "own:404", "guest": "guest:0:0"}) == (o1, g)


def test_too_few_legacies_is_an_error() -> None:
    with pytest.raises(ValueError):
        pick_pair([leg("own:1")], ["dirt"])
