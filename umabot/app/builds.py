"""The Set up build page (spec: docs/superpowers/specs/2026-11-22-set-up-build-design.md, App): pick a trainee and up
to three pink sparks; the page shows the legacies the store holds, ranked for those sparks, with the pair a career
start would use. Read-only on the store; writes only `config/builds.json`."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from umabot.legacy.builds import SPARKS, Build, BuildFile, choose
from umabot.legacy.rank import stars_for
from umabot.legacy.store import Legacy, LegacyStore

TOP = 20
HIDDEN = "Legacy hidden"


def _json(path: Path) -> object:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


class BuildsPage:
    def __init__(self, store: Path, builds: Path, roster: Path, owned: Path, now: Callable[[], float] = time.time):
        self.store = Path(store)
        self.builds = BuildFile(builds)
        self.roster = Path(roster)
        self.owned = Path(owned)
        self.now = now

    def _names(self) -> dict[int, str]:
        rows = _json(self.roster)
        rows = rows if isinstance(rows, list) else []
        return {int(r["card_id"]): str(r.get("character") or r.get("name")) for r in rows
                if isinstance(r, dict) and isinstance(r.get("card_id"), int)}

    def _trainee_chara(self, card: str) -> int | None:
        data = _json(self.owned)
        rows = data.get("trainees") if isinstance(data, dict) else data
        for r in rows if isinstance(rows, list) else []:
            if isinstance(r, dict) and r.get("card") == card and isinstance(r.get("card_id"), int):
                return int(r["card_id"]) // 100
        return None

    def _age_h(self) -> float | None:
        try:
            return max(0.0, (self.now() - self.store.stat().st_mtime) / 3600)
        except OSError:
            return None

    def _rows(self, card: str, build: Build, hide: bool) -> dict:
        chara = self._trainee_chara(card)
        if chara is None:
            return {"rows": [], "error": f"{card} is not an owned trainee"}
        legs = LegacyStore(self.store).all()
        if not legs:
            return {"rows": [], "error": "no legacies stored yet: run the bot once (it reads them at the game's Home)"}
        try:
            c = choose(legs, build, chara)
        except ValueError as e:
            return {"rows": [], "error": str(e)}
        names = self._names()

        def row(leg: Legacy) -> dict:
            parts = (leg.pinks, leg.parents[0], leg.parents[1])
            return {
                "key": leg.key,
                "name": HIDDEN if hide else names.get(leg.card_id, f"card {leg.card_id}"),
                "own": leg.own,
                "stars": {s: "+".join(str(p.get(s, 0)) for p in parts) for s in build.sparks},
                "total": sum(stars_for(leg, s) for s in build.sparks),
                "rank_score": leg.rank_score,
                "chosen": leg.key in (c.first.key, c.second.key),
            }

        top = c.ranked[:TOP]
        top += [leg for leg in (c.first, c.second) if leg not in top]  # a pinned pick ranked lower still shows
        return {"rows": [row(leg) for leg in top], "error": None}

    def candidates(self, card: str, sparks: list[str], hide: bool = False) -> dict:
        try:
            build = Build(tuple(sparks))
        except ValueError as e:
            return {"rows": [], "error": str(e)}
        return self._rows(card, build, hide)

    def page(self, card: str, hide: bool = False) -> dict:
        build = self.builds.get(card)
        rows = self._rows(card, build, hide) if build else {"rows": [], "error": None}
        return {
            "card": card,
            "build": None if build is None else {"sparks": list(build.sparks), "pin_own": build.pin_own,
                                                 "pin_guest": build.pin_guest, "updated": build.updated},
            "sparks": list(SPARKS),
            "store_age_h": self._age_h(),
            **rows,
        }

    def save(self, card: str, sparks: list[str], pin_own: str | None, pin_guest: str | None) -> dict:
        if self._trainee_chara(card) is None:
            return {"ok": False, "error": f"{card} is not an owned trainee"}
        try:
            build = Build(tuple(sparks), pin_own or None, pin_guest or None, datetime.now().isoformat(timespec="seconds"))
        except ValueError as e:
            return {"ok": False, "error": str(e)}
        self.builds.put(card, build)
        return {"ok": True}

    def clear(self, card: str) -> dict:
        self.builds.clear(card)
        return {"ok": True}
