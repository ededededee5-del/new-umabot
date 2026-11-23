"""Rank legacies for a build (spec: docs/superpowers/specs/2026-11-22-set-up-build-design.md, Ranking): stars per
build spark summed over the legacy and its two parents (0-9), compared in the build's priority order; ties by the total
of all build sparks, then by rank score. The pair is the best own veteran and the best guest (one guest at most, the
game's rule); with no guest above zero stars, the two best own veterans."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from umabot.legacy.store import Legacy


def stars_for(leg: Legacy, spark: str) -> int:
    return leg.pinks.get(spark, 0) + sum(p.get(spark, 0) for p in leg.parents)


def _key(leg: Legacy, sparks: Sequence[str]) -> tuple[tuple[int, ...], int, int]:
    per = tuple(-stars_for(leg, s) for s in sparks)
    return per, sum(per), -leg.rank_score


def rank(legs: Sequence[Legacy], sparks: Sequence[str]) -> list[Legacy]:
    return sorted(legs, key=lambda leg: _key(leg, sparks))


def _total(leg: Legacy, sparks: Sequence[str]) -> int:
    return sum(stars_for(leg, s) for s in sparks)


def pick_pair(
    legs: Sequence[Legacy], sparks: Sequence[str], pins: Mapping[str, str | None] | None = None
) -> tuple[Legacy, Legacy]:
    """(own veteran, guest or second own veteran). A pin ("own"/"guest" -> a legacy key) fixes that slot; a pinned key
    that isn't among `legs` falls back to the ranking for that slot."""
    pins = pins or {}
    by_key = {leg.key: leg for leg in legs}
    own = rank([leg for leg in legs if leg.own], sparks)
    guests = rank([leg for leg in legs if not leg.own], sparks)
    first = by_key.get(pins.get("own") or "")
    if first is None or not first.own:
        if not own:
            raise ValueError("no own veteran to pick")
        first = own[0]
    second = by_key.get(pins.get("guest") or "")
    if second is None or second.own:
        best_guest = guests[0] if guests and _total(guests[0], sparks) > 0 else None
        others = [leg for leg in own if leg.key != first.key]
        second = best_guest or (others[0] if others else None)
    if second is None:
        raise ValueError("fewer than two legacies to pick from")
    return first, second
