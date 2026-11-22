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
from typing import Any

from umabot.cli.main import _sim_deck
from umabot.sim.runner import build_config, run_many

SS, SS_PLUS = 17_500, 19_200
ROTATION = ("[Hot☆Summer Night] Maruzensky", "[Gilded Shrine to Glory] Kitasan Black")


def _span(text: str) -> range:
    a, b = text.split(":")
    return range(int(a), int(b))


def _p(rs: Sequence[dict[str, Any]], floor: int) -> float:
    return sum(r["rating"] >= floor for r in rs) / len(rs)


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
    args = ap.parse_args(argv)
    a_cfg = build_config("A", sets=args.base_set)
    b_cfg = build_config("B", sets=[*args.base_set, *args.sets])
    print(f"B = A + {' '.join(args.sets)}" + (f"; both: {' '.join(args.base_set)}" if args.base_set else ""))
    spans = [("dev", _span(args.seeds))] + ([("holdout", _span(args.holdout))] if args.holdout else [])
    for label, seeds in spans:
        all_a: list[dict[str, Any]] = []
        all_b: list[dict[str, Any]] = []
        for card in args.trainee or ROTATION:
            deck = _sim_deck(args.deck, 4, card)
            a = run_many(card, seeds, a_cfg, deck=deck, jobs=args.jobs)
            b = run_many(card, seeds, b_cfg, deck=deck, jobs=args.jobs)
            print(report(f"  {label} {card}", a, b))
            all_a += a
            all_b += b
        print(report(f"{label} pooled", all_a, all_b))
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
