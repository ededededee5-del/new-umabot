"""Paired simulator A/B for a rank change (CLAUDE.md speed and rank standards): the same seeds on both sides.

    python tools/sim_ab.py --set kb.finish_leftovers=true --seeds 0:300 --holdout 1000:1150 --jobs 6

Scored on P(rating >= SS 17,500), mean rating as the tie-break, also P >= SS+ 19,200 and completion. Trainees default to
the loop's rotation (Maruzensky, Kitasan Black) on the owner's live deck (config/sim_live_deck.txt). Write the pass
rule down before running; this prints the numbers, it doesn't judge.
"""

from __future__ import annotations

import argparse
import statistics
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from umabot.cli.main import _sim_deck
from umabot.legacy.factors import APT_KEY
from umabot.legacy.rank import pick_pair
from umabot.legacy.store import Legacy, LegacyStore
from umabot.sim.runner import build_config, run_many

SS, SS_PLUS = 17_500, 19_200
ROOT = Path(__file__).resolve().parents[1]
ROTATION = ("[Hot☆Summer Night] Maruzensky", "[Gilded Shrine to Glory] Kitasan Black")


def _span(text: str) -> range:
    a, b = text.split(":")
    return range(int(a), int(b))


def _p(rs: Sequence[dict[str, Any]], floor: int) -> float:
    return sum(r["rating"] >= floor for r in rs) / len(rs)


def auto_pair(legs: Sequence[Legacy]) -> tuple[Legacy, Legacy]:
    """Auto-Select's stand-in for a build A/B: the best own veteran and the best guest by rank score (two own veterans
    when there is no guest)."""
    own = sorted((x for x in legs if x.own), key=lambda x: -x.rank_score)
    guests = sorted((x for x in legs if not x.own), key=lambda x: -x.rank_score)
    if not own or len(own) + len(guests) < 2:
        raise ValueError("the legacy store has fewer than two legacies (run the bot once with packets on)")
    return own[0], guests[0] if guests else own[1]


def build_sides(legs: Sequence[Legacy], sparks: Sequence[str]) -> tuple[tuple[Legacy, ...], tuple[Legacy, ...]]:
    """(side A legacies, side B legacies) for a build: Auto-Select's stand-in against the build's pick."""
    return auto_pair(legs), pick_pair(legs, sparks)


def apt_report(name: str, spark: str, a: list[dict[str, Any]], b: list[dict[str, Any]]) -> str:
    """P(the build spark's aptitude is A or better at the end), paired."""
    key = APT_KEY[spark]
    d = [
        float(y["aptitudes"].get(key) in ("A", "S")) - float(x["aptitudes"].get(key) in ("A", "S"))
        for x, y in zip(a, b, strict=True)
    ]
    se = statistics.stdev(d) / len(d) ** 0.5 if len(d) > 1 else 0.0
    pa = sum(x["aptitudes"].get(key) in ("A", "S") for x in a) / len(a)
    pb = sum(y["aptitudes"].get(key) in ("A", "S") for y in b) / len(b)
    return f"{name}: P({key} >= A) {pa:.1%} -> {pb:.1%} ({statistics.fmean(d):+.1%} +- {se:.1%})"


def report(name: str, a: list[dict[str, Any]], b: list[dict[str, Any]]) -> str:
    d = [float(y["rating"]) - float(x["rating"]) for x, y in zip(a, b, strict=True)]
    n = len(d)
    se = statistics.stdev(d) / n**0.5 if n > 1 else 0.0
    ss = [float(y["rating"] >= SS) - float(x["rating"] >= SS) for x, y in zip(a, b, strict=True)]
    ss_se = statistics.stdev(ss) / n**0.5 if n > 1 else 0.0
    comp = (sum(bool(y["complete"]) for y in b) - sum(bool(x["complete"]) for x in a)) / n
    return (
        f"{name}: n {n} | P>=SS {_p(a, SS):.1%} -> {_p(b, SS):.1%} ({statistics.fmean(ss):+.1%} +- {ss_se:.1%}) | "
        f"mean {statistics.fmean(x['rating'] for x in a):,.0f} -> {statistics.fmean(y['rating'] for y in b):,.0f} "
        f"({statistics.fmean(d):+.0f} +- {se:.0f}) | P>=SS+ {_p(a, SS_PLUS):.1%} -> {_p(b, SS_PLUS):.1%} | "
        f"completed {comp:+.1%}"
    )


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", dest="sets", action="append", default=[], help="key=value for side B (repeat)")
    ap.add_argument("--base-set", action="append", default=[], help="key=value for side A too (repeat)")
    ap.add_argument("--seeds", default="0:300")
    ap.add_argument("--holdout", default=None, help="a second seed range, reported apart")
    ap.add_argument("--trainee", action="append", default=None)
    ap.add_argument("--deck", default="live")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--build", default=None, help="Set up build A/B: spark[,spark] (side A Auto-Select's stand-in)")
    args = ap.parse_args(argv)
    a_cfg = build_config("A", sets=args.base_set)
    b_cfg = build_config("B", sets=[*args.base_set, *args.sets])
    print(f"B = A + {' '.join(args.sets)}" + (f"; both: {' '.join(args.base_set)}" if args.base_set else ""))
    sparks = [x.strip() for x in args.build.split(",")] if args.build else []
    store = LegacyStore(ROOT / "data" / "legacies.local.json").all() if sparks else []
    if sparks:
        a, b = build_sides(store, sparks)
        print(f"build {sparks}: A {[x.key for x in a]} | B {[x.key for x in b]}")
    spans = [("dev", _span(args.seeds))] + ([("holdout", _span(args.holdout))] if args.holdout else [])
    for label, seeds in spans:
        all_a: list[dict[str, Any]] = []
        all_b: list[dict[str, Any]] = []
        for card in args.trainee or ROTATION:
            deck = _sim_deck(args.deck, 4, card)
            ca, cb = a_cfg, b_cfg
            if sparks:
                side_a, side_b = build_sides(store, sparks)
                ca = replace(a_cfg, sim={**a_cfg.sim, "legacies": side_a})
                cb = replace(b_cfg, sim={**b_cfg.sim, "legacies": side_b})
            a = run_many(card, seeds, ca, deck=deck, jobs=args.jobs)
            b = run_many(card, seeds, cb, deck=deck, jobs=args.jobs)
            print(report(f"  {label} {card}", a, b))
            if sparks:
                print(apt_report(f"  {label} {card}", sparks[0], a, b))
            all_a += a
            all_b += b
        print(report(f"{label} pooled", all_a, all_b))
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
