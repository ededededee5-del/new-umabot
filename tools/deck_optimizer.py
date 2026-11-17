"""Search the owner's support cards for the best Grand Concert deck for one trainee, by simulated career rating.

A deck is five owned cards (data/owned_supports.json, at the limit break and level the owner has) and the Friends
slot's borrowed card (the plan's borrow, Light Hello at LB4, unless --borrow says otherwise). The game's rules apply:
no character twice, no card of the trainee's own character.

The search is cheap on purpose:
1. a heuristic scores each owned card from its effects at its real level (the plan's stat targets weight the card's
   type and its stat bonuses) and keeps a pool: the best cards of each type, the live deck's cards, the best others;
2. every legal five-card deck from the pool is scored by the heuristic plus a type-balance term; the best --decks go on;
3. successive halving on paired seeds: every deck plays the same seeds, the better half goes on with twice the careers;
4. greedy swaps from the winner: every one-card swap from the pool (and every other borrow) is screened the same way,
   and the best swap is kept when it beats the current deck by more than one paired standard error;
5. the finalists and the live deck are played again on fresh seeds (the screening seeds flatter the winners) and
   ranked by mean rating, with completion and goal-failure rates and the paired difference to the live deck.

The simulator is a proxy (docs/simulator.md): rank decks with it, confirm a change live.

Usage: python tools/deck_optimizer.py --trainee "Gilded Shrine" [--careers 200] [--seeds 1] [--jobs 2] [--top 5]
       [--decks 32] [--pool 14] [--swap-rounds 2] [--borrow "name-or-id:lb[@level]" ...] [--live-deck live]
       [--json out.json]
"""

from __future__ import annotations

import argparse
import heapq
import itertools
import json
import math
import statistics
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from concurrent.futures import Executor, ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from umabot.sim.deck import Card, max_level  # noqa: E402
from umabot.sim.mechanics import STATS  # noqa: E402

OWNED_JSON = ROOT / "data" / "owned_supports.json"
VERIFY_OFFSET = 100_000  # the fresh seeds of the final ranking start here past the screening seeds
FRIEND_WEIGHT = 0.5  # friend / group cards train no stat of their own: their training effects count half
BALANCE_PENALTY = 40.0  # heuristic points per type-balance fault (no card of the first priority stat, ...)
MAX_PER_TYPE = 3  # more cards of one stat type than this is a balance fault
MAX_FRIENDS = 2  # friend / group cards (the borrow included) beyond this are a balance fault
MIN_LEVEL_SHARE = 0.5  # a card below half its level cap is never kept in the pool for its type alone
KEEP = ("seed", "rating", "complete", "failed_goal", "stat_score", "stats")  # result keys a worker sends back

Spec = tuple[str, int]  # ("card_id@level", lb), what umabot.sim.data.support_card reads
Result = dict[str, Any]
Simulate = Callable[[Sequence[tuple["Deck", int]]], list[Result]]


@dataclass(frozen=True)
class Slot:
    """One card at the limit break and level it is played at. `card` (its simulator effects) is not part of the key."""

    card_id: int
    name: str
    char: str
    type: str
    lb: int
    level: int
    card: Card | None = field(default=None, compare=False, hash=False, repr=False)

    @property
    def spec(self) -> Spec:
        return (f"{self.card_id}@{self.level}", self.lb)

    @property
    def stat(self) -> str | None:
        return self.type if self.type in STATS else None

    def label(self) -> str:
        return f"{self.name} LB{self.lb}@{self.level}"


@dataclass(frozen=True)
class Deck:
    """Five owned cards (sorted, so two orders are one deck) and the borrowed card."""

    owned: tuple[Slot, ...]
    borrow: Slot

    @staticmethod
    def of(owned: Iterable[Slot], borrow: Slot) -> Deck:
        return Deck(tuple(sorted(owned, key=lambda s: s.card_id)), borrow)

    @property
    def slots(self) -> tuple[Slot, ...]:
        return (*self.owned, self.borrow)

    @property
    def specs(self) -> list[Spec]:
        return [s.spec for s in self.slots]

    def label(self) -> str:
        return "; ".join(s.label() for s in self.owned) + f"; borrow {self.borrow.label()}"

    def line(self) -> str:
        """The deck in `umabot sim --deck` form (`name:lb@level;...`, the borrow last)."""
        return ";".join(f"{s.name}:{s.lb}@{s.level}" for s in self.slots)


# --- cards and the game's rules -------------------------------------------------------------------------------------


def slot_from(key: int | str, lb: int, level: int | None = None) -> Slot:
    """A Slot from a simulator card key (id or name, a trailing '@level' allowed); level None = the maximum at lb."""
    from umabot.sim.data import support_card

    if isinstance(key, str) and "@" in key and key.rsplit("@", 1)[1].isdigit():
        key, lv = key.rsplit("@", 1)
        level = int(lv)
    card = support_card(key, lb)  # at the maximum level: only the id, name and type are read here
    lvl = max_level(card.rarity, lb) if level is None else max(1, min(level, max_level(card.rarity, lb)))
    real = support_card(f"{card.id}@{lvl}", lb)
    return Slot(card.id, card.name, card.char_name, card.type, lb, lvl, real)


def load_owned(path: Path = OWNED_JSON, newer: Mapping[int, tuple[int, int]] | None = None) -> list[Slot]:
    """The owner's cards. `newer` maps card id -> (lb, level) read later (the live deck file): the higher one wins."""
    rows = json.loads(path.read_text(encoding="utf-8"))["cards"]
    out = []
    for r in rows:
        lb, level = int(r["lb"]), int(r["level"])
        if newer and int(r["card_id"]) in newer:
            lb, level = max((lb, level), newer[int(r["card_id"])])
        out.append(slot_from(int(r["card_id"]), lb, level))
    return out


def legal(slots: Iterable[Slot], trainee_char: str) -> bool:
    """The game's rule: no character twice in a deck and no card of the trainee's own character."""
    seen: set[str] = set()
    for s in slots:
        if s.char == trainee_char or s.char in seen:
            return False
        seen.add(s.char)
    return True


# --- the heuristic --------------------------------------------------------------------------------------------------


def stat_weights(targets: Mapping[str, int]) -> dict[str, float]:
    """The plan's stat targets as weights with mean 1 (speed 1500 of a 1000 mean -> 1.5)."""
    mean = statistics.fmean(targets.get(s, 0) for s in STATS) or 1.0
    return {s: targets.get(s, 0) / mean for s in STATS}


def card_score(card: Card, weights: Mapping[str, float]) -> float:
    """A rough value of one card for this plan, from its effects at its real level (so limit break and level count).
    ASSUMPTION: hand-set weights, only good enough to keep the obviously weak cards out of the simulated search."""
    fx = card.get
    own = weights.get(card.type, FRIEND_WEIGHT) if card.stat else FRIEND_WEIGHT
    train = fx("friendship") + 1.5 * fx("training_eff") + 0.5 * fx("mood_effect") + 0.3 * fx("specialty")
    bonus = sum(10 * fx(f"bonus_{s}") * weights[s] for s in STATS)
    start = sum(0.2 * fx(f"init_{s}") * weights[s] for s in STATS) + 0.1 * fx("init_bond")
    support = (
        0.5 * fx("race_bonus")
        + 0.3 * fx("fail_protect")
        + 0.5 * fx("energy_cut")
        + 0.1 * fx("event_recovery")
        + 0.1 * fx("event_eff")
        + 5 * fx("hint_levels")
        + 0.1 * fx("hint_freq")
        + 3 * fx("bonus_skill_pts")
        + 2 * fx("wit_recovery")
    )
    return own * train + bonus + start + support


def balance_faults(slots: Sequence[Slot], priority: Sequence[str]) -> int:
    """Type-balance faults: no card of the plan's first priority stat, a stat type more than MAX_PER_TYPE times,
    friend / group cards beyond MAX_FRIENDS."""
    counts = {s: sum(x.stat == s for x in slots) for s in STATS}
    friends = sum(x.stat is None for x in slots)
    faults = int(bool(priority) and counts.get(priority[0], 0) == 0)
    faults += sum(max(0, c - MAX_PER_TYPE) for c in counts.values())
    return faults + max(0, friends - MAX_FRIENDS)


def deck_score(deck: Deck, scores: Mapping[Slot, float], priority: Sequence[str]) -> float:
    return sum(scores[s] for s in deck.slots) - BALANCE_PENALTY * balance_faults(deck.slots, priority)


def _levelled(s: Slot) -> bool:
    cap = max_level(s.card.rarity, s.lb) if s.card is not None else s.level
    return s.level >= MIN_LEVEL_SHARE * cap


def candidate_pool(
    owned: Sequence[Slot],
    scores: Mapping[Slot, float],
    trainee_char: str,
    size: int,
    per_type: int = 2,
    must: Iterable[Slot] = (),
) -> list[Slot]:
    """The cards the search may use: `must` (the live deck's), the best `per_type` more of each type (only cards at
    MIN_LEVEL_SHARE of their level cap or more: the owner's level-1 cards would otherwise crowd out strong ones), then
    the best others, up to `size` (more when `must` and the per-type picks need it). The trainee's own character
    never."""
    ok = sorted((s for s in owned if s.char != trainee_char), key=lambda s: -scores[s])
    pool: list[Slot] = [s for s in must if s in ok]
    for t in sorted({s.type for s in ok}):
        pool += [s for s in ok if s.type == t and s not in pool and _levelled(s)][:per_type]
    pool += [s for s in ok if s not in pool][: max(0, size - len(pool))]
    return sorted(pool, key=lambda s: -scores[s])


def candidate_decks(
    pool: Sequence[Slot],
    borrows: Sequence[Slot],
    trainee_char: str,
    scores: Mapping[Slot, float],
    priority: Sequence[str],
    limit: int,
) -> list[Deck]:
    """The `limit` legal decks (five pool cards + one borrow) with the best heuristic score, best first."""
    decks = (
        Deck.of(five, b) for b in borrows for five in itertools.combinations(pool, 5) if legal((*five, b), trainee_char)
    )
    return heapq.nlargest(limit, decks, key=lambda d: deck_score(d, scores, priority))


def swap_neighbours(deck: Deck, pool: Sequence[Slot], borrows: Sequence[Slot], trainee_char: str) -> list[Deck]:
    """Every legal deck one card away: an owned card swapped for a pool card, or another borrow."""
    out: list[Deck] = []
    for i, p in itertools.product(range(len(deck.owned)), pool):
        if p in deck.owned:
            continue
        owned = (*deck.owned[:i], p, *deck.owned[i + 1 :])
        if legal((*owned, deck.borrow), trainee_char):
            out.append(Deck.of(owned, deck.borrow))
    out += [Deck(deck.owned, b) for b in borrows if b != deck.borrow and legal((*deck.owned, b), trainee_char)]
    return list(dict.fromkeys(out))


# --- simulated scores -----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Score:
    n: int
    mean: float
    se: float
    complete: float  # careers that reached the end
    goal_fail: float  # careers that failed a goal race
    stats: dict[str, float] = field(default_factory=dict, compare=False)

    def to_json(self) -> dict[str, Any]:
        return {
            "n": self.n,
            "rating": round(self.mean, 1),
            "rating_se": round(self.se, 1),
            "complete": self.complete,
            "goal_fail": self.goal_fail,
            "stats": {k: round(v) for k, v in self.stats.items()},
        }


def score(results: Sequence[Result]) -> Score:
    if not results:
        raise ValueError("no careers to score")
    n = len(results)
    ratings = [float(r["rating"]) for r in results]
    stats = {s: statistics.fmean(float(r["stats"][s]) for r in results) for s in STATS if "stats" in results[0]}
    return Score(
        n=n,
        mean=statistics.fmean(ratings),
        se=statistics.stdev(ratings) / math.sqrt(n) if n > 1 else 0.0,
        complete=sum(bool(r["complete"]) for r in results) / n,
        goal_fail=sum(r.get("failed_goal") is not None for r in results) / n,
        stats=stats,
    )


def paired(a: Sequence[Result], b: Sequence[Result]) -> tuple[float, float]:
    """b - a on the same seeds: mean rating difference and its standard error."""
    if [r["seed"] for r in a] != [r["seed"] for r in b]:
        raise ValueError("a paired comparison needs the same seeds on both sides")
    d = [float(y["rating"]) - float(x["rating"]) for x, y in zip(a, b, strict=True)]
    return statistics.fmean(d), (statistics.stdev(d) / math.sqrt(len(d)) if len(d) > 1 else 0.0)


def rank(results: Mapping[Deck, Sequence[Result]]) -> list[tuple[Deck, Score]]:
    """Best first: mean rating, then completion, then fewer goal failures."""
    scored = [(d, score(rs)) for d, rs in results.items()]
    return sorted(scored, key=lambda x: (-x[1].mean, -x[1].complete, x[1].goal_fail))


class Evaluator:
    """Careers per (deck, seed), cached: a deck that goes on to more careers only plays the new seeds. `simulate`
    plays a batch of (deck, seed) jobs and returns one result per job, in order."""

    def __init__(self, simulate: Simulate) -> None:
        self.simulate = simulate
        self.cache: dict[tuple[Deck, int], Result] = {}
        self.careers = 0

    def run(self, decks: Sequence[Deck], seeds: Sequence[int]) -> dict[Deck, list[Result]]:
        todo = [(d, s) for d in dict.fromkeys(decks) for s in seeds if (d, s) not in self.cache]
        if todo:
            for job, res in zip(todo, self.simulate(todo), strict=True):
                self.cache[job] = res
            self.careers += len(todo)
        return {d: [self.cache[(d, s)] for s in seeds] for d in decks}


def successive_halving(
    decks: Sequence[Deck],
    ev: Evaluator,
    seeds: Sequence[int],
    keep: int,
    min_careers: int = 10,
    log: Callable[[str], None] = lambda _: None,
) -> list[tuple[Deck, Score]]:
    """Play every deck on the first few seeds, keep the better half, double the seeds, until `keep` decks are left;
    they then play all `seeds`. Returns the survivors ranked on all seeds."""
    alive = list(dict.fromkeys(decks))
    keep = max(1, keep)
    rungs = max(0, math.ceil(math.log2(len(alive) / keep))) if len(alive) > keep else 0
    n = min(len(seeds), max(min_careers, len(seeds) >> rungs))
    while len(alive) > keep and n < len(seeds):
        ranked = rank(ev.run(alive, seeds[:n]))
        alive = [d for d, _ in ranked[: max(keep, math.ceil(len(alive) / 2))]]
        log(f"  {len(ranked)} decks on {n} careers: best {ranked[0][1].mean:.0f}, {len(alive)} go on")
        n = min(len(seeds), n * 2)
    return rank(ev.run(alive, seeds))[:keep]


def greedy_swap(
    start: Deck,
    pool: Sequence[Slot],
    borrows: Sequence[Slot],
    trainee_char: str,
    ev: Evaluator,
    seeds: Sequence[int],
    rounds: int,
    log: Callable[[str], None] = lambda _: None,
) -> Deck:
    """From `start`, take the best one-card swap while it beats the current deck by more than one paired s.e."""
    current = start
    for r in range(rounds):
        nbrs = swap_neighbours(current, pool, borrows, trainee_char)
        if not nbrs:
            break
        log(f" swap round {r + 1}: {len(nbrs)} one-card swaps")
        best, _ = successive_halving(nbrs, ev, seeds, keep=1, log=log)[0]
        res = ev.run([current, best], seeds)
        diff, se = paired(res[current], res[best])
        log(f"  best swap {diff:+.0f} +- {se:.0f}: {_swap_text(current, best)}")
        if diff <= max(se, 0.0) or diff <= 0:
            break
        current = best
    return current


def _swap_text(a: Deck, b: Deck) -> str:
    out = [s.label() for s in a.slots if s not in b.slots]
    into = [s.label() for s in b.slots if s not in a.slots]
    return f"{', '.join(out)} -> {', '.join(into)}"


# --- the search -----------------------------------------------------------------------------------------------------


@dataclass
class Setup:
    trainee: str  # the plan's card name
    trainee_char: str
    targets: dict[str, int]
    priority: tuple[str, ...]
    owned: list[Slot]
    borrows: list[Slot]
    live: Deck | None


def optimise(
    setup: Setup,
    simulate: Simulate,
    careers: int = 200,
    seed: int = 1,
    top: int = 5,
    decks: int = 32,
    pool_size: int = 14,
    swap_rounds: int = 2,
    log: Callable[[str], None] = lambda _: None,
) -> dict[str, Any]:
    """The whole search (module docstring); returns the report (the --json content)."""
    weights = stat_weights(setup.targets)
    scores = {s: card_score(s.card, weights) for s in (*setup.owned, *setup.borrows) if s.card is not None}
    must = list(setup.live.owned) if setup.live else []
    for s in must:
        scores.setdefault(s, card_score(s.card, weights) if s.card else 0.0)
    owned = list(dict.fromkeys([*setup.owned, *must]))
    pool = candidate_pool(owned, scores, setup.trainee_char, pool_size, must=must)
    cands = candidate_decks(pool, setup.borrows, setup.trainee_char, scores, setup.priority, decks)
    if setup.live and legal(setup.live.slots, setup.trainee_char) and setup.live not in cands:
        cands.append(setup.live)
    if not cands:
        raise ValueError("no legal deck from the owned cards and borrows")
    log(f"{setup.trainee}: pool of {len(pool)} cards, {len(cands)} candidate decks, {careers} careers per finalist")
    ev = Evaluator(simulate)
    seeds = list(range(seed, seed + careers))
    log(" successive halving:")
    finalists = successive_halving(cands, ev, seeds, keep=max(top, 2), log=log)
    best = greedy_swap(finalists[0][0], pool, setup.borrows, setup.trainee_char, ev, seeds, swap_rounds, log)
    final = list(dict.fromkeys([best, *(d for d, _ in finalists)]))
    if setup.live:
        final.append(setup.live)
    final = list(dict.fromkeys(final))
    fresh = list(range(seed + VERIFY_OFFSET, seed + VERIFY_OFFSET + careers))
    log(f" verifying {len(final)} decks on {careers} fresh seeds")
    res = ev.run(final, fresh)
    ranked = rank(res)
    live_res = res.get(setup.live) if setup.live else None
    shown = {d for d, _ in ranked[: max(top, 1)]} | ({setup.live} if setup.live else set())
    rows = []
    for place, (d, sc) in enumerate(ranked, 1):
        if d not in shown:
            continue
        row: dict[str, Any] = {"place": place, "deck": d.label(), "line": d.line(), "live": d == setup.live}
        row.update(sc.to_json())
        if live_res is not None and d != setup.live:
            diff, se = paired(live_res, res[d])
            row["vs_live"] = {"rating_diff": round(diff, 1), "rating_diff_se": round(se, 1)}
        rows.append(row)
    return {
        "trainee": setup.trainee,
        "careers": careers,
        "seeds": [seed, seed + careers - 1],
        "verify_seeds": [fresh[0], fresh[-1]],
        "pool": [s.label() for s in pool],
        "candidates": len(cands),
        "careers_played": ev.careers,
        "decks": rows,
    }


def format_report(rep: Mapping[str, Any]) -> str:
    lines = [
        f"{rep['trainee']}: {rep['careers']} careers per deck on fresh seeds {rep['verify_seeds'][0]}.."
        f"{rep['verify_seeds'][1]} ({rep['careers_played']} careers played in all)"
    ]
    for d in rep["decks"]:
        tag = f"#{d['place']}" + (" LIVE" if d["live"] else "")
        vs = d.get("vs_live")
        vs_txt = f"  vs live {vs['rating_diff']:+.0f} +- {vs['rating_diff_se']:.0f}" if vs else ""
        lines.append(
            f"{tag:>8} rating {d['rating']:.0f} +- {d['rating_se']:.0f}  completed {d['complete']:.0%}  "
            f"goal failures {d['goal_fail']:.0%}{vs_txt}"
        )
        lines.append(f"          {d['deck']}")
        st = d.get("stats") or {}
        if st:
            lines.append("          mean stats " + " ".join(f"{k[:3]} {v}" for k, v in st.items()))
    return "\n".join(lines)


# --- the real simulator ---------------------------------------------------------------------------------------------


def _career(job: tuple[str, list[Spec], int, Any]) -> Result:
    """One simulated career (a process-pool job); only the keys the ranking reads go back."""
    from umabot.sim.runner import run_many

    trainee, specs, seed, cfg = job
    res = run_many(trainee, [seed], cfg, list(specs))[0]
    return {k: res[k] for k in KEEP}


class RealSimulator:
    """umabot.sim careers with the default Grand Concert config, in `jobs` processes."""

    def __init__(self, trainee: str, jobs: int = 1) -> None:
        from umabot.sim.runner import build_config

        self.trainee = trainee
        self.cfg = build_config("deck-optimizer")
        self.jobs = jobs
        self._pool: Executor | None = ProcessPoolExecutor(max_workers=jobs) if jobs > 1 else None

    def __call__(self, work: Sequence[tuple[Deck, int]]) -> list[Result]:
        jobs = [(self.trainee, d.specs, s, self.cfg) for d, s in work]
        if self._pool is None:
            return [_career(j) for j in jobs]
        return list(self._pool.map(_career, jobs, chunksize=8))

    def close(self) -> None:
        if self._pool is not None:
            self._pool.shutdown()


def parse_card(text: str) -> Slot:
    """'name-or-id[:lb][@level]' (lb 4 when left out; level the maximum at lb when left out)."""
    key, sep, tail = text.strip().rpartition(":")
    level: int | None = None
    if sep and "@" in tail:
        tail, lv = tail.split("@", 1)
        level = int(lv)
    if not (sep and tail.isdigit()):
        return slot_from(text.strip(), 4)
    return slot_from(int(key) if key.isdigit() else key, int(tail), level)


def live_deck(spec: str, trainee: str) -> Deck:
    """A six-card deck spec (`live` = config/sim_live_deck.txt), the Friends slot (the borrow) last."""
    from umabot.cli.main import _sim_deck

    items = _sim_deck(spec, 4, trainee)
    if len(items) != 6:
        raise ValueError(f"a deck has six cards, got {len(items)}")
    slots = [slot_from(k, lb) for k, lb in items]
    return Deck.of(slots[:5], slots[5])


def build_setup(trainee: str, borrow: Sequence[str], live_spec: str | None, owned_path: Path = OWNED_JSON) -> Setup:
    from umabot.sim.data import trainee as find_trainee

    plan = find_trainee(trainee).plan
    live = live_deck(live_spec, plan.card) if live_spec else None
    newer = {s.card_id: (s.lb, s.level) for s in live.owned} if live else {}
    if borrow:
        borrows = [parse_card(b) for b in borrow]
    elif plan.borrow:
        borrows = [slot_from(plan.borrow, 4)]
    elif live:
        borrows = [live.borrow]
    else:
        raise ValueError(f"{plan.card}: the plan names no borrow; pass --borrow")
    return Setup(
        trainee=plan.card,
        trainee_char=plan.character,
        targets=dict(plan.targets),
        priority=tuple(plan.priority),
        owned=load_owned(owned_path, newer),
        borrows=borrows,
        live=live,
    )


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0] if __doc__ else None)
    ap.add_argument("--trainee", required=True, help="Trainee card (a unique part of the name is enough)")
    ap.add_argument("--careers", type=int, default=200, help="Careers per finalist (screening starts lower)")
    ap.add_argument("--seeds", "--seed", dest="seed", type=int, default=1, help="First seed of the shared seed list")
    ap.add_argument("--jobs", type=int, default=1, help="Simulator processes (at most 2 on the shared PC)")
    ap.add_argument("--top", type=int, default=5, help="Decks to print")
    ap.add_argument("--decks", type=int, default=32, help="Heuristic candidates that go to the simulator")
    ap.add_argument("--pool", type=int, default=14, help="Owned cards the search may use")
    ap.add_argument("--swap-rounds", type=int, default=2, help="Greedy one-card swap rounds after the halving")
    ap.add_argument("--borrow", action="append", default=[], help="Borrow candidate 'name-or-id:lb[@level]'")
    ap.add_argument("--live-deck", default="live", help="Deck to compare with ('live', a deck spec, or 'none')")
    ap.add_argument("--owned", type=Path, default=OWNED_JSON, help="The owner's support cards")
    ap.add_argument("--json", type=Path, default=None, help="Write the report here")
    args = ap.parse_args(argv)
    if args.careers < 2 or args.jobs < 1 or args.top < 1:
        ap.error("--careers >= 2, --jobs >= 1, --top >= 1")
    try:
        setup = build_setup(args.trainee, args.borrow, None if args.live_deck == "none" else args.live_deck, args.owned)
    except ValueError as e:
        print(f"deck_optimizer: {e}")
        return 1
    sim = RealSimulator(setup.trainee, args.jobs)
    try:
        rep = optimise(
            setup,
            sim,
            careers=args.careers,
            seed=args.seed,
            top=args.top,
            decks=args.decks,
            pool_size=args.pool,
            swap_rounds=args.swap_rounds,
            log=lambda m: print(m, flush=True),
        )
    finally:
        sim.close()
    print(format_report(rep))
    if args.json is not None:
        args.json.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"wrote {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
