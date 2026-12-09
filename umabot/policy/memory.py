"""Career memory (M4 spec 4.6): what the bot has done in this career that the screen can't show.

Persisted in the run DB's `memory` table, one row per save; the latest wins. Later tasks add fields, always with
defaults, so an older row still loads. The version is bumped only when a field's meaning changes.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

from umabot.core.state import FinalResult, Goal, LessonCard, TurnState
from umabot.telemetry.rundb import RunDb


class CareerMemory(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    version: Literal[1] = 1
    career_id: str
    trainee: str
    scenario: str
    turn: int | None = None
    trainings: int = 0
    rests_used: int = 0
    recreations_used: int = 0
    infirmary_used: int = 0
    infirmary_turn: int | None = None  # the turn of the latest confirmed Infirmary visit (once per turn: M4-INFIRMARY)
    races_run: int = 0
    event_defaults: int = 0
    finished: bool = False
    last_state: TurnState | None = None  # the latest turn screen read (a resume mid-turn needs it)
    goal: Goal | None = None  # the goal the latest turn screen showed (M4.1 Task 11)
    fans: int | None = None  # the trainee's fans as the race list last showed them
    goal_met: str | None = None  # `goal_label` of the fan goal the race list showed met
    # M4.1 Task 12: the end of the career
    final: FinalResult | None = None  # the Career Rank screen's result, once read
    great_successes: int = 0  # concerts whose result banner read GREAT SUCCESS (a measurement, never a decision input)
    # M4.2: Grand Concert lessons (measurements: Learns confirmed, and how many of them were songs)
    lessons_learned: int = 0
    songs_learned: int = 0
    # KB U2: songs and techniques learned toward the concert `period_concert` (planner/lessons.py period_counts)
    period_concert: int | None = None
    period_songs: int = 0
    period_techniques: int = 0
    # speed: the shop of the last Lessons visit that bought nothing, and the concert it led up to (flows/lessons.py
    # shop_can_buy): the next turn skips Lessons until the points can buy one of these cards or a concert has passed
    lesson_shop: tuple[LessonCard, ...] | None = None
    lesson_shop_concert: int | None = None
    # M4.3: skills. Learned this career (verified by the points' drop), the (turn, points) of the latest visit from the
    # turn screen (once per turn and points, old UmaBot `skills_checked`), and the points of the latest visit that
    # bought nothing (wait for 100 more before the next one, old `skills_nobuy_sp`)
    skills_bought: tuple[str, ...] = ()
    skills_checked: tuple[int, int] | None = None
    skills_nobuy_sp: int | None = None
    # CM23 C3 (owner 2026-12-09: record each career's legacy): from the game's packets, never the screen. The two
    # legacies' trained_chara ids (succession_trained_chara_id_1/2) and the latest aptitude grades (pink sparks
    # included), so the CM team picker scores the aptitude the veteran really has. Records only: no decision reads them.
    legacy_ids: tuple[int, int] | None = None
    aptitudes: dict[str, str] | None = None


class MemoryMismatch(ValueError):
    """The stored memory belongs to another trainee or scenario: pause before any input."""


class MemoryStore:
    def __init__(self, db: RunDb, career_id: str) -> None:
        self._db = db
        self._career_id = career_id
        self._memory: CareerMemory | None = None

    def open(self, trainee: str, scenario: str) -> CareerMemory:
        """Load the latest memory, or create and save a fresh one. Another trainee or scenario raises."""
        stored = self._db.load_memory(self._career_id)
        if stored is None:
            mem = CareerMemory(career_id=self._career_id, trainee=trainee, scenario=scenario)
            self._save(mem)
            return mem
        mem = CareerMemory.model_validate_json(stored)
        if (mem.trainee, mem.scenario) != (trainee, scenario):
            raise MemoryMismatch(
                f"career {self._career_id} is {mem.trainee!r} / {mem.scenario!r}, not {trainee!r} / {scenario!r}"
            )
        self._memory = mem
        return mem

    @property
    def memory(self) -> CareerMemory:
        if self._memory is None:
            raise RuntimeError("memory not opened")
        return self._memory

    def update(self, **changes: object) -> CareerMemory:
        """Validate, save and return the memory with `changes` applied."""
        mem = CareerMemory.model_validate({**self.memory.model_dump(), **changes})
        self._save(mem)
        return mem

    def bump(self, counter: str, by: int = 1) -> CareerMemory:
        current = getattr(self.memory, counter, None)
        if counter in ("trainee", "scenario", "career_id", "version") or not isinstance(current, int):
            raise ValueError(f"{counter!r} is not a counter")
        if isinstance(current, bool):
            raise ValueError(f"{counter!r} is not a counter")
        return self.update(**{counter: current + by})

    def _save(self, mem: CareerMemory) -> None:
        self._db.save_memory(self._career_id, mem.turn, mem.model_dump_json())
        self._memory = mem
