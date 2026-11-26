"""The navigator (plan M3 Task 7): one declared input per edge, verified arrival, interrupts in registry order, and no
input on a frame it isn't sure of.

Every test runs a `ScriptDevice` (tests/navigation/script_device.py) on a fake clock. States are fixture frames;
the screen and the dialog of each state come from lookups, not the real classifier, so the tests are fast. The real
template library and the real dialog registry (config/dialogs.yaml) are used; buttons Task 6 hasn't cut yet are
placed by `ScriptLib`.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

import cv2
import numpy as np
import pytest

from tests.navigation.script_device import FakeClock, ScriptDevice, ScriptLib, changing_frames
from umabot.core.config import NavConfig
from umabot.core.geometry import ref_to_norm
from umabot.device.port import Frame
from umabot.navigation.actor import Actor
from umabot.navigation.dialogs import DialogRegistry, DialogSpec, checkbox_ticked
from umabot.navigation.graph import ScreenGraph
from umabot.navigation.navigator import (
    CARAT_CONFIRM_S,
    ERROR_RETRIES,
    CaratPause,
    NavError,
    Navigator,
    Observation,
    PauseRequested,
    Perception,
)
from umabot.perception.classify.screens import Screen, ScreenGuess
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.training import FACILITY_PTS

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures"
TEMPLATES = ROOT / "assets" / "templates"
REG = DialogRegistry.load(ROOT / "config" / "dialogs.yaml", TemplateLibrary(TEMPLATES).names(), log=lambda s: None)
CFG = NavConfig()

# graph_small.yaml (Task 2) plus the edges these tests need: a facility select, an event advance (a change edge),
# the career menu (opens an info popup), the infirmary (guarded) and a skill buy sent through Actor.confirm.
EXTRA_EDGES = """
  - id: open_recover_tp
    from: home
    tap: {template: tp_header, offset: [167, 10]}
    to: [home]
    timeout_s: 30
    change: true
  - id: select_speed
    from: training_preview
    tap: {facility: speed}
    to: [training_preview]
    timeout_s: 10
    change: true
    guard: facility_not_selected
    arg: speed
  - id: advance_event
    from: event_dialogue
    tap: {at: [555, 880]}
    to: [event_dialogue, event_choice, career_turn]
    timeout_s: 10
    change: true
    change_region: [264, 790, 580, 160]
  - id: open_menu
    from: career_turn
    tap: {template: menu_button}
    to: [popup]
    timeout_s: 10
    opens: career_menu
  - id: infirmary
    from: career_turn
    tap: {at: [350, 960]}
    to: [dialog]
    timeout_s: 10
    opens: infirmary_confirm
    guard: infirmary_active
  - id: open_career
    from: home
    tap: {at: [745, 925]}
    to: [continue_career]
    timeout_s: 15
    guard: career_in_progress
  - id: open_races
    from: career_turn
    tap: {template: races_button}
    to: [skill_list]
    timeout_s: 15
    guard: unlocked
    arg: lock_races
  - id: open_races_warned
    from: career_turn
    tap: {at: [760, 960]}
    to: [skill_list, dialog]
    timeout_s: 15
    opens: consecutive_races
  - id: choose_2
    from: event_choice
    tap: {template: choice_row, index: 2}
    to: [career_turn]
    timeout_s: 10
    commit: true
  - id: choose_5
    from: event_choice
    tap: {template: choice_row, index: 5}
    to: [career_turn]
    timeout_s: 10
    commit: true
  - id: view_results
    from: paddock
    tap: {template: view_results}
    to: [race_placing, result]
    timeout_s: 30
    on_unknown: pause
  - id: watch_race
    from: paddock
    tap: {template: paddock_race}
    to: [dialog]
    timeout_s: 15
    opens: race_playback
  - id: race_skip
    from: race_view
    tap: {template: race_skip}
    to: [race_view, race_placing, result]
    timeout_s: 30
    change: true
    on_unknown: pause
  - id: buy_skill
    from: skill_list
    tap: {at: [700, 990]}
    to: [skill_list]
    timeout_s: 10
    change: true
    commit: true
    confirm: true
  - id: scroll_skills
    from: skill_list
    drag: {from: [520, 760], to: [520, 470]}
    to: [skill_list]
    timeout_s: 10
    change: true
  - id: new_career
    from: home
    tap: {template: career_idle}
    to: [scenario_select]
    timeout_s: 30
    guard: career_idle
  - id: pick_row_2
    from: event_choice
    tap: {template: choice_row, index: 2, offset: [111, -46]}
    to: [career_turn]
    timeout_s: 10
    commit: true
  - id: open_rp_restore
    from: career_turn
    tap: {at: [555, 500]}
    to: [dialog]
    timeout_s: 10
    commit: true
    opens: rp_restore
"""
GRAPH_SCREENS = (
    Screen.CAREER_TURN,
    Screen.TRAINING_PREVIEW,
    Screen.SKILL_LIST,
    Screen.LOADING,
    Screen.EVENT_CHOICE,
    Screen.EVENT_DIALOGUE,
)


@cache
def image(rel: str) -> np.ndarray:
    out = cv2.imread(str(FIX / rel))
    assert out is not None, rel
    return out


@cache
def unticked(rel: str) -> np.ndarray:
    """The frame with its "Do not show again" tick turned grey (same grey level, so the box template still matches)."""
    img = image(rel).copy()
    x0, y0, x1, y1 = 437, 565, 479, 609  # the box (fact D1, Task 5 ledger)
    box = img[y0:y1, x0:x1]
    hsv = cv2.cvtColor(box, cv2.COLOR_BGR2HSV)
    green = (hsv[..., 0] >= 35) & (hsv[..., 0] <= 85) & (hsv[..., 1] >= 100)
    grey = cv2.cvtColor(box, cv2.COLOR_BGR2GRAY)
    box[green] = np.repeat(grey[green][:, None], 3, axis=1)
    return img


def states() -> dict[str, np.ndarray | Sequence[np.ndarray]]:
    return {
        "turn": image("screens/career_turn/fs-20261112-195119-792.png"),
        "turn2": image("screens/career_turn/golden-b-6a1713417569.png"),  # summer camp: no Rest button
        "training": image("screens/training_preview/fs-20261112-195143-760.png"),
        "training2": image("screens/training_preview/dev-a-187ace.png"),
        "skills": image("screens/skill_list/fs-20261112-195157-368.png"),
        "rest": image("dialogs/rest_confirm/golden-b-f5af51ef2ada.png"),  # "Do not show again" ticked
        "rest_off": unticked("dialogs/rest_confirm/golden-b-f5af51ef2ada.png"),
        "bonus": image("dialogs/bonuses_updated/dev-a-cf7920bbe92e.png"),
        "menu": image("dialogs/career_menu/20261112-163238-621.png"),
        "carat": image("screens/carat_dialog/20261112-163559-023.png"),
        "home": image("screens/home/golden-c-5e5d4b1b3318.png"),
        "event": image("screens/event_dialogue/dev-a-6155f19652a8.png"),
        "event2": image("screens/event_dialogue/golden-b-4d3589c67416.png"),
        "choice": image("screens/event_choice/dev-a-13e50cbd826e.png"),
        "session": image("dialogs/session_error/golden-c-ba91f04f3c5c.png"),
        "conn": image("dialogs/connection_error/live-20261118-153035-career.png"),
        "loading": image("screens/loading/dev-a-46e9ab28d5f6.png"),
        "paddock": image("screens/paddock/dev-a-44f31707739c.png"),
        "rp": image("dialogs/rp_restore/live-20261121-9c4a8a25de50.png"),  # Not enough RP: No / Restore (M7 dailies)
        "badge": image("screens/career_turn/fs-20261112-195119-792.png").copy(),  # a turn screen that is "Connecting"
        "badge_odd": image("screens/transition/dev-a-c758cb3c6bb2.png").copy(),  # an unknown one
        "odd": image("screens/transition/dev-a-c758cb3c6bb2.png"),
        "black": np.zeros((1080, 1920, 3), np.uint8),
        "anim": changing_frames(),
    }


SCREENS = {
    "turn": Screen.CAREER_TURN,
    "turn2": Screen.CAREER_TURN,
    "training": Screen.TRAINING_PREVIEW,
    "training2": Screen.TRAINING_PREVIEW,
    "skills": Screen.SKILL_LIST,
    "rest": Screen.DIALOG,
    "rest_off": Screen.DIALOG,
    "bonus": Screen.POPUP,
    "menu": Screen.POPUP,
    "carat": Screen.CARAT_DIALOG,
    "home": Screen.HOME,
    "event": Screen.EVENT_DIALOGUE,
    "event2": Screen.EVENT_DIALOGUE,
    "choice": Screen.EVENT_CHOICE,
    "loading": Screen.LOADING,
    "paddock": Screen.PADDOCK,
    "rp": Screen.DIALOG,
    "badge": Screen.CAREER_TURN,
}
DIALOGS: dict[str, str | None] = {
    "rest": "rest_confirm",
    "rest_off": "rest_confirm",
    "bonus": "bonuses_updated",
    "menu": "career_menu",
    "carat": "carat",
    "session": "session_error",
    "conn": "connection_error",
    "rp": "rp_restore",
}
PLACED = {  # buttons with no template yet (Task 6), placed on the states that show them
    "training_button": {"turn": (552, 840)},
    "skills_button": {"turn": (555, 960)},
    "choice_row": {"choice": (555, 600)},
}


class FakeOcr:
    def __init__(self, text: str = "") -> None:
        self.text = text

    def read_text(self, img: np.ndarray, box: tuple[int, int, int, int] | None = None, multiline: bool = False) -> str:
        return self.text


@dataclass
class Rig:
    nav: Navigator
    dev: ScriptDevice
    clock: FakeClock
    ticks: list[Observation | None] = field(default_factory=list)
    logs: list[str] = field(default_factory=list)


def rig(
    tmp_path: Path,
    start: str,
    moves: Mapping[tuple[str, str], str] | None = None,
    *,
    screens: Mapping[str, Screen] | None = None,
    dialogs: Mapping[str, str | None] | None = None,
    placed: Mapping[str, Mapping[str, object]] | None = None,
    selected: Callable[[Frame], str] = lambda f: "power",
    conf: float = 1.0,
    ocr_text: str = "",
    cfg: NavConfig = CFG,
    graph: ScreenGraph | None = None,
    extra: Mapping[str, np.ndarray] | None = None,
    busy_states: Collection[str] = (),
    **dev_kw: object,
) -> Rig:
    clock = FakeClock()
    dev = ScriptDevice({**states(), **(extra or {})}, start, moves, clock=clock, **dev_kw)  # type: ignore[arg-type]
    scr = {**SCREENS, **(screens or {})}
    dlg = {**DIALOGS, **(dialogs or {})}
    lib = ScriptLib(TEMPLATES, dev, {**PLACED, **(placed or {})})  # type: ignore[dict-item]

    def classify(f: Frame) -> ScreenGuess:
        st = dev.state_of(f.image)
        screen = scr.get(st, Screen.UNKNOWN) if st is not None else Screen.UNKNOWN
        return ScreenGuess(screen, 0.0 if screen is Screen.UNKNOWN else conf)

    def identify(f: Frame, g: ScreenGuess) -> DialogSpec | None:
        st = dev.state_of(f.image)
        did = dlg.get(st) if st is not None else None
        return REG.get(did) if did else None

    def turn(f: Frame) -> int:
        raise Unsure("turn", "not read in these tests")

    def busy(f: Frame) -> bool:
        return dev.state_of(f.image) in busy_states

    perception = Perception(classify=classify, identify=identify, selected=selected, turn=turn, busy=busy)
    actor = Actor(dev, lib, FakeOcr(ocr_text), log=lambda s: None, clock=clock.now, sleep=clock.sleep)
    out = Rig(nav=None, dev=dev, clock=clock)  # type: ignore[arg-type]
    out.nav = Navigator(
        dev,
        actor,
        lib,
        perception,
        graph if graph is not None else _graph(tmp_path),
        REG,
        cfg,
        tmp_path,
        clock=clock.now,
        sleep=clock.sleep,
        on_tick=out.ticks.append,
        log=out.logs.append,
    )
    return out


_GRAPH: dict[str, ScreenGraph] = {}


def _graph(tmp_path: Path) -> ScreenGraph:
    if "g" not in _GRAPH:
        p = tmp_path / "graph.yaml"
        p.write_text(Path(__file__).with_name("graph_small.yaml").read_text(encoding="utf-8") + EXTRA_EDGES, "utf-8")
        _GRAPH["g"] = ScreenGraph.load(p, screens=GRAPH_SCREENS)
    return _GRAPH["g"]


def saved(run_dir: Path, kind: str) -> list[Path]:
    return sorted((run_dir / "anomalies").glob(f"*-{kind}.png"))


def no_input(dev: ScriptDevice) -> bool:
    return dev.clicks == [] and dev.keys == []


# --- the test frames are what the tests say they are -------------------------------------------------------------


def test_fixture_frames_show_the_buttons_the_tests_rely_on() -> None:
    lib = TemplateLibrary(TEMPLATES)
    s = states()
    assert lib.find(s["turn"], "rest_button") is not None  # type: ignore[arg-type]
    assert lib.find(s["turn2"], "rest_button") is None  # type: ignore[arg-type]
    assert lib.find(s["turn"], "infirmary_off") is not None  # type: ignore[arg-type]
    assert lib.find(s["home"], "career_idle") is None  # type: ignore[arg-type]  # a career in progress
    assert lib.find(HOME_IDLE["home_idle"], "career_idle") is not None
    assert lib.find(s["training"], "back_button") is not None  # type: ignore[arg-type]
    assert lib.find(s["bonus"], "close_button") is not None  # type: ignore[arg-type]
    assert lib.find(s["rest_off"], "ok_button") is not None  # type: ignore[arg-type]
    vp = ScriptDevice(s, "turn").viewport
    assert checkbox_ticked(Frame(s["rest"], 0.0, vp), lib) is True  # type: ignore[arg-type]
    assert checkbox_ticked(Frame(s["rest_off"], 0.0, vp), lib) is False  # type: ignore[arg-type]
    for name in ("turn", "training", "rest", "bonus", "home", "event", "black"):
        assert lib.find(s[name], "carat_icon") is None  # type: ignore[arg-type]
    assert lib.find(s["carat"], "carat_icon") is not None  # type: ignore[arg-type]


# --- run: one input per edge, verified arrival --------------------------------------------------------------------


def test_run_edge_arrives(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", {("turn", "open_training"): "training"})
    obs = r.nav.run("open_training")
    assert obs.screen is Screen.TRAINING_PREVIEW and obs.dialog is None
    assert r.dev.clicks == [(ref_to_norm(552, 840), "open_training")] and r.dev.keys == []


def test_no_second_tap_while_screen_changes(tmp_path: Path) -> None:  # Review Focus 1: 3 s of changing frames
    r = rig(tmp_path, "turn", {("turn", "open_training"): "training"}, lead_in={"training": 3.0})
    obs = r.nav.run("open_training")
    assert r.dev.labels == ["open_training"] and obs.screen is Screen.TRAINING_PREVIEW
    assert r.clock.now() >= 3.0 + CFG.still_s


def test_no_second_tap_while_the_game_lags_on_the_source(tmp_path: Path) -> None:  # Review Focus 1
    lag = np.array(states()["turn"], copy=True)  # the same picture for 2 s after the tap, then the destination
    r = rig(
        tmp_path,
        "turn",
        {("turn", "open_training"): "lag"},
        screens={"lag": Screen.CAREER_TURN},
        after={"lag": (2.0, "training")},
        extra={"lag": lag},
    )
    obs = r.nav.run("open_training")
    assert r.dev.labels == ["open_training"] and obs.screen is Screen.TRAINING_PREVIEW


def test_input_only_on_still_frame(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", {("turn", "open_training"): "training"}, start_lead_in_s=2.0)
    r.nav.run("open_training")
    assert r.dev.input_times["open_training"] >= 2.0 + CFG.still_s


def test_resend_once_when_nothing_changed(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", {("turn", "open_training"): "training"}, ignore={"open_training": 1})
    obs = r.nav.run("open_training")
    assert r.dev.labels == ["open_training", "open_training"] and obs.screen is Screen.TRAINING_PREVIEW
    assert r.dev.input_times["open_training"] >= 10.0  # re-sent only after the edge's timeout


def test_no_effect_after_retries(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", {("turn", "open_training"): "training"}, ignore={"open_training": 99})
    with pytest.raises(NavError, match="no_effect") as e:
        r.nav.run("open_training")
    assert e.value.kind == "no_effect" and r.dev.labels == ["open_training", "open_training"]
    assert e.value.obs is not None and e.value.obs.screen is Screen.CAREER_TURN


def test_timeout_on_another_screen_is_not_resent(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", {("turn", "open_training"): "skills"})
    with pytest.raises(NavError, match="timeout") as e:
        r.nav.run("open_training")
    assert e.value.obs is not None and e.value.obs.screen is Screen.SKILL_LIST
    assert r.dev.labels == ["open_training"]


def test_wait_edge_arrives_without_input(tmp_path: Path) -> None:
    r = rig(tmp_path, "loading", after={"loading": (2.0, "turn")})
    obs = r.nav.run("boot_wait")
    assert obs.screen is Screen.CAREER_TURN and r.dev.labels == []


def _spinning_loading() -> dict[str, Sequence[np.ndarray]]:
    """The loading screen with its spinner animated (as the real one, and the replay's slow fault): never frozen."""
    from umabot.device.faults import loading_frames

    return {"spin": list(loading_frames(image("screens/loading/dev-a-46e9ab28d5f6.png")))}


def test_tap_edge_waits_out_a_long_loading_screen(tmp_path: Path) -> None:  # Task 11: slow faults, call 14
    r = rig(
        tmp_path,
        "turn",
        {("turn", "open_training"): "spin"},
        screens={"spin": Screen.LOADING},
        after={"spin": (50.0, "training")},
        extra=_spinning_loading(),  # type: ignore[arg-type]
    )
    obs = r.nav.run("open_training")  # its timeout is 10 s; the game loads for 50 s
    assert obs.screen is Screen.TRAINING_PREVIEW and r.dev.labels == ["open_training"]


def test_loading_longer_than_the_wait_cap_times_out(tmp_path: Path) -> None:
    r = rig(
        tmp_path,
        "turn",
        {("turn", "open_training"): "spin"},
        screens={"spin": Screen.LOADING},
        extra=_spinning_loading(),  # type: ignore[arg-type]
    )
    with pytest.raises(NavError, match="timeout") as e:
        r.nav.run("open_training")
    assert e.value.obs is not None and e.value.obs.screen is Screen.LOADING
    assert r.dev.labels == ["open_training"]
    assert 120.0 <= r.clock.now() <= 120.0 + 10.0 + 1.0  # the Wait cap (call 14), not more than one edge timeout over


def test_frozen_game_is_caught_across_the_edges_resend(tmp_path: Path) -> None:  # Task 11: detect <= 30 s
    # Tap edges wait 15 s and are re-sent once: a frozen game used to surface only as no_effect after 30 s and more.
    g = tmp_path / "g15.yaml"
    g.write_text(
        "edges:\n  - {id: open_training, from: career_turn, tap: {at: [552, 840]}, to: [training_preview], "
        "timeout_s: 15}\n"
        "  - {id: back_training, from: training_preview, back: {}, to: [career_turn], timeout_s: 15}\n",
        encoding="utf-8",
    )
    graph = ScreenGraph.load(g, screens=(Screen.CAREER_TURN, Screen.TRAINING_PREVIEW))
    r = rig(tmp_path, "turn", graph=graph, ignore={"open_training": 99})  # pixels never change again
    with pytest.raises(NavError, match="frozen") as e:
        r.nav.run("open_training")
    assert e.value.kind == "frozen" and r.dev.labels == ["open_training", "open_training"]
    assert r.clock.now() <= CFG.frozen_after_s + 2.0


def test_an_edge_that_opens_the_consecutive_races_warning_hands_it_to_the_policy(tmp_path: Path) -> None:
    # live 2026-11-20 05:59: answered by the navigator (Escape), the warning left Races "with no effect": it was sent
    # twice more and recovery restarted the game. Opened by the edge, it comes back for the policy to decline.
    warn = image("dialogs/consecutive_races/live-20261120-023025.png")
    r = rig(
        tmp_path,
        "turn",
        {("turn", "open_races_warned"): "warn"},
        screens={"warn": Screen.DIALOG},
        dialogs={"warn": "consecutive_races"},
        extra={"warn": warn},
    )
    obs = r.nav.run("open_races_warned")
    assert obs.dialog is not None and obs.dialog.id == "consecutive_races"
    assert r.dev.labels == ["open_races_warned"] and r.dev.keys == []


def test_change_edge_arrives_on_a_new_frame(tmp_path: Path) -> None:
    r = rig(tmp_path, "event", {("event", "advance_event"): "event2"})
    obs = r.nav.run("advance_event")
    assert obs.screen is Screen.EVENT_DIALOGUE and r.dev.labels == ["advance_event"]
    assert r.dev.clicks == [(ref_to_norm(555, 880), "advance_event")]


def test_a_change_edge_arrives_on_another_listed_screen_even_when_little_moved(tmp_path: Path) -> None:
    # live 2026-11-20 (Go Live, turn 1): the event was a text box over the turn screen; the tap ended it and the
    # turn screen showed, but almost nothing moved (and nothing in the change region), so the edge timed out as
    # "no response" and recovery restarted the game. Another screen from the edge's list is proof enough.
    under = image("screens/event_dialogue/dev-a-6155f19652a8.png").copy()
    under[0:4, 0:4] = 255 - under[0:4, 0:4]  # the same picture, but a different state the classifier calls the turn
    r = rig(
        tmp_path,
        "event",
        {("event", "advance_event"): "under"},
        screens={"under": Screen.CAREER_TURN},
        extra={"under": under},
    )
    obs = r.nav.run("advance_event")
    assert obs.screen is Screen.CAREER_TURN and r.dev.labels == ["advance_event"]


def test_advance_tap_only_on_a_still_event_dialogue(tmp_path: Path) -> None:
    # Live, golden-f: an advance tap on the text box landed on a choice row when the choice panel slid in under it.
    r = rig(tmp_path, "event", {("event", "advance_event"): "event2"}, start_lead_in_s=1.0)
    r.nav.run("advance_event")
    assert r.dev.clicks == [(ref_to_norm(555, 880), "advance_event")]
    assert r.dev.input_times["advance_event"] >= 1.0 + CFG.still_s  # never within still_s of the screen changing


def test_no_advance_tap_when_the_choices_slide_in_before_it(tmp_path: Path) -> None:
    probe = rig(tmp_path, "event")
    probe.nav.observe()
    looked = probe.dev.frames_served  # frames the navigator needs before it decides
    # The choice panel arrives on the very next frame, between the look and the tap.
    r = rig(tmp_path, "event", {("event", "advance_event"): "event2"}, after_frames={"event": (looked, "choice")})
    with pytest.raises(NavError, match="no_path"):
        r.nav.run("advance_event")
    assert no_input(r.dev)


def test_no_advance_tap_on_event_choice(tmp_path: Path) -> None:
    r = rig(tmp_path, "choice", {("choice", "advance_event"): "turn"})
    with pytest.raises(NavError, match="no_path"):
        r.nav.run("advance_event")
    assert no_input(r.dev)


def test_change_edge_needs_a_new_frame(tmp_path: Path) -> None:  # src is in dst: the same frame isn't arrival
    r = rig(tmp_path, "event", ignore={"advance_event": 99})
    with pytest.raises(NavError, match="no_effect"):
        r.nav.run("advance_event")
    assert r.dev.labels == ["advance_event", "advance_event"]


def test_run_from_another_screen_is_refused(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")
    with pytest.raises(NavError, match="no_path"):
        r.nav.run("back_training")
    assert no_input(r.dev)


def test_no_target_when_the_button_is_missing(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn2")  # summer-camp turn: no Rest button
    with pytest.raises(NavError, match="no_target"):
        r.nav.run("rest")
    assert no_input(r.dev)


def test_choose_top_taps_the_topmost_row(tmp_path: Path) -> None:
    r = rig(
        tmp_path,
        "choice",
        {("choice", "choose_top"): "turn"},
        placed={"choice_row": {"choice": [(555, 600), (555, 480), (555, 720)]}},
    )
    r.nav.run("choose_top")  # a commit edge, run because it was asked for explicitly
    assert r.dev.clicks == [(ref_to_norm(555, 480), "choose_top")]


def test_drag_edge_drags_and_arrives_on_the_moved_list(tmp_path: Path) -> None:  # M4.3: the skill list's scroll
    moved = image("screens/skill_list/20261112-163418-397.png")
    r = rig(
        tmp_path,
        "skills",
        {("skills", "scroll_skills"): "skills2"},
        extra={"skills2": moved},
        screens={"skills2": Screen.SKILL_LIST},
    )
    obs = r.nav.run("scroll_skills")
    assert r.dev.state_of(obs.frame.image) == "skills2"
    assert r.dev.drags == [(ref_to_norm(520, 760), ref_to_norm(520, 470), "scroll_skills")] and no_input(r.dev)


def test_drag_that_moves_nothing_is_no_effect(tmp_path: Path) -> None:  # the list's end: the flow must not drag
    r = rig(tmp_path, "skills", ignore={"scroll_skills": 99})
    with pytest.raises(NavError, match="no_effect"):
        r.nav.run("scroll_skills")
    assert [d[2] for d in r.dev.drags] == ["scroll_skills", "scroll_skills"]


def test_confirm_edge_goes_through_the_full_carat_check(tmp_path: Path) -> None:
    r = rig(tmp_path, "skills", {("skills", "buy_skill"): "turn"}, ocr_text="Use 20 Carats")
    with pytest.raises(CaratPause):
        r.nav.run("buy_skill")  # Actor.confirm reads "carat": refused, no click
    assert r.dev.clicks == [] and r.dev.keys == [("escape", "cancel carat")]


# --- guards (Review Focus 2) -------------------------------------------------------------------------------------


def test_select_guard_refuses_selected_facility(tmp_path: Path) -> None:
    r = rig(tmp_path, "training", selected=lambda f: "speed")
    with pytest.raises(NavError, match="guard"):
        r.nav.run("select_speed")
    assert r.dev.clicks == [] and r.dev.keys == []


def test_select_taps_the_facility_when_another_is_selected(tmp_path: Path) -> None:
    r = rig(tmp_path, "training", {("training", "select_speed"): "training2"}, selected=lambda f: "power")
    obs = r.nav.run("select_speed")
    assert r.dev.clicks == [(FACILITY_PTS["speed"], "select_speed")] and obs.screen is Screen.TRAINING_PREVIEW


def test_guard_unsure_refuses(tmp_path: Path) -> None:
    def unsure(f: Frame) -> str:
        raise Unsure("selected", "banner unreadable")

    for edge in ("select_speed", "train"):
        r = rig(tmp_path, "training", selected=unsure)
        with pytest.raises(NavError, match="guard"):
            r.nav.run(edge)
        assert no_input(r.dev)


def test_train_taps_the_selected_facility(tmp_path: Path) -> None:
    r = rig(tmp_path, "training", {("training", "train"): "turn2"}, selected=lambda f: "guts")
    obs = r.nav.run("train")
    assert r.dev.clicks == [(FACILITY_PTS["guts"], "train")] and obs.screen is Screen.CAREER_TURN


HOME_IDLE = {"home_idle": image("screens/home/dev-m3-home-idle.png")}
CONTINUE = {"cont": image("screens/continue_career/dev-a-5cbccb14131f.png")}


def test_open_career_stops_when_no_career_is_in_progress(tmp_path: Path) -> None:
    # Live 2026-11-13: the career had ended, Home showed the plain CAREER button (no trainee, no date bubble) and the
    # bot looked for the in-progress button, then restarted the game twice. Now: a clear stop, no input.
    r = rig(tmp_path, "home_idle", extra=HOME_IDLE, screens={"home_idle": Screen.HOME})
    with pytest.raises(NavError) as e:
        r.nav.run("open_career")
    assert e.value.kind == "no_career" and "no career in progress" in str(e.value)
    assert no_input(r.dev)


def test_open_career_taps_while_a_career_is_in_progress(tmp_path: Path) -> None:
    r = rig(
        tmp_path,
        "home",
        {("home", "open_career"): "cont"},
        extra=CONTINUE,
        screens={"cont": Screen.CONTINUE_CAREER},
    )
    assert r.nav.run("open_career").screen is Screen.CONTINUE_CAREER and len(r.dev.clicks) == 1


SCENARIO = {"scen": image("screens/scenario_select/golden-d-2bef5bd1b534.png")}


def test_new_career_is_never_started_over_a_career_in_progress(tmp_path: Path) -> None:
    # umabot run --new-career: Home's CAREER button with a trainee and a date resumes the running career; a new one
    # starts only from the plain button (career_idle). No input otherwise.
    r = rig(tmp_path, "home", extra=SCENARIO, screens={"scen": Screen.SCENARIO_SELECT})
    with pytest.raises(NavError) as e:
        r.nav.run("new_career")
    assert e.value.kind == "guard" and "a career is in progress" in str(e.value)
    assert no_input(r.dev)


def test_new_career_taps_the_plain_career_button(tmp_path: Path) -> None:
    r = rig(
        tmp_path,
        "home_idle",
        {("home_idle", "new_career"): "scen"},
        extra={**HOME_IDLE, **SCENARIO},
        screens={"home_idle": Screen.HOME, "scen": Screen.SCENARIO_SELECT},
    )
    assert r.nav.run("new_career").screen is Screen.SCENARIO_SELECT
    m = TemplateLibrary(TEMPLATES).find(HOME_IDLE["home_idle"], "career_idle")
    assert m is not None and r.dev.clicks == [(ref_to_norm(*m.center), "new_career")]


def test_an_offset_tap_lands_beside_the_nth_match(tmp_path: Path) -> None:
    rows = {"choice_row": {"choice": [(555, 600), (555, 750)]}}
    r = rig(tmp_path, "choice", {("choice", "pick_row_2"): "turn"}, placed=rows)
    r.nav.run("pick_row_2")
    assert r.dev.clicks == [(ref_to_norm(555 + 111, 750 - 46), "pick_row_2")]


def test_open_career_taps_whoever_the_trainee_is(tmp_path: Path) -> None:
    # Live 2026-11-13: Kitasan's chibi covers the "C" of CAREER and the art behind the letters differs per trainee;
    # the career_button template scored 0.69 and the bot couldn't continue the career. The tap is a fixed point.
    kit = {"home_kit": image("screens/home/dev-m3-home-kitasan.png"), **CONTINUE}
    r = rig(
        tmp_path,
        "home_kit",
        {("home_kit", "open_career"): "cont"},
        extra=kit,
        screens={"home_kit": Screen.HOME, "cont": Screen.CONTINUE_CAREER},
    )
    assert r.nav.run("open_career").screen is Screen.CONTINUE_CAREER and len(r.dev.clicks) == 1


EVENT_PAGES = FIX / "event_pages"


def test_a_text_page_change_counts_even_when_the_whole_frame_barely_moves(tmp_path: Path) -> None:
    # Live 2026-11-13: a real page change ("Skill Pts went up by 120") moved the whole-frame thumbnail by 1.45, under
    # still_diff (1.5), and advance_event reported "no effect". Its change_region (the text box) moved 5.9.
    pages = {
        "p2": cv2.imread(str(EVENT_PAGES / "dev-m3-a2-20261113-215618-536.png")),
        "p3": cv2.imread(str(EVENT_PAGES / "dev-m3-a3-20261113-215630-064.png")),
    }
    r = rig(
        tmp_path,
        "p2",
        {("p2", "advance_event"): "p3"},
        extra=pages,
        screens={"p2": Screen.EVENT_DIALOGUE, "p3": Screen.EVENT_DIALOGUE},
    )
    assert r.nav.run("advance_event").screen is Screen.EVENT_DIALOGUE
    assert len(r.dev.clicks) == 1  # arrived on the first tap: no re-send


def test_a_still_page_with_breathing_characters_is_no_effect(tmp_path: Path) -> None:
    # The same page twice (a character blinked between them): the text box didn't change, so the tap had no effect.
    same = {
        "q1": cv2.imread(str(EVENT_PAGES / "dev-m3-a3-20261113-215630-721.png")),
        "q2": cv2.imread(str(EVENT_PAGES / "dev-m3-a3-20261113-215631-389.png")),
    }
    r = rig(
        tmp_path,
        "q1",
        {("q1", "advance_event"): "q2", ("q2", "advance_event"): "q1"},
        extra=same,
        screens={"q1": Screen.EVENT_DIALOGUE, "q2": Screen.EVENT_DIALOGUE},
    )
    with pytest.raises(NavError) as e:
        r.nav.run("advance_event")
    assert e.value.kind == "no_effect"


LOCKED = {"turn_locked": image("screens/career_turn/dev-m3-turn-locked.png")}


def test_a_locked_button_is_refused_without_a_tap(tmp_path: Path) -> None:
    # Live 2026-11-13: before Make Debut the Races button wears a padlock and ignores taps; the tour tapped it 4 times
    # and recovery restarted the game. A padlock is "locked", not a hung game.
    r = rig(tmp_path, "turn_locked", extra=LOCKED, screens={"turn_locked": Screen.CAREER_TURN})
    with pytest.raises(NavError) as e:
        r.nav.run("open_races")
    assert e.value.kind == "locked" and no_input(r.dev)


def test_an_unlocked_button_is_tapped(tmp_path: Path) -> None:
    unlocked = {"turn_u": image("screens/career_turn/dev-a-c8d96249393a.png")}  # post-debut: Races is live
    r = rig(
        tmp_path, "turn_u", {("turn_u", "open_races"): "skills"}, extra=unlocked, screens={"turn_u": Screen.CAREER_TURN}
    )
    assert r.nav.run("open_races").screen is Screen.SKILL_LIST and len(r.dev.clicks) == 1


def idling(base: np.ndarray, n: int = 24) -> list[np.ndarray]:
    """The screen with a character-sized area flickering every frame (an idle animation); the rest still."""
    out = []
    for i in range(n):
        img = base.copy()
        area = img[300:600, 600:800].astype(np.int16) + (50 if i % 2 else -50)
        img[300:600, 600:800] = np.clip(area, 0, 255).astype(np.uint8)
        out.append(img)
    return out


def test_an_idling_character_doesnt_block_the_input(tmp_path: Path) -> None:
    # Live 2026-11-13: on Kitasan's training preview the check just before the input ("the screen still looks like the
    # observation") compared whole frames, so her idle animation failed it again and again. It leaves out the same
    # ambient cells the stillness check left out.
    anim = {"kit": idling(image("screens/training_preview/fs-20261112-195143-760.png"))}
    r = rig(tmp_path, "kit", {("kit", "back_training"): "turn"}, extra=anim, screens={"kit": Screen.TRAINING_PREVIEW})
    assert r.nav.run("back_training").screen is Screen.CAREER_TURN
    assert len(r.dev.clicks) == 1


ROWS = [(555, 600), (555, 480), (555, 720)]  # three event choices, listed out of order


def test_index_taps_the_nth_row_from_the_top(tmp_path: Path) -> None:
    for edge, y in (("choose_top", 480), ("choose_2", 600)):
        r = rig(tmp_path, "choice", {("choice", edge): "turn"}, placed={"choice_row": {"choice": ROWS}})
        r.nav.run(edge)
        assert r.dev.clicks == [(ref_to_norm(555, y), edge)]


def test_index_beyond_matches_is_no_target(tmp_path: Path) -> None:
    r = rig(tmp_path, "choice", {("choice", "choose_5"): "turn"}, placed={"choice_row": {"choice": ROWS}})
    with pytest.raises(NavError, match="no_target"):
        r.nav.run("choose_5")
    assert no_input(r.dev)


def test_busy_frame_is_not_acted_on(tmp_path: Path) -> None:  # R17: a still turn screen with the badge, then without
    r = rig(
        tmp_path,
        "badge",
        {("turn", "open_training"): "training"},
        busy_states={"badge"},
        after={"badge": (3.0, "turn")},
    )
    r.nav.run("open_training")
    assert r.dev.input_times["open_training"] >= 3.0


def test_busy_unknown_frames_do_not_count_toward_unknown_still(tmp_path: Path) -> None:
    r = rig(tmp_path, "badge_odd", busy_states={"badge_odd"}, after={"badge_odd": (8.0, "turn")})
    assert r.nav.observe().screen is Screen.CAREER_TURN  # 8 s > unknown_still_s, but the screen said Connecting
    assert no_input(r.dev)


def test_busy_forever_still_times_out_and_sends_nothing(tmp_path: Path) -> None:
    r = rig(tmp_path, "badge", {("turn", "open_training"): "training"}, busy_states={"badge"})
    with pytest.raises(NavError, match="timeout"):
        r.nav.run("open_training")
    assert no_input(r.dev) and r.clock.now() <= CFG.stuck_after_s + 0.5


def test_busy_after_a_tap_is_not_resent(tmp_path: Path) -> None:
    r = rig(
        tmp_path,
        "turn",
        {("turn", "open_training"): "badge"},
        busy_states={"badge"},
        after={"badge": (8.0, "training")},
        graph=None,
    )
    out = r.nav.run(
        "open_training"
    )  # the tap lands, "Connecting" for 8 s (the 10 s edge timeout runs on), then the screen
    assert out.screen is Screen.TRAINING_PREVIEW and r.dev.labels == ["open_training"]


def test_unknown_after_race_pauses_without_escape(tmp_path: Path) -> None:  # Review Focus 4
    r = rig(tmp_path, "paddock", {("paddock", "view_results"): "odd"})
    with pytest.raises(PauseRequested, match="view_results") as e:
        r.nav.run("view_results")
    assert e.value.frame is not None and e.value.frame.exists()
    assert r.dev.keys == [] and r.dev.labels == ["view_results"] and len(saved(tmp_path, "pause")) == 1


def test_timing_out_on_an_unknown_screen_pauses_too(tmp_path: Path) -> None:
    r = rig(tmp_path, "paddock", {("paddock", "view_results"): "anim"})  # the race view keeps moving, unknown
    with pytest.raises(PauseRequested, match="view_results"):
        r.nav.run("view_results")
    assert r.dev.keys == [] and r.dev.labels == ["view_results"] and len(saved(tmp_path, "pause")) == 1


def test_an_unnamed_dialog_after_a_race_pauses_too(tmp_path: Path) -> None:
    r = rig(tmp_path, "paddock", {("paddock", "view_results"): "odd"}, screens={"odd": Screen.DIALOG})
    with pytest.raises(PauseRequested, match="view_results"):
        r.nav.run("view_results")
    assert r.dev.keys == [] and r.dev.labels == ["view_results"]


def test_on_unknown_recover_is_the_default(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", {("turn", "open_training"): "odd"})  # the same screen on an ordinary edge
    with pytest.raises(NavError, match="unknown") as e:
        r.nav.run("open_training")
    assert e.value.kind == "unknown" and r.dev.keys == []


def test_pause_edge_still_arrives_on_a_known_screen(tmp_path: Path) -> None:
    r = rig(tmp_path, "paddock", {("paddock", "view_results"): "skills"}, screens={"skills": Screen.RACE_PLACING})
    assert r.nav.run("view_results").screen is Screen.RACE_PLACING


def test_infirmary_guard_refuses_a_greyed_button(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")  # this frame shows the greyed Infirmary button (no condition to cure)
    with pytest.raises(NavError, match="guard"):
        r.nav.run("infirmary")
    assert no_input(r.dev)


# --- unsure frames: never an input -------------------------------------------------------------------------------


def test_unknown_still_never_clicked(tmp_path: Path) -> None:
    r = rig(tmp_path, "odd")
    with pytest.raises(NavError, match="unknown") as e:
        r.nav.observe()
    assert e.value.kind == "unknown"
    assert r.dev.clicks == [] and r.dev.keys == [] and r.clock.now() <= 5.5
    assert len(saved(tmp_path, "unknown")) == 1


def test_run_on_an_unknown_screen_sends_nothing(tmp_path: Path) -> None:
    r = rig(tmp_path, "odd", placed={"training_button": {"odd": (552, 840)}})
    with pytest.raises(NavError, match="unknown"):
        r.nav.run("open_training")
    assert no_input(r.dev)


def test_unknown_changing_frames_wait_for_timeout(tmp_path: Path) -> None:
    r = rig(tmp_path, "anim")
    with pytest.raises(NavError, match="timeout"):
        r.nav.observe()
    assert CFG.stuck_after_s <= r.clock.now() <= CFG.stuck_after_s + 0.5 and no_input(r.dev)


def test_low_confidence_never_acted_on(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", conf=0.2)
    with pytest.raises(NavError, match="unknown"):
        r.nav.run("open_training")
    assert no_input(r.dev)


def test_black_frame_not_acted_on(tmp_path: Path) -> None:  # even when the classifier names a screen
    r = rig(tmp_path, "black", screens={"black": Screen.CAREER_TURN}, placed={"training_button": {"black": (552, 840)}})
    with pytest.raises(NavError, match="black") as e:
        r.nav.run("open_training")
    assert e.value.kind == "black" and no_input(r.dev) and r.clock.now() <= 5.5


def test_frozen_while_waiting(tmp_path: Path) -> None:
    r = rig(tmp_path, "training", selected=lambda f: "speed", ignore={"train": 99})
    with pytest.raises(NavError, match="frozen"):
        r.nav.run("train")  # timeout 30 s; the frozen check (20 s) comes first
    assert r.dev.labels == ["train"] and r.clock.now() < 30.0
    assert len(saved(tmp_path, "frozen")) == 1


def test_on_tick_called_while_waiting(tmp_path: Path) -> None:
    r = rig(tmp_path, "anim")
    with pytest.raises(NavError):
        r.nav.observe(timeout_s=2.0)
    assert len(r.ticks) >= 2.0 / CFG.poll_s


# --- interrupts, in registry order --------------------------------------------------------------------------------


def test_carat_dialog_escapes_and_pauses(tmp_path: Path) -> None:
    r = rig(tmp_path, "carat")
    with pytest.raises(CaratPause) as e:
        r.nav.observe()
    assert r.dev.clicks == [] and r.dev.keys == [("escape", "cancel carat")]
    assert e.value.frame is not None and e.value.frame.exists() and e.value.frame.name.endswith("-carat.png")


def test_carat_after_a_tap_escapes_and_pauses(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", {("turn", "open_training"): "carat"})
    with pytest.raises(CaratPause):
        r.nav.run("open_training")
    assert r.dev.labels == ["open_training", "cancel carat"] and len(r.dev.clicks) == 1


def test_carat_icon_under_a_wrong_guess_is_never_tapped(tmp_path: Path) -> None:
    # The classifier calls the frame a turn screen, but it shows a carat icon: the Actor refuses the tap.
    r = rig(
        tmp_path,
        "carat",
        screens={"carat": Screen.CAREER_TURN},
        placed={"training_button": {"carat": (552, 840)}},
    )
    with pytest.raises(CaratPause):
        r.nav.run("open_training")
    assert r.dev.clicks == [] and r.dev.keys == [("escape", "cancel carat")]


def test_carat_handled_at_once_even_while_the_screen_moves(tmp_path: Path) -> None:
    # A carat guess needs no still frame and no registry match: Escape can't spend, a pause on a false alarm is fine.
    # "At once" = within CARAT_CONFIRM_S (2026-11-16: a reward fading in read as carat for a moment), nothing tapped.
    shimmer = [np.array(states()["carat"], copy=True), cv2.convertScaleAbs(states()["carat"], alpha=0.8)]
    r = rig(
        tmp_path,
        "glow",
        screens={"glow": Screen.CARAT_DIALOG},
        dialogs={"glow": None},
        extra={"glow": shimmer},  # type: ignore[dict-item]
    )
    with pytest.raises(CaratPause):
        r.nav.observe()
    assert r.dev.keys == [("escape", "cancel carat")] and r.dev.clicks == []
    assert r.clock.now() < CARAT_CONFIRM_S + 2 * CFG.poll_s


def test_dialog_the_registry_calls_carat_pauses(tmp_path: Path) -> None:
    # The classifier says dialog, the registry read "carat" in its text: carat rules, not the dialog's own action.
    r = rig(tmp_path, "rest", dialogs={"rest": "carat"})
    with pytest.raises(CaratPause):
        r.nav.observe()
    assert r.dev.keys == [("escape", "cancel carat")] and r.dev.clicks == []


def test_stop_dialog_pauses(tmp_path: Path) -> None:
    r = rig(tmp_path, "session", dialogs={"session": "update"})  # a stop dialog (session_error now taps, below)
    with pytest.raises(PauseRequested, match="update") as e:
        r.nav.observe()
    assert no_input(r.dev) and e.value.frame is not None and e.value.frame.exists()


def test_error_dialog_raises(tmp_path: Path) -> None:
    r = rig(tmp_path, "session", dialogs={"session": "network_error"})  # an error entry that restarts at once
    with pytest.raises(NavError, match="error_dialog"):
        r.nav.observe()
    assert no_input(r.dev)


def test_connection_error_taps_retry(tmp_path: Path) -> None:
    # Soak 2026-11-18: the game's servers dropped connections for an hour; each Connection Error restarted the game
    # and three of them spent the hour's restart budget. The dialog's own Retry is what a player presses.
    r = rig(tmp_path, "conn", {("conn", "connection_error:retry_button"): "turn"}, screens={"conn": Screen.DIALOG})
    obs = r.nav.observe()
    assert r.dev.labels == ["connection_error:retry_button"] and obs.screen is Screen.CAREER_TURN
    button = TemplateLibrary(TEMPLATES).find(states()["conn"], "retry_button")  # type: ignore[arg-type]
    assert button is not None and r.dev.clicks[0] == (ref_to_norm(*button.center), "connection_error:retry_button")


def test_connection_error_restarts_after_retries_fail(tmp_path: Path) -> None:
    r = rig(tmp_path, "conn", {("conn", "connection_error:retry_button"): "conn"}, screens={"conn": Screen.DIALOG})
    with pytest.raises(NavError, match="error_dialog"):
        r.nav.observe()
    assert r.dev.labels == ["connection_error:retry_button"] * ERROR_RETRIES and r.dev.keys == []


def test_unregistered_dialog_raises(tmp_path: Path) -> None:
    r = rig(tmp_path, "rest", dialogs={"rest": None})
    with pytest.raises(NavError, match="unregistered_dialog"):
        r.nav.observe()
    assert no_input(r.dev) and len(saved(tmp_path, "unregistered_dialog")) == 1


def test_commit_dialog_not_opened_by_us_is_cancelled(tmp_path: Path) -> None:  # Review Focus 3
    r = rig(tmp_path, "rest", {("rest", "cancel rest_confirm"): "turn"})
    obs = r.nav.observe()
    assert r.dev.keys == [("escape", "cancel rest_confirm")] and not any(
        lb.endswith(":ok_button") for lb in r.dev.labels
    )
    assert r.dev.clicks == [] and obs.screen is Screen.CAREER_TURN


def test_fall_through_commit_dialog_is_cancelled_while_waiting(tmp_path: Path) -> None:
    # A tap on an event's last line falls through to the next turn screen's Rest button.
    r = rig(tmp_path, "event", {("event", "advance_event"): "rest", ("rest", "cancel rest_confirm"): "turn"})
    obs = r.nav.run("advance_event")
    assert r.dev.labels == ["advance_event", "cancel rest_confirm"] and obs.screen is Screen.CAREER_TURN
    assert r.dev.keys == [("escape", "cancel rest_confirm")]


def test_info_popup_handled_then_jump_back(tmp_path: Path) -> None:
    r = rig(
        tmp_path,
        "turn",
        {("turn", "open_training"): "bonus", ("bonus", "bonuses_updated:close_button"): "training"},
    )
    obs = r.nav.run("open_training")
    assert r.dev.labels == ["open_training", "bonuses_updated:close_button"]
    assert obs.screen is Screen.TRAINING_PREVIEW
    close = TemplateLibrary(TEMPLATES).find(states()["bonus"], "close_button")  # type: ignore[arg-type]
    assert close is not None and r.dev.clicks[1] == (ref_to_norm(*close.center), "bonuses_updated:close_button")


def test_session_error_taps_title_screen(tmp_path: Path) -> None:
    # live 2026-11-14: pausing on "Returning to Title screen due to inactivity." cost an hour; its one button is safe
    r = rig(tmp_path, "session", {("session", "session_error:title_screen_button"): "home"})
    obs = r.nav.observe()
    assert r.dev.labels == ["session_error:title_screen_button"] and obs.screen is Screen.HOME
    button = TemplateLibrary(TEMPLATES).find(states()["session"], "title_screen_button")  # type: ignore[arg-type]
    assert button is not None and r.dev.clicks[0] == (ref_to_norm(*button.center), "session_error:title_screen_button")


def test_info_back_dialog_is_escaped(tmp_path: Path) -> None:
    r = rig(tmp_path, "menu", {("menu", "escape"): "turn"})
    obs = r.nav.observe()
    assert r.dev.keys == [("escape", "career_menu:escape")] and r.dev.clicks == []
    assert obs.screen is Screen.CAREER_TURN


def test_dialog_still_there_after_its_action_is_no_effect(tmp_path: Path) -> None:
    r = rig(tmp_path, "bonus", ignore={"bonuses_updated:close_button": 99})
    with pytest.raises(NavError, match="no_effect"):
        r.nav.observe()
    assert r.dev.labels == ["bonuses_updated:close_button"] * 2  # re-sent once, after dialog_timeout_s


def test_dialog_input_not_resent_while_it_is_closing(tmp_path: Path) -> None:
    # The popup stays on screen, unchanged, for 3 s after Close (the game is slow): no second tap.
    r = rig(
        tmp_path,
        "bonus",
        {("bonus", "bonuses_updated:close_button"): "closing"},
        screens={"closing": Screen.POPUP},
        dialogs={"closing": "bonuses_updated"},
        after={"closing": (3.0, "turn")},
        extra={"closing": np.array(states()["bonus"], copy=True)},
    )
    obs = r.nav.observe()
    assert r.dev.labels == ["bonuses_updated:close_button"] and obs.screen is Screen.CAREER_TURN


# --- dialogs the bot opens: confirm and cancel --------------------------------------------------------------------


def test_run_opens_dialog_and_remembers_it(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", {("turn", "rest"): "rest"})
    obs = r.nav.run("rest")
    assert obs.dialog is not None and obs.dialog.id == "rest_confirm" and r.nav.opened == "rest_confirm"
    assert r.dev.keys == [] and r.dev.clicks == [(ref_to_norm(350, 840), "rest")]


def test_confirm_unticks_then_confirms(tmp_path: Path) -> None:
    r = rig(
        tmp_path,
        "turn",
        {
            ("turn", "rest"): "rest",
            ("rest", "rest_confirm:checkbox"): "rest_off",
            ("rest_off", "rest_confirm:ok_button"): "turn2",
        },
    )
    obs = r.nav.confirm(r.nav.run("rest"))
    assert r.dev.labels == ["rest", "rest_confirm:checkbox", "rest_confirm:ok_button"]
    assert r.dev.clicks[1][0] == ref_to_norm(459, 587) and r.dev.clicks[2][0] == ref_to_norm(684, 705)
    assert obs.screen is Screen.CAREER_TURN and r.nav.opened is None and r.dev.keys == []


def test_confirm_never_taps_an_unticked_box(tmp_path: Path) -> None:  # a tap would tick it
    r = rig(tmp_path, "turn", {("turn", "rest"): "rest_off", ("rest_off", "rest_confirm:ok_button"): "turn2"})
    r.nav.confirm(r.nav.run("rest"))
    assert r.dev.labels == ["rest", "rest_confirm:ok_button"]


def test_confirm_pauses_when_the_box_stays_ticked(tmp_path: Path) -> None:
    r = rig(
        tmp_path,
        "turn",
        {("turn", "rest"): "rest", ("rest", "cancel rest_confirm"): "turn"},
        ignore={"rest_confirm:checkbox": 99},
    )
    obs = r.nav.run("rest")
    with pytest.raises(PauseRequested, match=r"checkbox.*after 2 taps"):
        r.nav.confirm(obs)
    assert r.dev.labels == ["rest", "rest_confirm:checkbox", "rest_confirm:checkbox", "cancel rest_confirm"]
    assert not any(lb.endswith(":ok_button") for lb in r.dev.labels) and r.nav.opened is None


def test_confirm_rechecks_the_box_just_before_the_button(tmp_path: Path) -> None:
    # The box read grey after one tap, then turned green again (a late tap landing): no OK on a ticked box.
    r = rig(
        tmp_path,
        "turn",
        {
            ("turn", "rest"): "rest",
            ("rest", "rest_confirm:checkbox"): "rest_off",
            ("rest", "cancel rest_confirm"): "turn",
        },
        after={"rest_off": (1.0, "rest")},
    )
    obs = r.nav.run("rest")
    with pytest.raises(PauseRequested, match="checkbox"):
        r.nav.confirm(obs)
    assert r.dev.labels == ["rest", "rest_confirm:checkbox", "cancel rest_confirm"] and r.nav.opened is None


def test_confirm_refuses_dialog_it_did_not_open(tmp_path: Path) -> None:
    r = rig(tmp_path, "rest", {("rest", "cancel rest_confirm"): "turn"})
    obs = Observation(r.dev.frame(), ScreenGuess(Screen.DIALOG, 1.0), REG.get("rest_confirm"))
    with pytest.raises(NavError, match="guard: confirm refused: rest_confirm is not a commit dialog this run opened"):
        r.nav.confirm(obs)  # refused at once, before looking again
    assert r.dev.keys == [("escape", "cancel rest_confirm")] and r.dev.clicks == []


def test_confirm_refuses_another_commit_dialog_than_the_one_opened(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", {("turn", "rest"): "rest", ("rest", "cancel rest_confirm"): "turn"})
    r.nav.run("rest")
    obs = Observation(r.dev.frame(), ScreenGuess(Screen.DIALOG, 1.0), REG.get("recreation_confirm"))
    with pytest.raises(NavError, match="this run opened"):
        r.nav.confirm(obs)
    assert not any(lb.endswith(":ok_button") for lb in r.dev.labels) and r.nav.opened is None


def test_cancel_escapes_and_forgets_the_dialog(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", {("turn", "rest"): "rest", ("rest", "cancel rest_confirm"): "turn"})
    obs = r.nav.cancel(r.nav.run("rest"))
    assert obs.screen is Screen.CAREER_TURN and r.nav.opened is None
    assert r.dev.keys == [("escape", "cancel rest_confirm")]


def test_cancel_of_our_own_info_dialog_taps_its_registry_answer(tmp_path: Path) -> None:
    # M7 dailies: Race Again opens "Not enough RP. Restore RP?" (No / Restore) when the RP is spent: the done signal the
    # flow must see, then No. Escape on it was never verified, so Cancel taps the registry's own answer (No).
    r = rig(tmp_path, "turn", {("turn", "open_rp_restore"): "rp", ("rp", "rp_restore:no_button"): "turn"})
    opened = r.nav.run("open_rp_restore")
    assert opened.dialog is not None and opened.dialog.id == "rp_restore" and r.nav.opened == "rp_restore"
    obs = r.nav.cancel(opened)
    assert r.dev.labels == ["open_rp_restore", "rp_restore:no_button"] and r.dev.keys == []
    no = TemplateLibrary(TEMPLATES).find(states()["rp"], "no_button")  # type: ignore[arg-type]
    assert no is not None and r.dev.clicks[1] == (ref_to_norm(*no.center), "rp_restore:no_button")
    assert obs.screen is Screen.CAREER_TURN and r.nav.opened is None


def test_opened_is_forgotten_once_the_dialog_is_gone(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn", {("turn", "rest"): "rest", ("rest", "cancel rest_confirm"): "turn"})
    r.nav.run("rest")
    r.dev.force("turn")  # closed by something else (recovery, the owner)
    r.nav.observe()
    assert r.nav.opened is None
    r.dev.force("rest")  # a fall-through tap opens it again: not ours any more
    assert r.nav.observe().screen is Screen.CAREER_TURN
    assert r.dev.keys == [("escape", "cancel rest_confirm")]


# --- go: path-finding over non-commit edges ------------------------------------------------------------------------


def test_go_follows_the_path(tmp_path: Path) -> None:
    r = rig(tmp_path, "training", {("training", "back_training"): "turn", ("turn", "open_skills"): "skills"})
    obs = r.nav.go(Screen.SKILL_LIST)
    assert r.dev.labels == ["back_training", "open_skills"] and obs.screen is Screen.SKILL_LIST


def test_go_already_there_sends_nothing(tmp_path: Path) -> None:
    r = rig(tmp_path, "turn")
    assert r.nav.go(Screen.CAREER_TURN).screen is Screen.CAREER_TURN and no_input(r.dev)


def test_go_replans_after_unexpected_screen(tmp_path: Path) -> None:
    r = rig(
        tmp_path,
        "turn",
        {
            ("turn", "open_skills"): "training",  # the tap landed elsewhere
            ("training", "back_training"): "turn2",
            ("turn2", "open_skills"): "skills",
        },
        placed={"skills_button": {"turn": (555, 960), "turn2": (555, 960)}},
    )
    obs = r.nav.go(Screen.SKILL_LIST)
    assert r.dev.labels == ["open_skills", "back_training", "open_skills"] and obs.screen is Screen.SKILL_LIST


def test_go_never_takes_commit_edges(tmp_path: Path) -> None:
    r = rig(tmp_path, "choice")  # left only by choose_top, a commit edge
    with pytest.raises(NavError, match="no_path"):
        r.nav.go(Screen.CAREER_TURN)
    assert no_input(r.dev)
    r = rig(tmp_path, "training", {("training", "back_training"): "turn"}, selected=lambda f: "speed")
    r.nav.go(Screen.CAREER_TURN)  # back, never train (which also reaches career_turn)
    assert r.dev.labels == ["back_training"]


def test_go_gives_up_after_max_edges(tmp_path: Path) -> None:
    cfg = CFG.model_copy(update={"max_edges_per_go": 1})
    r = rig(tmp_path, "training", {("training", "back_training"): "turn", ("turn", "open_skills"): "skills"}, cfg=cfg)
    with pytest.raises(NavError, match="no_path"):
        r.nav.go(Screen.SKILL_LIST)
    assert r.dev.labels == ["back_training"]


# Race day (live 2026-11-14, turn 47): the race list's Back leads to the turn screen or to the race day, depending on
# where the list was opened from, so path() from a race day to the turn screen goes through the race list, and on a
# race day the Back always comes back to the race day. go() ran race_day / back_races six times (12 edges).
BOUNCE_GRAPH = """
edges:
  - {id: race_day, from: race_day, tap: {at: [546, 933]}, to: [race_list], timeout_s: 15}
  - {id: back_races, from: race_list, tap: {at: [223, 1037]}, to: [career_turn, race_day], timeout_s: 15}
  - {id: open_skills, from: career_turn, tap: {at: [555, 960]}, to: [skill_list], timeout_s: 10}
  - {id: back_skills, from: skill_list, back: {}, to: [career_turn], timeout_s: 10}
"""
BOUNCE_MOVES = {("raceday", "race_day"): "racelist", ("racelist", "back_races"): "raceday"}


def bounce_rig(tmp_path: Path, start: str) -> Rig:
    p = tmp_path / "race_graph.yaml"
    p.write_text(BOUNCE_GRAPH, encoding="utf-8")
    graph = ScreenGraph.load(p, screens=(Screen.RACE_DAY, Screen.RACE_LIST, Screen.CAREER_TURN, Screen.SKILL_LIST))
    return rig(
        tmp_path,
        start,
        BOUNCE_MOVES,
        graph=graph,
        extra={
            "raceday": image("screens/race_day/dev-a-015a79d9a230.png"),
            "racelist": image("screens/race_list/dev-a-864c3dbbe5eb.png"),
        },
        screens={"raceday": Screen.RACE_DAY, "racelist": Screen.RACE_LIST},
    )


def test_go_fails_fast_when_two_screens_bounce(tmp_path: Path) -> None:
    r = bounce_rig(tmp_path, "raceday")
    with pytest.raises(NavError, match="no_path") as e:
        r.nav.go(Screen.CAREER_TURN)
    assert "back and forth" in str(e.value) and e.value.obs is not None
    assert r.dev.labels == ["race_day", "back_races"]  # one round trip, then no second one (was 12 edges)


def test_go_stops_on_a_screen_it_was_told_to_stop_at(tmp_path: Path) -> None:
    r = bounce_rig(tmp_path, "raceday")
    assert r.nav.go(Screen.CAREER_TURN, stop={Screen.RACE_DAY}).screen is Screen.RACE_DAY and no_input(r.dev)
    r = bounce_rig(tmp_path, "racelist")
    assert r.nav.go(Screen.CAREER_TURN, stop={Screen.RACE_DAY}).screen is Screen.RACE_DAY
    assert r.dev.labels == ["back_races"]


def test_go_event_pages_in_a_row_are_not_a_bounce(tmp_path: Path) -> None:
    # The same edge from the same screen again (an event's next page) is progress, not a bounce.
    r = rig(
        tmp_path,
        "event",
        {
            ("event", "advance_event"): "event2",
            ("event2", "advance_event"): "event3",
            ("event3", "advance_event"): "turn",
        },
        extra={"event3": image("screens/event_dialogue/dev-a-6155f19652a8.png").copy()},
        screens={"event3": Screen.EVENT_DIALOGUE},
    )
    assert r.nav.go(Screen.CAREER_TURN).screen is Screen.CAREER_TURN
    assert r.dev.labels == ["advance_event"] * 3


def test_go_cancels_our_own_open_dialog_first(tmp_path: Path) -> None:
    r = rig(
        tmp_path,
        "turn",
        {("turn", "rest"): "rest", ("rest", "cancel rest_confirm"): "turn", ("turn", "open_skills"): "skills"},
    )
    r.nav.run("rest")
    obs = r.nav.go(Screen.SKILL_LIST)
    assert r.dev.labels == ["rest", "cancel rest_confirm", "open_skills"] and obs.screen is Screen.SKILL_LIST


# --- back: the recovery ladder's Escape ---------------------------------------------------------------------------


def test_back_presses_escape_then_observes(tmp_path: Path) -> None:
    r = rig(tmp_path, "odd", {("odd", "escape"): "turn"})
    obs = r.nav.back("recovery back")
    assert obs is not None and obs.screen is Screen.CAREER_TURN
    assert r.dev.keys == [("escape", "recovery back")] and r.dev.clicks == []


def test_back_returns_none_when_nothing_known_follows(tmp_path: Path) -> None:
    r = rig(tmp_path, "odd")
    assert r.nav.back("b") is None and r.dev.keys == [("escape", "b")] and r.dev.clicks == []


def test_back_never_on_career_turn_or_home(tmp_path: Path) -> None:
    for start in ("turn", "home"):
        r = rig(tmp_path, start, {(start, "escape"): "odd"})
        assert r.nav.back("b") is None and no_input(r.dev)


def test_back_on_a_carat_dialog_pauses(tmp_path: Path) -> None:
    r = rig(tmp_path, "carat")
    with pytest.raises(CaratPause):
        r.nav.back("recovery back")
    assert r.dev.keys == [("escape", "cancel carat")] and r.dev.clicks == []


def test_back_at_most_twice_without_a_known_screen(tmp_path: Path) -> None:
    r = rig(tmp_path, "odd")
    assert [r.nav.back(f"b{i}") for i in range(3)] == [None, None, None]
    assert [lb for _, lb in r.dev.keys] == ["b0", "b1"] and r.dev.clicks == []
    r.dev.force("turn")
    r.nav.observe()  # a known screen again: the count starts over
    r.dev.force("odd")
    r.nav.back("b3")
    assert [lb for _, lb in r.dev.keys] == ["b0", "b1", "b3"]


def test_a_screen_that_moved_on_before_the_input_is_marked_unsent(tmp_path: Path) -> None:
    # live 2026-11-14: with Skip x2 the event jumped to its choices between the bot's look and advance_event
    r = rig(tmp_path, "choice", {("choice", "advance_event"): "turn"})
    with pytest.raises(NavError, match="no_path") as e:
        r.nav.run("advance_event")
    assert e.value.unsent and e.value.obs is not None and e.value.obs.screen is Screen.EVENT_CHOICE
    assert no_input(r.dev)


# --- a race watched because View Results is locked (live 2026-11-14, dev-m4a) -----------------------------------------

LANDSCAPE = (287, 438)  # the Race Playback radios' 40x40 boxes (dialogs.RADIO_*): Landscape, Portrait
PORTRAIT = (570, 438)


@cache
def playback_portrait() -> np.ndarray:
    """The Race Playback frame (Landscape selected) with its two radios swapped: Portrait selected, still."""
    img = image("dialogs/race_playback/dev-m4a-3253e1c4aa5b.png").copy()
    (lx, ly), (px, py) = LANDSCAPE, PORTRAIT
    on, off = img[ly : ly + 40, lx : lx + 40].copy(), img[py : py + 40, px : px + 40].copy()
    img[ly : ly + 40, lx : lx + 40], img[py : py + 40, px : px + 40] = off, on
    return img


def race_states() -> dict[str, np.ndarray | Sequence[np.ndarray]]:
    race = [image(f"screens/race_view/dev-m4a-{fid}.png") for fid in ("56cc04763b7c", "a805ef891a68", "c8a70c9623c8")]
    return {
        "playback": image("dialogs/race_playback/dev-m4a-3253e1c4aa5b.png"),
        "playback_p": playback_portrait(),
        "race": race,  # the race moves: no two frames alike
        "trophy": image("dialogs/trophy_won/dev-m4a-cbaa83e63e45.png"),
        "pressed": image("race_watch/dev-m4a-75e1a1947b35.png"),  # Close being pressed
        "result": image("screens/result/dev-a-b06c1656781b.png"),
    }


RACE_SCREENS = {
    "playback": Screen.DIALOG,
    "playback_p": Screen.DIALOG,
    "race": Screen.RACE_VIEW,
    "trophy": Screen.POPUP,
    "result": Screen.RESULT,
}
RACE_DIALOGS = {
    "playback": "race_playback",
    "playback_p": "race_playback",
    "trophy": "trophy_won",
    "pressed": "trophy_won",
}


def race_rig(tmp_path: Path, start: str, moves: Mapping[tuple[str, str], str], **kw: object) -> Rig:
    return rig(
        tmp_path,
        start,
        moves,
        screens={**RACE_SCREENS, **kw.pop("screens", {})},  # type: ignore[dict-item]
        dialogs={**RACE_DIALOGS, **kw.pop("dialogs", {})},  # type: ignore[dict-item]
        extra={**race_states(), **kw.pop("extra", {})},  # type: ignore[dict-item]
        **kw,
    )


def test_the_swapped_playback_frame_reads_portrait() -> None:
    from umabot.navigation.dialogs import option_selected

    lib = TemplateLibrary(TEMPLATES)
    vp = ScriptDevice(states(), "turn").viewport
    assert option_selected(Frame(race_states()["playback"], 0.0, vp), lib, "playback_portrait") is False  # type: ignore[arg-type]
    assert option_selected(Frame(playback_portrait(), 0.0, vp), lib, "playback_portrait") is True
    assert checkbox_ticked(Frame(playback_portrait(), 0.0, vp), lib) is False


def test_watch_race_selects_portrait_keeps_the_box_unticked_and_confirms(tmp_path: Path) -> None:
    r = race_rig(
        tmp_path,
        "paddock",
        {
            ("paddock", "watch_race"): "playback",
            ("playback", "race_playback:option"): "playback_p",
            ("playback_p", "race_playback:ok_button"): "loading",
        },
    )
    opened = r.nav.run("watch_race")
    assert opened.dialog is not None and opened.dialog.id == "race_playback" and r.nav.opened == "race_playback"
    out = r.nav.confirm(opened)
    assert r.dev.labels == ["watch_race", "race_playback:option", "race_playback:ok_button"]  # no checkbox tap
    x, y = r.dev.clicks[1][0].x * 1920, r.dev.clicks[1][0].y * 1080
    assert abs(x - 590) <= 6 and abs(y - 458) <= 6  # the Portrait radio
    assert out.screen is Screen.LOADING and r.nav.opened is None and r.dev.keys == []


def test_watch_race_pauses_when_portrait_wont_select(tmp_path: Path) -> None:
    r = race_rig(
        tmp_path,
        "paddock",
        {("paddock", "watch_race"): "playback", ("playback", "cancel race_playback"): "paddock"},
        ignore={"race_playback:option": 99},
    )
    obs = r.nav.run("watch_race")
    with pytest.raises(PauseRequested, match="option"):
        r.nav.confirm(obs)
    assert r.dev.labels == ["watch_race", "race_playback:option", "race_playback:option", "cancel race_playback"]
    assert not any(lb.endswith(":ok_button") for lb in r.dev.labels) and saved(tmp_path, "option")


def test_the_race_view_is_skipped_while_it_moves(tmp_path: Path) -> None:
    # The race never holds its pixels: an ANIMATED screen, acted on once it has been the race view for still_s.
    r = race_rig(tmp_path, "race", {("race", "race_skip"): "result"})
    obs = r.nav.run("race_skip")
    assert r.dev.labels == ["race_skip"] and obs.screen is Screen.RESULT
    skip = TemplateLibrary(TEMPLATES).find(race_states()["race"][0], "race_skip")  # type: ignore[arg-type]
    assert skip is not None and r.dev.clicks[0][0] == ref_to_norm(*skip.center)


def test_the_trophy_won_reward_is_closed_never_paused_on(tmp_path: Path) -> None:
    r = race_rig(
        tmp_path,
        "trophy",
        {("trophy", "trophy_won:close_button"): "pressed"},
        after={"pressed": (1.0, "result")},  # the Close's sparkles hide it, then the result
    )
    obs = r.nav.observe()
    assert r.dev.labels == ["trophy_won:close_button"] and obs.screen is Screen.RESULT  # one tap, no Escape
    close = TemplateLibrary(TEMPLATES).find(race_states()["trophy"], "close_button")  # type: ignore[arg-type]
    assert close is not None and r.dev.clicks[0][0] == ref_to_norm(*close.center)
    assert not saved(tmp_path, "carat")


def test_a_carat_elsewhere_on_a_reward_popup_is_never_tapped(tmp_path: Path) -> None:
    # Even if the registry were fooled into naming it, the Actor sees the carat outside the reward row.
    img = race_states()["trophy"].copy()  # type: ignore[union-attr]
    x, y, w, h = TemplateLibrary(TEMPLATES).meta["carat_icon"]["box"]
    img[400 : 400 + h, 600 : 600 + w] = states()["carat"][y : y + h, x : x + w]  # type: ignore[index]
    r = race_rig(
        tmp_path, "fake", {}, screens={"fake": Screen.POPUP}, dialogs={"fake": "trophy_won"}, extra={"fake": img}
    )
    with pytest.raises(CaratPause):
        r.nav.observe()
    assert r.dev.clicks == [] and r.dev.keys == [("escape", "cancel carat")]


# --- the Grand Concert finale and the end of the career (live 2026-11-14; dev-m4a, dev-d) -----------------------------


@cache
def epithet_ticked() -> np.ndarray:
    """The Epithet frame with its "Do not show again" box ticked: the ticked Rest confirm's box pasted over it."""
    img = image("dialogs/epithet/dev-d-57cb98bff1cf.png").copy()
    lib = TemplateLibrary(TEMPLATES)
    src = image("dialogs/rest_confirm/golden-b-f5af51ef2ada.png")
    a, b = lib.find(src, "checkbox"), lib.find(img, "checkbox")
    assert a is not None and b is not None
    (ax, ay, w, h), (bx, by) = a.box, b.box[:2]
    img[by : by + h, bx : bx + w] = src[ay : ay + h, ax : ax + w]
    return img


def finale_states() -> dict[str, np.ndarray | Sequence[np.ndarray]]:
    return {
        "concert": image("buttons/concert/golden-c-8303e288a55a.png"),  # the finale's concert screen
        "cstart": image("dialogs/concert_start/dev-a-4904f274ba18.png"),
        "cplay_l": image("dialogs/concert_playback/dev-m4a-34ce90a9f2c6.png"),  # Landscape selected, as it opened
        "cplay_p": image("dialogs/concert_playback/dev-m4a-1dd386743fbe.png"),  # Portrait selected
        "onstage": image("screens/on_stage/dev-m4a-72d5744ea662.png"),
        "epithet": image("dialogs/epithet/dev-d-57cb98bff1cf.png"),  # "Do not show again" unticked (grey)
        "epithet_t": epithet_ticked(),
        "keep": image("dialogs/sparks_keep/dev-d-8bfee3ed1309.png"),
        "summary": image("dialogs/career_summary/dev-d-6f4ea5823c07.png"),
        "rank": image("screens/result/dev-d-db7e45f37c6a.png"),
    }


FINALE_SCREENS = {
    "concert": Screen.CONCERT,
    "cstart": Screen.DIALOG,
    "cplay_l": Screen.DIALOG,
    "cplay_p": Screen.DIALOG,
    "onstage": Screen.ON_STAGE,
    "keep": Screen.DIALOG,
    "summary": Screen.POPUP,
    "rank": Screen.RESULT,
}
FINALE_DIALOGS = {
    "cstart": "concert_start",
    "cplay_l": "concert_playback",
    "cplay_p": "concert_playback",
    "epithet": "epithet",
    "epithet_t": "epithet",
    "keep": "sparks_keep",
    "summary": "career_summary",
}


def finale_rig(tmp_path: Path, start: str, moves: Mapping[tuple[str, str], str], **kw: object) -> Rig:
    return rig(
        tmp_path,
        start,
        moves,
        screens=FINALE_SCREENS,
        dialogs=FINALE_DIALOGS,
        extra=finale_states(),  # type: ignore[arg-type]
        **kw,
    )


def test_the_finale_frames_read_as_the_tests_say() -> None:
    from umabot.navigation.dialogs import option_selected

    lib = TemplateLibrary(TEMPLATES)
    vp = ScriptDevice(states(), "turn").viewport
    fr = finale_states()
    assert option_selected(Frame(fr["cplay_l"], 0.0, vp), lib, "concert_portrait") is False  # type: ignore[arg-type]
    assert option_selected(Frame(fr["cplay_p"], 0.0, vp), lib, "concert_portrait") is True  # type: ignore[arg-type]
    assert checkbox_ticked(Frame(fr["epithet"], 0.0, vp), lib) is False  # type: ignore[arg-type]
    assert checkbox_ticked(Frame(fr["epithet_t"], 0.0, vp), lib) is True  # type: ignore[arg-type]


def test_the_grand_concert_start_opens_confirm_playback_which_is_the_runs_own(tmp_path: Path) -> None:
    # Live 2026-11-14, turn 72: Start opened Confirm Playback, unregistered, and the run paused. Now the confirm arrives
    # on it and the navigator keeps it as this run's dialog: Portrait selected, then OK (the owner's walk).
    r = finale_rig(
        tmp_path,
        "cstart",
        {
            ("cstart", "concert_start:start_button"): "cplay_l",
            ("cplay_l", "concert_playback:option"): "cplay_p",
            ("cplay_p", "concert_playback:ok_button"): "onstage",
        },
    )
    r.nav.opened = "concert_start"  # as grand_concert_start leaves it
    opened = r.nav.confirm(r.nav.observe())
    assert opened.dialog is not None and opened.dialog.id == "concert_playback"
    assert r.nav.opened == "concert_playback" and r.dev.keys == []  # not Escaped as a stray commit dialog
    out = r.nav.confirm(opened)
    assert r.dev.labels == ["concert_start:start_button", "concert_playback:option", "concert_playback:ok_button"]
    x, y = r.dev.clicks[1][0].x * 1920, r.dev.clicks[1][0].y * 1080
    assert abs(x - 590) <= 6 and abs(y - 612) <= 6  # the Portrait radio (dev-m4a 1dd386743fbe: ref 590, 612)
    assert out.screen is Screen.ON_STAGE and r.nav.opened is None and r.dev.keys == []


def test_confirm_playback_already_on_portrait_is_just_confirmed(tmp_path: Path) -> None:  # the game remembers it
    r = finale_rig(
        tmp_path,
        "cstart",
        {("cstart", "concert_start:start_button"): "cplay_p", ("cplay_p", "concert_playback:ok_button"): "onstage"},
    )
    r.nav.opened = "concert_start"
    r.nav.confirm(r.nav.confirm(r.nav.observe()))
    assert r.dev.labels == ["concert_start:start_button", "concert_playback:ok_button"]


def test_confirm_playback_stuck_on_landscape_is_cancelled_and_paused(tmp_path: Path) -> None:
    # Escape closes Confirm Playback onto the Confirmation, and that (no longer this run's) onto the concert screen.
    r = finale_rig(
        tmp_path,
        "cstart",
        {
            ("cstart", "concert_start:start_button"): "cplay_l",
            ("cplay_l", "cancel concert_playback"): "cstart",
            ("cstart", "cancel concert_start"): "concert",
        },
        ignore={"concert_playback:option": 99},
    )
    r.nav.opened = "concert_start"
    opened = r.nav.confirm(r.nav.observe())
    with pytest.raises(PauseRequested, match="option"):
        r.nav.confirm(opened)
    assert not any(lb.endswith(":ok_button") for lb in r.dev.labels) and saved(tmp_path, "option")
    assert r.dev.keys == [("escape", "cancel concert_playback"), ("escape", "cancel concert_start")]
    assert r.dev.state == "concert"


def test_confirm_playback_the_run_did_not_open_is_escaped(tmp_path: Path) -> None:  # e.g. a resume lands on it
    r = finale_rig(tmp_path, "cplay_l", {("cplay_l", "cancel concert_playback"): "rank"})
    obs = r.nav.observe()
    assert r.dev.keys == [("escape", "cancel concert_playback")] and r.dev.clicks == []
    assert obs.screen is Screen.RESULT


def test_the_epithet_is_confirmed_with_its_box_left_unticked(tmp_path: Path) -> None:  # dev-d 57cb98bff1cf
    r = finale_rig(tmp_path, "epithet", {("epithet", "epithet:epithet_confirm"): "rank"})
    obs = r.nav.observe()
    assert r.dev.labels == ["epithet:epithet_confirm"] and obs.screen is Screen.RESULT  # grey box: never tapped
    button = TemplateLibrary(TEMPLATES).find(finale_states()["epithet"], "epithet_confirm")  # type: ignore[arg-type]
    assert button is not None and r.dev.clicks[0][0] == ref_to_norm(*button.center) and r.dev.keys == []


def test_a_ticked_epithet_box_is_unticked_before_its_confirm(tmp_path: Path) -> None:
    r = finale_rig(
        tmp_path,
        "epithet_t",
        {("epithet_t", "epithet:checkbox"): "epithet", ("epithet", "epithet:epithet_confirm"): "rank"},
    )
    obs = r.nav.observe()
    assert r.dev.labels == ["epithet:checkbox", "epithet:epithet_confirm"] and obs.screen is Screen.RESULT


def test_an_epithet_box_that_stays_ticked_pauses_with_nothing_else_sent(tmp_path: Path) -> None:
    r = finale_rig(tmp_path, "epithet_t", {}, ignore={"epithet:checkbox": 99})
    with pytest.raises(PauseRequested, match="checkbox"):
        r.nav.observe()
    assert r.dev.labels == ["epithet:checkbox", "epithet:checkbox"] and r.dev.keys == []  # no Confirm!, no Escape
    assert saved(tmp_path, "pause")


def test_the_sparks_confirm_arrives_on_the_summary_popup_closed_on_the_next_look(tmp_path: Path) -> None:
    r = finale_rig(
        tmp_path,
        "keep",
        {("keep", "sparks_keep:sparks_confirm"): "summary", ("summary", "career_summary:close_button"): "rank"},
    )
    r.nav.opened = "sparks_keep"  # as keep_sparks leaves it
    out = r.nav.confirm(r.nav.observe())
    assert out.dialog is not None and out.dialog.id == "career_summary" and r.nav.opened is None
    after = r.nav.observe()
    assert r.dev.labels == ["sparks_keep:sparks_confirm", "career_summary:close_button"]
    assert after.screen is Screen.RESULT and r.dev.keys == []


# --- Recover TP with a Toughness 30 item (live 2026-11-15) ------------------------------------------------------------


def tp_rig(tmp_path: Path, moves: Mapping[tuple[str, str], str], lst: np.ndarray | None = None) -> Rig:
    homes = sorted((FIX / "screens" / "home").glob("*.png"))
    return rig(
        tmp_path,
        "home",
        moves,
        screens={
            "home": Screen.HOME,
            "home2": Screen.HOME,
            "tplist": Screen.CARAT_DIALOG,  # the classifier's guess (its Carats row icon)
            "tpconfirm": Screen.DIALOG,
            "tpdone": Screen.POPUP,
        },
        dialogs={"tplist": "recover_tp_list", "tpconfirm": "recover_tp_confirm", "tpdone": "recover_tp_done"},
        extra={
            "home": image(f"screens/home/{homes[0].name}"),
            "home2": image(f"screens/home/{homes[-1].name}"),  # another capture (TP changed)
            "tplist": image("dialogs/recover_tp_list/live-20261115-225917.png") if lst is None else lst,
            "tpconfirm": image("dialogs/recover_tp_confirm/live-20261115-230038.png"),
            "tpdone": image("dialogs/recover_tp_done/live-20261115-230101.png"),
        },
    )


REFILL = {
    ("home", "open_recover_tp"): "tplist",
    ("tplist", "recover_tp_list:use"): "tpconfirm",
    ("tpconfirm", "recover_tp_confirm:ok_button"): "tpdone",
    ("tpdone", "recover_tp_done:close_button"): "home2",
}


def test_the_refill_taps_the_toughness_use_its_ok_and_close(tmp_path: Path) -> None:
    r = tp_rig(tmp_path, REFILL)
    out = r.nav.run("open_recover_tp")
    assert r.dev.labels == [
        "open_recover_tp",
        "recover_tp_list:use",
        "recover_tp_confirm:ok_button",
        "recover_tp_done:close_button",
    ]
    x, y = r.dev.clicks[1][0].x * 1920, r.dev.clicks[1][0].y * 1080
    assert abs(x - 763) <= 12 and abs(y - 269) <= 12  # Toughness 30's Use; the Carats row's is at y 151
    x, y = r.dev.clicks[0][0].x * 1920, r.dev.clicks[0][0].y * 1080
    assert abs(x - 569) <= 12 and abs(y - 49) <= 12  # the TP "+", not the RP or carat "+"
    assert out.screen is Screen.HOME and r.dev.keys == [] and not saved(tmp_path, "carat")


def test_the_list_met_outside_the_refill_pauses_untouched(tmp_path: Path) -> None:  # not the bot's own
    r = tp_rig(tmp_path, {})
    r.dev.state = "tplist"  # type: ignore[attr-defined]
    with pytest.raises(PauseRequested):
        r.nav.observe()
    assert r.dev.clicks == []


def test_a_carat_elsewhere_on_the_recover_tp_list_is_never_tapped(tmp_path: Path) -> None:
    # Even if the registry were fooled into naming it, the fresh-frame check and the Actor see the second carat.
    img = image("dialogs/recover_tp_list/live-20261115-225917.png").copy()
    x, y, w, h = TemplateLibrary(TEMPLATES).meta["carat_icon"]["box"]
    img[400 : 400 + h, 600 : 600 + w] = states()["carat"][y : y + h, x : x + w]  # type: ignore[index]
    r = tp_rig(tmp_path, REFILL, lst=img)
    with pytest.raises((NavError, CaratPause, PauseRequested)):
        r.nav.run("open_recover_tp")
    assert r.dev.labels == ["open_recover_tp"]  # the "+" only: nothing on the list was tapped


# --- a reward popup fading in reads as a carat dialog for a moment (live 2026-11-16, TROPHY WON! turn 38) ----------


def test_a_fading_in_reward_is_closed_not_paused_on(tmp_path: Path) -> None:
    fade = image("race_watch/live-20261116-033209-trophy-fading.png")
    r = race_rig(
        tmp_path,
        "fade",
        {("trophy", "trophy_won:close_button"): "pressed"},
        screens={"fade": Screen.CARAT_DIALOG},
        extra={"fade": fade},
        after={"fade": (0.5, "trophy"), "pressed": (1.0, "result")},
    )
    obs = r.nav.observe()
    assert r.dev.keys == [] and r.dev.labels == ["trophy_won:close_button"] and obs.screen is Screen.RESULT


def test_a_carat_dialog_that_stays_is_escaped_after_the_confirm_window(tmp_path: Path) -> None:
    r = rig(tmp_path, "carat", {}, screens={"carat": Screen.CARAT_DIALOG}, dialogs={"carat": "carat"})
    with pytest.raises(CaratPause):
        r.nav.observe()
    assert r.dev.clicks == [] and r.dev.keys == [("escape", "cancel carat")]


def test_go_takes_a_sibling_edge_when_the_planned_ones_button_is_not_shown(tmp_path: Path) -> None:
    # live 2026-11-16 10:45: recovery's way to the turn screen planned result_next (plain Next) on a result that shows
    # only the chibi Next (beside Watch Concert); it failed no_target every 1.5 s for 20 minutes
    g = tmp_path / "gs.yaml"
    g.write_text(
        "edges:\n  - {id: open_plain, from: career_turn, tap: {template: close_button}, to: [skill_list], "
        "timeout_s: 10}\n"
        "  - {id: open_skills, from: career_turn, tap: {template: skills_button}, to: [skill_list], timeout_s: 10}\n"
        "  - {id: back_skills, from: skill_list, back: {}, to: [career_turn], timeout_s: 10}\n",
        encoding="utf-8",
    )
    graph = ScreenGraph.load(g, screens=(Screen.CAREER_TURN, Screen.SKILL_LIST))
    r = rig(tmp_path, "turn", {("turn", "open_skills"): "skills"}, graph=graph)
    assert r.nav.go(Screen.SKILL_LIST).screen is Screen.SKILL_LIST
    assert r.dev.labels == ["open_skills"]


def test_a_flickering_carat_dialog_never_lets_the_dialog_under_it_be_tapped(tmp_path: Path) -> None:
    # cloud review 2026-11-17 (of c922361): frames alternating carat / an info dialog must not let the dialog go still
    # and get its button tapped while a carat dialog may be on screen. Carat frames reset the stillness.
    import dataclasses

    carat_img = np.array(states()["carat"], copy=True)
    bonus_img = np.array(states()["bonus"], copy=True)
    r = rig(tmp_path, "turn", {("turn", "open_skills"): "flick"}, extra={"flick": [carat_img, bonus_img]})  # type: ignore[dict-item]
    base = r.nav.perception

    def classify(f: Frame) -> ScreenGuess:
        if f.image is carat_img:
            return ScreenGuess(Screen.CARAT_DIALOG, 1.0)
        return ScreenGuess(Screen.POPUP, 1.0) if f.image is bonus_img else base.classify(f)

    def identify(f: Frame, g: ScreenGuess) -> DialogSpec | None:
        if f.image is bonus_img:
            return REG.get("bonuses_updated")
        return None if f.image is carat_img else base.identify(f, g)

    r.nav.perception = dataclasses.replace(base, classify=classify, identify=identify)
    with pytest.raises((NavError, CaratPause, PauseRequested)):
        r.nav.run("open_skills")
    assert r.dev.labels == ["open_skills"]  # the bonus dialog's Close was never tapped


# --- speed: the observation a decision was made on is reused for its input (nav.reuse_obs_s, owner 2026-11-17) --------


def test_a_fresh_observation_is_reused_for_the_next_input(tmp_path: Path) -> None:
    cfg = CFG.model_copy(update={"reuse_obs_s": 1.5})
    r = rig(tmp_path, "event", {("event", "advance_event"): "event2"}, cfg=cfg)
    seen = r.nav.observe()
    t0 = r.clock.now()
    r.nav.run("advance_event", seen)
    sent_after = r.dev.input_times["advance_event"] - t0
    assert sent_after < CFG.still_s  # no second wait for stillness before the tap


def test_a_stale_or_unused_observation_waits_for_stillness_as_before(tmp_path: Path) -> None:
    r = rig(tmp_path, "event", {("event", "advance_event"): "event2"})  # reuse off (0)
    seen = r.nav.observe()
    t0 = r.clock.now()
    r.nav.run("advance_event", seen)
    assert r.dev.input_times["advance_event"] - t0 >= CFG.still_s
    cfg = CFG.model_copy(update={"reuse_obs_s": 1.5})
    r = rig(tmp_path, "event", {("event", "advance_event"): "event2"}, cfg=cfg)
    seen = r.nav.observe()
    r.clock.sleep(2.0)  # older than reuse_obs_s
    t0 = r.clock.now()
    r.nav.run("advance_event", seen)
    assert r.dev.input_times["advance_event"] - t0 >= CFG.still_s


def test_a_dialog_whose_box_is_always_ticked_gets_it_ticked_before_its_confirm(tmp_path: Path) -> None:
    """`checkbox: tick` (owner 2026-11-22: the Grand Concert's "Skip the Grand Concert cutscene" is always ticked): an
    unticked box is tapped to ticked, read again, then the button. Shown on the Rest dialog's box."""
    r = rig(
        tmp_path,
        "turn",
        {
            ("turn", "rest"): "rest_off",
            ("rest_off", "rest_confirm:checkbox"): "rest",
            ("rest", "rest_confirm:ok_button"): "turn2",
        },
    )
    reg = r.nav.registry
    spec = reg.get("rest_confirm").model_copy(update={"checkbox": "tick"})
    reg.specs = [spec if s.id == spec.id else s for s in reg.specs]
    reg._by_id[spec.id] = spec
    obs = r.nav.confirm(r.nav.run("rest"))
    assert r.dev.labels == ["rest", "rest_confirm:checkbox", "rest_confirm:ok_button"]
    assert obs.screen is Screen.CAREER_TURN


def test_confirm_never_clicks_an_unverified_dialog(tmp_path: Path) -> None:
    """Call 8 at the click: a commit dialog with no real frame yet (verified: false) is paused on, frame saved,
    nothing tapped, even when this run opened it (the Grand Concert finale's confirm, owner 2026-11-22)."""
    r = rig(tmp_path, "turn", {("turn", "rest"): "rest"})
    reg = r.nav.registry
    spec = reg.get("rest_confirm").model_copy(update={"verified": False, "action": "pause"})
    reg.specs = [spec if s.id == spec.id else s for s in reg.specs]
    reg._by_id[spec.id] = spec
    obs = r.nav.run("rest")
    with pytest.raises(PauseRequested, match="unverified"):
        r.nav.confirm(obs)
    assert r.dev.labels == ["rest"]


def _home_moved() -> np.ndarray:
    """Home with its top band changed: the same screen after an input that worked (a change edge's arrival)."""
    img = image("screens/home/golden-c-5e5d4b1b3318.png").copy()
    img[:120] = 255 - img[:120]
    return img


def _home_fading() -> list[np.ndarray]:
    """Home with a transition playing over it: every frame different, never still, never frozen."""
    base = image("screens/home/golden-c-5e5d4b1b3318.png")
    return [np.clip(base.astype(np.int16) + d, 0, 255).astype(np.uint8) for d in (-40, -20, 0, 20, 40, 20, 0, -20)]


def test_a_dropped_input_on_a_long_edge_is_resent_before_the_frozen_check(tmp_path: Path) -> None:
    # Replay golden-b since 588cb1b (11-20, result_next 15 -> 25 s): the recorded game took the race result's Next
    # only on the second tap. With the edge waiting its whole timeout, the unchanged screen was declared frozen at
    # frozen_after_s (20 s) and the game restarted. An input that changed nothing for no_effect_s is sent again.
    assert CFG.no_effect_s < CFG.frozen_after_s
    r = rig(
        tmp_path,
        "home",
        {("home", "open_recover_tp"): "home_moved"},
        screens={"home_moved": Screen.HOME},
        extra={"home_moved": _home_moved()},
        ignore={"open_recover_tp": 1},
    )
    obs = r.nav.run("open_recover_tp")  # timeout_s 30, longer than frozen_after_s
    assert r.dev.labels == ["open_recover_tp", "open_recover_tp"] and obs.screen is Screen.HOME
    assert r.dev.input_times["open_recover_tp"] < CFG.frozen_after_s


def test_a_screen_still_moving_after_the_input_is_not_resent(tmp_path: Path) -> None:
    # Live 11-20 (why result_next waits 25 s): ~13 s of transition frames before the next screen. Frames that keep
    # changing show the input worked; the edge waits its timeout and sends nothing more.
    r = rig(
        tmp_path,
        "home",
        {("home", "open_recover_tp"): "fading"},
        screens={"fading": Screen.HOME, "home_moved": Screen.HOME},
        extra={"fading": _home_fading(), "home_moved": _home_moved()},  # type: ignore[dict-item]
        after={"fading": (24.0, "home_moved")},
    )
    obs = r.nav.run("open_recover_tp")
    assert r.dev.labels == ["open_recover_tp"] and obs.screen is Screen.HOME


def test_a_commit_edge_is_never_resent_early(tmp_path: Path) -> None:
    # The early re-send (no_effect_s) leaves commit edges alone: Train sent once, a game that never takes it is frozen.
    r = rig(tmp_path, "training", selected=lambda f: "speed", ignore={"train": 99})
    with pytest.raises(NavError, match="frozen"):
        r.nav.run("train")
    assert r.dev.labels == ["train"]
