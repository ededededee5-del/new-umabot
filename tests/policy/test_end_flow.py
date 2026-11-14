"""Concerts and the end of the career (M4 Task 12): the concert flow, the result screens and the end flow.

The policy runs with fake readers on blank frames; the real readers are tested in tests/perception/test_career_rank.py.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

import numpy as np
import pytest

from tests.policy.states import turn_state
from umabot.core.config import ROOT, CareerConfig
from umabot.core.geometry import Rect, Viewport
from umabot.core.state import CareerRank, ConcertTurn, FacilityRead, FinalResult, TurnState
from umabot.device.port import Frame
from umabot.navigation.dialogs import DialogRegistry, DialogSpec
from umabot.navigation.graph import ScreenGraph
from umabot.navigation.navigator import Observation, PauseRequested
from umabot.perception.classify.screens import Screen, ScreenGuess
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.readers.base import Unsure
from umabot.policy.career import CareerPolicy
from umabot.policy.memory import CareerMemory, MemoryStore
from umabot.policy.readers import CareerReaders
from umabot.policy.scenarios import load_scenario
from umabot.policy.trainees.plan import load_plans
from umabot.policy.value.rating import RatingTables
from umabot.supervisor.bot import BotContext, Confirm, Do, Done, Hold
from umabot.telemetry.rundb import RunDb

LIB = TemplateLibrary(ROOT / "assets" / "templates")
GRAPH = ScreenGraph.load(ROOT / "config" / "graph.yaml", LIB.names())
REG = DialogRegistry.load(ROOT / "config" / "dialogs.yaml", LIB.names(), log=lambda s: None)
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))
PLAN = next(p for p in load_plans() if p.use)
LAST = turn_state(turn=78)
A_11416 = CareerRank(rank="A", rating=11416)


def obs(screen: Screen, dialog: DialogSpec | None = None) -> Observation:
    return Observation(Frame(np.zeros((1080, 1920, 3), np.uint8), 0.0, VP), ScreenGuess(screen, 1.0), dialog)


def ctx(career: str, turn: int = 23, opened: str | None = None, state: TurnState | None = None) -> BotContext:
    return BotContext(career, turn, None, opened, state=state)


def unsure(name: str) -> Callable[..., object]:
    def read(*args: object) -> object:
        raise Unsure(name, "unreadable")

    return read


def readers(
    has: Mapping[str, bool] | None = None,
    concert_turn: Callable[[Frame], ConcertTurn] | None = None,
    concert_result: Callable[[Frame], str] | None = None,
    career_rank: Callable[[Frame], CareerRank] | None = None,
) -> CareerReaders:
    def facility(f: Frame, expect: str | None) -> FacilityRead:
        raise Unsure("facility", "not used here")

    return CareerReaders(
        turn_state=lambda f: LAST,
        facility=facility,
        has=lambda f, name: (has or {}).get(name, False),
        concert_turn=concert_turn or (lambda f: ConcertTurn(year="junior", turn=24)),
        concert_result=concert_result or unsure("concert_result"),  # type: ignore[arg-type]
        career_rank=career_rank or (lambda f: A_11416),
    )


@pytest.fixture
def db(tmp_path: Path) -> RunDb:
    return RunDb(tmp_path / "umabot.sqlite")


class Setup:
    def __init__(self, tmp_path: Path, db: RunDb, *, shadow: bool = False, **kw: object) -> None:
        self.db = db
        self.career = db.open_career()
        self.logs: list[str] = []
        self.policy = CareerPolicy(
            load_scenario("grand_concert"),
            PLAN,
            readers(**kw),  # type: ignore[arg-type]
            db,
            CareerConfig(),
            GRAPH,
            tmp_path / "run",
            shadow=shadow,
            log=self.logs.append,
        )

    def memory(self) -> CareerMemory:
        return MemoryStore(self.db, self.career).open(PLAN.card, "grand_concert")

    def update(self, **changes: object) -> None:
        store = MemoryStore(self.db, self.career)
        store.open(PLAN.card, "grand_concert")
        store.update(**changes)

    def step(self, o: Observation, turn: int = 23, opened: str | None = None) -> object:
        return self.policy.next(o, ctx(self.career, turn, opened))


def dialog(did: str) -> DialogSpec:
    return REG.get(did)


# --- the concert -----------------------------------------------------------------------------------------------------


def test_concert_screen_starts_the_concert(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db, has={"concert_button": True})
    assert s.step(obs(Screen.CONCERT)) == Do("concert_start")
    rows = db.decisions(s.career)
    assert [(r.turn, r.layer, r.chosen) for r in rows] == [(24, "gate", "concert")]  # the concert's own turn, logged


def test_the_concert_decision_is_logged_once_per_concert(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db, has={"concert_button": True})
    s.step(obs(Screen.CONCERT))
    s.step(obs(Screen.CONCERT))
    assert len(db.decisions(s.career)) == 1


def test_finale_uses_grand_concert_start(tmp_path: Path, db: RunDb) -> None:  # golden-c 8303e288a55a
    s = Setup(
        tmp_path,
        db,
        has={"grand_concert_button": True},
        concert_turn=lambda f: ConcertTurn(year="senior", turn=72),
    )
    assert s.step(obs(Screen.CONCERT)) == Do("grand_concert_start")


def test_concert_screen_with_no_button_pauses(tmp_path: Path, db: RunDb) -> None:
    with pytest.raises(PauseRequested, match="none of grand_concert_start, concert_start"):
        Setup(tmp_path, db).step(obs(Screen.CONCERT))


def test_concert_screen_off_the_turn_map_pauses(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db, has={"concert_button": True}, concert_turn=lambda f: ConcertTurn(year="classic", turn=30))
    with pytest.raises(PauseRequested, match="turn map") as e:
        s.step(obs(Screen.CONCERT))
    assert e.value.frame is not None and e.value.frame.exists()


def test_unreadable_concert_screen_pauses(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db, has={"concert_button": True}, concert_turn=unsure("turn"))  # type: ignore[arg-type]
    with pytest.raises(PauseRequested, match="concert screen"):
        s.step(obs(Screen.CONCERT))


def test_concert_start_dialog_is_confirmed(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    assert s.step(obs(Screen.DIALOG, dialog("concert_start")), opened="concert_start") == Confirm()


def test_live_concert_is_fast_forwarded(tmp_path: Path, db: RunDb) -> None:
    assert Setup(tmp_path, db).step(obs(Screen.CONCERT_LIVE)) == Do("concert_ff")


# --- the result screens -----------------------------------------------------------------------------------------------


def test_result_goes_next_with_the_button_that_is_there(tmp_path: Path, db: RunDb) -> None:
    assert Setup(tmp_path, db, has={"next_button": True}).step(obs(Screen.RESULT)) == Do("result_next")
    assert Setup(tmp_path, db, has={"next_chibi": True}).step(obs(Screen.RESULT)) == Do("result_next_chibi")
    with pytest.raises(PauseRequested, match="none of result_next"):
        Setup(tmp_path, db).step(obs(Screen.RESULT))


def test_great_success_is_counted_once(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db, has={"concert_button": True, "next_button": True}, concert_result=lambda f: "great_success")
    s.step(obs(Screen.CONCERT))
    s.step(obs(Screen.CONCERT_LIVE))
    assert s.step(obs(Screen.RESULT)) == Do("result_next")
    assert s.step(obs(Screen.RESULT)) == Do("result_next")  # the banner is still up when the game looks again
    assert s.memory().great_successes == 1


def test_a_plain_success_is_not_a_great_success(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db, has={"concert_button": True, "next_button": True}, concert_result=lambda f: "success")
    s.step(obs(Screen.CONCERT))
    assert s.step(obs(Screen.RESULT)) == Do("result_next")
    assert s.memory().great_successes == 0


def test_concert_result_unsure_only_logs(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db, has={"concert_button": True, "next_button": True})  # concert_result raises Unsure
    s.step(obs(Screen.CONCERT))
    assert s.step(obs(Screen.RESULT)) == Do("result_next")  # never a pause
    assert any("concert result" in line and "unreadable" in line for line in s.logs)
    assert s.memory().great_successes == 0


def test_a_race_result_is_not_read_as_a_concert_result(tmp_path: Path, db: RunDb) -> None:
    def boom(f: Frame) -> str:
        raise AssertionError("no concert is under way")

    s = Setup(tmp_path, db, has={"next_chibi": True}, concert_result=boom)
    assert s.step(obs(Screen.RESULT)) == Do("result_next_chibi")


# --- the end of the career -------------------------------------------------------------------------------------------


def test_career_complete_taps_complete_career_and_logs_the_gate(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    assert s.step(obs(Screen.CAREER_COMPLETE), turn=78) == Do("complete_career")
    assert s.step(obs(Screen.CAREER_COMPLETE), turn=78) == Do("complete_career")
    rows = db.decisions(s.career)
    assert [(r.layer, r.rules, r.chosen) for r in rows] == [("gate", ["GC-END-03"], "complete_career")]


END_BUTTONS = {"end_lessons_button": True, "end_skills_button": True}  # dev-d a46490c89878: both show


def test_career_complete_spends_lessons_then_skills_then_finishes(tmp_path: Path, db: RunDb) -> None:
    # Adapted from the old UmaBot's _career_end (uma_ref/own/umabot @ 68f5fb9, decide/dialogs.py): points left at Finish
    # are lost, so Lessons first (techniques also give skill points), then Skills, then Complete Career.
    s = Setup(tmp_path, db, has=END_BUTTONS)
    assert s.step(obs(Screen.CAREER_COMPLETE), turn=78) == Do("career_complete_lessons")
    assert s.step(obs(Screen.CAREER_COMPLETE), turn=78) == Do("career_complete_skills")  # back from Lessons
    assert s.step(obs(Screen.CAREER_COMPLETE), turn=78) == Do("complete_career")  # back from Skills
    assert s.step(obs(Screen.CAREER_COMPLETE), turn=78) == Do("complete_career")  # each opened once only
    rows = db.decisions(s.career)
    assert [(r.layer, r.chosen) for r in rows] == [("gate", "lessons"), ("gate", "skills"), ("gate", "complete_career")]
    assert rows[-1].inputs == {"lessons": "visited", "skills": "visited"}


def test_the_skill_list_at_the_end_backs_out_until_a_skills_flow_is_wired(tmp_path: Path, db: RunDb) -> None:
    # The skills call site: the end flow opens Skills; the skill list's flow decides what to buy. Today that flow is
    # BackFlow (no skills are bought yet), so the list backs straight out to Career complete (graph: back_skills).
    s = Setup(tmp_path, db, has=END_BUTTONS)
    s.step(obs(Screen.CAREER_COMPLETE), turn=78)
    assert s.step(obs(Screen.CAREER_COMPLETE), turn=78) == Do("career_complete_skills")
    assert s.step(obs(Screen.SKILL_LIST), turn=78) == Do("back_skills")
    assert Screen.CAREER_COMPLETE in GRAPH.edge("back_skills").dst


def test_career_complete_without_the_buttons_just_finishes(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    assert s.step(obs(Screen.CAREER_COMPLETE), turn=78) == Do("complete_career")
    inputs = db.decisions(s.career)[-1].inputs
    assert inputs == {"lessons": "no end_lessons_button on screen", "skills": "no end_skills_button on screen"}


def test_the_end_never_rerolls_sparks(tmp_path: Path, db: RunDb) -> None:
    # The career ends at the Career Rank screen: the Sparks screen (Reroll Sparks costs TP; Confirm keeps them) and the
    # Epithet dialog have no detection yet, so the flow is Done before them and nothing there is ever tapped.
    assert not any("reroll" in e.id or "spark" in e.id for e in GRAPH.edges)
    s = Setup(tmp_path, db)
    s.update(last_state=LAST, finished=True)
    assert s.step(obs(Screen.RESULT), turn=78) == Done()


def test_end_flow_reads_rank_ends_career_and_is_done(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    s.update(last_state=LAST)
    assert s.step(obs(Screen.CAREER_COMPLETE), turn=78) == Do("complete_career")
    assert s.step(obs(Screen.DIALOG, dialog("complete_career_confirm")), 78, "complete_career_confirm") == Confirm()
    assert s.memory().finished
    assert db.current_career() == s.career  # not ended yet
    assert s.step(obs(Screen.RESULT), turn=78) == Done()
    assert db.current_career() is None  # ended
    final = s.memory().final
    assert final is not None and (final.rank, final.rating) == ("A", 11416) and final.stats == LAST.stats
    assert db.decisions(s.career)[-1].chosen == "done"


def test_residual_logged(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    s.update(last_state=LAST, finished=True)
    assert s.step(obs(Screen.RESULT), turn=78) == Done()
    score = RatingTables.load().stat_score(LAST.stats)
    final = s.memory().final
    assert final is not None and (final.stat_score, final.residual) == (score, 11416 - score)
    row = db.decisions(s.career)[-1]
    assert (row.layer, row.chosen, row.rules) == ("gate", "done", ["GC-END-03"])
    assert row.inputs["residual"] == 11416 - score and row.inputs["rating"] == 11416 and row.inputs["rank"] == "A"
    assert any(f"residual {11416 - score}" in line for line in s.logs)


def test_unreadable_rank_holds_three_times_then_pauses(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db, career_rank=unsure("career_rank"))  # type: ignore[arg-type]
    s.update(last_state=LAST, finished=True)
    assert [s.step(obs(Screen.RESULT), turn=78) for _ in range(3)] == [Hold(1.0)] * 3
    with pytest.raises(PauseRequested, match="career rank") as e:
        s.step(obs(Screen.RESULT), turn=78)
    assert e.value.frame is not None and e.value.frame.exists()
    assert db.current_career() == s.career and s.memory().final is None  # nothing was ended or written


def test_a_finished_career_without_its_last_turn_pauses(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    s.update(finished=True)  # no last_state: the stats for the residual are unknown
    with pytest.raises(PauseRequested, match="last turn"):
        s.step(obs(Screen.RESULT), turn=78)


def test_shadow_mode_does_not_end_the_career_row(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db, shadow=True)
    s.update(last_state=LAST, finished=True)
    assert s.step(obs(Screen.RESULT), turn=78) == Done()
    assert db.current_career() == s.career
    assert db.decisions(s.career)[-1].shadow


def test_a_result_before_the_finish_is_still_just_next(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db, has={"next_button": True})
    s.update(last_state=LAST)
    assert s.step(obs(Screen.RESULT), turn=78) == Do("result_next")
    assert s.memory().final is None


def test_memory_keeps_the_final_result_and_loads_an_older_row(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    store = MemoryStore(db, career)
    store.open(PLAN.card, "grand_concert")
    store.update(
        great_successes=2, final=FinalResult(rank="A", rating=11416, stats=LAST.stats, stat_score=1, residual=2)
    )
    again = MemoryStore(db, career).open(PLAN.card, "grand_concert")
    assert again.great_successes == 2 and again.final is not None and again.final.residual == 2
    old = CareerMemory(career_id="c", trainee="t", scenario="s").model_dump(exclude={"final", "great_successes"})
    assert CareerMemory.model_validate(old).final is None  # a row saved before this task still loads
