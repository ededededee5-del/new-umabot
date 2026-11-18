"""Skills (M4.3): SkillsFlow on the skill list, its Learn confirm and the Skills Learned popup, and where the list is
opened (the turn screen's `skills_due`, Career complete's `skills_at_end`).

The policy runs with fake readers on blank frames; the real readers are tested in
tests/perception/test_skill_reader.py on recorded frames. The script below is dev-d's first purchase (turn 73, race
day before the URA Finale Qualifier: Leader's Pride, Moxie and Triple 7s for 502 of 664 points), the rows as the
reader returns them.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from tests.policy.states import turn_state
from umabot.core.config import ROOT, CareerConfig
from umabot.core.geometry import Rect, Viewport
from umabot.core.state import FacilityRead, SkillConfirmRead, SkillListRead, SkillRow, TurnState
from umabot.data.skills import load_catalogue
from umabot.device.port import Frame
from umabot.navigation.dialogs import DialogRegistry, DialogSpec
from umabot.navigation.graph import ScreenGraph
from umabot.navigation.navigator import Observation, PauseRequested
from umabot.perception.classify.screens import Screen, ScreenGuess
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.readers.base import Unsure
from umabot.policy.career import CareerPolicy
from umabot.policy.decisions import DecisionLog
from umabot.policy.flows.base import FlowContext, TurnScratch
from umabot.policy.flows.skills import MAX_TICK_MISSES, MAX_UNSURE, skills_at_end
from umabot.policy.memory import CareerMemory, MemoryStore
from umabot.policy.readers import CareerReaders
from umabot.policy.scenarios import load_scenario
from umabot.policy.trainees.plan import load_plans
from umabot.sim.skill_gain import GainSim, SimUma
from umabot.supervisor.bot import BotContext, Cancel, Confirm, Do, Hold, Step
from umabot.telemetry.rundb import RunDb

LIB = TemplateLibrary(ROOT / "assets" / "templates")
GRAPH = ScreenGraph.load(ROOT / "config" / "graph.yaml", LIB.names())
REG = DialogRegistry.load(ROOT / "config" / "dialogs.yaml", LIB.names(), log=lambda s: None)
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))
MARU = next(p for p in load_plans() if p.card == "[Hot☆Summer Night] Maruzensky")
PLAN = replace(MARU, skills_buy=(), skills_skip=())
CONFIRM = REG.get("skill_confirm")
LEARNED = REG.get("skills_learned")


def buy(name: str, cost: int, plus: int, y: int = 500, hint: int = 1) -> SkillRow:
    return SkillRow(name=name, read=name, state="buy", y=y, cost=cost, hint=hint, plus=plus)


def row(name: str, state: str, y: int = 500) -> SkillRow:
    return SkillRow(name=name, read=name, state=state, y=y)  # type: ignore[arg-type]


def view(points: int, *rows: SkillRow, top: bool = False, bottom: bool = False, lit: bool = False) -> SkillListRead:
    return SkillListRead(points=points, rows=rows, top=top, bottom=bottom, confirm_lit=lit)


TOP = view(
    664,
    row("A Kiss for Courage", "owned"),
    buy("Chasing After You", 180, 1),
    row("Triumphant Pulse", "owned"),
    top=True,
)
BOTTOM = view(
    664, buy("Leader's Pride", 162, 1), buy("Moxie", 180, 2, hint=0), buy("Triple 7s", 160, 3, hint=0), bottom=True
)
TICK1 = view(
    502,
    row("Leader's Pride", "ticked"),
    buy("Moxie", 180, 1, hint=0),
    buy("Triple 7s", 160, 2, hint=0),
    bottom=True,
    lit=True,
)
TICK2 = view(
    322,
    row("Leader's Pride", "ticked"),
    row("Moxie", "ticked"),
    buy("Triple 7s", 160, 1, hint=0),
    bottom=True,
    lit=True,
)
TICK3 = view(
    162, row("Leader's Pride", "ticked"), row("Moxie", "ticked"), row("Triple 7s", "ticked"), bottom=True, lit=True
)
LEARNED_VIEW = view(162, row("Leader's Pride", "owned"), row("Moxie", "owned"), row("Triple 7s", "owned"), bottom=True)
NAMES = SkillConfirmRead(names=("Leader's Pride", "Moxie", "Triple 7s"))


def obs(screen: Screen, dialog: DialogSpec | None = None) -> Observation:
    return Observation(Frame(np.zeros((1080, 1920, 3), np.uint8), 0.0, VP), ScreenGuess(screen, 1.0), dialog)


@pytest.fixture
def db(tmp_path: Path) -> RunDb:
    return RunDb(tmp_path / "umabot.sqlite")


class Setup:
    def __init__(self, tmp_path: Path, db: RunDb, cfg: CareerConfig | None = None, sim: GainSim | None = None) -> None:
        self.db = db
        self.career = db.open_career()
        self.list: SkillListRead | Exception = TOP
        self.confirm: SkillConfirmRead | Exception = NAMES
        self.has: dict[str, bool] = {}
        self.expects: list[int | None] = []  # what each skill-list read was told the points should be
        self.cfg = cfg or CareerConfig()
        self.turn = 73  # the turn the bot last read (a new turn starts a fresh scratch)

        def facility(f: Frame, expect: str | None) -> FacilityRead:
            raise Unsure("facility", "not used here")

        def skill_list(f: Frame, expect_points: int | None = None) -> SkillListRead:
            self.expects.append(expect_points)
            if isinstance(self.list, Exception):
                raise self.list
            return self.list

        def skill_confirm(f: Frame) -> SkillConfirmRead:
            if isinstance(self.confirm, Exception):
                raise self.confirm
            return self.confirm

        self.readers = CareerReaders(
            turn_state=lambda f: turn_state(turn=73),
            facility=facility,
            has=lambda f, name: self.has.get(name, False),
            skill_list=skill_list,
            skill_confirm=skill_confirm,
        )
        self.policy = CareerPolicy(
            load_scenario("grand_concert"),
            PLAN,
            self.readers,
            db,
            self.cfg,
            GRAPH,
            tmp_path / "run",
            log=lambda s: None,
            skill_sim=sim,
        )

    def memory(self) -> CareerMemory:
        return MemoryStore(self.db, self.career).open(PLAN.card, "grand_concert")

    def step(
        self, o: Observation, turn: int | None = None, state: TurnState | None = None, opened: str | None = None
    ) -> Step:
        if turn is not None:
            self.turn = turn
        return self.policy.next(o, BotContext(self.career, self.turn, None, opened, state=state))

    def on_list(self, read: SkillListRead | Exception) -> Step:
        self.list = read
        return self.step(obs(Screen.SKILL_LIST))

    def open(self) -> None:
        """The turn screen opens the list (its skill step)."""
        st = turn_state(turn=73, skill_pts=664, goal_text="Run in Junior Make Debut")
        assert self.step(obs(Screen.CAREER_TURN), state=st) == Do("open_skills")


# --- a whole visit --------------------------------------------------------------------------------------------------


def test_dev_d_purchase_scan_plan_tick_learn_back(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    s.open()
    assert s.on_list(TOP) == Do("skill_scroll_down")  # the whole list is read first
    assert s.on_list(BOTTOM) == Do("skill_plus_1")  # planned: Leader's Pride, Moxie, Triple 7s (502 of 664)
    plan_row = next(r for r in db.decisions(s.career) if r.chosen.startswith("skills:"))
    assert plan_row.chosen == "skills:Leader's Pride,Moxie,Triple 7s"
    assert plan_row.inputs["offers"] == {
        "Chasing After You": 180,
        "Leader's Pride": 162,
        "Moxie": 180,
        "Triple 7s": 160,
    }
    assert s.on_list(TICK1) == Do("skill_plus_1")  # Moxie's '+' is now the first
    assert s.on_list(TICK2) == Do("skill_plus_1")
    assert s.on_list(TICK3) == Do("open_skill_confirm")
    assert s.step(obs(Screen.DIALOG, CONFIRM), opened="skill_confirm") == Confirm()
    assert s.memory().skills_bought == ()  # counted once the list shows the points fell
    assert s.step(obs(Screen.POPUP, LEARNED)) == Hold(0.0)  # Skills Learned: the navigator closes it
    assert s.on_list(LEARNED_VIEW) == Do("back_skills")
    mem = s.memory()
    assert mem.skills_bought == ("Leader's Pride", "Moxie", "Triple 7s") and mem.skills_nobuy_sp is None


def test_each_read_is_told_the_points_a_tick_or_the_learn_should_leave(tmp_path: Path, db: RunDb) -> None:
    """Live 2026-11-15: a lone "0" reads at 0.50; the reader takes a weak read only when it says this number. A scroll
    leaves the points as last read (live 2026-11-16: "477" at 0.84 after a scroll up); the first read must say what the
    turn screen read (live 2026-11-16: "274" at 0.84 on opening)."""
    s = Setup(tmp_path, db)
    s.open()
    s.on_list(TOP)
    s.on_list(BOTTOM)
    s.on_list(TICK1)
    s.on_list(TICK2)
    s.on_list(TICK3)
    s.step(obs(Screen.DIALOG, CONFIRM), opened="skill_confirm")
    s.step(obs(Screen.POPUP, LEARNED))
    s.on_list(LEARNED_VIEW)
    s.on_list(LEARNED_VIEW)  # live 2026-11-16: a look after the verified Learn (a scroll) must expect them too
    assert s.expects == [664, 664, 664 - 162, 664 - 162 - 180, 664 - 502, 664 - 502, 664 - 502]


def test_the_list_opened_lower_is_dragged_to_the_top_first(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    s.open()
    assert s.on_list(BOTTOM) == Do("skill_scroll_up")
    assert s.on_list(TOP) == Do("skill_scroll_down")


def test_a_list_nobody_opened_is_backed_out_of(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)  # a run started on the skill list (live 2026-11-14)
    assert s.on_list(TOP) == Do("back_skills")


def test_buy_skills_off_backs_out(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db, CareerConfig(buy_skills=False))
    st = turn_state(turn=73, skill_pts=664)
    assert s.step(obs(Screen.CAREER_TURN), state=st) != Do("open_skills")
    assert s.on_list(TOP) == Do("back_skills")


def test_nothing_worth_buying_backs_out_and_waits_for_more_points(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    s.open()
    # dearer than the points (KB U8 buys off-aptitude skills for rating, so a G-style one is no longer "nothing")
    only = view(664, buy("Be Still", 700, 1, hint=0), top=True, bottom=True)
    assert s.on_list(only) == Do("back_skills")
    assert s.memory().skills_nobuy_sp == 664
    assert [r.chosen for r in db.decisions(s.career)][-1] == "skills:none"


# --- ticks ------------------------------------------------------------------------------------------------------------


def test_a_tap_that_changed_nothing_is_tried_again_then_pauses(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    s.open()
    s.on_list(TOP)
    assert s.on_list(BOTTOM) == Do("skill_plus_1")
    for _ in range(MAX_TICK_MISSES):
        assert s.on_list(BOTTOM) == Do("skill_plus_1")
    with pytest.raises(PauseRequested, match="did nothing"):
        s.on_list(BOTTOM)


def test_points_that_drop_by_another_amount_pause(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    s.open()
    s.on_list(TOP)
    s.on_list(BOTTOM)
    wrong = view(484, row("Leader's Pride", "ticked"), buy("Moxie", 180, 1), bottom=True, lit=True)
    with pytest.raises(PauseRequested, match="points read 484, not 502"):
        s.on_list(wrong)


def test_an_unreadable_list_holds_then_pauses(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    s.open()
    for _ in range(MAX_UNSURE):
        assert isinstance(s.on_list(Unsure("skill_list", "the scrollbar shows no thumb")), Hold)
    with pytest.raises(PauseRequested, match="skill list could not be read") as e:
        s.on_list(Unsure("skill_list", "the scrollbar shows no thumb"))
    assert e.value.frame is not None and e.value.frame.exists()


# --- the Learn confirm ------------------------------------------------------------------------------------------------


def _to_confirm(s: Setup) -> None:
    s.open()
    for v in (TOP, BOTTOM, TICK1, TICK2):
        s.on_list(v)
    assert s.on_list(TICK3) == Do("open_skill_confirm")


@pytest.mark.parametrize(
    ("names", "has", "why"),
    [
        (SkillConfirmRead(names=("Leader's Pride", "Moxie")), {}, "lists"),
        (SkillConfirmRead(names=("Leader's Pride", "Moxie", "Restless")), {}, "lists"),
        (Unsure("skill_confirm", "not settled"), {}, "could not be read"),
        (NAMES, {"carat_icon": True}, "carat"),
    ],
)
def test_a_confirm_that_is_not_the_ticked_set_is_cancelled_then_pauses(
    tmp_path: Path, db: RunDb, names: SkillConfirmRead | Exception, has: dict[str, bool], why: str
) -> None:
    s = Setup(tmp_path, db)
    _to_confirm(s)
    s.confirm = names
    s.has.update(has)
    assert s.step(obs(Screen.DIALOG, CONFIRM), opened="skill_confirm") == Cancel()
    with pytest.raises(PauseRequested, match=why):
        s.on_list(TICK3)
    assert s.memory().skills_bought == ()


def test_the_list_back_while_confirming_pauses(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    _to_confirm(s)  # Confirm tapped; the list shows again instead of its dialog (recovery pressed Escape)
    with pytest.raises(PauseRequested, match="closed without a Learn"):
        s.on_list(TICK3)


def test_a_confirm_open_before_any_tick_is_cancelled(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    assert s.step(obs(Screen.DIALOG, CONFIRM)) == Cancel()


def test_a_learn_not_shown_yet_holds_then_pauses(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    _to_confirm(s)
    s.step(obs(Screen.DIALOG, CONFIRM), opened="skill_confirm")
    unchanged = view(664, *BOTTOM.rows, bottom=True)  # still the points before the ticks
    for _ in range(MAX_UNSURE):
        assert isinstance(s.on_list(unchanged), Hold)
    with pytest.raises(PauseRequested, match="after Learn"):
        s.on_list(unchanged)


def test_a_learn_that_bought_less_pauses(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    _to_confirm(s)
    s.step(obs(Screen.DIALOG, CONFIRM), opened="skill_confirm")
    with pytest.raises(PauseRequested, match="Learn bought"):
        s.on_list(view(322, *TICK2.rows, bottom=True))  # only 342 of the 502 fell (Leader's Pride and Moxie)


# --- where the list is opened -----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("turn", "sp", "left", "goal", "opens"),
    [
        (73, 664, 4, "Run in Junior Make Debut", True),  # late: turn 72+, 120+ points
        (73, 100, 4, "Run in Junior Make Debut", False),
        (60, 600, 4, "Run in Junior Make Debut", True),  # after the last Inspiration, 600+ points
        (60, 590, 4, "Run in Junior Make Debut", False),
        (40, 900, 4, "Run in Junior Make Debut", False),  # hints still stacking
        (40, 160, 1, "Run in Junior Make Debut", True),  # the turn before a race goal, 150+ points
        (40, 140, 1, "Run in Junior Make Debut", False),
        (40, 160, 1, "Earn 5,000 fans", False),  # a fan goal never opens it early (old: "fan|pts" in the goal)
    ],
)
def test_skills_due_ports_the_old_visit_points(
    tmp_path: Path, db: RunDb, turn: int, sp: int, left: int, goal: str, opens: bool
) -> None:
    s = Setup(tmp_path, db)
    st = turn_state(turn=turn, skill_pts=sp, goal_turns_left=left, goal_text=goal)
    got = s.step(obs(Screen.CAREER_TURN), turn=turn, state=st)
    assert (got == Do("open_skills")) is opens


@pytest.mark.parametrize(("sp", "opens"), [(700, False), (1000, True)])
def test_the_visit_points_follow_the_config(tmp_path: Path, db: RunDb, sp: int, opens: bool) -> None:
    # speed (owner 2026-11-17): a skill visit costs ~100 s, so career.skill_visit_points can make them rarer
    s = Setup(tmp_path, db, cfg=CareerConfig(skill_visit_points=1000))
    st = turn_state(turn=60, skill_pts=sp, goal_turns_left=4, goal_text="Run in Junior Make Debut")
    assert (s.step(obs(Screen.CAREER_TURN), turn=60, state=st) == Do("open_skills")) is opens


def test_skills_open_once_a_turn_and_wait_after_a_visit_that_bought_nothing(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    st = turn_state(turn=60, skill_pts=650)
    assert s.step(obs(Screen.CAREER_TURN), turn=60, state=st) == Do("open_skills")
    assert s.on_list(view(650, buy("Be Still", 700, 1, hint=0), top=True, bottom=True)) == Do("back_skills")
    assert s.step(obs(Screen.CAREER_TURN), turn=60, state=st) != Do("open_skills")  # once a turn
    later = turn_state(turn=61, skill_pts=700)
    assert s.step(obs(Screen.CAREER_TURN), turn=61, state=later) != Do("open_skills")  # 650 + 100 not reached
    more = turn_state(turn=62, skill_pts=760)
    assert s.step(obs(Screen.CAREER_TURN), turn=62, state=more) == Do("open_skills")


def test_skills_at_end_opens_the_list_once(tmp_path: Path, db: RunDb) -> None:
    s = Setup(tmp_path, db)
    store = MemoryStore(db, s.career)
    store.open(PLAN.card, "grand_concert")
    fx = FlowContext(
        ctx=BotContext(s.career, 78, None, None),
        store=store,
        scratch=TurnScratch(turn=78),
        readers=s.readers,
        decisions=DecisionLog(db, s.career, "test", "test", False),
        plan=PLAN,
        scenario=load_scenario("grand_concert"),
        cfg=CareerConfig(),
        graph=GRAPH,
        run_dir=tmp_path / "run",
        log=lambda m: None,
    )
    o = obs(Screen.CAREER_COMPLETE)
    assert skills_at_end(o, fx) is None  # no Skills button on screen
    s.has["end_skills_button"] = True
    assert skills_at_end(o, fx) == Do("career_complete_skills")
    assert fx.scratch.skill_visit is not None and fx.scratch.skill_visit.where == "end"
    assert skills_at_end(o, fx) is None  # once


# --- M5 Task 6: the simulated gain in the plan ------------------------------------------------------------------------


class FakeSim:
    """Gains by skill id; every call is recorded."""

    def __init__(self, gains: dict[int, float | None]) -> None:
        self.gains = gains
        self.calls: list[tuple[int, SimUma, int]] = []
        self.last_error = ""

    def known(self, skill_id: int) -> bool:
        return skill_id in self.gains

    def gain(self, course_id: int, uma: SimUma, skill_id: int) -> float | None:
        self.calls.append((course_id, uma, skill_id))
        g = self.gains[skill_id]
        self.last_error = "" if g is not None else "timeout after 20 s"
        return g


def test_the_plan_decision_carries_the_simulated_gains(tmp_path: Path, db: RunDb) -> None:
    cat = load_catalogue()
    ids = {n: cat.buyable(n).id for n in ("Leader's Pride", "Moxie", "Triple 7s", "Chasing After You")}  # type: ignore[union-attr]
    sim = FakeSim(
        {ids["Leader's Pride"]: 0.5, ids["Moxie"]: None, ids["Triple 7s"]: 2.0, ids["Chasing After You"]: 0.1}
    )
    s = Setup(tmp_path, db, sim=sim)
    s.open()
    s.on_list(TOP)
    s.on_list(BOTTOM)
    row = next(r for r in db.decisions(s.career) if r.chosen.startswith("skills:"))
    assert row.inputs["gains"] == {"Leader's Pride": 0.5, "Triple 7s": 2.0, "Chasing After You": 0.1}
    assert row.inputs["sim_errors"] == {"Moxie": "timeout after 20 s"}
    course, uma, _ = sim.calls[0]
    assert course == 10602 and uma.style == "Front"  # Maruzensky: Turf Mile -> Tokyo 1600; Front Runner


# --- a gold skill brings its white onto the confirm (live 2026-11-17, Maruzensky turn 67) ----------------------------


def test_a_gold_skill_bought_without_its_white_lists_the_white_too() -> None:
    """Restless (gold) was ticked with Moxie (its white) not owned: the game's confirm lists Restless, Moxie and the
    other ticked skill, and the bot cancelled a correct purchase. The white of a ticked gold may be listed; the
    white's cost is already in the gold's price (pick.py)."""
    from umabot.data.skills import load_catalogue
    from umabot.policy.flows.skills import confirm_problem

    cat = load_catalogue()
    ticked = ["Restless", "Focus"]
    assert confirm_problem(("Focus", "Restless", "Moxie"), ticked, set(), cat) is None
    assert confirm_problem(("Restless", "Focus"), ticked, set(), cat) is None  # the white owned: not listed
    assert confirm_problem(("Restless", "Focus"), ticked, {"Moxie"}, cat) is None


@pytest.mark.parametrize(
    ("reads", "owned"),
    [
        (("Focus", "Restless", "Moxie"), {"Moxie"}),  # the white is owned: listing it again is not this purchase
        (("Focus", "Restless", "Concentration"), set()),  # a higher version is never brought in
        (("Focus", "Restless", "Leader's Pride"), set()),  # an unrelated skill
        (("Focus", "Moxie"), set()),  # the ticked gold is missing
    ],
)
def test_anything_else_on_the_confirm_is_still_a_problem(reads: tuple[str, ...], owned: set[str]) -> None:
    from umabot.data.skills import load_catalogue
    from umabot.policy.flows.skills import confirm_problem

    assert confirm_problem(reads, ["Restless", "Focus"], owned, load_catalogue()) is not None


# --- the confirm's five lines count a gold's white (live 2026-11-17, Kitasan turn 41) -------------------------------


def test_confirm_lines_count_a_gold_s_unowned_white() -> None:
    """Five ticks with Taking the Lead (gold) and Early Lead (its white) not owned listed six lines; the confirm shows
    five, the reader read five, and the bot cancelled a correct purchase. A tick that would make more than five lines
    waits for the next Learn."""
    from umabot.data.skills import load_catalogue
    from umabot.policy.flows.skills import confirm_lines

    cat = load_catalogue()
    whites = ["Front Runner Savvy ○", "Stamina Eater", "Front Runner Straightaways ○", "Long Straightaways ○"]
    assert confirm_lines(whites, set(), cat) == 4
    assert confirm_lines([*whites, "Taking the Lead"], set(), cat) == 6  # the gold brings Early Lead
    assert confirm_lines([*whites, "Taking the Lead"], {"Early Lead"}, cat) == 5  # the white owned: not listed
    assert confirm_lines(["Taking the Lead", "Early Lead"], set(), cat) == 2  # both ticked: two lines, not three


def test_a_tick_that_would_overflow_the_confirm_waits() -> None:
    from umabot.data.skills import load_catalogue
    from umabot.policy.flows.skills import tick_fits

    cat = load_catalogue()
    four = ["Front Runner Savvy ○", "Stamina Eater", "Front Runner Straightaways ○", "Long Straightaways ○"]
    assert tick_fits(four, "Moxie", set(), cat)  # five lines
    assert not tick_fits(four, "Taking the Lead", set(), cat)  # six: the gold waits for the next Learn
    assert tick_fits(four, "Taking the Lead", {"Early Lead"}, cat)
    assert not tick_fits([*four, "Moxie"], "Focus", set(), cat)  # five ticked already
