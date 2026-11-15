"""Recreation's partner picker through the career policy: a row is taken only for a Recreation decision, the confirm it
opens is the usual recreation_confirm, and a picker that won't go away pauses."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from tests.policy.states import turn_state
from tests.policy.test_turn_flow import GRAPH, PLAN, dialog, obs
from tests.supervisor.test_bot import WALL0
from umabot.core.config import CareerConfig
from umabot.core.state import Mood
from umabot.device.port import Frame
from umabot.navigation.navigator import PauseRequested
from umabot.perception.classify.screens import Screen
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.recreation import PartnerRow, RecreationPickerRead
from umabot.policy.career import CareerPolicy
from umabot.policy.memory import MemoryStore
from umabot.policy.planner.recreation import MAX_ROW_TAPS, PARTNER_RULE, TRAINEE_RULE
from umabot.policy.readers import CareerReaders
from umabot.policy.scenarios import load_scenario
from umabot.supervisor.bot import BotContext, Confirm, Do, Hold
from umabot.telemetry.rundb import RunDb

KITASAN = RecreationPickerRead(partners=(PartnerRow(1, False), PartnerRow(2, False)), trainee=3)  # golden-e
SPENT = RecreationPickerRead(partners=(PartnerRow(1, True),), trainee=2)  # AkiraVD light_hello_complete
BAD_MOOD = turn_state(turn=8, mood=Mood.BAD)  # the Grand Concert gates choose Recreation


@pytest.fixture
def db(tmp_path: Path) -> RunDb:
    return RunDb(tmp_path / "umabot.sqlite", clock=lambda: WALL0)


def policy(tmp_path: Path, db: RunDb, picker: Callable[[Frame], RecreationPickerRead]) -> CareerPolicy:
    readers = CareerReaders(
        turn_state=lambda f: BAD_MOOD,
        facility=lambda f, e: (_ for _ in ()).throw(Unsure("facility")),
        has=lambda f, n: False,
        recreation_picker=picker,
    )
    return CareerPolicy(
        load_scenario("grand_concert"), PLAN, readers, db, CareerConfig(), GRAPH, tmp_path / "run", log=lambda s: None
    )


def ctx(career: str, turn: int = 8, state: object = None) -> BotContext:
    return BotContext(career, turn, None, None, state=state)  # type: ignore[arg-type]


def decided(p: CareerPolicy, career: str) -> None:
    assert p.next(obs(Screen.CAREER_TURN), ctx(career, 8, BAD_MOOD)) == Do("recreation")


def test_a_recreation_decision_takes_the_first_friend_row_then_confirms(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = policy(tmp_path, db, lambda f: KITASAN)
    decided(p, career)
    assert p.next(obs(Screen.RECREATION_PICKER), ctx(career)) == Do("recreation_row_1")
    assert db.decisions(career)[-1].rules == [PARTNER_RULE]
    assert p.next(obs(Screen.DIALOG, dialog("recreation_confirm")), ctx(career)) == Confirm()
    assert MemoryStore(db, career).open(PLAN.card, "grand_concert").recreations_used == 1


def test_a_spent_chain_takes_the_trainee_row(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = policy(tmp_path, db, lambda f: SPENT)
    decided(p, career)
    assert p.next(obs(Screen.RECREATION_PICKER), ctx(career)) == Do("recreation_row_2")
    assert db.decisions(career)[-1].rules == [TRAINEE_RULE]


def test_a_row_that_does_not_answer_is_given_up_then_the_picker_pauses(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = policy(tmp_path, db, lambda f: SPENT)
    decided(p, career)
    for _ in range(MAX_ROW_TAPS):
        assert p.next(obs(Screen.RECREATION_PICKER), ctx(career)) == Do("recreation_row_2")
    with pytest.raises(PauseRequested, match="picker"):
        p.next(obs(Screen.RECREATION_PICKER), ctx(career))


def test_without_a_recreation_decision_the_picker_is_cancelled(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = policy(tmp_path, db, lambda f: KITASAN)
    assert p.next(obs(Screen.RECREATION_PICKER), ctx(career)) == Do("recreation_picker_cancel")


def test_an_unreadable_picker_waits_then_pauses(tmp_path: Path, db: RunDb) -> None:
    def unsure(f: Frame) -> RecreationPickerRead:
        raise Unsure("recreation_picker", "rows off their slots")

    career = db.open_career()
    p = policy(tmp_path, db, unsure)
    decided(p, career)
    assert isinstance(p.next(obs(Screen.RECREATION_PICKER), ctx(career)), Hold)
    assert isinstance(p.next(obs(Screen.RECREATION_PICKER), ctx(career)), Hold)
    with pytest.raises(PauseRequested, match="unreadable"):
        p.next(obs(Screen.RECREATION_PICKER), ctx(career))


def test_the_picker_edges() -> None:
    first = GRAPH.edge("recreation")
    assert set(first.dst) == {Screen.DIALOG, Screen.RECREATION_PICKER} and first.opens == "recreation_confirm"
    for n, y in ((1, 370), (2, 492), (3, 614)):
        e = GRAPH.edge(f"recreation_row_{n}")
        assert (e.src, e.dst, e.opens, e.commit) == (
            Screen.RECREATION_PICKER,
            (Screen.DIALOG,),
            "recreation_confirm",
            False,
        )
        assert e.action.at == (552, y)  # type: ignore[union-attr]
    cancel = GRAPH.edge("recreation_picker_cancel")
    assert cancel.dst == (Screen.CAREER_TURN,)
