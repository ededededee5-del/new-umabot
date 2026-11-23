"""Pink (aptitude) spark factors: master.mdb succession_factor rows with factor_type 2. A pink factor id is
`group * 100 + stars` (1203 = Dirt, 3 stars); blue, green and white factors have other shapes and are not pink."""

from __future__ import annotations

PINK_GROUPS: dict[int, str] = {
    11: "turf",
    12: "dirt",
    21: "front",
    22: "pace",
    23: "late",
    24: "end",
    31: "sprint",
    32: "mile",
    33: "medium",
    34: "long",
}
# spark -> the trainee plan's aptitude key (data/trainee_plans.json "aptitudes")
APT_KEY: dict[str, str] = {
    "turf": "Turf",
    "dirt": "Dirt",
    "front": "Front",
    "pace": "Pace",
    "late": "Late",
    "end": "End",
    "sprint": "Sprint",
    "mile": "Mile",
    "medium": "Medium",
    "long": "Long",
}


def pink_of(factor_id: int) -> tuple[str, int] | None:
    """(spark, stars) of a pink factor id, None for any other factor."""
    if not 0 < factor_id < 10000:
        return None
    group, stars = divmod(factor_id, 100)
    if group not in PINK_GROUPS or not 1 <= stars <= 3:
        return None
    return PINK_GROUPS[group], stars


BLUE_GROUPS: dict[int, str] = {1: "speed", 2: "stamina", 3: "power", 4: "guts", 5: "wit"}


def blue_of(factor_id: int) -> tuple[str, int] | None:
    """(stat, stars) of a blue (stat) factor id (`group * 100 + stars`, 203 = Stamina 3), None for any other."""
    if not 0 < factor_id < 1000:
        return None
    group, stars = divmod(factor_id, 100)
    if group not in BLUE_GROUPS or not 1 <= stars <= 3:
        return None
    return BLUE_GROUPS[group], stars
