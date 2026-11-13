"""A small recorded session made of fixture frames, for the replay harness's tests (plan M3 Task 9). No datasets.

`MAIN` is the session: the boot path (title -> loading -> home -> Continue Career -> loading), then Career turns with
a training select, a Rest confirm whose box arrives ticked and whose last frame shows OK being pressed, the skill list
(left by Escape), a Recreation confirm the recording cancelled, a train, an event choice, an unknown screen on the way,
and a popup that appeared by itself. `BOOT` is the same opening, played after a restart.

Frame ids are fixture paths with a `#<beat>` suffix, so one picture can be labelled differently in two beats (the
loader strips the suffix and returns one array per picture). `game()` builds a `ReplayGame` on the small graph
`GRAPH_YAML` and the small registry `REGISTRY_YAML`. `step(game)` plays the input the recording expects next, as
Task 11's FollowScript will; `play_to` and `play_boot` repeat it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import cv2
import numpy as np

from umabot.core.geometry import ref_to_norm
from umabot.device.faults import FaultImages, FaultPlan
from umabot.device.replay import FrameLabel, ReplayGame, SimClock
from umabot.navigation.beats import Beat
from umabot.navigation.dialogs import DialogRegistry
from umabot.navigation.graph import ScreenGraph
from umabot.perception.classify.screens import Screen
from umabot.perception.match.templates import TemplateLibrary

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures"
TEMPLATES = ROOT / "assets" / "templates"
LIB = TemplateLibrary(TEMPLATES)
S = Screen

# graph_small.yaml's edges (Task 2) plus the facility selects, Recreation and the boot path. Its own file because
# graph_small's boot_wait leads only to the turn screen; here, as in config/graph.yaml, the loading screen may lead to
# Home too (a navigator booting through boot_wait would otherwise wait out its 120 s when the game goes Home).
GRAPH_YAML = """
needs_policy: [event_choice]
edges:
  - id: open_training
    from: career_turn
    tap: {template: training_button}
    to: [training_preview]
    timeout_s: 10
  - id: back_training
    from: training_preview
    tap: {template: back_button}
    to: [career_turn]
    timeout_s: 10
  - id: train
    from: training_preview
    tap: {facility: selected}
    to: [career_turn, event_choice]
    timeout_s: 30
    commit: true
    guard: facility_selected
  - id: select_speed
    from: training_preview
    tap: {facility: speed}
    to: [training_preview]
    timeout_s: 10
    change: true
    guard: facility_not_selected
    arg: speed
  - id: select_wit
    from: training_preview
    tap: {facility: wit}
    to: [training_preview]
    timeout_s: 10
    change: true
    guard: facility_not_selected
    arg: wit
  - id: open_skills
    from: career_turn
    tap: {template: skills_button}
    to: [skill_list]
    timeout_s: 10
  - id: back_skills
    from: skill_list
    back: {}
    to: [career_turn]
    timeout_s: 10
  - id: choose_top
    from: event_choice
    tap: {template: choice_row, pick: top}
    to: [career_turn]
    timeout_s: 10
    commit: true
  - id: rest
    from: career_turn
    tap: {template: rest_button}
    to: [dialog]
    timeout_s: 10
    opens: rest_confirm
  - id: recreation
    from: career_turn
    tap: {at: [760, 960]}
    to: [dialog]
    timeout_s: 10
    opens: recreation_confirm
  - id: tap_title
    from: title
    tap: {at: [555, 700]}
    to: [loading, home]
    timeout_s: 30
  - id: boot_wait
    from: loading
    wait: {}
    to: [home, career_turn]
    timeout_s: 120
  - id: open_career
    from: home
    tap: {template: career_button}
    to: [continue_career]
    timeout_s: 10
  - id: resume_career
    from: continue_career
    tap: {template: resume_button}
    to: [loading, career_turn]
    timeout_s: 30
"""
GRAPH_SCREENS = (
    S.CAREER_TURN,
    S.TRAINING_PREVIEW,
    S.SKILL_LIST,
    S.LOADING,
    S.EVENT_CHOICE,
    S.TITLE,
    S.HOME,
    S.CONTINUE_CAREER,
)

REGISTRY_YAML = """
dialogs:
  - id: carat
    kind: carat
    screens: [carat_dialog, dialog, popup]
    action: pause
    verified: true
  - id: session_error
    kind: stop
    screens: [dialog, popup, unknown]
    title: ["Session Error"]
    action: pause
    verified: true
  - id: rest_confirm
    kind: commit
    screens: [dialog]
    title: ["Rest"]
    action: back
    button: ok_button
    checkbox: untick
    then: [career_turn]
    verified: true
  - id: recreation_confirm
    kind: commit
    screens: [dialog]
    title: ["Recreation"]
    action: back
    button: ok_button
    checkbox: untick
    then: [event_choice]
    verified: true
  - id: bonuses_updated
    kind: info
    screens: [popup]
    text: ["Concert bonuses updated!"]
    action: tap
    button: close_button
    then: [career_turn, popup]
    verified: true
  - id: bonus_effects
    kind: info
    screens: [popup]
    title: ["Active Concert Bonuses"]
    action: tap
    button: close_button
    then: [career_turn]
    verified: true
  - id: skills_learned
    kind: info
    screens: [popup]
    title: ["Skills Learned"]
    action: tap
    button: close_button
    then: [skill_list, career_turn]
    verified: true
  - id: career_menu
    kind: info
    screens: [popup]
    title: ["Menu"]
    action: back
    verified: true
"""

TR1 = "screens/transition/dev-a-c758cb3c6bb2.png"
TR2 = "screens/transition/dev-d-8218cee65da7.png"
TR3 = "screens/transition/golden-b-1b38a891bb1f.png"


@dataclass(frozen=True)
class B:
    """One beat of the fixture session: name, screen, frames and lead-in (fixture paths), recorded times, fields."""

    name: str
    screen: Screen
    frames: tuple[str, ...]
    lead_in: tuple[str, ...]
    t0: float
    t1: float
    dialog: str | None = None
    turn: int | None = None
    facility: str | None = None


SESSION = (
    B("title", S.TITLE, ("screens/title/dev-a-7b20a2f6ec16.png",), (), 0, 2),
    B("load1", S.LOADING, ("screens/loading/dev-a-46e9ab28d5f6.png",), (TR1,), 3, 6),  # waits 3 s, then Home
    B("home", S.HOME, ("screens/home/golden-c-5e5d4b1b3318.png",), (), 7, 8),
    # The second frame shows Resume being pressed (no resume_button match): served after the input.
    B(
        "cont",
        S.CONTINUE_CAREER,
        ("screens/continue_career/20261112-165020-335.png", "screens/continue_career/dev-a-5cbccb14131f.png"),
        (),
        9,
        11,
    ),
    B("load2", S.LOADING, ("screens/loading/dev-a-87ee9059aec9.png",), (), 12, 42),  # 30 s recorded: capped at 8 s
    B(
        "turn1",
        S.CAREER_TURN,
        ("screens/career_turn/fs-20261112-195119-792.png", "screens/career_turn/fs-20261112-195120-659.png"),
        (TR3,),
        44,
        50,
        turn=10,
    ),
    B(
        "train1",
        S.TRAINING_PREVIEW,
        ("screens/training_preview/fs-20261112-195143-760.png",),
        (TR2,),
        51,
        52,
        facility="power",
    ),
    B("train2", S.TRAINING_PREVIEW, ("screens/training_preview/dev-a-187ace.png",), (TR1,), 54, 55, facility="speed"),
    B("turn2", S.CAREER_TURN, ("screens/career_turn/20261112-163350-423.png",), (), 57, 58, turn=10),
    # Ticked "Do not show again", then OK being pressed (golden-b f5af51ef2ada -> 6930fb7db822).
    B(
        "rest",
        S.DIALOG,
        ("dialogs/rest_confirm/golden-b-f5af51ef2ada.png", "dialogs/rest_confirm/golden-b-6930fb7db822.png"),
        (),
        60,
        72,
        dialog="rest_confirm",
    ),
    # Lead-in recorded over 8 s (72 -> 80): served over 4 s.
    B("turn3", S.CAREER_TURN, ("screens/career_turn/20261112-163351-090.png",), (TR1,), 80, 81, turn=11),
    B("skills", S.SKILL_LIST, ("screens/skill_list/fs-20261112-195157-368.png",), (), 83, 85),
    B("turn4", S.CAREER_TURN, ("screens/career_turn/golden-b-6a1713417569.png",), (), 87, 88, turn=11),
    B("rec", S.DIALOG, ("dialogs/recreation_confirm/dev-a-39b19a3cf03b.png",), (), 90, 92, dialog="recreation_confirm"),
    B("turn5", S.CAREER_TURN, ("screens/career_turn/fs-20261112-195120-659.png",), (), 94, 95, turn=11),
    B("train3", S.TRAINING_PREVIEW, ("screens/training_preview/dev-a-19694c.png",), (), 97, 98, facility="wit"),
    B("choice", S.EVENT_CHOICE, ("screens/event_choice/dev-a-13e50cbd826e.png",), (), 100, 102),
    B("odd", S.UNKNOWN, ("screens/unknown/golden-b-baba3cfc6e1d.png",), (), 103, 104),  # on the way: no input known
    B("turn6", S.CAREER_TURN, ("screens/career_turn/20261112-163350-423.png",), (), 106, 109, turn=12),
    B("bonus", S.POPUP, ("dialogs/bonuses_updated/dev-a-cf7920bbe92e.png",), (), 110, 111, dialog="bonuses_updated"),
    B("turn7", S.CAREER_TURN, ("screens/career_turn/20261112-163351-090.png",), (), 113, 114, turn=12),
    B("skills2", S.SKILL_LIST, ("screens/skill_list/fs-20261112-195157-989.png",), (), 116, 117),
)
NAMES = [b.name for b in SESSION]
IDX = {n: i for i, n in enumerate(NAMES)}
BOOT_NAMES = ("title", "load1", "home", "cont", "load2")
NEXT_TURN_AFTER_TRAIN1 = IDX["turn2"]


def fid(path: str, beat: str) -> str:
    return f"{path}#{beat}"


@cache
def _picture(path: str) -> np.ndarray:
    img = cv2.imread(str(FIX / path))
    assert img is not None, path
    return img


def image(frame_id: str) -> np.ndarray:
    return _picture(frame_id.split("#")[0])


def _beat(b: B, boot: bool = False) -> Beat:
    tag = f"boot-{b.name}" if boot else b.name
    return Beat(
        screen=b.screen,
        frames=tuple(fid(p, tag) for p in b.frames),
        lead_in=tuple(fid(p, tag) for p in b.lead_in),
        t0=b.t0,
        t1=b.t1,
        dialog=b.dialog,
        turn=b.turn,
        facility=b.facility,
    )


def beats() -> list[Beat]:
    return [_beat(b) for b in SESSION]


def boot_beats() -> list[Beat]:
    by = {b.name: b for b in SESSION}
    return [_beat(by[n], boot=True) for n in BOOT_NAMES]


def labels() -> dict[str, FrameLabel]:
    out: dict[str, FrameLabel] = {}
    for boot in (False, True):
        for b in SESSION:
            if boot and b.name not in BOOT_NAMES:
                continue
            tag = f"boot-{b.name}" if boot else b.name
            for p in b.frames:
                out[fid(p, tag)] = FrameLabel(b.screen, b.dialog, b.turn, b.facility)
            for p in b.lead_in:
                out[fid(p, tag)] = FrameLabel(S.TRANSITION)
    return out


@cache
def graph(tmp: Path) -> ScreenGraph:
    p = tmp / "replay_graph.yaml"
    p.write_text(GRAPH_YAML, encoding="utf-8")
    return ScreenGraph.load(p, LIB.names(), screens=GRAPH_SCREENS)


@cache
def registry(tmp: Path) -> DialogRegistry:
    p = tmp / "replay_dialogs.yaml"
    p.write_text(REGISTRY_YAML, encoding="utf-8")
    return DialogRegistry.load(p, LIB.names(), log=lambda s: None)


_TMP: list[Path] = []


def _tmp() -> Path:
    """One folder for the generated YAML (graph and registry are cached per folder)."""
    if not _TMP:
        import tempfile

        _TMP.append(Path(tempfile.mkdtemp(prefix="umabot-replay-")))
    return _TMP[0]


@cache
def fault_images(seed: int = 0) -> FaultImages:
    return FaultImages.from_fixtures(FIX, seed)


def game(
    *,
    start: str | None = None,
    faults: FaultPlan | None = None,
    with_boot: bool = True,
    seed: int = 0,
    the_beats: Sequence[Beat] | None = None,
    clock: SimClock | None = None,
    **kw: object,
) -> ReplayGame:
    """A ReplayGame of the fixture session (or `the_beats`), optionally starting at the beat named `start`."""
    bs = list(the_beats) if the_beats is not None else beats()
    if start is not None:
        bs = bs[IDX[start] :]
    return ReplayGame(
        bs,
        image,
        labels(),
        graph(_tmp()),
        registry(_tmp()),
        LIB,
        clock if clock is not None else SimClock(),
        faults=faults if faults is not None else FaultPlan(),
        fault_images=fault_images(seed),
        boot=boot_beats() if with_boot else (),
        seed=seed,
        **kw,  # type: ignore[arg-type]
    )


def settle(g: ReplayGame, max_s: float = 60.0) -> None:
    deadline = g.clock.now() + max_s
    while not g.settled:
        assert g.clock.now() < deadline, "the beat never settled"
        g.clock.sleep(0.05)


def step(g: ReplayGame, max_s: float = 60.0) -> None:
    """Play the input the recording expects next: the first expected click (at its target) or an Escape; for a
    beat that moves on by itself, wait for it."""
    settle(g, max_s)
    exp = g.expected()
    clicks = sorted((i for i in exp.inputs if i.kind == "click"), key=lambda i: i.point is None)  # found first
    if clicks:
        c = clicks[0]
        assert c.point is not None, f"no target for {c.label}"
        g.click(ref_to_norm(*c.point), c.label)
        assert g.inputs[-1].outcome == "advanced", g.inputs[-1]
    elif any(i.kind == "key" for i in exp.inputs):
        g.key("escape", "test escape")
        assert g.inputs[-1].outcome == "advanced", g.inputs[-1]
    else:
        assert exp.auto_in_s is not None, f"nothing advances beat {g.pos}: {exp.how}"
        g.clock.sleep(exp.auto_in_s + 0.01)
        g.frame()


def play_to(g: ReplayGame, pos: int) -> None:
    while g.pos < pos:
        step(g)


def play_boot(g: ReplayGame) -> None:
    while g.booting:
        step(g)
    settle(g)
