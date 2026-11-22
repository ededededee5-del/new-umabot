"""The readers the career policy uses (plan M4 Task 5), kept apart from the navigator's `Perception`.

A reader that isn't built yet is `not_built(name)`: it raises `Unsure`, so a flow that reaches it pauses with the
frame instead of guessing. Later tasks add fields whose default is `not_built(...)`, always at the end.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, NoReturn

from umabot.core.state import (
    CareerRank,
    ConcertTurn,
    EventRead,
    FacilityRead,
    Goal,
    LessonConfirmRead,
    LessonsRead,
    RaceListRead,
    SkillConfirmRead,
    SkillListRead,
    SkipQuick,
    TurnState,
)
from umabot.device.packets.turn import PacketTurn
from umabot.device.port import Frame
from umabot.navigation.dialogs import prompt_box
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.ocr.rapid import Ocr
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.career_rank import read_career_rank
from umabot.perception.readers.concert import read_concert_result
from umabot.perception.readers.event import read_choice_labels, read_event, read_skip_quick, read_title
from umabot.perception.readers.goal import parse_goal
from umabot.perception.readers.lessons import read_lesson_confirm, read_lessons
from umabot.perception.readers.race_list import read_banner_name, read_race_list
from umabot.perception.readers.recreation import RecreationPickerRead, read_recreation_picker
from umabot.perception.readers.skills import read_skill_confirm, read_skill_list
from umabot.perception.readers.training import read_facility, read_selected
from umabot.perception.readers.turn import GC_CONCERT_TURNS, read_turn
from umabot.policy.planner.retry import RetryOffer, parse_offer

if TYPE_CHECKING:
    from umabot.policy.scenarios.base import ScenarioPolicy


def not_built(name: str) -> Callable[..., NoReturn]:
    def reader(*args: object, **kwargs: object) -> NoReturn:
        raise Unsure(name, "reader not built yet")

    return reader


_NO_EVENT = not_built("event")
_NO_SKIP_QUICK = not_built("skip_quick")
# The Try Again button after a lost goal race (template cut from the first live frame, 2026-11-16). `try_again` finds it
# by this name and reads the offer's words; the race flow's `goal_retry` decides and confirms. Without the template in
# the library the reader sees nothing (`_no_try_again`), and the registry's `goal_failed` entry then pauses the bot.
TRY_AGAIN_TEMPLATE = "try_again_button"


def _no_try_again(frame: Frame) -> RetryOffer | None:
    return None


@dataclass(frozen=True)
class CareerReaders:
    turn_state: Callable[[Frame], TurnState]
    facility: Callable[[Frame, str | None], FacilityRead]  # (frame, the facility just selected)
    has: Callable[[Frame, str], bool]  # is this template on the frame?
    # the newest turn state from the game's packets (device/packets), or None: no packets, or a bad message
    packet_turn: Callable[[], PacketTurn | None] = lambda: None
    # the selected training's (facility, level) from its banner alone (raises Unsure): Train's check when that
    # facility's gains came from the packets (TrainScanFlow)
    selected: Callable[[Frame], tuple[str, int]] = field(default_factory=lambda: not_built("selected"))
    # --- M4.1 Task 11 ---
    race_list: Callable[[Frame], RaceListRead] = field(default_factory=lambda: not_built("race_list"))
    goal: Callable[[str], Goal] = parse_goal  # the turn screen's goal line (raises Unsure("goal"))
    event: Callable[[Frame], EventRead] = _NO_EVENT  # the event's title and each choice's effects (Task 10)
    skip_quick: Callable[[Frame], SkipQuick] = _NO_SKIP_QUICK  # the Skip / Quick toggles (Task 10)
    # each choice row's words, top to bottom (live 2026-11-14: menu events have no Effects panel)
    choice_labels: Callable[[Frame], tuple[str, ...]] = field(default_factory=lambda: not_built("choice_labels"))
    # M4.1 Task 12: concerts and the end of the career
    # concert_turn: the concert screen's title as a turn; concert_result: "great_success" | "success" (a measurement)
    concert_turn: Callable[[Frame], ConcertTurn] = field(default_factory=lambda: not_built("concert_turn"))
    concert_result: Callable[[Frame], str] = field(default_factory=lambda: not_built("concert_result"))
    career_rank: Callable[[Frame], CareerRank] = field(default_factory=lambda: not_built("career_rank"))
    # the race list's banner title (multi-line OCR, 3-6 s): read only when no Goal ribbon names the goal race
    race_name: Callable[[Frame], str] = field(default_factory=lambda: not_built("race_name"))
    # M4.2: the Lessons screen (points and three cards) and its Learn confirm (title and points left over)
    lessons: Callable[[Frame], LessonsRead] = field(default_factory=lambda: not_built("lessons"))
    lesson_confirm: Callable[[Frame], LessonConfirmRead] = field(default_factory=lambda: not_built("lesson_confirm"))
    # M4.3: the skill list (points, rows in view, scroll ends, Confirm lit) and its "Learn the above skills?" confirm
    skill_list: Callable[[Frame, int | None], SkillListRead] = field(default_factory=lambda: not_built("skill_list"))
    skill_confirm: Callable[[Frame], SkillConfirmRead] = field(default_factory=lambda: not_built("skill_confirm"))
    # the event's title alone (the banner): with `choice_labels`, what the overrides and the events database need when
    # the Effects panel can't be read
    event_title: Callable[[Frame], str] = field(default_factory=lambda: not_built("event_title"))
    # the lost-goal-race retry offer: None while no Try Again button is seen (always, until TRY_AGAIN_TEMPLATE exists)
    try_again: Callable[[Frame], RetryOffer | None] = _no_try_again
    # Recreation's partner picker: its friend rows (spent or not) and the trainee's row
    recreation_picker: Callable[[Frame], RecreationPickerRead] = field(
        default_factory=lambda: not_built("recreation_picker")
    )


def for_scenario(
    readers: CareerReaders,
    scenario: ScenarioPolicy,
    turn_reader: Callable[[Frame, tuple[int, ...]], TurnState],
) -> CareerReaders:
    """`readers` for a scenario other than Grand Concert (M8): its turn screen is read with its own concert turns (none:
    no concert box), and a screen it lists as unverified (no real frame yet) is Unsure, so the bot pauses and saves
    the frame instead of reading a layout nobody has seen. Grand Concert gets `readers` unchanged."""
    if reads_as_grand_concert(scenario):
        return readers
    unverified = scenario.unverified_screens
    name = scenario.name

    def facility(frame: Frame, expect: str | None) -> FacilityRead:
        if "training_preview" in unverified:
            raise Unsure("facility", f"the {name} training screen is unverified (no real frame yet): capture it")
        return readers.facility(frame, expect)

    return replace(readers, turn_state=scenario_turn_state(scenario, turn_reader), facility=facility)


def reads_as_grand_concert(scenario: ScenarioPolicy) -> bool:
    """The scenario's screens read like Grand Concert's (its concerts, nothing unverified): no reader changes."""
    return scenario.concert_turns() == GC_CONCERT_TURNS and not scenario.unverified_screens


def scenario_turn_state(
    scenario: ScenarioPolicy, turn_reader: Callable[[Frame, tuple[int, ...]], TurnState]
) -> Callable[[Frame], TurnState]:
    """The turn screen's reader for `scenario` (M8): Unsure while its turn screen is unverified, otherwise read with
    its concert turns (none: no concert box)."""
    concerts, name = scenario.concert_turns(), scenario.name
    unverified = "career_turn" in scenario.unverified_screens

    def turn_state(frame: Frame) -> TurnState:
        if unverified:
            raise Unsure("turn", f"the {name} turn screen is unverified (no real frame yet): capture it")
        return turn_reader(frame, concerts)

    return turn_state


def scenario_turn_reader(lib: TemplateLibrary, ocr: Ocr) -> Callable[[Frame, tuple[int, ...]], TurnState]:
    """The turn screen's reader with a scenario's concert turns (`for_scenario`)."""

    def read(frame: Frame, concert_turns: tuple[int, ...]) -> TurnState:
        try:
            return read_turn(frame, ocr, lib, concert_turns)
        except ValueError as e:  # pydantic's ValidationError: the read values are impossible together
            raise Unsure("turn", f"the turn screen read failed its checks: {e}") from e

    return read


def real_readers(lib: TemplateLibrary, ocr: Ocr) -> CareerReaders:
    def turn_state(frame: Frame) -> TurnState:
        try:
            return read_turn(frame, ocr, lib)
        except ValueError as e:  # pydantic's ValidationError: the read values are impossible together
            raise Unsure("turn", f"the turn screen read failed its checks: {e}") from e

    def facility(frame: Frame, expect: str | None) -> FacilityRead:
        try:
            return read_facility(frame, ocr, lib, expect)
        except ValueError as e:
            raise Unsure("facility", f"the training read failed its checks: {e}") from e

    def has(frame: Frame, name: str) -> bool:
        return lib.find(frame.image, name) is not None

    def race_list(frame: Frame) -> RaceListRead:
        try:
            return read_race_list(frame, ocr, lib)
        except ValueError as e:
            raise Unsure("race_list", f"the race list read failed its checks: {e}") from e

    def event(frame: Frame) -> EventRead:
        try:
            return read_event(frame, ocr, lib)
        except ValueError as e:  # pydantic's ValidationError
            raise Unsure("choices", f"the event read failed its checks: {e}") from e

    def skip_quick(frame: Frame) -> SkipQuick:
        return read_skip_quick(frame, lib)

    def choice_labels(frame: Frame) -> tuple[str, ...]:
        return read_choice_labels(frame, ocr, lib)

    def concert_turn(frame: Frame) -> ConcertTurn:
        try:
            return read_turn(frame, ocr, lib, screen="concert")
        except ValueError as e:
            raise Unsure("turn", f"the concert screen read failed its checks: {e}") from e

    def concert_result(frame: Frame) -> str:
        return read_concert_result(frame, lib)

    def career_rank(frame: Frame) -> CareerRank:
        try:
            return read_career_rank(frame, ocr, lib)
        except ValueError as e:
            raise Unsure("career_rank", f"the rank screen read failed its checks: {e}") from e

    def race_name(frame: Frame) -> str:
        return read_banner_name(frame, ocr)

    def lessons(frame: Frame) -> LessonsRead:
        try:
            return read_lessons(frame, ocr, lib)
        except ValueError as e:
            raise Unsure("lessons", f"the Lessons read failed its checks: {e}") from e

    def lesson_confirm(frame: Frame) -> LessonConfirmRead:
        try:
            return read_lesson_confirm(frame, ocr, lib)
        except ValueError as e:
            raise Unsure("lesson_confirm", f"the Learn confirm read failed its checks: {e}") from e

    def skill_list(frame: Frame, expect_points: int | None = None) -> SkillListRead:
        try:
            return read_skill_list(frame, ocr, lib, expect_points=expect_points)
        except ValueError as e:
            raise Unsure("skill_list", f"the skill list read failed its checks: {e}") from e

    def skill_confirm(frame: Frame) -> SkillConfirmRead:
        return read_skill_confirm(frame, ocr, lib)

    def event_title(frame: Frame) -> str:
        return read_title(frame, ocr, lib)

    def try_again(frame: Frame) -> RetryOffer | None:
        if TRY_AGAIN_TEMPLATE not in lib.meta:
            return None
        m = lib.find(frame.image, TRY_AGAIN_TEMPLATE)
        if m is None:
            return None
        # live 2026-11-16: "Use an alarm clock to give your trainee another chance?" sits 343 px above the button's
        # top; the line above the buttons is "You can try again N more time(s)." Both are read (a price shows there)
        question = (285, m.box[1] - 343, 530, 32)
        words = " ".join(ocr.read_text(frame.image, b) for b in (question, prompt_box(frame.image, lib)) if b)
        return parse_offer(words, try_again=True)

    def selected(frame: Frame) -> tuple[str, int]:
        return read_selected(frame, ocr)

    return CareerReaders(
        turn_state=turn_state,
        facility=facility,
        selected=selected,
        has=has,
        race_list=race_list,
        event=event,
        skip_quick=skip_quick,
        choice_labels=choice_labels,
        concert_turn=concert_turn,
        concert_result=concert_result,
        career_rank=career_rank,
        race_name=race_name,
        lessons=lessons,
        lesson_confirm=lesson_confirm,
        skill_list=skill_list,
        skill_confirm=skill_confirm,
        event_title=event_title,
        try_again=try_again,
        recreation_picker=lambda frame: read_recreation_picker(frame, lib),
    )
