"""The Set up build page (spec: docs/superpowers/specs/2026-11-22-set-up-build-design.md, App): pick a trainee and up
to three pink sparks; the page shows the legacies the store holds, ranked for those sparks, with the pair a career
start would use. Read-only on the store; writes only `config/builds.json`."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from umabot.app.media import GifCache
from umabot.app.presets import DECKS, OWNED_SUPPORTS, card_names, preset_for
from umabot.legacy.builds import (
    DISTANCES,
    SPARKS,
    STYLES,
    SURFACES,
    Build,
    BuildFile,
    choose,
    derive_sparks,
)
from umabot.legacy.rank import stars_for
from umabot.legacy.store import Legacy, LegacyStore

TOP = 20
HIDDEN = "Legacy hidden"
HIDDEN_CARD = "Hidden"


def _json(path: Path) -> object:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


class BuildsPage:
    def __init__(self, store: Path, builds: Path, roster: Path, owned: Path, now: Callable[[], float] = time.time,
                 pictures=None, supports=None, gifs=None, decks: Path = DECKS, support_names: Path = OWNED_SUPPORTS):
        # pictures.url_for(trainee card id), supports.url_for(support id), gifs.url_for(link): the page's cache paths,
        # or None while downloading; one left None here means that kind of picture is never shown
        self.pictures, self.supports, self.gifs = pictures, supports, gifs
        self.decks = Path(decks)
        self.support_names = Path(support_names)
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

    def _owned_row(self, card: str) -> dict | None:
        data = _json(self.owned)
        rows = data.get("trainees") if isinstance(data, dict) else data
        for r in rows if isinstance(rows, list) else []:
            if isinstance(r, dict) and r.get("card") == card and isinstance(r.get("card_id"), int):
                return r
        return None

    def _trainee_chara(self, card: str) -> int | None:
        r = self._owned_row(card)
        return int(r["card_id"]) // 100 if r else None

    def _choice(self, card: str, build: Build | None) -> dict:
        if build is not None:
            style, distance, surface = build.style, build.distance, build.surface
            if not (style or distance or surface):
                # an old spark-only build: put each stored spark in its slot (the first of each kind)
                slots: dict[str, str | None] = {"style": None, "distance": None, "surface": None}
                for sp in build.sparks:
                    for kind, allowed in (("style", STYLES), ("distance", DISTANCES), ("surface", SURFACES)):
                        if sp in allowed and slots[kind] is None:
                            slots[kind] = sp
                            break
                style, distance, surface = slots["style"], slots["distance"], slots["surface"]
            return {"purpose": build.purpose, "style": style, "distance": distance, "surface": surface,
                    "gif_url": build.gif_url}
        r = self._owned_row(card) or {}

        def low(key: str, allowed: tuple[str, ...]) -> str | None:
            v = str(r.get(key) or "").lower()
            return v if v in allowed else None

        return {"purpose": "rank", "style": low("style", STYLES), "distance": low("distance", DISTANCES),
                "surface": low("surface", SURFACES), "gif_url": None, "prefilled": True}

    def _preset(self, card: str, hide: bool) -> dict | None:
        p = preset_for(card, self.decks)
        if p is None:
            return None
        names = card_names(self.support_names)
        if p.friend is not None and p.friend_name:
            names.setdefault(p.friend, p.friend_name)

        def one(cid: int) -> dict:
            pic = None if hide or self.supports is None else self.supports.url_for(cid)
            name = HIDDEN_CARD if hide else names.get(cid, f"card {cid}")
            return {"id": cid, "name": name, "picture": pic}

        return {"name": HIDDEN_CARD if hide else p.name, "cards": [one(c) for c in p.cards],
                "friend": None if p.friend is None else one(p.friend)}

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
        choice = self._choice(card, build)
        row = self._owned_row(card)
        photo = None if hide or self.pictures is None or row is None else self.pictures.url_for(int(row["card_id"]))
        gif = None if hide or self.gifs is None or not choice["gif_url"] else self.gifs.url_for(choice["gif_url"])
        if hide:
            choice["gif_url"] = None  # no picture address while names are hidden
        legacy = None
        if build is not None and not (build.style or build.distance or build.surface):
            shown = [s for s in (choice["style"], choice["distance"], choice["surface"]) if s]
            if sorted(shown) != sorted(build.sparks):
                legacy = list(build.sparks)  # two sparks of one kind don't fit the three dropdowns
        return {
            "legacy_sparks": legacy,
            "card": card,
            "build": None if build is None else {"sparks": list(build.sparks), "pin_own": build.pin_own,
                                                 "pin_guest": build.pin_guest, "updated": build.updated},
            "choice": choice,
            "playable": choice["purpose"] == "rank",
            "preset": self._preset(card, hide),
            "photo": photo,
            "gif": gif,
            "sparks": list(SPARKS),
            "store_age_h": self._age_h(),
            **rows,
        }

    def save(self, card: str, purpose: str, style: str | None, distance: str | None, surface: str | None,
             gif_url: str | None, pin_own: str | None, pin_guest: str | None) -> dict:
        """Store the build; the sparks are derived from the style, distance and surface. A bad GIF link is reported
        in `gif_error` and not stored (the stored link stays); the rest is still saved. gif_url None keeps the stored
        link, "" clears it."""
        if self._trainee_chara(card) is None:
            return {"ok": False, "error": f"{card} is not an owned trainee", "gif_error": None}
        style, distance, surface = style or None, distance or None, surface or None
        sparks = derive_sparks(style, distance, surface)
        if not sparks:
            return {"ok": False, "error": "pick at least one of style, distance and surface", "gif_error": None}
        old = self.builds.get(card)
        kept = old.gif_url if old else None
        gif_url = kept if gif_url is None else gif_url.strip()
        gif_error = GifCache.check_url(gif_url) if gif_url and gif_url != kept else None
        if gif_url and gif_url != kept and gif_error is None and self.gifs is not None and not self.gifs.ensure(gif_url):
            gif_error = "That link is not an image under 10 MB, or it couldn't be reached"
        try:
            build = Build(sparks, pin_own or None, pin_guest or None, datetime.now().isoformat(timespec="seconds"),
                          purpose, style, distance, surface, (gif_url or None) if gif_error is None else kept)
        except ValueError as e:
            return {"ok": False, "error": str(e), "gif_error": None}
        self.builds.put(card, build)
        if build.gif_url and self.gifs is not None:
            self.gifs.url_for(build.gif_url)  # starts the download in the background
        return {"ok": True, "error": None, "gif_error": gif_error}

    def clear(self, card: str) -> dict:
        self.builds.clear(card)
        return {"ok": True}
