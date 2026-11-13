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


def _parse(key: str, data: dict) -> Profile:
    trainee = data.get("trainee") or {}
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
