"""tools/deck_optimizer.py: candidate generation, the game's deck rules, ranking, and a stubbed search."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import deck_optimizer as opt  # noqa: E402

from umabot.sim.deck import Card  # noqa: E402

TARGETS = {"speed": 1500, "stamina": 1000, "power": 1000, "guts": 500, "wit": 1000}


def slot(i: int, char: str, typ: str, power: float = 10.0, lb: int = 4, level: int = 50) -> opt.Slot:
    card = Card(id=i, name=f"[C{i}] {char}", char_name=char, type=typ, fx={"friendship": power})
    return opt.Slot(i, card.name, char, typ, lb, level, card)


def test_legal_refuses_a_repeated_character_and_the_trainee() -> None:
    a, b, a2 = slot(1, "Seiun Sky", "stamina"), slot(2, "Vodka", "speed"), slot(3, "Seiun Sky", "wit")
    assert opt.legal([a, b], "Kitasan Black")
    assert not opt.legal([a, b, a2], "Kitasan Black")
    assert not opt.legal([a, b], "Vodka")


def test_stat_weights_have_mean_one() -> None:
    w = opt.stat_weights(TARGETS)
    assert w["speed"] == pytest.approx(1.5)
    assert w["guts"] == pytest.approx(0.5)
    assert sum(w.values()) == pytest.approx(5.0)


def test_card_score_follows_the_plan_and_the_card_level() -> None:
    w = opt.stat_weights(TARGETS)
    speed = Card(1, "s", "A", "speed", fx={"friendship": 30, "training_eff": 10})
    guts = Card(2, "g", "B", "guts", fx={"friendship": 30, "training_eff": 10})
    weak = Card(3, "w", "C", "speed", fx={"friendship": 5})
    assert opt.card_score(speed, w) > opt.card_score(guts, w) > 0
    assert opt.card_score(speed, w) > opt.card_score(weak, w)


def test_card_score_reads_real_levels() -> None:
    """A card at level 1 is worth less than the same card at its limit break's maximum (real data)."""
    w = opt.stat_weights(TARGETS)
    low, high = opt.slot_from(30028, 4, 1), opt.slot_from(30028, 4)
    assert high.level == 50 and low.level == 1
    assert low.card is not None and high.card is not None
    assert opt.card_score(high.card, w) > opt.card_score(low.card, w)


def test_balance_faults() -> None:
    sp = [slot(i, f"S{i}", "speed") for i in range(4)]
    fr = [slot(10 + i, f"F{i}", "friend") for i in range(3)]
    st = slot(20, "T", "stamina")
    assert opt.balance_faults([*sp[:2], st, fr[0]], ["speed"]) == 0
    assert opt.balance_faults([st, fr[0]], ["speed"]) == 1  # no speed card
    assert opt.balance_faults([*sp, st], ["speed"]) == 1  # four speed cards
    assert opt.balance_faults([sp[0], *fr], ["speed"]) == 1  # three friend cards


def _owned() -> list[opt.Slot]:
    return [
        slot(1, "Kitasan Black", "speed", 50),  # the trainee's own character
        slot(2, "Vodka", "speed", 40),
        slot(3, "Biko Pegasus", "speed", 35),
        slot(4, "Narita Top Road", "speed", 30),
        slot(5, "Mejiro Ryan", "stamina", 30),
        slot(6, "Mejiro Ryan", "power", 25),  # the same character twice
        slot(7, "Satono Diamond", "wit", 30),
        slot(8, "Agnes Tachyon", "wit", 5),
        slot(9, "Fine Motion", "power", 20),
        slot(10, "Riko Kashimoto", "friend", 5),
    ]


def test_candidate_pool_keeps_each_type_and_the_must_cards_but_not_the_trainee() -> None:
    owned = _owned()
    scores = {s: opt.card_score(s.card, opt.stat_weights(TARGETS)) for s in owned if s.card}
    pool = opt.candidate_pool(owned, scores, "Kitasan Black", size=6, per_type=1, must=[owned[7]])
    ids = {s.card_id for s in pool}
    assert 1 not in ids
    assert 8 in ids  # the weak wit card is a must (the live deck's)
    assert {s.type for s in pool} == {"speed", "stamina", "power", "wit", "friend"}
    assert len(pool) == 6


def test_candidate_pool_keeps_no_low_level_card_for_type_coverage() -> None:
    """Level-1 cards must not push strong cards out for the sake of their type (2026-11-17 Maruzensky run: level-1
    guts and friend cards took the places of Narita Top Road and Gold City)."""
    strong = [slot(i, f"S{i}", "speed", 50 - i) for i in range(6)]
    junk = [slot(10, "G1", "guts", 1, level=1), slot(11, "G2", "guts", 1, level=1)]
    junk.append(slot(12, "F1", "friend", 1, level=4))
    wit = slot(20, "W", "wit", 20)
    owned = [*strong, *junk, wit]
    scores = {s: opt.card_score(s.card, opt.stat_weights(TARGETS)) for s in owned if s.card}
    pool = opt.candidate_pool(owned, scores, "Nobody", size=7, per_type=2)
    assert {s.card_id for s in pool} == {0, 1, 2, 3, 4, 5, 20}


def test_candidate_decks_are_legal_distinct_and_best_first() -> None:
    owned = _owned()
    borrow = slot(99, "Light Hello", "friend", 15)
    scores = {s: opt.card_score(s.card, opt.stat_weights(TARGETS)) for s in [*owned, borrow] if s.card}
    pool = [s for s in owned if s.char != "Kitasan Black"]
    decks = opt.candidate_decks(pool, [borrow], "Kitasan Black", scores, ("speed",), limit=10)
    assert len(decks) == 10 == len(set(decks))
    assert all(opt.legal(d.slots, "Kitasan Black") and len(d.slots) == 6 for d in decks)
    assert all(not ({5, 6} <= {s.card_id for s in d.owned}) for d in decks)
    vals = [opt.deck_score(d, scores, ("speed",)) for d in decks]
    assert vals == sorted(vals, reverse=True)


def test_swap_neighbours_are_one_card_away_and_legal() -> None:
    owned = [s for s in _owned() if s.char != "Kitasan Black"]
    b1, b2 = slot(99, "Light Hello", "friend"), slot(98, "Vodka", "friend")
    deck = opt.Deck.of(owned[:5], b1)
    nbrs = opt.swap_neighbours(deck, owned, [b1, b2], "Kitasan Black")
    assert nbrs and deck not in nbrs
    for n in nbrs:
        assert opt.legal(n.slots, "Kitasan Black")
        assert len(set(n.slots) - set(deck.slots)) == 1
    assert all(n.borrow == b1 for n in nbrs)  # b2 is Vodka, who is in the deck already


def _res(seed: int, rating: float, complete: bool = True, failed: str | None = None) -> dict[str, Any]:
    return {"seed": seed, "rating": rating, "complete": complete, "failed_goal": failed, "stat_score": rating / 2}


def test_score_and_rank_with_fake_results() -> None:
    a, b, c = (opt.Deck.of([slot(i, f"X{i}", "speed")], slot(99, "L", "friend")) for i in range(3))
    results = {
        a: [_res(1, 100), _res(2, 120)],
        b: [_res(1, 130), _res(2, 150, False, "Arima Kinen (Long)")],
        c: [_res(1, 130), _res(2, 150)],
    }
    sa = opt.score(results[a])
    assert sa.mean == 110 and sa.se == pytest.approx(10.0) and sa.complete == 1.0 and sa.goal_fail == 0.0
    ranked = opt.rank(results)
    assert [d for d, _ in ranked] == [c, b, a]  # c and b tie on rating: c completes more
    assert ranked[1][1].goal_fail == 0.5
    diff, se = opt.paired(results[a], results[c])
    assert diff == 30 and se == 0.0
    with pytest.raises(ValueError):
        opt.paired(results[a], [_res(3, 1), _res(4, 1)])


def test_evaluator_caches_per_deck_and_seed() -> None:
    calls: list[int] = []

    def sim(work: Sequence[tuple[opt.Deck, int]]) -> list[dict[str, Any]]:
        calls.append(len(work))
        return [_res(s, float(s)) for _, s in work]

    d = opt.Deck.of([slot(1, "A", "speed")], slot(99, "L", "friend"))
    ev = opt.Evaluator(sim)
    ev.run([d], [1, 2])
    out = ev.run([d], [1, 2, 3, 4])
    assert calls == [2, 2] and ev.careers == 4
    assert [r["seed"] for r in out[d]] == [1, 2, 3, 4]


def _stub(values: dict[int, float]) -> opt.Simulate:
    """Rating = the sum of each card's value plus seeded noise that is the same for every deck on a seed."""

    def sim(work: Sequence[tuple[opt.Deck, int]]) -> list[dict[str, Any]]:
        out = []
        for d, s in work:
            r = sum(values.get(x.card_id, 0.0) for x in d.slots) + (s * 37 % 11) * 10
            out.append({**_res(s, r), "stats": dict.fromkeys(("speed", "stamina", "power", "guts", "wit"), r / 5)})
        return out

    return sim


def test_successive_halving_finds_the_best_deck() -> None:
    border = slot(99, "L", "friend")
    decks = [opt.Deck.of([slot(i, f"X{i}", "speed")], border) for i in range(16)]
    ev = opt.Evaluator(_stub({i: 100.0 * i for i in range(16)}))
    seeds = list(range(1, 41))
    best = opt.successive_halving(decks, ev, seeds, keep=2, min_careers=5)
    assert [d.owned[0].card_id for d, _ in best] == [15, 14]
    assert ev.careers < 16 * 40  # the weak decks stopped early


def test_smoke_search_with_a_stubbed_simulator_beats_the_live_deck() -> None:
    owned = _owned()
    values = {s.card_id: 0.0 for s in owned}
    values.update({2: 500, 3: 400, 5: 300, 7: 300, 9: 200, 4: 100, 8: 50})  # true values, not the heuristic's
    borrow = slot(99, "Light Hello", "friend", 15)
    live = opt.Deck.of([owned[i] for i in (3, 5, 7, 9, 6)], borrow)  # Top Road, Ryan pow, Tachyon, Riko, Diamond
    setup = opt.Setup(
        trainee="[Gilded Shrine to Glory] Kitasan Black",
        trainee_char="Kitasan Black",
        targets=TARGETS,
        priority=("speed", "stamina", "wit", "power", "guts"),
        owned=owned,
        borrows=[borrow],
        live=live,
    )
    rep = opt.optimise(setup, _stub(values), careers=20, top=3, decks=8, pool_size=8, swap_rounds=2)
    best = rep["decks"][0]
    assert best["place"] == 1 and not best["live"]
    assert best["line"].split(";")[:5] == [
        f"{s.name}:4@50" for s in sorted(owned, key=lambda s: s.card_id) if s.card_id in (2, 3, 5, 7, 9)
    ]
    assert best["vs_live"]["rating_diff"] > 0
    assert sum(d["live"] for d in rep["decks"]) == 1
    assert rep["verify_seeds"][0] == 1 + opt.VERIFY_OFFSET
    text = opt.format_report(rep)
    assert "LIVE" in text and "vs live" in text


def test_parse_card_and_live_deck_read_real_data() -> None:
    s = opt.parse_card("[From the Ground Up] Light Hello:4")
    assert s.char == "Light Hello" and s.lb == 4 and s.level == 50
    s = opt.parse_card("30020:1@35")
    assert s.char == "Biko Pegasus" and (s.lb, s.level) == (1, 35)
    live = opt.live_deck("live", "[Gilded Shrine to Glory] Kitasan Black")
    assert live.borrow.char == "Light Hello" and len(live.owned) == 5


def test_load_owned_takes_the_newer_level() -> None:
    owned = opt.load_owned(newer={30036: (1, 35)})  # Riko: level 31 in the card list, 35 in the live deck file
    riko = next(s for s in owned if s.card_id == 30036)
    assert (riko.lb, riko.level) == (1, 35)
    assert len(owned) == 53  # the owner's SR/SSR cards (game list 2026-11-22; was 48 on 2026-11-16)
