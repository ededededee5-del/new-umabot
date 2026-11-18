"""Grand Concert lessons (M4.2): LessonsFlow on the Lessons screen and its Learn confirm, and the three places that
open Lessons (the turn screen, the concert screen, Career complete).

The policy runs with fake readers on blank frames; the real readers are tested in
tests/perception/test_lessons_reader.py, on recorded frames.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

import numpy as np
import pytest

from tests.policy.states import turn_state
from umabot.core.config import ROOT, CareerConfig
from umabot.core.geometry import Rect, Viewport
from umabot.core.state import (
    PERF,
    ConcertTurn,
    FacilityRead,
    LessonCard,
    LessonConfirmRead,
    LessonKind,
    LessonsRead,
    TurnState,
)
from umabot.device.port import Frame
from umabot.navigation.dialogs import DialogRegistry, DialogSpec
from umabot.navigation.graph import ScreenGraph
from umabot.navigation.navigator import Observation, PauseRequested
from umabot.perception.classify.screens import Screen, ScreenGuess
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.readers.base import Unsure
from umabot.policy.career import CareerPolicy
from umabot.policy.flows.lessons import MAX_LEARNS_PER_TURN, MAX_UNSURE
from umabot.policy.memory import CareerMemory, MemoryStore
from umabot.policy.readers import CareerReaders
from umabot.policy.scenarios import load_scenario
from umabot.policy.trainees.plan import load_plans
from umabot.supervisor.bot import BotContext, Cancel, Confirm, Do, Hold, Step
from umabot.telemetry.rundb import RunDb

LIB = TemplateLibrary(ROOT / "assets" / "templates")
GRAPH = ScreenGraph.load(ROOT / "config" / "graph.yaml", LIB.names())
REG = DialogRegistry.load(ROOT / "config" / "dialogs.yaml", LIB.names(), log=lambda s: None)
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))
PLAN = next(p for p in load_plans() if p.use)
CONFIRM = REG.get("lesson_confirm")


def pts(da: int, pa: int, vo: int, vi: int, co: int) -> dict[str, int]:
    return dict(zip(PERF, (da, pa, vo, vi, co), strict=True))


def card(
    index: int, name: str, effect: str, learnable: bool = True, kind: LessonKind = "stat", **cost: int
) -> LessonCard:
    return LessonCard(
        index=index,
        name=name,
        kind=kind,
        effect=effect,
        cost={t: cost.get(t, 0) for t in PERF},
        learnable=learnable,
    )


# dev-d 54bb0aba32e1 as the reader returns it (tests/perception/test_lessons_reader.py)
POINTS = pts(142, 118, 147, 174, 144)
SCREEN = LessonsRead(
    points=POINTS,
    cards=(
        card(1, "Dance Step Advanced Class", "Speed+12", da=24),
        card(2, "Facial-Slimming Massage", "Energy +20", kind="energy", da=25),
        card(3, "Composure Training Advanced Class", "Wit+12", co=24),
    ),
)
AFTER = pts(118, 118, 147, 174, 144)  # Dance Step Advanced Class learned (24 Dance)
NOTHING = LessonsRead(
    points=pts(5, 5, 5, 5, 5),
    cards=(
        card(1, "Dance Step Advanced Class", "Speed+12", learnable=False, da=24),
        card(2, "Facial-Slimming Massage", "Energy +20", learnable=False, kind="energy", da=25),
        card(3, "Composure Training Advanced Class", "Wit+12", learnable=False, co=24),
    ),
)
SONGS = LessonsRead(
    points=POINTS,
    cards=(
        card(1, "Dance Step Advanced Class", "Speed+12", da=24),
        card(2, "Ring Ring Diary", "Training Stamina Gain +1", kind="song", pa=21, vi=21),
        card(3, "Composure Training Advanced Class", "Wit+12", co=24),
    ),
)


class Screens:
    """What the fake readers return; a test changes these between steps."""

    def __init__(self) -> None:
        self.lessons: LessonsRead | Exception = SCREEN
        self.confirm: LessonConfirmRead | Exception = LessonConfirmRead(
            name="Dance Step Advanced Class", points_left=AFTER
        )

    def read_lessons(self, f: Frame) -> LessonsRead:
        if isinstance(self.lessons, Exception):
            raise self.lessons
        return self.lessons

    def read_confirm(self, f: Frame) -> LessonConfirmRead:
        if isinstance(self.confirm, Exception):
            raise self.confirm
        return self.confirm


def obs(screen: Screen, dialog: DialogSpec | None = None) -> Observation:
    return Observation(Frame(np.zeros((1080, 1920, 3), np.uint8), 0.0, VP), ScreenGuess(screen, 1.0), dialog)


@pytest.fixture
def db(tmp_path: Path) -> RunDb:
    return RunDb(tmp_path / "umabot.sqlite")


class Setup:
    def __init__(
        self,
        tmp_path: Path,
        db: RunDb,
        has: Mapping[str, bool] | None = None,
        state: TurnState | None = None,
        concert_turn: Callable[[Frame], ConcertTurn] | None = None,
    ) -> None:
        self.db = db
        self.career = db.open_career()
        self.screens = Screens()
        self.has = dict(has or {})
        self.state = state or turn_state(turn=10)

        def facility(f: Frame, expect: str | None) -> FacilityRead:
            raise Unsure("facility", "not used here")

        readers = CareerReaders(
            turn_state=lambda f: self.state,
            facility=facility,
            has=lambda f, name: self.has.get(name, False),
            concert_turn=concert_turn or (lambda f: ConcertTurn(year="junior", turn=24)),
            lessons=self.screens.read_lessons,
            lesson_confirm=self.screens.read_confirm,
        )
        self.policy = CareerPolicy(
            load_scenario("grand_concert"),
            PLAN,
            readers,
            db,
            CareerConfig(),
            GRAPH,
            tmp_path / "run",
            log=lambda s: None,
        )

    def memory(self) -> CareerMemory:
        return MemoryStore(self.db, self.career).open(PLAN.card, "grand_concert")

    def step(self, o: Observation, turn: int = 10, state: TurnState | None = None, opened: str | None = None) -> Step:
        return self.policy.next(o, BotContext(self.career, turn, None, opened, state=state))

    def lessons(self, turn: int = 10) -> Step:
        return self.step(obs(Screen.LESSONS), turn)

    def confirm(self, turn: int = 10) -> Step:
        return self.step(obs(Screen.DIALOG, CONFIRM), turn, opened="lesson_confirm")


# --- the Lessons screen ----------------------------------------------------------------------------------------------


def test_lessons_picks_the_best_learnable_card(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    assert s.lessons() == Do("pick_lesson_1")  # Speed +12 beats Wit +12 and the energy lesson
    rows = db.decisions(s.career)
    assert [(r.layer, r.chosen, r.screen) for r in rows] == [("planner", "lesson:Dance Step Advanced Class", "lessons")]
    assert rows[0].inputs["points"] == POINTS


def test_a_song_is_picked_before_techniques(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    s.screens.lessons = SONGS
    assert s.lessons() == Do("pick_lesson_2")


def test_nothing_learnable_backs_out(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    s.screens.lessons = NOTHING
    assert s.lessons() == Do("back_lessons")
    assert [r.chosen for r in db.decisions(s.career)] == ["lessons_done"]


def test_an_energy_lesson_waits_while_energy_is_high(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    s.screens.lessons = LessonsRead(
        points=POINTS,
        cards=(
            card(1, "Dance Step Advanced Class", "Speed+12", learnable=False, da=200),
            card(2, "Facial-Slimming Massage", "Energy +20", kind="energy", da=25),
            card(3, "Composure Training Advanced Class", "Wit+12", learnable=False, co=200),
        ),
    )
    store = MemoryStore(db, s.career)
    store.open(PLAN.card, "grand_concert")
    store.update(last_state=turn_state(turn=10, energy=90))
    assert s.lessons() == Do("back_lessons")  # energy 90 on turn 10: the massage waits
    s2 = Setup(tmp_path / "b", RunDb(tmp_path / "b.sqlite"))
    s2.screens.lessons = s.screens.lessons
    assert s2.lessons() == Do("pick_lesson_2")  # no turn screen read yet: nothing to hold for


def test_an_unreadable_lessons_screen_holds_then_pauses(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    s.screens.lessons = Unsure("lessons", "the cards are not settled")
    for _ in range(MAX_UNSURE):
        assert isinstance(s.lessons(), Hold)
    with pytest.raises(PauseRequested, match="Lessons screen could not be read") as e:
        s.lessons()
    assert e.value.frame is not None and e.value.frame.exists()


# --- the Learn confirm ----------------------------------------------------------------------------------------------


def test_the_confirm_of_the_picked_card_is_confirmed(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    assert s.lessons() == Do("pick_lesson_1")
    assert s.confirm() == Confirm()
    assert s.memory().lessons_learned == 0  # counted once the Lessons screen shows the totals fell
    s.screens.lessons = LessonsRead(points=AFTER, cards=SCREEN.cards)
    s.lessons()
    mem = s.memory()
    assert (mem.lessons_learned, mem.songs_learned) == (1, 0)


def test_a_song_learned_is_counted(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    s.screens.lessons = SONGS
    left = pts(142, 97, 147, 153, 144)
    s.screens.confirm = LessonConfirmRead(name="Ring Ring Diary", points_left=left)
    s.lessons()
    assert s.confirm() == Confirm()
    s.screens.lessons = LessonsRead(points=left, cards=NOTHING.cards)
    assert s.lessons() == Do("back_lessons")
    assert (s.memory().lessons_learned, s.memory().songs_learned) == (1, 1)


@pytest.mark.parametrize(
    ("confirm", "why"),
    [
        (LessonConfirmRead(name="Makeup Advanced Class", points_left=AFTER), "names Makeup Advanced Class"),
        (LessonConfirmRead(name="Dance Step Advanced Class", points_left=POINTS), "points left over"),
        (Unsure("lesson_confirm", "title read '' with score 0.00"), "could not be read"),
    ],
)
def test_a_confirm_that_does_not_add_up_is_cancelled_then_pauses(
    tmp_path: Path, db: RunDb, confirm: LessonConfirmRead | Exception, why: str
) -> None:
    s = Setup(tmp_path, db)
    s.lessons()
    s.screens.confirm = confirm
    assert s.confirm() == Cancel()
    with pytest.raises(PauseRequested, match=why):
        s.lessons()  # back on the Lessons screen after the Cancel: stop with the frame
    assert s.memory().lessons_learned == 0


def test_a_confirm_showing_carats_is_cancelled_then_pauses(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    s.lessons()
    s.has["carat_icon"] = True
    assert s.confirm() == Cancel()
    with pytest.raises(PauseRequested, match="carat"):
        s.lessons()


def test_a_confirm_nobody_picked_is_cancelled_then_pauses(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    assert s.confirm() == Cancel()  # e.g. a resumed run that finds the confirm open
    with pytest.raises(PauseRequested, match="no card was picked"):
        s.lessons()


def test_the_totals_must_fall_by_the_cost_after_a_learn(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    s.lessons()
    s.confirm()
    s.screens.lessons = SCREEN  # still the old totals: the screen may be catching up
    for _ in range(MAX_UNSURE):
        assert isinstance(s.lessons(), Hold)
    with pytest.raises(PauseRequested, match="after learning Dance Step Advanced Class"):
        s.lessons()


def test_the_next_pick_follows_a_learn_that_added_up(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    s.lessons()
    s.confirm()
    s.screens.lessons = LessonsRead(points=AFTER, cards=SCREEN.cards)
    assert s.lessons() == Do("pick_lesson_3")  # Dance (118) is now the scarcest type: Wit +12 leads


def test_too_many_learns_in_one_turn_pause(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    cheap = (card(1, "Dance Step Basics", "Speed+5", da=1), *NOTHING.cards[1:])  # a made-up 1-point lesson
    points = pts(300, 300, 300, 300, 300)
    for _ in range(MAX_LEARNS_PER_TURN):
        s.screens.lessons = LessonsRead(points=points, cards=cheap)
        assert s.lessons() == Do("pick_lesson_1")
        points = {**points, "da": points["da"] - 1}
        s.screens.confirm = LessonConfirmRead(name="Dance Step Basics", points_left=points)
        assert s.confirm() == Confirm()
    s.screens.lessons = LessonsRead(points=points, cards=cheap)
    with pytest.raises(PauseRequested, match="learns on turn 10"):
        s.lessons()


# --- where Lessons is opened from ------------------------------------------------------------------------------------


def test_the_turn_screen_opens_lessons_once_a_turn(tmp_path: Path, db: RunDb) -> None:
    st = turn_state(turn=10, performance=pts(10, 0, 0, 0, 0))  # Dance Step Basics costs 10 Dance
    s = Setup(tmp_path, db, state=st)
    assert s.step(obs(Screen.CAREER_TURN), 10, st) == Do("open_lessons")
    assert [(r.layer, r.chosen) for r in db.decisions(s.career)] == [("gate", "lessons")]
    assert s.step(obs(Screen.CAREER_TURN), 10, st) == Do("open_training")  # back from Lessons: the turn goes on
    assert s.step(obs(Screen.CAREER_TURN), 11, turn_state(turn=11, performance=pts(10, 0, 0, 0, 0))) == Do(
        "open_lessons"
    )


def test_the_turn_screen_skips_lessons_it_cannot_afford(tmp_path: Path, db: RunDb) -> None:
    st = turn_state(turn=10, performance=pts(7, 7, 7, 7, 7))  # the cheapest lessons cost 8 (Rhythm Basics, ...)
    s = Setup(tmp_path, db, state=st)
    assert s.step(obs(Screen.CAREER_TURN), 10, st) == Do("open_training")


def test_the_turn_screen_has_no_lessons_before_they_open(tmp_path: Path, db: RunDb) -> None:
    st = turn_state(turn=3)  # lessons open on turn 5
    s = Setup(tmp_path, db, state=st)
    assert s.step(obs(Screen.CAREER_TURN), 3, st) == Do("open_training")


def test_the_concert_screen_opens_lessons_first(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db, has={"concert_button": True, "concert_lessons": True})
    assert s.step(obs(Screen.CONCERT), 24) == Do("concert_lessons")
    assert s.step(obs(Screen.CONCERT), 24) == Do("concert_start")  # back from Lessons
    rows = db.decisions(s.career)
    assert [(r.layer, r.chosen) for r in rows] == [("gate", "lessons"), ("gate", "concert")]


def test_career_complete_opens_lessons_before_finishing(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db, has={"end_lessons_button": True})
    assert s.step(obs(Screen.CAREER_COMPLETE), 78) == Do("career_complete_lessons")
    assert s.step(obs(Screen.CAREER_COMPLETE), 78) == Do("complete_career")


# --- the real readers on recorded frames (slow: OCR) -----------------------------------------------------------------

READERS_FIX = ROOT / "tests" / "fixtures" / "readers"


def recorded(rel: str) -> Frame:
    import cv2

    img = cv2.imread(str(READERS_FIX / rel))
    assert img is not None, rel
    return Frame(img, 0.0, VP)


class RealSetup(Setup):
    def __init__(self, tmp_path: Path, db: RunDb) -> None:
        super().__init__(tmp_path, db)
        from umabot.perception.ocr.rapid import Ocr
        from umabot.policy.readers import real_readers

        self.policy.readers = real_readers(LIB, Ocr())

    def look(self, rel: str, screen: Screen, dialog: DialogSpec | None = None) -> Step:
        o = Observation(recorded(rel), ScreenGuess(screen, 1.0), dialog)
        return self.policy.next(o, BotContext(self.career, 45, None, "lesson_confirm" if dialog else None))


@pytest.mark.slow
def test_a_recorded_song_purchase_is_picked_and_confirmed(tmp_path: Path, db: RunDb) -> None:
    # golden-b turn 45: Lessons 0223f81048b4 (Run for Our Dream! and Believe in Miracles! learnable) -> the owner
    # learned Run for Our Dream! (confirm 249212447a04: 54 14 86 70 69 left), which is also this pick
    s = RealSetup(tmp_path, db)
    assert s.look("lessons/golden-b-0223f81048b4.png", Screen.LESSONS) == Do("pick_lesson_1")
    assert s.look("lesson_confirm/golden-b-249212447a04.png", Screen.DIALOG, CONFIRM) == Confirm()


@pytest.mark.slow
def test_a_recorded_confirm_for_another_card_is_cancelled(tmp_path: Path, db: RunDb) -> None:
    # dev-d: on Lessons 54bb0aba32e1 the pick is Dance Step Advanced Class (card 1), but the recorded confirm after it
    # is the owner's Composure Training Advanced Class (card 3): its title and points left both disagree
    s = RealSetup(tmp_path, db)
    assert s.look("lessons/dev-d-54bb0aba32e1.png", Screen.LESSONS) == Do("pick_lesson_1")
    assert s.look("lesson_confirm/dev-d-eadb6e7e45e8.png", Screen.DIALOG, CONFIRM) == Cancel()
    with pytest.raises(PauseRequested, match="Composure Training Advanced Class"):
        s.look("lessons/dev-d-c8b3def58c13.png", Screen.LESSONS)


def test_a_verified_learn_counts_toward_the_next_concerts_period(tmp_path: Path, db: RunDb) -> None:
    # KB U2: the song planner's period counts (memory period_concert / period_songs / period_techniques)
    s = Setup(tmp_path, db)
    s.screens.lessons = SONGS
    left = pts(142, 97, 147, 153, 144)
    s.screens.confirm = LessonConfirmRead(name="Ring Ring Diary", points_left=left)
    s.lessons()
    s.confirm()
    s.screens.lessons = LessonsRead(points=left, cards=NOTHING.cards)
    s.lessons()
    m = s.memory()
    assert (m.period_concert, m.period_songs, m.period_techniques) == (24, 1, 0)  # turn 10: the concert at 24


# --- speed: a Lessons visit that can't buy anything is skipped (owner 2026-11-17; Kitasan: 38 of 59 visits empty) -----


def test_an_empty_visit_remembers_the_shop(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    s.screens.lessons = NOTHING
    s.lessons()
    m = s.memory()
    assert m.lesson_shop == NOTHING.cards and m.lesson_shop_concert == 24  # turn 10: the concert at 24


def test_shop_can_buy() -> None:
    from umabot.policy.flows.lessons import shop_can_buy

    cards = NOTHING.cards
    dear = {t: max(c.cost[t] for c in cards) for t in PERF}
    poor = dict.fromkeys(PERF, 0)
    assert shop_can_buy(cards, 24, 24, poor) is False  # same shop, still too poor: skip the visit
    assert shop_can_buy(cards, 24, 24, dear) is True  # the points now cover a remembered card
    assert shop_can_buy(cards, 24, 36, poor) is True  # a concert since: the shop may have changed
    assert shop_can_buy(None, None, 24, poor) is True  # nothing remembered: look
