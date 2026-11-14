"""Grand Concert game facts, loaded from the plugin's data/ folder and cross-checked.

data/*.json is written by tools/export_grand_concert.py from a read-only copy of master.mdb.
data/playbook.yaml is hand-written (what master.mdb lacks), each key with its source.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError

PERF_IDS = {1: "da", 2: "pa", 3: "vo", 4: "vi", 5: "co"}  # token type ids (findings: "Token type ids")
DATA_DIR = Path(__file__).parent / "data"

EXPECTED_CONCERTS = (24, 36, 48, 60, 72)
EXPECTED_CAMP = (37, 38, 39, 40, 61, 62, 63, 64)
EXPECTED_FINALE_RACES = (74, 76, 78)
EXPECTED_LESSONS_FROM = 5
EXPECTED_SONG_TOTALS = {"da": 252, "pa": 201, "vo": 150, "vi": 275, "co": 196}
EXPECTED_STAT_CAPS = {"speed": 1600, "stamina": 1300, "power": 1300, "guts": 1500, "wit": 1300}
EXPECTED_TOKEN_CAPS = (200, 250, 300, 350, 400)
EXPECTED_SONG_COUNT = 21


class FactsError(ValueError):
    """A fact file is missing, malformed or fails a cross-check."""


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class Song(_Frozen):
    id: int  # square id
    name: str  # Global name
    cost: dict[str, int]  # PERF keys, nonzero only
    mastery: str
    bonus: Literal["friendship", "specialty", "chain"]
    bonus_value: int
    period: int | None


class Lesson(_Frozen):
    id: int
    name: str
    kind: Literal["stat", "hint", "energy", "song"]
    cost: dict[str, int]
    energy: int | None


class TurnInfo(_Frozen):
    turn: int
    year: Literal["junior", "classic", "senior", "finale"]
    month: int | None
    half: Literal["early", "late"] | None
    camp: bool
    lessons: bool
    race: bool


class Concert(_Frozen):
    turn: int
    great_success_songs: int
    special_songs: int


class FanMilestone(_Frozen):
    turn: int
    fans: int
    fans_dirt: int
    source: str


class GCFacts(_Frozen):
    songs: tuple[Song, ...]
    lessons: tuple[Lesson, ...]
    turns: tuple[TurnInfo, ...]
    concerts: tuple[Concert, ...]
    stat_caps: dict[str, int]
    token_caps: tuple[int, ...]
    cadence: dict[int, tuple[int, ...]]  # period -> techniques per song
    fan_milestones: tuple[FanMilestone, ...]

    def turn(self, n: int) -> TurnInfo:
        return self.turns[n - 1]

    def concert_turns(self) -> tuple[int, ...]:
        return tuple(c.turn for c in self.concerts)

    def next_concert(self, turn: int) -> int | None:
        """The first concert on or after `turn`, or None once the last one is behind."""
        return next((t for t in self.concert_turns() if t >= turn), None)

    def lessons_from(self) -> int:
        return next(t.turn for t in self.turns if t.lessons)

    def finale_race_turns(self) -> tuple[int, ...]:
        return tuple(t.turn for t in self.turns if t.year == "finale" and t.race)


def _json(data_dir: Path, name: str) -> Any:
    try:
        return json.loads((data_dir / name).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise FactsError(f"{name}: cannot read ({e})") from e


def _playbook(data_dir: Path) -> dict[str, Any]:
    try:
        raw = yaml.safe_load((data_dir / "playbook.yaml").read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        raise FactsError(f"playbook.yaml: cannot read ({e})") from e
    for key in ("song_periods", "token_caps", "cadence", "fan_milestones"):
        section = raw.get(key) if isinstance(raw, dict) else None
        if not isinstance(section, dict) or not section.get("source") or "values" not in section:
            raise FactsError(f"playbook.yaml: {key} needs a source and values")
    return dict(raw)


def _check(ok: bool, what: str) -> None:
    if not ok:
        raise FactsError(what)


def load_facts(data_dir: Path = DATA_DIR) -> GCFacts:
    pb = _playbook(data_dir)
    periods: dict[int, int] = pb["song_periods"]["values"]
    try:
        songs = tuple(Song(**s, period=periods.get(s["id"])) for s in _json(data_dir, "songs.json"))
        lessons = tuple(Lesson(**x) for x in _json(data_dir, "lessons.json"))
        turns = tuple(TurnInfo(**t) for t in _json(data_dir, "turns.json"))
        concerts = tuple(Concert(**c) for c in _json(data_dir, "concerts.json"))
        scenario = _json(data_dir, "scenario.json")
        source = pb["fan_milestones"]["source"]
        fans = tuple(FanMilestone(**m, source=source) for m in pb["fan_milestones"]["values"])
        facts = GCFacts(
            songs=songs,
            lessons=lessons,
            turns=turns,
            concerts=concerts,
            stat_caps=dict(scenario["stat_caps"]),
            token_caps=tuple(pb["token_caps"]["values"]),
            cadence={int(p): tuple(v) for p, v in pb["cadence"]["values"].items()},
            fan_milestones=fans,
        )
    except (ValidationError, TypeError, KeyError) as e:
        raise FactsError(f"fact files do not match their models: {e}") from e

    _check([t.turn for t in turns] == list(range(1, 79)), "turns: need exactly turns 1..78")
    _check(facts.concert_turns() == EXPECTED_CONCERTS, f"concerts: expected turns {EXPECTED_CONCERTS}")
    _check(facts.lessons_from() == EXPECTED_LESSONS_FROM, f"lessons: expected from turn {EXPECTED_LESSONS_FROM}")
    _check(facts.finale_race_turns() == EXPECTED_FINALE_RACES, f"finale races: expected {EXPECTED_FINALE_RACES}")
    _check(tuple(t.turn for t in turns if t.camp) == EXPECTED_CAMP, f"camp: expected turns {EXPECTED_CAMP}")
    _check(len(songs) == EXPECTED_SONG_COUNT, f"songs: expected {EXPECTED_SONG_COUNT}, got {len(songs)}")
    totals: Counter[str] = Counter()
    for s in songs:
        totals.update(s.cost)
    _check(dict(totals) == EXPECTED_SONG_TOTALS, f"song costs: expected {EXPECTED_SONG_TOTALS}, got {dict(totals)}")
    _check(facts.stat_caps == EXPECTED_STAT_CAPS, f"stat caps: expected {EXPECTED_STAT_CAPS}")
    _check(facts.token_caps == EXPECTED_TOKEN_CAPS, f"token caps: expected {EXPECTED_TOKEN_CAPS}")
    missing = [s.name for s in songs if s.period not in (1, 2, 3, 4)]
    _check(not missing, f"song period missing or outside 1..4 for: {missing}")
    return facts
