"""Deck presets: the five support cards (and the borrowed Friends card) of each named deck, from data/trainee_decks.json.

`decks` there maps a trainee card to a preset name (read by umabot/policy/start.py); `presets` maps the name to ids.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from umabot.core.config import ROOT

DECKS = ROOT / "data" / "trainee_decks.json"
OWNED_SUPPORTS = ROOT / "data" / "owned_supports.json"


@dataclass(frozen=True)
class Preset:
    name: str
    cards: tuple[int, ...]
    friend: int | None
    friend_name: str | None = None


def _load(path: Path) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def preset_for(card: str, path: Path = DECKS) -> Preset | None:
    """The preset of a trainee card, or None (no deck for her, or the file is missing or broken)."""
    data = _load(path)
    try:
        name = data["decks"][card]
        p = data["presets"][name]
        friend = p.get("friend")
        fname = p.get("friend_name")
        return Preset(name, tuple(int(c) for c in p["cards"]), int(friend) if friend is not None else None,
                      str(fname) if fname else None)
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def card_names(path: Path = OWNED_SUPPORTS) -> dict[int, str]:
    """{support card id: name} of the owned supports (empty when the file is missing or broken)."""
    try:
        return {int(c["card_id"]): str(c["card"]) for c in _load(path).get("cards", [])}
    except (KeyError, TypeError, ValueError):
        return {}
