"""The career policy: dispatch to flows, the turn screen's M4.0 form, recovery counting and the commit pause."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import numpy as np
import pytest

from tests.policy.states import turn_state
from umabot.core.config import ROOT, CareerConfig
from umabot.core.geometry import Rect, Viewport
from umabot.core.state import FacilityRead, Mood, TurnState
from umabot.device.port import Frame
from umabot.navigation.dialogs import DialogRegistry, DialogSpec
from umabot.navigation.graph import ScreenGraph
from umabot.navigation.navigator import Observation, PauseRequested
from umabot.perception.classify.screens import Screen, ScreenGuess
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.readers.base import Unsure
from umabot.policy.career import CareerPolicy
from umabot.policy.flows.base import Flow, FlowContext, first_present
from umabot.policy.memory import MemoryStore
from umabot.policy.readers import CareerReaders, not_built
from umabot.policy.scenarios import load_scenario
from umabot.policy.trainees.plan import TraineePlan, load_plans
from umabot.supervisor.bot import BotContext, Cancel, Confirm, Do, Go, Hold, Step
from umabot.telemetry.rundb import RunDb

LIB = TemplateLibrary(ROOT / "assets" / "templates")
GRAPH = ScreenGraph.load(ROOT / "config" / "graph.yaml", LIB.names())
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))
PLANS = {p.card: p for p in load_plans()}
CRANE = PLANS["[Crane's Ambition] Kitasan Black"]
GILDED = PLANS["[Gilded Shrine to Glory] Kitasan Black"]
STATE_8 = turn_state(turn=8)
REST_CONFIRM = DialogRegistry.load(ROOT / "config" / "dialogs.yaml", LIB.names(), log=lambda s: None).get(
    "rest_confirm"
)


def frame() -> Frame:
    return Frame(np.zeros((1080, 1920, 3), np.uint8), 0.0, VP)


def obs(screen: Screen = Screen.CAREER_TURN, dialog: DialogSpec | None = None) -> Observation:
    return Observation(frame(), ScreenGuess(screen, 1.0), dialog)


def turn_obs() -> Observation:
    return obs(Screen.CAREER_TURN)


def ctx(
    career: str,
    turn: int | None,
    state: TurnState | None = None,
    recovered: str | None = None,
    opened: str | None = None,
) -> BotContext:
    return BotContext(career, turn, None, opened, state=state, recovered=recovered)


def readers(has: Mapping[str, bool] | None = None) -> CareerReaders:
    def turn_read(f: Frame) -> TurnState:
        return STATE_8

    def facility(f: Frame, expect: str | None) -> FacilityRead:
        raise Unsure("facility", "not used here")

    return CareerReaders(turn_state=turn_read, facility=facility, has=lambda f, name: (has or {}).get(name, False))


def make_policy(
    tmp_path: Path,
    db: RunDb,
    plan: TraineePlan = CRANE,
    *,
    cfg: CareerConfig | None = None,
    flows: Mapping[Screen, Flow] | None = None,
    dialog_flows: Mapping[str, Flow] | None = None,
    has: Mapping[str, bool] | None = None,
    shadow: bool = False,
) -> CareerPolicy:
    return CareerPolicy(
        load_scenario("grand_concert"),
        plan,
        readers(has),
        db,
        cfg or CareerConfig(),
        GRAPH,
        tmp_path / "run",
        shadow=shadow,
        flows=flows,
        dialog_flows=dialog_flows,
        log=lambda s: None,
    )


@pytest.fixture
def db(tmp_path: Path) -> RunDb:
    return RunDb(tmp_path / "umabot.sqlite")


class Always:
    def __init__(self, step: Step) -> None:
        self.out = step

    def step(self, o: Observation, fx: FlowContext) -> Step:
        return self.out


def test_resume_with_another_trainee_pauses(tmp_path: Path, db: RunDb) -> None:  # Review Focus 5
    career = db.open_career()
    MemoryStore(db, career).open(CRANE.card, "grand_concert")
    with pytest.raises(PauseRequested, match="trainee") as e:
        make_policy(tmp_path, db, plan=GILDED).next(turn_obs(), ctx(career, 8, STATE_8))
    assert e.value.frame is not None and e.value.frame.exists()
    assert db.decisions(career) == []
    stored = db.load_memory(career)
    assert stored is not None and CRANE.card in stored  # the old memory is untouched


def test_first_call_creates_the_memory(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    make_policy(tmp_path, db).next(turn_obs(), ctx(career, 8, STATE_8))
    stored = db.load_memory(career)
    assert stored is not None and CRANE.card in stored


def test_turn_screen_logs_a_scan_decision(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    step = make_policy(tmp_path, db).next(turn_obs(), ctx(career, 8, STATE_8))
    rows = db.decisions(career)
    assert step == Do("open_training") and [r.chosen for r in rows] == ["scan"]
    assert rows[0].layer == "gate" and rows[0].turn == 8 and rows[0].screen == "career_turn" and not rows[0].shadow


def test_infirmary_gate_logged_and_taken(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    state = STATE_8.model_copy(update={"infirmary_active": True})
    step = make_policy(tmp_path, db).next(turn_obs(), ctx(career, 8, state))
    rows = db.decisions(career)
    assert step == Do("infirmary") and rows[0].rules == ["M4-INFIRMARY"] and rows[0].chosen == "infirmary"


def test_low_mood_takes_recreation(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    state = STATE_8.model_copy(update={"mood": Mood.BAD})
    step = make_policy(tmp_path, db).next(turn_obs(), ctx(career, 8, state))
    assert step == Do("recreation") and db.decisions(career)[0].rules == ["GC-ENERGY-06"]


def test_no_turn_state_pauses_with_frame(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    with pytest.raises(PauseRequested, match="no turn state") as e:
        make_policy(tmp_path, db).next(turn_obs(), ctx(career, 8, None))
    assert e.value.frame is not None and e.value.frame.exists()


def test_scenario_state_unsure_pauses_with_frame(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    bad = STATE_8.model_copy(update={"concert_in": 3})  # breaks the turn map (GC-CONCERT-01)
    with pytest.raises(PauseRequested, match="concert_in") as e:
        make_policy(tmp_path, db).next(turn_obs(), ctx(career, 8, bad))
    assert e.value.frame is not None and e.value.frame.exists() and db.decisions(career) == []


def test_same_edge_recovered_twice_in_a_turn_pauses(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = make_policy(tmp_path, db)
    p.next(turn_obs(), ctx(career, 8, STATE_8, recovered="unregistered_dialog:recreation"))
    with pytest.raises(PauseRequested, match="recreation"):
        p.next(turn_obs(), ctx(career, 8, STATE_8, recovered="unregistered_dialog:recreation"))


def test_recovery_count_starts_afresh_on_a_new_turn(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = make_policy(tmp_path, db)
    p.next(turn_obs(), ctx(career, 8, STATE_8, recovered="no_effect:recreation"))
    p.next(turn_obs(), ctx(career, 9, turn_state(turn=9), recovered="no_effect:recreation"))


def test_different_edges_recovered_once_each_do_not_pause(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = make_policy(tmp_path, db)
    p.next(turn_obs(), ctx(career, 8, STATE_8, recovered="no_effect:rest"))
    p.next(turn_obs(), ctx(career, 8, STATE_8, recovered="no_effect:recreation"))


def test_no_flow_for_screen_pauses_with_frame(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    with pytest.raises(PauseRequested, match="no flow for transition") as e:
        make_policy(tmp_path, db).next(obs(Screen.TRANSITION), ctx(career, 8))
    assert e.value.frame is not None and e.value.frame.exists()


def test_unknown_dialog_without_flow_pauses(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    predictions = DialogRegistry.load(ROOT / "config" / "dialogs.yaml", LIB.names(), log=lambda s: None).get(
        "race_prediction"
    )
    with pytest.raises(PauseRequested, match="no flow for dialog race_prediction"):  # race_entry has one since Task 11
        make_policy(tmp_path, db).next(obs(Screen.DIALOG, predictions), ctx(career, 8, opened="race_prediction"))


def test_dialog_goes_to_its_flow(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = make_policy(tmp_path, db, dialog_flows={"rest_confirm": Always(Cancel())})
    assert p.next(obs(Screen.DIALOG, REST_CONFIRM), ctx(career, 8)) == Cancel()


def test_nav_flow_sends_boot_screens_to_the_turn_and_holds_on_loading(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = make_policy(tmp_path, db)
    for screen in (Screen.TITLE, Screen.HOME, Screen.CONTINUE_CAREER):
        assert p.next(obs(screen), ctx(career, None)) == Go(Screen.CAREER_TURN)
    assert p.next(obs(Screen.LOADING), ctx(career, None)) == Hold(1.0)


def test_confirm_commits_pauses_before_a_confirm(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = make_policy(
        tmp_path,
        db,
        cfg=CareerConfig(confirm_commits=True),
        flows={Screen.CAREER_TURN: Always(Do("rest"))},  # opens a dialog: not a commit itself
        dialog_flows={"rest_confirm": Always(Confirm())},
    )
    assert p.next(turn_obs(), ctx(career, 8, STATE_8)) == Do("rest")
    with pytest.raises(PauseRequested, match="confirm_commits") as e:
        p.next(obs(Screen.DIALOG, REST_CONFIRM), ctx(career, 8, opened="rest_confirm"))
    assert e.value.frame is not None


def test_confirm_commits_pauses_before_a_commit_edge(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    commit_edge = next(e.id for e in GRAPH.edges if e.commit)
    p = make_policy(
        tmp_path, db, cfg=CareerConfig(confirm_commits=True), flows={Screen.CAREER_TURN: Always(Do(commit_edge))}
    )
    with pytest.raises(PauseRequested, match=commit_edge):
        p.next(turn_obs(), ctx(career, 8, STATE_8))


def test_confirm_commits_lets_the_approved_commit_through_once(tmp_path: Path, db: RunDb) -> None:
    # live 2026-11-14 (Task 13): `--resume` after a confirm_commits pause re-paused at the same commit, forever. A
    # resumed run is the owner's approval of the commit it stopped at: that one goes through, the next pauses again.
    career = db.open_career()
    commit_edge = next(e.id for e in GRAPH.edges if e.commit)
    p = CareerPolicy(
        load_scenario("grand_concert"), CRANE, readers(), db, CareerConfig(confirm_commits=True), GRAPH,
        tmp_path / "run", flows={Screen.CAREER_TURN: Always(Do(commit_edge))}, approved_commits=1, log=lambda s: None,
    )  # fmt: skip
    assert p.next(turn_obs(), ctx(career, 8, STATE_8)) == Do(commit_edge)
    with pytest.raises(PauseRequested, match=commit_edge):
        p.next(turn_obs(), ctx(career, 9, STATE_8))


def test_confirm_commits_names_the_last_decision(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    state = STATE_8.model_copy(update={"infirmary_active": True})
    p = make_policy(
        tmp_path, db, cfg=CareerConfig(confirm_commits=True), dialog_flows={"rest_confirm": Always(Confirm())}
    )
    p.next(turn_obs(), ctx(career, 8, state))  # the Infirmary gate (opens a dialog: no pause)
    with pytest.raises(PauseRequested, match="infirmary"):
        p.next(obs(Screen.DIALOG, REST_CONFIRM), ctx(career, 8, opened="infirmary_confirm"))


def test_confirm_commits_off_lets_a_confirm_through(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = make_policy(tmp_path, db, dialog_flows={"rest_confirm": Always(Confirm())})
    assert p.next(obs(Screen.DIALOG, REST_CONFIRM), ctx(career, 8, opened="rest_confirm")) == Confirm()


def test_shadow_flag_reaches_the_decision_rows(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    make_policy(tmp_path, db, shadow=True).next(turn_obs(), ctx(career, 8, STATE_8))
    assert db.decisions(career)[0].shadow is True


def test_first_present_takes_the_first_edge_whose_template_shows(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    seen: list[str] = []

    class Probe:
        def step(self, o: Observation, fx: FlowContext) -> Step:
            seen.append(first_present(fx, o, ["rest", "recreation"]))
            return Hold(0.0)

    p = make_policy(tmp_path, db, flows={Screen.CAREER_TURN: Probe()}, has={"recreation_button": True})
    p.next(turn_obs(), ctx(career, 8, STATE_8))
    assert seen == ["recreation"]
    q = make_policy(tmp_path, db, flows={Screen.CAREER_TURN: Probe()}, has={})
    with pytest.raises(PauseRequested):
        q.next(turn_obs(), ctx(career, 8, STATE_8))


def test_not_built_reader_is_unsure() -> None:
    with pytest.raises(Unsure, match="race_list"):
        not_built("race_list")(1, 2)


def test_skills_back_out(tmp_path: Path, db: RunDb) -> None:
    # live 2026-11-14 (Task 13): a run started on the skill list paused "no flow for skill_list". M4.1 buys no skills,
    # so the screen backs out to where it was opened from.
    p = make_policy(tmp_path, db, GILDED)
    assert p.next(obs(Screen.SKILL_LIST), ctx("c1", None)) == Do("back_skills")


def test_lessons_and_their_confirm_go_to_the_lessons_flow() -> None:  # M4.2: lessons are learned, not backed out of
    from umabot.policy.career import default_dialog_flows, default_flows
    from umabot.policy.flows.lessons import LessonsFlow

    assert isinstance(default_flows()[Screen.LESSONS], LessonsFlow)
    assert isinstance(default_dialog_flows()["lesson_confirm"], LessonsFlow)


def test_a_turn_that_never_ends_pauses(tmp_path: Path, db: RunDb) -> None:
    # live 2026-11-14 (Task 13): 6,378 taps over 5 hours on one turn without a pause. Too many steps on one turn stop.
    from umabot.policy.career import MAX_STEPS_PER_TURN

    career = db.open_career()
    p = make_policy(tmp_path, db, flows={Screen.EVENT_DIALOGUE: Always(Do("advance_event"))})
    for _ in range(MAX_STEPS_PER_TURN):
        p.next(obs(Screen.EVENT_DIALOGUE), ctx(career, 8))
    with pytest.raises(PauseRequested, match="no new turn"):
        p.next(obs(Screen.EVENT_DIALOGUE), ctx(career, 8))
    p.next(obs(Screen.EVENT_DIALOGUE), ctx(career, 9))  # the count starts over on a new turn


# --- a resume that lands on the opening scene (audit 2026-11-18 §3: "no flow for opening" ended the loop) ------------


def test_a_resumed_opening_scene_is_skipped(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = make_policy(tmp_path, db)
    assert p.next(obs(Screen.OPENING), ctx(career, None)) == Do("skip_scene")
    skip = DialogRegistry.load(ROOT / "config" / "dialogs.yaml", LIB.names(), log=lambda s: None).get(
        "skip_scene_confirm"
    )
    assert p.next(obs(Screen.DIALOG, skip), ctx(career, None, opened="skip_scene_confirm")) == Confirm()


def test_an_opening_scene_that_wont_skip_pauses(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = make_policy(tmp_path, db)
    for _ in range(3):
        assert p.next(obs(Screen.OPENING), ctx(career, None)) == Do("skip_scene")
    with pytest.raises(PauseRequested, match="opening scene after 3 skips"):
        p.next(obs(Screen.OPENING), ctx(career, None))
