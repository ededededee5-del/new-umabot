"""Build profiles: what the bot trains a horse girl for. One TOML file per profile in config/profiles/."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Profile:
    key: str
    name: str
    trainee_card_id: int
    trainee_name: str
    scenario: str
    distance: str = ""
    style: str = ""
    surface: str = ""
    stat_targets: dict = field(default_factory=dict)
    rotation: tuple[str, ...] = ()  # cards new careers take in turn (umabot loop --trainee A --trainee B ...)

    def cards(self) -> list[str]:
        """The trainee cards the career loop plays: the rotation, else the profile's own trainee."""
        if self.rotation:
            return list(self.rotation)
        return [self.trainee_name] if self.trainee_name else []


def _parse(key: str, data: dict) -> Profile:
    trainee = data.get("trainee") or {}
    rotation = data.get("rotation", [])
    if not isinstance(rotation, list) or not all(isinstance(c, str) and c for c in rotation):
        raise TypeError("rotation must be a list of trainee card names")
    return Profile(
        key=key,
        name=str(data["name"]),
        trainee_card_id=int(trainee.get("card_id", 0)),
        trainee_name=str(trainee.get("name", "")),
        scenario=str(data.get("scenario", "")),
        distance=str(data.get("distance", "")),
        style=str(data.get("style", "")),
        surface=str(data.get("surface", "")),
        stat_targets=dict(data.get("stat_targets") or {}),
        rotation=tuple(rotation),
    )


def load_profiles(directory: Path) -> dict[str, Profile]:
    out: dict[str, Profile] = {}
    for p in sorted(Path(directory).glob("*.toml")):
        try:
            out[p.stem] = _parse(p.stem, tomllib.loads(p.read_text(encoding="utf-8")))
        except (OSError, ValueError, KeyError, TypeError):
            continue  # a broken profile never stops the app
    return out


def get_profile(directory: Path, key: str) -> Profile | None:
    return load_profiles(directory).get(key)
