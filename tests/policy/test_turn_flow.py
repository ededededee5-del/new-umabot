"""The turn flow (M4 Task 9): the training scan, the dialogs, and a whole turn through the real Bot on a scripted game.

The unit tests drive `CareerPolicy` with fake readers; the Bot tests run the real `Navigator`, `Recovery` and `Bot`
with the real graph on a `ScriptDevice` (fixture frames, a fake clock), as in `tests/supervisor/test_bot.py`.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

import numpy as np
import pytest

from tests.navigation.script_device import FakeClock, ScriptDevice, ScriptLib
from tests.policy.states import turn_state
from tests.supervisor.test_bot import REG, TEMPLATES, WALL0, Beats, CloseTimes, NoOcr, Notes, image
from umabot.core.config import ROOT, CareerConfig, NavConfig, RecoveryConfig
from umabot.core.state import STATS, FacilityRead, Mood, TurnState
from umabot.device.port import Frame
from umabot.navigation.actor import Actor
from umabot.navigation.dialogs import DialogSpec
from umabot.navigation.graph import ScreenGraph
from umabot.navigation.navigator import Navigator, Observation, PauseRequested, Perception
from umabot.perception.classify.screens import Screen, ScreenGuess
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.readers.base import Unsure
from umabot.policy.career import CareerPolicy
from umabot.policy.flows.base import TurnScratch
from umabot.policy.memory import MemoryStore
from umabot.policy.readers import CareerReaders
from umabot.policy.scenarios import load_scenario
from umabot.policy.trainees.plan import load_plans
from umabot.policy.types import Candidate, TurnDecision
from umabot.supervisor.bot import Bot, BotContext, Cancel, Confirm, Do, Done, Hold, Step
from umabot.supervisor.codes import ExitCode
from umabot.supervisor.recovery import Recovery
from umabot.telemetry.rundb import RunDb

LIB = TemplateLibrary(TEMPLATES)
GRAPH = ScreenGraph.load(ROOT / "config" / "graph.yaml", LIB.names())
PLAN = next(p for p in load_plans() if p.use)
FACILITIES = ("speed", "stamina", "power", "guts", "wit")


def read(facility: str, failure: int = 0, level: int = 1, **gains: int) -> FacilityRead:
    return FacilityRead.model_validate(
        {
            "facility": facility,
            "level": level,
            "gains": {**dict.fromkeys(STATS, 0), "sp": 0, **gains},
            "failure": failure,
            "bonds": ("blue",),
            "bond_fill": (30,),
            "hints": 0,
            "performance_gain": {"vo": 12, "da": 8},
        }
    )


READS = {
    "speed": read("speed", speed=32),
    "stamina": read("stamina", stamina=20),
    "power": read("power", power=20),
    "guts": read("guts", guts=20),
    "wit": read("wit", wit=20),
}


@pytest.fixture
def db(tmp_path: Path) -> RunDb:
    return RunDb(tmp_path / "umabot.sqlite", clock=lambda: WALL0)


# --- unit: the policy with fake readers --------------------------------------------------------------------------


def frame() -> Frame:
    from tests.policy.test_career import VP

    return Frame(np.zeros((1080, 1920, 3), np.uint8), 0.0, VP)


def obs(screen: Screen, dialog: DialogSpec | None = None) -> Observation:
    return Observation(frame(), ScreenGuess(screen, 1.0), dialog)


def ctx(career: str, turn: int | None, state: TurnState | None = None, recovered: str | None = None) -> BotContext:
    return BotContext(career, turn, None, None, state=state, recovered=recovered)


def policy(
    tmp_path: Path,
    db: RunDb,
    facility: Callable[[Frame, str | None], FacilityRead] | None = None,
    **kw: object,
) -> CareerPolicy:
    def unsure(f: Frame, expect: str | None) -> FacilityRead:
        raise Unsure("facility", "unreadable")

    readers = CareerReaders(turn_state=lambda f: turn_state(), facility=facility or unsure, has=lambda f, name: False)
    return CareerPolicy(
        load_scenario("grand_concert"),
        PLAN,
        readers,
        db,
        CareerConfig(),
        GRAPH,
        tmp_path / "run",
        log=lambda s: None,
        **kw,  # type: ignore[arg-type]
    )


def dialog(did: str) -> DialogSpec:
    return REG.get(did)


def test_rest_in_camp_uses_rest_recreation(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    # fans seen above every entry requirement ahead (else the race list is looked at first: planner/entry.py)
    store = MemoryStore(db, career)
    store.open(PLAN.card, "grand_concert")
    store.update(fans=30000)
    p = policy(tmp_path, db)
    s = turn_state(turn=38)  # summer camp, mood Good: no gate
    assert p.next(obs(Screen.CAREER_TURN), ctx(career, 38, s)) == Do("open_training")
    rest = TurnDecision(chosen=Candidate(kind="rest", rules=("GC-ENERGY-01",)), layer="gate", rules=("GC-ENERGY-01",))
    p._scratch = TurnScratch(turn=38, state=s, decision=rest)  # a decision made on an earlier visit
    assert p.next(obs(Screen.CAREER_TURN), ctx(career, 38, s)) == Do("rest_recreation")
    s30 = turn_state(turn=30)
    p._scratch = TurnScratch(turn=30, state=s30, decision=rest)
    assert p.next(obs(Screen.CAREER_TURN), ctx(career, 30, s30)) == Do("rest")


def test_confirm_only_the_decided_dialog(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = policy(tmp_path, db)
    s = turn_state(turn=8, mood=Mood.BAD)
    assert p.next(obs(Screen.CAREER_TURN), ctx(career, 8, s)) == Do("recreation")
    assert p.next(obs(Screen.DIALOG, dialog("rest_confirm")), ctx(career, 8)) == Cancel()
    assert MemoryStore(db, career).open(PLAN.card, "grand_concert").recreations_used == 0
    assert p.next(obs(Screen.DIALOG, dialog("recreation_confirm")), ctx(career, 8)) == Confirm()
    assert MemoryStore(db, career).open(PLAN.card, "grand_concert").recreations_used == 1


def test_dialog_without_a_decision_is_cancelled(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = policy(tmp_path, db)
    s = turn_state(turn=8)
    p.next(obs(Screen.CAREER_TURN), ctx(career, 8, s))  # scan decision only
    assert p.next(obs(Screen.DIALOG, dialog("infirmary_confirm")), ctx(career, 8)) == Cancel()


def test_infirmary_decision_confirms_and_counts(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = policy(tmp_path, db)
    s = turn_state(turn=8, infirmary_active=True)
    assert p.next(obs(Screen.CAREER_TURN), ctx(career, 8, s)) == Do("infirmary")
    assert p.next(obs(Screen.DIALOG, dialog("infirmary_confirm")), ctx(career, 8)) == Confirm()
    assert MemoryStore(db, career).open(PLAN.card, "grand_concert").infirmary_used == 1


def test_infirmary_once_per_turn(tmp_path: Path, db: RunDb) -> None:
    # old UmaBot home.py: `memory["infirmary_turn"] != t` (the same turn showing again after a visit goes on)
    career = db.open_career()
    p = policy(tmp_path, db)
    s = turn_state(turn=8, infirmary_active=True)
    assert p.next(obs(Screen.CAREER_TURN), ctx(career, 8, s)) == Do("infirmary")
    assert p.next(obs(Screen.DIALOG, dialog("infirmary_confirm")), ctx(career, 8)) == Confirm()
    assert MemoryStore(db, career).open(PLAN.card, "grand_concert").infirmary_turn == 8
    assert p.next(obs(Screen.CAREER_TURN), ctx(career, 8, s)) == Do("open_training")
    assert db.decisions(career)[-1].chosen == "scan"


def test_recreation_unregistered_falls_back_to_rest(tmp_path: Path, db: RunDb) -> None:  # plan ruling 6
    career = db.open_career()
    p = policy(tmp_path, db)
    s = turn_state(turn=8, mood=Mood.BAD)
    assert p.next(obs(Screen.CAREER_TURN), ctx(career, 8, s)) == Do("recreation")
    got = p.next(obs(Screen.CAREER_TURN), ctx(career, 8, s, recovered="unregistered_dialog:recreation"))
    assert got == Do("rest")
    assert db.decisions(career)[-1].rules == ["M4-NO-RECREATION"]
    assert p.next(obs(Screen.DIALOG, dialog("rest_confirm")), ctx(career, 8)) == Confirm()
    assert MemoryStore(db, career).open(PLAN.card, "grand_concert").rests_used == 1


def scan_policy(tmp_path: Path, db: RunDb) -> tuple[CareerPolicy, str]:
    career = db.open_career()
    p = policy(tmp_path, db)  # its facility reader always refuses
    assert p.next(obs(Screen.CAREER_TURN), ctx(career, 8, turn_state(turn=8))) == Do("open_training")
    return p, career


def test_unreadable_facility_three_times_pauses(tmp_path: Path, db: RunDb) -> None:
    p, career = scan_policy(tmp_path, db)
    assert p.next(obs(Screen.TRAINING_PREVIEW), ctx(career, 8)) == Hold(0.5)
    assert p.next(obs(Screen.TRAINING_PREVIEW), ctx(career, 8)) == Hold(0.5)
    with pytest.raises(PauseRequested, match="facility"):
        p.next(obs(Screen.TRAINING_PREVIEW), ctx(career, 8))


def test_no_turn_state_goes_back_to_read_it(tmp_path: Path, db: RunDb) -> None:
    career = db.open_career()
    p = policy(tmp_path, db)  # a fresh policy on the training screen, memory without a turn state
    assert p.next(obs(Screen.TRAINING_PREVIEW), ctx(career, None)) == Do("back_training")


# --- the Bot on a scripted game -----------------------------------------------------------------------------------


class UntilTurn:
    """The career policy, then Done when the turn screen reads `turn` (the next turn)."""

    def __init__(self, inner: CareerPolicy, turn: int) -> None:
        self.inner = inner
        self.turn = turn

    def next(self, o: Observation, c: BotContext) -> Step:
        if c.state is not None and c.state.turn == self.turn:
            return Done()
        return self.inner.next(o, c)


class Game:
    def __init__(self, tmp_path: Path, start: str, db: RunDb, reads: Mapping[str, FacilityRead]) -> None:
        turn = image("screens/career_turn/dev-a-c8d96249393a.png")
        training = image("screens/training_preview/fs-20261112-195143-760.png")
        states: dict[str, np.ndarray] = {"turn": turn.copy(), "turn9": turn.copy()}
        for i, f in enumerate(FACILITIES):  # each selected facility is its own look (the tap must change the frame)
            img = training.copy()
            img[300:700, 1200:1900] = 30 + 40 * i
            states[f"train_{f}"] = img
        screens = {"turn": Screen.CAREER_TURN, "turn9": Screen.CAREER_TURN}
        screens.update({f"train_{f}": Screen.TRAINING_PREVIEW for f in FACILITIES})
        moves: dict[tuple[str, str], str] = {("turn", "open_training"): "train_speed"}
        for a in FACILITIES:
            moves[(f"train_{a}", "back_training")] = "turn"
            moves[(f"train_{a}", "train")] = "turn9"
            for b in FACILITIES:
                if a != b:
                    moves[(f"train_{a}", f"select_{b}")] = f"train_{b}"
        self.clock = FakeClock()
        self.dev = ScriptDevice(states, start, moves, clock=self.clock)  # type: ignore[arg-type]
        self.tmp = tmp_path
        self.db = db
        self.reads = reads
        dev = self.dev
        lib = ScriptLib(TEMPLATES, dev, {})

        def which(f: Frame) -> str | None:
            return dev.state_of(f.image)

        def classify(f: Frame) -> ScreenGuess:
            st = which(f)
            screen = screens.get(st, Screen.UNKNOWN) if st else Screen.UNKNOWN
            return ScreenGuess(screen, 0.0 if screen is Screen.UNKNOWN else 1.0)

        def selected(f: Frame) -> str:
            st = which(f)
            assert st is not None and st.startswith("train_")
            return st.removeprefix("train_")

        def turn_of(f: Frame) -> TurnState:
            return turn_state(turn=9 if which(f) == "turn9" else 8)

        self.selected = selected
        self.turn_state = turn_of
        self.facility_reads: list[str | None] = []

        def facility(f: Frame, expect: str | None) -> FacilityRead:
            self.facility_reads.append(expect)
            sel = selected(f)
            if expect is not None and sel != expect:
                raise Unsure("selected", f"banner says {sel}, expected {expect}")
            return reads[sel]

        self.readers = CareerReaders(turn_state=turn_of, facility=facility, has=lambda f, n: False)
        logs: list[str] = []
        actor = Actor(dev, lib, NoOcr(), log=logs.append, clock=self.clock.now, sleep=self.clock.sleep)
        nav = Navigator(
            dev,
            actor,
            lib,
            Perception(
                classify=classify,
                identify=lambda f, g: None,
                selected=selected,
                turn=lambda f: turn_of(f).turn,
                turn_state=turn_of,
            ),
            GRAPH,
            REG,
            NavConfig(),
            tmp_path,
            clock=self.clock.now,
            sleep=self.clock.sleep,
            log=logs.append,
        )
        self.logs = logs
        hb = Beats(self.clock)
        rec = Recovery(
            nav,
            CloseTimes(self.clock),
            lambda: None,
            Notes(),
            db,
            "run-1",
            tmp_path,
            RecoveryConfig(),
            launch_timeout_s=180.0,
            clock=self.clock.now,
            sleep=self.clock.sleep,
            beat=lambda: hb.beat("recovering", None),
            log=logs.append,
        )
        self.nav, self.rec, self.hb = nav, rec, hb

    def bot(self, policy_: UntilTurn) -> Bot:
        b = Bot(
            self.nav,
            self.rec,
            self.nav.perception,
            self.db,
            self.hb,
            Notes(),
            policy_,
            CloseTimes(self.clock),
            "run-1",
            self.tmp,
            clock=self.clock.now,
            sleep=self.clock.sleep,
            log=self.logs.append,
        )
        self.nav.on_tick = b.on_tick
        self.rec.beat = b.recovery_beat
        return b

    def policy(self) -> UntilTurn:
        p = CareerPolicy(
            load_scenario("grand_concert"),
            PLAN,
            self.readers,
            self.db,
            CareerConfig(),
            GRAPH,
            self.tmp / "run",
            log=self.logs.append,
        )
        return UntilTurn(p, 9)


def test_full_turn_through_the_bot(tmp_path: Path, db: RunDb) -> None:  # speed selected on arrival; speed wins
    g = Game(tmp_path, "turn", db, READS)
    assert g.bot(g.policy()).run(resume=False) == ExitCode.OK
    assert g.dev.labels == [
        "open_training",
        "select_stamina",
        "select_power",
        "select_guts",
        "select_wit",
        "select_speed",
        "train",
    ]
    (career,) = [db.current_career()]
    assert career is not None
    assert [d.chosen for d in db.decisions(career)] == ["scan", "train:speed"]
    assert MemoryStore(db, career).open(PLAN.card, "grand_concert").last_state is not None


def test_resumed_turn_rescans_before_training(tmp_path: Path, db: RunDb) -> None:  # Review Focus 1: fresh policy
    career = db.open_career()
    st8 = turn_state(turn=8)
    db.seen(career, 8, st8, "career_turn")
    db.intend(career, 8, "train")  # the previous run chose and began; this one knows nothing of it
    store = MemoryStore(db, career)
    store.open(PLAN.card, "grand_concert")
    store.update(last_state=st8)
    g = Game(tmp_path, "train_speed", db, READS)
    assert g.bot(g.policy()).run(resume=True) == ExitCode.OK
    assert g.dev.labels[:5] == ["select_stamina", "select_power", "select_guts", "select_wit", "select_speed"]
    assert g.dev.labels.count("train") == 1 and g.dev.labels[-1] == "train"
    assert g.dev.labels.count("select_speed") == 1


# --- speed: the other facilities from the packets (owner 2026-11-17; 296 select taps a career, ~2.4 s each) -----------


def _packet_turn(turn: int, speed_gain: int = 10) -> object:
    from umabot.device.packets.turn import PacketFacility, PacketTurn

    def pf(name: str, cid: int, **g: int) -> PacketFacility:
        return PacketFacility(
            facility=name,  # type: ignore[arg-type]
            command_id=cid,
            level=1,
            enabled=True,
            failure=0,
            gains={**dict.fromkeys(STATS, 0), "sp": 0, **g},
            energy=-20,
            partners=(1, 102),
            bonds=(30, 40),
            hints=(1,),
            performance_gain={"vo": 12, "da": 8},
        )

    return PacketTurn(
        t=1.0,
        turn=turn,
        year="junior",
        scenario_id=6,
        card_id=106801,
        energy=70,
        max_energy=100,
        mood=Mood.GOOD,
        stats=dict.fromkeys(STATS, 100),
        caps=dict.fromkeys(STATS, 1300),
        skill_pts=100,
        fans=1000,
        effects=(),
        facilities=(
            pf("speed", 101, speed=speed_gain),
            pf("stamina", 105, stamina=40),
            pf("power", 102, power=9),
            pf("guts", 103, guts=8),
            pf("wit", 106, wit=7),
        ),
        events=(),
    )


def test_packet_facility_reads_mirror_the_screen_reads() -> None:
    from umabot.device.packets.turn import packet_facility_reads

    reads = packet_facility_reads(_packet_turn(8))  # type: ignore[arg-type]
    assert set(reads) == set(FACILITIES)
    s = reads["stamina"]
    assert (s.facility, s.level, s.failure, s.gains["stamina"], s.hints) == ("stamina", 1, 0, 40, 1)
    assert s.bond_fill == (30, 40) and s.bonds == ("blue", "blue")
    assert s.performance_gain == {"vo": 12, "da": 8}


def _packet_policy(tmp_path: Path, db: RunDb, pt: object) -> tuple[CareerPolicy, str]:
    career = db.open_career()
    readers = CareerReaders(
        turn_state=lambda f: turn_state(),
        facility=lambda f, expect: read("speed", speed=10, power=0),
        has=lambda f, name: False,
        packet_turn=lambda: pt,  # type: ignore[arg-type,return-value]
    )
    p = CareerPolicy(
        load_scenario("grand_concert"),
        PLAN,
        readers,
        db,
        CareerConfig(packet_facilities=True),
        GRAPH,
        tmp_path / "run",
        log=lambda s: None,
    )
    assert p.next(obs(Screen.CAREER_TURN), ctx(career, 8, turn_state(turn=8))) == Do("open_training")
    return p, career


def test_a_packet_that_agrees_with_the_screen_spares_the_other_four_taps(tmp_path: Path, db: RunDb) -> None:
    p, career = _packet_policy(tmp_path, db, _packet_turn(8))
    got = p.next(obs(Screen.TRAINING_PREVIEW), ctx(career, 8))
    last = db.decisions(career)[-1]
    assert last.inputs["source"] == "packets" and last.chosen.startswith("train:")  # decided on the first look
    assert got == Do(f"select_{last.chosen.split(':')[1]}")  # straight to the pick: no scan taps


def test_a_packet_that_disagrees_or_is_stale_falls_back_to_the_scan(tmp_path: Path, db: RunDb) -> None:
    p, career = _packet_policy(tmp_path, db, _packet_turn(8, speed_gain=11))  # the screen reads Speed +10
    assert p.next(obs(Screen.TRAINING_PREVIEW), ctx(career, 8)) == Do("select_stamina")  # the scan's next tap
    assert not db.decisions(career)[-1].chosen.startswith("train:")  # no decision yet: the scan goes on
    p, career = _packet_policy(tmp_path, db, _packet_turn(7))  # last turn's packet
    p.next(obs(Screen.TRAINING_PREVIEW), ctx(career, 8))
    assert all(r.inputs.get("source") != "packets" for r in db.decisions(career))


# --- an unreadable selected facility with this turn's packets (live 2026-11-22, Maruzensky turn 77) ---------------


def _unreadable_speed_policy(
    tmp_path: Path, db: RunDb, pt: object, selected: Callable[[Frame], tuple[str, int]]
) -> tuple[CareerPolicy, str, list[str]]:
    """Speed's gains can't be read (an "8" under the glyph margin); every other facility reads as the packet has it."""
    career = db.open_career()
    seen: list[str] = []

    def facility(f: Frame, expect: str | None) -> FacilityRead:
        seen.append(expect or "?")
        if expect in (None, "speed"):
            raise Unsure("speed", "digit 2 after '+1': 8 0.90 vs 3 0.80")
        return read(expect, **{expect: 40 if expect == "stamina" else {"power": 9, "guts": 8, "wit": 7}[expect]})

    readers = CareerReaders(
        turn_state=lambda f: turn_state(),
        facility=facility,
        has=lambda f, name: False,
        packet_turn=lambda: pt,  # type: ignore[arg-type,return-value]
        selected=selected,
    )
    p = CareerPolicy(
        load_scenario("grand_concert"),
        PLAN,
        readers,
        db,
        CareerConfig(packet_facilities=True),
        GRAPH,
        tmp_path / "run",
        log=lambda s: None,
    )
    assert p.next(obs(Screen.CAREER_TURN), ctx(career, 8, turn_state(turn=8))) == Do("open_training")
    return p, career, seen


def test_an_unreadable_facility_is_crossed_by_another_that_matches_the_packets(tmp_path: Path, db: RunDb) -> None:
    """Speed is refused three times; the bot reads Stamina instead, which matches this turn's packet, so the packet
    gives all five, Speed included. Picking Speed, it checks the banner says Speed before Train: no gains needed."""
    p, career, _ = _unreadable_speed_policy(tmp_path, db, _packet_turn(8, speed_gain=60), lambda f: ("speed", 1))
    steps = [p.next(obs(Screen.TRAINING_PREVIEW), ctx(career, 8)) for _ in range(3)]
    assert steps[-1] == Do("select_stamina")  # two holds, then another facility instead of a pause
    assert p.next(obs(Screen.TRAINING_PREVIEW), ctx(career, 8)) == Do("select_speed")  # decided from the packets
    last = db.decisions(career)[-1]
    assert last.chosen == "train:speed" and last.inputs["source"] == "packets"
    assert p.next(obs(Screen.TRAINING_PREVIEW), ctx(career, 8)) == Do("train")  # the banner says Speed


def test_the_banner_must_name_the_pick_before_train(tmp_path: Path, db: RunDb) -> None:
    banner = iter([("speed", 1), ("power", 1)])  # the first look: on Speed; after select_speed the banner says Power
    p, career, _ = _unreadable_speed_policy(tmp_path, db, _packet_turn(8, speed_gain=60), lambda f: next(banner))
    for _ in range(4):
        p.next(obs(Screen.TRAINING_PREVIEW), ctx(career, 8))
    assert p.next(obs(Screen.TRAINING_PREVIEW), ctx(career, 8)) == Do("select_speed")  # not Train


def test_an_unreadable_facility_without_this_turns_packet_still_pauses(tmp_path: Path, db: RunDb) -> None:
    p, career, _ = _unreadable_speed_policy(tmp_path, db, _packet_turn(7), lambda f: ("speed", 1))  # a stale packet
    p.next(obs(Screen.TRAINING_PREVIEW), ctx(career, 8))
    p.next(obs(Screen.TRAINING_PREVIEW), ctx(career, 8))
    with pytest.raises(PauseRequested, match="unreadable 3 times"):
        p.next(obs(Screen.TRAINING_PREVIEW), ctx(career, 8))


# --- CM23 C3: the career's legacies and aptitudes recorded from this turn's packet ------------------------------------

APTS = {
    "Turf": "A", "Dirt": "G", "Sprint": "E", "Mile": "C", "Medium": "A", "Long": "A",
    "Front": "S", "Pace": "B", "Late": "C", "End": "G",
}  # fmt: skip


def _legacy_memory(tmp_path: Path, db: RunDb, pt_turn: int) -> dict[str, object]:
    """One look at the turn-8 screen with a packet of `pt_turn` that carries legacies; the stored memory."""
    import json

    pt = _packet_turn(pt_turn).model_copy(update={"legacy_ids": (41, 57), "aptitudes": APTS})  # type: ignore[attr-defined]
    career = db.open_career()
    readers = CareerReaders(
        turn_state=lambda f: turn_state(),
        facility=lambda f, expect: read("speed", speed=10),
        has=lambda f, name: False,
        packet_turn=lambda: pt,
    )
    p = CareerPolicy(
        load_scenario("grand_concert"), PLAN, readers, db, CareerConfig(), GRAPH, tmp_path / "run", log=lambda s: None
    )
    assert p.next(obs(Screen.CAREER_TURN), ctx(career, 8, turn_state(turn=8))) == Do("open_training")  # play unchanged
    stored = db.load_memory(career)
    assert stored is not None
    mem: dict[str, object] = json.loads(stored)
    return mem


def test_this_turns_packet_records_the_legacy_and_aptitudes(tmp_path: Path, db: RunDb) -> None:
    mem = _legacy_memory(tmp_path, db, 8)
    assert mem["legacy_ids"] == [41, 57] and mem["aptitudes"] == APTS


def test_a_stale_packet_records_nothing(tmp_path: Path, db: RunDb) -> None:
    mem = _legacy_memory(tmp_path, db, 7)
    assert mem["legacy_ids"] is None and mem["aptitudes"] is None
