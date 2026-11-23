"""The legacies a build can pick (spec: docs/superpowers/specs/2026-11-22-set-up-build-design.md, Data): the owner's
veterans (`trained_chara` in the login and career-finish responses) and the followed trainers' shared legacies
(`succession_trained_chara_data.succession_trained_chara_array` at career setup), each with its own pink sparks and its
two parents' (positions 10 and 20). Kept in a git-ignored JSON file; a bad record never changes it."""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from umabot.legacy.factors import blue_of, pink_of

PARENT_POSITIONS = (10, 20)


@dataclass(frozen=True)
class Legacy:
    key: str  # "own:<trained_chara_id>" or "guest:<trained_chara_id>:<chara_seed>" (guest viewer ids are redacted)
    own: bool
    card_id: int
    rank_score: int
    pinks: dict[str, int] = field(default_factory=dict)  # spark -> stars, the legacy's own
    parents: tuple[dict[str, int], dict[str, int]] = field(default_factory=lambda: ({}, {}))
    created: str = ""  # the packet's create_time: the game's Date Acquired, which orders the Legacy Select lists
    blue: tuple[str, int] | None = None  # (stat, stars), the legacy's own blue spark (shown on its list cell)

    @property
    def chara_id(self) -> int:
        return self.card_id // 100


def _pinks(factors: Any) -> dict[str, int]:
    out: dict[str, int] = {}
    for f in factors if isinstance(factors, list) else []:
        p = pink_of(int(f["factor_id"])) if isinstance(f, Mapping) and "factor_id" in f else None
        if p is not None:
            out[p[0]] = out.get(p[0], 0) + p[1]
    return out


def _blue(factors: Any) -> tuple[str, int] | None:
    for f in factors if isinstance(factors, list) else []:
        b = blue_of(int(f["factor_id"])) if isinstance(f, Mapping) and "factor_id" in f else None
        if b is not None:
            return b
    return None


def _legacy(x: Any, own: bool) -> Legacy | None:
    if not isinstance(x, Mapping) or "trained_chara_id" not in x or "card_id" not in x:
        return None
    by_pos = {p.get("position_id"): p for p in x.get("succession_chara_array") or [] if isinstance(p, Mapping)}
    parents = tuple(_pinks((by_pos.get(pos) or {}).get("factor_info_array")) for pos in PARENT_POSITIONS)
    tid = int(x["trained_chara_id"])
    key = f"own:{tid}" if own else f"guest:{tid}:{int(x.get('chara_seed') or 0)}"
    return Legacy(
        key,
        own,
        int(x["card_id"]),
        int(x.get("rank_score") or 0),
        _pinks(x.get("factor_info_array")),
        (parents[0], parents[1]),
        str(x.get("create_time") or ""),
        _blue(x.get("factor_info_array")),
    )


def legacies_from_record(rec: Mapping[str, Any]) -> list[Legacy]:
    """The legacies a recorded packet carries (own or guest), [] for any other record."""
    try:
        data = (rec.get("body") or {}).get("data") or {}
        if not isinstance(data, Mapping):
            return []
        if isinstance(data.get("trained_chara"), list):
            items, own = data["trained_chara"], True
        else:
            items = (data.get("succession_trained_chara_data") or {}).get("succession_trained_chara_array")
            own = False
            if not isinstance(items, list):
                return []
        legs = [leg for leg in (_legacy(x, own) for x in items) if leg is not None]
        return legs if len(legs) == len(items) else []  # a list with junk in it is not trusted
    except (AttributeError, TypeError, ValueError, KeyError):
        return []


class LegacyStore:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._legs: list[Legacy] = self._load()

    def _load(self) -> list[Legacy]:
        """The stored legacies; a missing, unreadable or wrongly shaped file is an empty store (never an error: the
        store is only a cache of what the packets said)."""
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            return [
                Legacy(
                    str(d["key"]),
                    bool(d["own"]),
                    int(d["card_id"]),
                    int(d["rank_score"]),
                    {str(k): int(v) for k, v in d["pinks"].items()},
                    (
                        {str(k): int(v) for k, v in d["parents"][0].items()},
                        {str(k): int(v) for k, v in d["parents"][1].items()},
                    ),
                    str(d.get("created") or ""),
                    (str(d["blue"][0]), int(d["blue"][1])) if d.get("blue") else None,
                )
                for d in raw["legacies"]
            ]
        except Exception:  # a broken cache is an empty one
            return []

    def update(self, legs: list[Legacy]) -> None:
        """A new own list replaces the own snapshot, a new guest list the guests; [] changes nothing."""
        if not legs:
            return
        own = legs[0].own
        self._legs = [leg for leg in self._legs if leg.own != own] + list(legs)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps({"legacies": [asdict(leg) for leg in self._legs]}, indent=1), encoding="utf-8")
        os.replace(tmp, self.path)  # whole files only: a kill mid-write leaves the old store

    def all(self) -> list[Legacy]:
        return list(self._legs)
