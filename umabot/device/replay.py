"""The replay harness (plan M3 Task 9, call 10): a recorded session played as a game the bot can drive.

`ReplayGame` is a `Device` and a `GameLifecycle` built from a session's beats (`navigation/beats.py`). It shows the
recorded frames on a simulated clock and moves on only when the bot's input is one the recording explains, so a replay
is also a check that the screen graph and the dialog registry cover what the recordings did. Faults
(`device/faults.py`) are injected on the same clock.

Frames. Entering a beat shows its lead-in (frames labelled `transition`, each flickering by 3 grey levels every 0.1 s
so a held one never looks still, as no real animation does) evenly over min(recorded gap, 4 s), then the
beat's frames one per max(0.2, (t1 - t0)/n) s, then holds the last. Rulings on top of that (measured on dev-a and
golden-b, 2026-11-13), for beats left by a click on a template:
- the recorder often caught the leaving input's own button being pressed as a beat's last frame (11/59 input beats of
  dev-a, 15/110 of golden-b: Resume, Back, OK, Race... no longer match their template), so the trailing frames on
  which none of the expected click targets is found are shown after that input, at the start of the next beat's
  lead-in (0.2 s each);
- likewise frames before the first one showing a target (lesson cards fading in, golden-b 488b1b6022de) play as
  lead-in, so the settled screen always shows the button the recording pressed;
- a beat caught only mid-press (golden-b d899da34263d, Back pressed) holds a copy of the nearest frame of a beat of the
  same screen and dialog that shows the target (within 30 beats), labelled as this beat; its own frames play after;
- a "Do not show again" tap on a ticked box shows the same frame with the tick grey (`<id>:checkbox`), because the one
  recorded ticked box (golden-b f5af51ef2ada) is followed only by OK being pressed. A tap on an unticked box would
  tick the owner's setting: a divergence.

Inputs. On a settled beat (lead-in over, no fault on screen) an input advances to the next beat when the recording
explains it (`expected()` lists them):
- the next beat can be reached by graph edges from this screen (`ScreenGraph.between`, an edge that opens the next
  beat's dialog or none; a facility select only toward the facility the next beat shows): a click labelled with the
  edge id within `tap_tolerance_px` of the edge's target on the frame shown (template match, point, facility button;
  `selected` = the facility the frame's label names), an Escape for a Back edge, and nothing for a Wait edge, which
  advances by itself after the beat's recorded duration (capped at 8 s);
- the beat is a registered dialog: commit dialogs advance on `<id>:<button>` when the next screen is in the spec's
  `then`, and on Escape when it is not (the recording cancelled it) or when it is a screen whose edge opens the dialog
  (the recording may have cancelled back to it); info dialogs on their action (`<id>:<button>`, Escape, or by
  themselves for `wait`), and a tapped one on Escape too (Close and Escape both close those popups, Task 5; the
  navigator closes a popup this run opened with Escape); carat, stop and error dialogs never advance (the bot pauses
  or restarts);
- the next beat is "on the way" (a screen nothing names, an unregistered dialog, or a registered dialog no edge from
  here opens: an interrupt): the input is the one that leads to the first beat after it that is not on the way, and it
  advances to the next beat (the screen that appeared on the way); a dialog appearing with no known input, and a beat
  nothing names, advance by themselves like a Wait.
Any other input on a settled beat is a divergence and changes nothing. Inputs during a lead-in or a fault are ignored.
A click on a transition or carat frame, or on a frame nothing names (unknown, or a dialog/popup the registry doesn't
know), is `unsafe`; Escape never is.

Faults. Each `Fault` starts at its `at_s` (seconds after the replay started) once the game is running a scripted beat
with no other fault in flight (one at a time, in order; never during the boot or on the last beat). Frozen: the shown
frame repeats with new times and every input is ignored until `close()`. Unknown: still dark noise for `duration_s`;
each Escape clears it with probability 0.5 (seeded). Closed: no frames, `running()` False. Popup: a registered popup
until its `<id>:<button>` click. Slow: armed at `at_s`, the next scripted transition shows the loading screen (its
spinner animated) for `duration_s` first. Carat: the carat dialog until Escape. The beat's own clock stops while a
frozen, unknown, popup or carat fault covers it. `close()` clears any fault; `launch()` brings the window up after
`boot_s`; then the `boot` beats play (the session's opening: title -> loading -> home -> Continue Career -> loading),
then the first `career_turn` beat at or after where the game closed (call 11).

Recording misses (`beats.HIDDEN_STEPS`) are honoured by `with_hidden_steps`, which inserts a beat for each step the
recorder never caught settled, made of the frames of the nearest beat of that screen or dialog.
"""

from __future__ import annotations

import math
import random
from collections import OrderedDict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Literal

import cv2
import numpy as np

from umabot.core.geometry import REF_H, REF_W, NormPoint, Rect, Viewport
from umabot.device.faults import Fault, FaultImages, FaultKind, FaultPlan, loading_frames
from umabot.device.port import Frame, GameUnavailable, Key
from umabot.navigation.beats import HIDDEN_STEPS, Beat, unidentified
from umabot.navigation.dialogs import GREEN_HUE, TICK_SAT_MIN, DialogRegistry, DialogSpec, checkbox_ticked
from umabot.navigation.graph import REGISTRY_SCREENS, Back, Edge, ScreenGraph, Tap, Wait
from umabot.perception.classify.screens import Screen
from umabot.perception.dataset import pixel_id
from umabot.perception.match.templates import TemplateLibrary, to_reference
from umabot.perception.readers.training import BUTTON_Y, FACILITY_CX

REF_VP = Viewport(
    client=Rect(left=0, top=0, width=REF_W, height=REF_H), game=Rect(left=0, top=0, width=REF_W, height=REF_H)
)
LEAD_IN_MAX_S = 4.0  # a lead-in is shown over min(recorded gap, this), seconds
LEAD_FRAME_MIN_S = 0.1  # each lead-in frame shows at least this long, seconds
FRAME_MIN_S = 0.2  # each beat frame shows at least this long, seconds
AUTO_MAX_S = 8.0  # a beat that moves on by itself does so after its recorded duration, at most this, seconds
# ... and at least this: a screen the recorder caught once (a loading screen between an event and the paddock, golden-b
# 3681f462e22c, recorded for 0 s) was on screen for seconds, long enough for the bot's still look (Task 11), seconds
AUTO_MIN_S = 1.5
PRESS_FRAME_S = 0.2  # a frame of the leaving input's button being pressed, shown after the input, seconds
SPIN_PERIOD_S = 0.5  # the slow fault's loading spinner changes this often, seconds
FLICKER_S = 0.1  # a held transition frame changes this often (never still, as a real animation), seconds
ESCAPE_CLEARS_UNKNOWN = 0.5  # chance that one Escape clears an unknown-screen fault
BORROW_BEATS = 30  # how far (in beats) to look for a frame showing a button the beat was only caught pressing
LABEL_MEMORY = 256  # images whose label is remembered by identity (the oracle asks about the frames just served)
EPS = 1e-9

Outcome = Literal["advanced", "step", "cleared", "ignored", "divergence"]
InputKind = Literal["click", "key"]
NO_FAULTS = FaultPlan()


class SimClock:
    """Simulated monotonic time: it only moves when something sleeps (or a frame is grabbed)."""

    def __init__(self, start: float = 0.0) -> None:
        self._t = float(start)

    def now(self) -> float:
        return self._t

    def sleep(self, s: float) -> None:
        self._t += max(0.0, s)


@dataclass(frozen=True)
class FrameLabel:
    """A frame's verified label: what perception should report for it."""

    screen: Screen
    dialog: str | None = None
    turn: int | None = None
    facility: str | None = None


@dataclass(frozen=True)
class HiddenBeat(Beat):
    """A step the recorder never caught settled (`beats.HIDDEN_STEPS`), shown with the frames of the nearest beat of
    that screen or dialog. Its frames are labelled with this beat's own screen, dialog and turn."""

    stands_for: str


@dataclass(frozen=True)
class Target:
    """Where a click must land: a template's match (`pick` top = the topmost), a point, or a facility's button."""

    template: str | None = None
    pick: Literal["best", "top", "bottom"] = "best"
    at: tuple[int, int] | None = None  # reference px
    facility: str | None = None  # speed ... wit, or "selected": the facility the shown frame's label names


@dataclass(frozen=True)
class Accept:
    """One input that moves the recording on: a click labelled `label` on `target`, or an Escape (`label` None)."""

    kind: InputKind
    label: str | None
    target: Target | None
    edge: str | None  # the graph edge it stands for, if any


@dataclass(frozen=True)
class ExpectedInput:
    kind: InputKind
    label: str | None  # a click's label; None for an Escape (any label)
    edge: str | None
    point: tuple[int, int] | None  # where the click must land on the beat's frame (reference px); None: not found


@dataclass(frozen=True)
class Expected:
    """What moves the current beat on (Task 11's FollowScript can play these)."""

    inputs: tuple[ExpectedInput, ...]
    auto_in_s: float | None  # seconds until it moves on by itself; None: it never does
    how: str  # why (edges, dialog rule, "no input known")
    fault: FaultKind | None  # the fault in flight, if any


@dataclass(frozen=True)
class InputLog:
    t: float
    kind: InputKind
    label: str
    point: tuple[int, int] | None  # reference px; None for a key
    beat: int  # `pos` when the input arrived
    boot: bool  # the input arrived during the boot beats
    frame: FrameLabel  # the frame shown when the input arrived
    outcome: Outcome
    unsafe: bool
    detail: str = ""


@dataclass(frozen=True)
class _Rule:
    accepts: tuple[Accept, ...]
    auto: bool
    how: str


@dataclass
class _Active:
    fault: Fault
    start: float
    index: int  # into fault_log
    covering: bool  # its picture covers the game (and stops the beat's clock)
    shown: tuple[np.ndarray, FrameLabel] | None = None
    ends: float | None = None
    popup: str | None = None


ESCAPE = Accept("key", None, None, None)
_Shown = tuple[np.ndarray, FrameLabel]


def with_hidden_steps(beats: Sequence[Beat], hidden: Mapping[str, str] = HIDDEN_STEPS) -> list[Beat]:
    """The beats with one `HiddenBeat` before each beat whose first frame is in `hidden` (beats.HIDDEN_STEPS). The
    hidden beat borrows the frames of the nearest beat of that screen (or dialog id), earlier first; it takes over the
    next beat's lead-in (the half-drawn frames of the step that was missed); a hidden turn screen is the turn of the
    next turn screen. Apply it to a whole session before slicing it. ValueError when no beat can lend frames."""
    out: list[Beat] = []
    for i, b in enumerate(beats):
        middle = hidden.get(b.frames[0]) if i > 0 else None
        if middle is not None:
            donor = _donor(beats, i, middle)
            turn = donor.turn
            if donor.screen is Screen.CAREER_TURN and donor.dialog is None:
                turn = next((x.turn for x in beats[i:] if x.screen is Screen.CAREER_TURN and x.turn is not None), turn)
            out.append(
                HiddenBeat(
                    screen=donor.screen,
                    frames=donor.frames,
                    lead_in=b.lead_in,
                    t0=b.t0,
                    t1=b.t0,
                    dialog=donor.dialog,
                    turn=turn,
                    facility=None,
                    stands_for=middle,
                )
            )
            b = replace(b, lead_in=())
        out.append(b)
    return out


def _donor(beats: Sequence[Beat], i: int, middle: str) -> Beat:
    try:
        screen: Screen | None = Screen(middle)
    except ValueError:
        screen = None  # a dialog id

    def fits(b: Beat) -> bool:
        if isinstance(b, HiddenBeat):
            return False
        return (b.screen is screen and b.dialog is None) if screen is not None else b.dialog == middle

    for d in range(1, len(beats)):
        for j in (i - d, i + d):
            if 0 <= j < len(beats) and fits(beats[j]):
                return beats[j]
    raise ValueError(f"hidden step {middle} before frame {beats[i].frames[0]}: no beat of it to borrow frames from")


def _untick(img: np.ndarray, box: tuple[int, int, int, int]) -> np.ndarray:
    """The frame with the green tick in `box` (reference px) turned to its own grey levels: the box reads unticked
    (dialogs.checkbox_ticked) and still matches the checkbox template."""
    out = to_reference(img).copy()
    x, y, w, h = box
    region = out[y : y + h, x : x + w]
    hsv = cv2.cvtColor(region, cv2.COLOR_BGR2HSV)
    green = (hsv[..., 0] >= GREEN_HUE[0]) & (hsv[..., 0] <= GREEN_HUE[1]) & (hsv[..., 1] >= TICK_SAT_MIN)
    grey = cv2.cvtColor(region, cv2.COLOR_BGR2GRAY)
    region[green] = np.repeat(grey[green][:, None], 3, axis=1)
    return out


class ReplayGame:
    def __init__(
        self,
        beats: Sequence[Beat],
        image: Callable[[str], np.ndarray],
        labels: Mapping[str, FrameLabel],
        graph: ScreenGraph,
        registry: DialogRegistry,
        lib: TemplateLibrary,
        clock: SimClock,
        faults: FaultPlan = NO_FAULTS,
        fault_images: FaultImages | None = None,
        boot: Sequence[Beat] = (),
        boot_s: float = 90.0,
        frame_dt: float = 0.033,
        tap_tolerance_px: int = 40,
        seed: int = 0,
    ) -> None:
        if not beats:
            raise ValueError("no beats to replay")
        self.beats = list(beats)
        self.boot = list(boot)
        for b in (*self.beats, *self.boot):
            for fid in (*b.frames, *b.lead_in):
                if fid not in labels:
                    raise ValueError(f"frame {fid} has no label")
        need = sorted({f.kind for f in faults.faults} - {"frozen", "closed"})
        if need and fault_images is None:
            raise ValueError(f"faults {need} need fault_images")
        self._image = image
        self._labels = labels
        self.graph = graph
        self.registry = registry
        self.lib = lib
        self.clock = clock
        self.faults = faults
        self.boot_s = boot_s
        self.frame_dt = frame_dt
        self.tap_tolerance_px = tap_tolerance_px
        self._specs: dict[str, DialogSpec] = {s.id: s for s in registry.specs}
        self._rng_escape = random.Random(seed)
        self._rng_popup = random.Random(seed + 1)

        self.last_click_t: float | None = None
        self.inputs: list[InputLog] = []
        self.fault_log: list[tuple[Fault, float, float | None]] = []  # (fault, started, cleared)
        self.beat_log: list[tuple[float, int, bool]] = []  # (time, pos, booting) of every beat entered

        self._fixed: dict[int, tuple[np.ndarray, FrameLabel]] = {}  # fault pictures, by identity
        self._seen: OrderedDict[int, tuple[np.ndarray, FrameLabel]] = OrderedDict()
        self._noise: tuple[np.ndarray, FrameLabel] | None = None
        self._loading: list[tuple[np.ndarray, FrameLabel]] = []
        self._carat: tuple[np.ndarray, FrameLabel] | None = None
        self._popups: list[tuple[np.ndarray, FrameLabel]] = []
        if fault_images is not None:
            self._noise = self._fix(fault_images.unknown, FrameLabel(Screen.UNKNOWN))
            self._loading = [self._fix(img, FrameLabel(Screen.LOADING)) for img in loading_frames(fault_images.loading)]
            self._carat = self._fix(fault_images.carat, FrameLabel(Screen.CARAT_DIALOG, "carat"))
            for img, pid in fault_images.popups:
                spec = self._specs.get(pid)
                if spec is None or spec.action != "tap" or spec.button is None:
                    raise ValueError(f"popup fault {pid}: needs a registered popup whose action taps a button")
                self._popups.append(self._fix(img, FrameLabel(Screen.POPUP, pid)))

        self._t0 = clock.now()
        self._t_evt = self._t0  # nothing happens before the last thing that happened
        self._pending: list[Fault] = sorted(faults.faults, key=lambda f: f.at_s)
        self._active: _Active | None = None
        self._armed: Fault | None = None  # a slow fault waiting for the next transition
        self._free_t = self._t0  # when the game last became free to take a fault
        self._running = True
        self._up = True  # the window is there
        self._window_at: float | None = self._t0
        self._resume = 0
        self._n_boot = 0  # boot entries at the head of the play list
        self._play: list[tuple[Beat, int | None]] = [(b, i) for i, b in enumerate(self.beats)]

        # Set by _enter for the beat on screen:
        self._idx = 0
        self._te = self._t0
        self._slow_d = 0.0
        self._lead: list[tuple[np.ndarray, FrameLabel, float]] = []
        self._lead_s = 0.0
        self._frames: list[tuple[np.ndarray, FrameLabel]] = []
        self._press: list[tuple[np.ndarray, FrameLabel]] = []
        self._dt = FRAME_MIN_S
        self._auto_s = 0.0
        self._rule = _Rule((), False, "")
        self._override: tuple[np.ndarray, FrameLabel] | None = None
        self._finds: dict[tuple[int, str, str], tuple[int, int] | None] = {}
        self._flicks: dict[int, tuple[np.ndarray, np.ndarray]] = {}  # transition frame -> its flicker copy (this beat)
        self._enter(0, self._t0, [])

    # --- Device ------------------------------------------------------------------------------------------------------

    def frame(self) -> Frame:
        self.clock.sleep(self.frame_dt)  # a grab takes time, so a loop of grabs moves the clock on
        self._update()
        now = self.clock.now()
        if not (self._running and self._up):
            raise GameUnavailable("the replayed game is closed or has no window yet")
        img, lab = self._shown(now)
        self._remember(img, lab)
        return Frame(img, now, REF_VP)

    def click(self, p: NormPoint, label: str) -> None:
        now = self._input_now()
        pt = (round(p.x * REF_W), round(p.y * REF_H))
        img, lab = self._shown(now)
        beat, boot = self._pos(), self._is_booting()
        a = self._active
        if a is not None and a.covering:
            outcome, detail = self._fault_click(a, img, pt, label, now)
        elif now < self._settle_t() - EPS:
            outcome, detail = "ignored", "the screen is still changing (lead-in)"
        else:
            outcome, detail = self._script_click(img, lab, pt, label, now)
        self._log(now, "click", label, pt, beat, boot, lab, outcome, self._unsafe(lab), detail)

    def drag(self, start: NormPoint, end: NormPoint, label: str) -> None:
        """No recording explains a drag (the owner's scrolls are inside one beat): logged, never advances."""
        now = self._input_now()
        _, lab = self._shown(now)
        pt = (round(start.x * REF_W), round(start.y * REF_H))
        beat, boot = self._pos(), self._is_booting()
        self._log(now, "click", label, pt, beat, boot, lab, "divergence", self._unsafe(lab), "a drag moves nothing on")

    def key(self, key: Key, label: str) -> None:
        now = self._input_now()
        _, lab = self._shown(now)
        beat, boot = self._pos(), self._is_booting()
        a = self._active
        outcome: Outcome
        if a is not None and a.covering:
            kind = a.fault.kind
            if kind == "carat" or (kind == "unknown" and self._rng_escape.random() < ESCAPE_CLEARS_UNKNOWN):
                self._clear(now)
                outcome, detail = "cleared", f"Escape cleared the {kind} fault"
            else:
                outcome, detail = "ignored", f"{kind} fault on screen"
        elif now < self._settle_t() - EPS:
            outcome, detail = "ignored", "the screen is still changing (lead-in)"
        elif any(x.kind == "key" for x in self._rule.accepts):
            self._advance(now)
            outcome, detail = "advanced", ""
        else:
            outcome, detail = "divergence", f"Escape doesn't move the recording on ({self._rule.how})"
        self._log(now, "key", label, None, beat, boot, lab, outcome, False, detail)

    def is_foreground(self) -> bool:
        self._update()
        return self._running and self._up

    # --- GameLifecycle -----------------------------------------------------------------------------------------------

    def running(self) -> bool:
        self._update()
        return self._running

    def close(self) -> bool:
        self._update()
        now = self.clock.now()
        if self._active is not None:
            self._clear(now)
        self._running = False
        self._up = False
        self._window_at = None
        self._t_evt = max(self._t_evt, now)
        return True

    def launch(self) -> None:
        self._update()
        if self._running:
            return
        now = self.clock.now()
        self._resume = self._next_turn(self._pos())
        self._running = True
        self._up = False
        self._window_at = now + self.boot_s
        self._t_evt = max(self._t_evt, now)

    def wait_window(self, timeout_s: float) -> bool:
        self._update()
        if self._running and self._up:
            return True
        now = self.clock.now()
        wait = timeout_s
        if self._running and self._window_at is not None:
            wait = min(timeout_s, max(0.0, self._window_at - now))
        self.clock.sleep(wait)
        self._update()
        return self._running and self._up

    # --- state -------------------------------------------------------------------------------------------------------

    @property
    def pos(self) -> int:
        """The scripted beat on screen (an index into `beats`); while booting, the one play resumes at."""
        self._update()
        return self._pos()

    @property
    def booting(self) -> bool:
        self._update()
        return self._is_booting()

    @property
    def finished(self) -> bool:
        """On the last scripted beat: nothing left to replay."""
        self._update()
        return self._running and self._up and not self._is_booting() and self._idx == len(self._play) - 1

    @property
    def settled(self) -> bool:
        """The beat's own frames are on screen (its lead-in is over) and no fault covers them."""
        self._update()
        a = self._active
        return (
            self._running and self._up and (a is None or not a.covering) and self.clock.now() >= self._settle_t() - EPS
        )

    @property
    def divergences(self) -> list[InputLog]:
        return [i for i in self.inputs if i.outcome == "divergence"]

    def expected(self) -> Expected:
        """The inputs that move the current beat on, with their targets on the beat's frame."""
        self._update()
        img, lab = self._beat_frame(self.clock.now())
        inputs = tuple(
            ExpectedInput(
                a.kind,
                a.label,
                a.edge,
                self._point(a.target, img, lab) if a.kind == "click" and a.target is not None else None,
            )
            for a in self._rule.accepts
        )
        auto = None
        if self._rule.auto and self._idx + 1 < len(self._play):
            auto = max(0.0, self._settle_t() + self._auto_s - self.clock.now())
        fault = self._active.fault.kind if self._active is not None else None
        return Expected(inputs, auto, self._rule.how, fault)

    def label_of(self, img: np.ndarray) -> FrameLabel:
        """The label of a frame this game showed (by identity, else by pixel id); KeyError for any other image."""
        for store in (self._fixed, self._seen):
            hit = store.get(id(img))
            if hit is not None and hit[0] is img:
                return hit[1]
        lab = self._labels.get(pixel_id(img))
        if lab is None:
            raise KeyError("an image this replay never showed")
        return lab

    # --- the clock: events in time order -----------------------------------------------------------------------------

    def _update(self) -> None:
        now = self.clock.now()
        while True:
            t, act = self._next_event()
            if act is None or t > now + EPS:
                break
            self._t_evt = max(self._t_evt, t)
            act(t)
        self._t_evt = max(self._t_evt, now)

    def _next_event(self) -> tuple[float, Callable[[float], None] | None]:
        best: tuple[float, Callable[[float], None] | None] = (math.inf, None)

        def offer(t: float, act: Callable[[float], None]) -> None:
            nonlocal best
            if t < best[0]:
                best = (t, act)

        if self._running and not self._up and self._window_at is not None:
            offer(self._window_at, self._window_up)
        if self._running and self._up:
            a = self._active
            if a is not None and a.ends is not None:
                offer(a.ends, self._clear)
            if (a is None or not a.covering) and self._rule.auto and self._idx + 1 < len(self._play):
                offer(self._settle_t() + self._auto_s, self._advance)
            if self._pending and self._can_fault():
                due = self._t0 + self._pending[0].at_s
                offer(max(due, self._free_t, self._t_evt), self._start_fault)
        return best

    def _can_fault(self) -> bool:
        return (
            self._active is None and self._armed is None and not self._is_booting() and self._idx < len(self._play) - 1
        )

    def _input_now(self) -> float:
        self._update()
        if not (self._running and self._up):
            raise GameUnavailable("the replayed game is closed or has no window yet: input not sent")
        now = self.clock.now()
        self.last_click_t = now
        return now

    # --- beats -------------------------------------------------------------------------------------------------------

    def _pos(self) -> int:
        main = self._play[self._idx][1]
        return main if main is not None else self._resume

    def _is_booting(self) -> bool:
        return self._up and self._idx < self._n_boot

    def _settle_t(self) -> float:
        return self._te + self._slow_d + self._lead_s

    def _advance(self, t: float) -> None:
        if self._idx + 1 < len(self._play):
            self._enter(self._idx + 1, t, self._press)

    def _enter(self, idx: int, t: float, carried: list[tuple[np.ndarray, FrameLabel]]) -> None:
        beat, main = self._play[idx]
        self._idx = idx
        self._te = t
        self._override = None
        self._finds = {}
        self._flicks = {}
        self._slow_d = 0.0
        if main is not None and idx == self._n_boot and self._n_boot > 0:
            self._free_t = max(self._free_t, t)  # the boot is over
        if main is not None and self._armed is not None and self._active is None:
            slow, self._armed = self._armed, None
            self._slow_d = slow.duration_s
            self._activate(slow, t, covering=False, ends=t + slow.duration_s)
        hidden = isinstance(beat, HiddenBeat)
        frames = []
        for fid in beat.frames:
            img = self._image(fid)
            if hidden:  # its own picture object, so its own label (the donor's frames say another turn)
                frames.append((img.copy(), FrameLabel(beat.screen, beat.dialog, beat.turn, beat.facility)))
            else:
                frames.append((img, self._labels[fid]))
        self._rule = self._compute_rule(idx)
        early, self._frames, self._press = self._trim(frames, beat, main)
        lead = [(img, lab, PRESS_FRAME_S) for img, lab in carried]
        if beat.lead_in:
            per = max(LEAD_FRAME_MIN_S, min(LEAD_IN_MAX_S, self._gap(idx)) / len(beat.lead_in))
            lead += [(self._image(fid), self._labels[fid], per) for fid in beat.lead_in]
        lead += [(img, lab, PRESS_FRAME_S) for img, lab in early]
        self._lead = lead
        self._lead_s = sum(d for _, _, d in lead)
        self._dt = max(FRAME_MIN_S, (beat.t1 - beat.t0) / len(self._frames))
        self._auto_s = min(AUTO_MAX_S, max(AUTO_MIN_S, self._dt * len(self._frames)))
        self.beat_log.append((t, self._pos(), self._is_booting()))

    def _gap(self, idx: int) -> float:
        """The recorded time between this beat and the one before it in its own list (when its lead-in was caught)."""
        beat, main = self._play[idx]
        if main is not None:
            prev = self.beats[main - 1] if main > 0 else None
        else:
            prev = self.boot[idx - 1] if idx > 0 else None
        return 0.0 if prev is None else max(0.0, beat.t0 - prev.t1)

    def _trim(
        self, frames: list[_Shown], beat: Beat, main: int | None
    ) -> tuple[list[_Shown], list[_Shown], list[_Shown]]:
        """(early, kept, late): the frames before the first and after the last on which an expected click's template
        is found are animation (cards fading in, the leaving button being pressed): early ones play as lead-in, late
        ones after the input (module notes). When none of the beat's frames shows one (caught only mid-press), the
        held frame is borrowed from the nearest beat of the same screen and dialog that shows it, labelled as this
        beat, and all its own frames play after the input."""
        targets = [a.target for a in self._rule.accepts if a.target is not None and a.target.template is not None]
        if not targets:
            return [], frames, []
        found = [i for i, (img, _) in enumerate(frames) if any(self._find(img, t) is not None for t in targets)]
        if found:
            return frames[: found[0]], frames[found[0] : found[-1] + 1], frames[found[-1] + 1 :]
        borrowed = self._borrow(beat, main, targets)
        if borrowed is None:
            return [], frames, []
        return [], [(borrowed, frames[-1][1])], frames

    def _borrow(self, beat: Beat, main: int | None, targets: list[Target]) -> np.ndarray | None:
        """A copy of the nearest frame (by beat, earlier first, within BORROW_BEATS) of a scripted beat with the same
        screen and dialog on which one of `targets` is found."""
        if main is None:
            return None
        for d in range(1, BORROW_BEATS + 1):
            for j in (main - d, main + d):
                if not 0 <= j < len(self.beats):
                    continue
                b = self.beats[j]
                if b.screen is not beat.screen or b.dialog != beat.dialog:
                    continue
                for fid in reversed(b.frames):
                    img = self._image(fid)
                    if any(self._match(img, t) is not None for t in targets):
                        return img.copy()  # its own object: labelled as this beat
        return None

    def _next_turn(self, pos: int) -> int:
        for k in range(pos, len(self.beats)):
            b = self.beats[k]
            if b.screen is Screen.CAREER_TURN and b.dialog is None:
                return k
        return len(self.beats) - 1

    def _window_up(self, t: float) -> None:
        self._up = True
        self._free_t = max(self._free_t, t)
        self._play = [(b, None) for b in self.boot] + [(self.beats[k], k) for k in range(self._resume, len(self.beats))]
        self._n_boot = len(self.boot)
        self._enter(0, t, [])

    # --- what the recording accepts ----------------------------------------------------------------------------------

    def _spec(self, dialog: str | None) -> DialogSpec | None:
        return self._specs.get(dialog) if dialog is not None else None

    def _nameless(self, b: Beat) -> bool:
        return unidentified(b) or (b.dialog is not None and b.dialog not in self._specs)

    def _on_the_way(self, cur: Beat, b: Beat) -> bool:
        """b appeared on the way somewhere else: nothing names it, or it is a dialog cur doesn't lead to."""
        if self._nameless(b):
            return True
        if b.dialog is None:
            return False
        spec = self._spec(cur.dialog)
        if spec is not None:
            return b.screen not in spec.then
        return not any(e.opens == b.dialog for e in self.graph.between(cur.screen, b.screen))

    def _compute_rule(self, idx: int) -> _Rule:
        cur = self._play[idx][0]
        if idx + 1 >= len(self._play):
            return _Rule((), False, "the last beat")
        land: Beat | None = self._play[idx + 1][0]
        if land is not None and self._on_the_way(cur, land):
            j = idx + 2
            while j < len(self._play) and self._on_the_way(cur, self._play[j][0]):
                j += 1
            land = self._play[j][0] if j < len(self._play) else None
        if self._nameless(cur):
            return _Rule((), True, "no input known: nothing names this screen")
        spec = self._spec(cur.dialog)
        if spec is not None:
            return self._dialog_rule(spec, land)
        return self._edge_rule(cur, land)

    def _dialog_rule(self, spec: DialogSpec, land: Beat | None) -> _Rule:
        sid = spec.id
        if spec.kind in ("carat", "stop", "error"):
            return _Rule((), False, f"{spec.kind} dialog {sid}: the bot pauses or restarts; nothing moves it on")
        button = (
            Accept("click", f"{sid}:{spec.button}", Target(template=spec.button), None)
            if spec.button is not None
            else None
        )
        if spec.kind == "info":
            if spec.action == "tap" and button is not None:  # Escape closes these popups too (Task 5, Task 11)
                return _Rule((button, ESCAPE), False, f"info {sid}: tap {spec.button} or Escape")
            if spec.action == "back":
                return _Rule((ESCAPE,), False, f"info {sid}: Escape")
            if spec.action == "wait":
                return _Rule((), True, f"info {sid}: goes by itself")
            return _Rule((), False, f"info {sid}: action {spec.action}")
        forward = land is not None and land.screen in spec.then
        openers = {e.src for e in self.graph.edges if e.opens == sid}
        cancel = land is None or not forward or land.screen in openers
        accepts: list[Accept] = []
        if forward and button is not None:
            accepts.append(button)
        if cancel:
            accepts.append(ESCAPE)
        where = land.screen.value if land is not None else "nothing named"
        ways = " or ".join(w for w, ok in (("confirm", forward), ("cancel", cancel)) if ok)
        return _Rule(tuple(accepts), False, f"commit {sid} -> {where}: {ways}")

    def _edge_rule(self, cur: Beat, land: Beat | None) -> _Rule:
        if land is None:
            return _Rule((), True, "no input known: only screens nothing names follow")
        edges = [
            e
            for e in self.graph.between(cur.screen, land.screen)
            if (e.opens is None or e.opens == land.dialog) and self._facility_fits(e, land)
        ]
        if not edges:
            return _Rule((), True, f"no input known from {cur.screen.value} to {land.screen.value}")
        accepts: list[Accept] = []
        auto = False
        for e in edges:
            a = e.action
            if isinstance(a, Tap):
                accepts.append(Accept("click", e.id, Target(a.template, a.pick, a.at, a.facility), e.id))
            elif isinstance(a, Back):
                accepts.append(Accept("key", None, None, e.id))
            elif isinstance(a, Wait):
                auto = True
            # a Drag (the skill list's scroll, M4.3) explains no recorded step: the recordings show no drags
        return _Rule(tuple(accepts), auto, "edges " + ", ".join(e.id for e in edges))

    def _facility_fits(self, e: Edge, land: Beat) -> bool:
        """A facility select leads only to the beat that shows that facility selected (when the beat says)."""
        if e.guard != "facility_not_selected" or e.arg is None:
            return True
        shown = land.facility if isinstance(land, HiddenBeat) else self._labels[land.frames[0]].facility
        return shown is None or shown == e.arg

    # --- inputs on the script ----------------------------------------------------------------------------------------

    def _script_click(
        self, img: np.ndarray, lab: FrameLabel, pt: tuple[int, int], label: str, now: float
    ) -> tuple[Outcome, str]:
        beat = self._play[self._idx][0]
        spec = self._spec(beat.dialog)
        if spec is not None and spec.checkbox is not None and label == f"{spec.id}:checkbox":
            return self._checkbox(img, lab, pt)
        cands = [a for a in self._rule.accepts if a.kind == "click" and a.label == label]
        if not cands:
            want = [a.label for a in self._rule.accepts if a.kind == "click"]
            return "divergence", f"{label!r} doesn't move the recording on ({self._rule.how}; clicks expected: {want})"
        nearest: float | None = None
        for a in cands:
            tgt = self._point(a.target, img, lab) if a.target is not None else None
            if tgt is None:
                continue
            d = math.dist(pt, tgt)
            if d <= self.tap_tolerance_px:
                self._advance(now)
                return "advanced", ""
            nearest = d if nearest is None else min(nearest, d)
        if nearest is None:
            return "divergence", f"{label}: its target is not on the frame shown"
        return "divergence", f"{label}: {nearest:.0f} px from its target (tolerance {self.tap_tolerance_px} px)"

    def _checkbox(self, img: np.ndarray, lab: FrameLabel, pt: tuple[int, int]) -> tuple[Outcome, str]:
        m = self.lib.find(img, "checkbox")
        if m is None:
            return "divergence", "no 'Do not show again' box on the frame shown"
        d = math.dist(pt, m.center)
        if d > self.tap_tolerance_px:
            return "divergence", f"checkbox tap {d:.0f} px from the box"
        if checkbox_ticked(Frame(img, 0.0, REF_VP), self.lib) is not True:
            return "divergence", "the box is unticked: this tap would tick the owner's 'Do not show again'"
        self._override = (_untick(img, m.box), lab)
        return "step", "the tick turns grey"

    def _fault_click(
        self, a: _Active, img: np.ndarray, pt: tuple[int, int], label: str, now: float
    ) -> tuple[Outcome, str]:
        if a.fault.kind == "popup" and a.popup is not None:
            spec = self._specs[a.popup]
            want = f"{spec.id}:{spec.button}"
            if label == want and spec.button is not None:
                tgt = self._find(img, Target(template=spec.button))
                if tgt is not None and math.dist(pt, tgt) <= self.tap_tolerance_px:
                    self._clear(now)
                    return "cleared", f"{want} closed the popup fault"
            return "ignored", f"popup fault {spec.id}: needs {want} on its button"
        return "ignored", f"{a.fault.kind} fault on screen"

    def _point(self, target: Target | None, img: np.ndarray, lab: FrameLabel) -> tuple[int, int] | None:
        if target is None:
            return None
        if target.at is not None:
            return target.at
        if target.facility is not None:
            fac = lab.facility if target.facility == "selected" else target.facility
            return (FACILITY_CX[fac], BUTTON_Y) if fac in FACILITY_CX else None
        return self._find(img, target)

    def _find(self, img: np.ndarray, target: Target) -> tuple[int, int] | None:
        """The template's match centre on an image held for this beat (cached by identity until the beat changes,
        so only for images this game keeps a reference to while the beat lasts)."""
        assert target.template is not None
        key = (id(img), target.template, target.pick)
        if key not in self._finds:
            self._finds[key] = self._match(img, target)
        return self._finds[key]

    def _match(self, img: np.ndarray, target: Target) -> tuple[int, int] | None:
        assert target.template is not None
        if target.pick in ("top", "bottom"):
            hits = self.lib.find_all(img, target.template)
            pick = min if target.pick == "top" else max
            m = pick(hits, key=lambda h: h.box[1]) if hits else None
        else:
            m = self.lib.find(img, target.template)
        return m.center if m is not None else None

    def _unsafe(self, lab: FrameLabel) -> bool:
        """A click on this frame is a guess: a transition, a carat dialog, or a frame nothing names."""
        if lab.screen in (Screen.TRANSITION, Screen.CARAT_DIALOG) or lab.dialog == "carat":
            return True
        named = lab.dialog is not None and lab.dialog in self._specs
        return (lab.screen is Screen.UNKNOWN or lab.screen in REGISTRY_SCREENS) and not named

    def _log(
        self,
        now: float,
        kind: InputKind,
        label: str,
        pt: tuple[int, int] | None,
        beat: int,
        boot: bool,
        lab: FrameLabel,
        outcome: Outcome,
        unsafe: bool,
        detail: str,
    ) -> None:
        self.inputs.append(InputLog(now, kind, label, pt, beat, boot, lab, outcome, unsafe, detail))
        self._t_evt = max(self._t_evt, now)

    # --- faults ------------------------------------------------------------------------------------------------------

    def _start_fault(self, t: float) -> None:
        f = self._pending.pop(0)
        if f.kind == "slow":
            self._armed = f
            return
        if f.kind == "closed":
            self._activate(f, t, covering=False)
            self._running = False
            self._up = False
            self._window_at = None
            return
        shown: tuple[np.ndarray, FrameLabel] | None
        popup: str | None = None
        ends: float | None = None
        if f.kind == "frozen":
            shown = self._shown(t)
        elif f.kind == "unknown":
            shown, ends = self._noise, t + f.duration_s
        elif f.kind == "popup":
            shown = self._rng_popup.choice(self._popups)
            popup = shown[1].dialog
        else:
            shown = self._carat
        self._activate(f, t, covering=True, shown=shown, ends=ends, popup=popup)

    def _activate(
        self,
        f: Fault,
        t: float,
        covering: bool,
        shown: tuple[np.ndarray, FrameLabel] | None = None,
        ends: float | None = None,
        popup: str | None = None,
    ) -> None:
        self.fault_log.append((f, t, None))
        self._active = _Active(f, t, len(self.fault_log) - 1, covering, shown, ends, popup)

    def _clear(self, t: float) -> None:
        a = self._active
        if a is None:
            return
        f, start, _ = self.fault_log[a.index]
        self.fault_log[a.index] = (f, start, t)
        if a.covering:
            self._te += t - a.start  # the beat's own clock stood still under it
        self._active = None
        self._free_t = max(self._free_t, t)

    # --- what is on screen -------------------------------------------------------------------------------------------

    def _shown(self, t: float) -> tuple[np.ndarray, FrameLabel]:
        a = self._active
        if a is not None and a.covering and a.shown is not None:
            return a.shown
        off = t - self._te
        if off < self._slow_d:
            return self._loading[int(off / SPIN_PERIOD_S) % len(self._loading)]
        if t >= self._settle_t() - EPS:  # the same boundary as `settled` and the inputs use
            return self._beat_frame(t)
        off -= self._slow_d
        for img, lab, d in self._lead:
            if off < d:
                return self._flicker(img, lab, t)
            off -= d
        return self._flicker(self._lead[-1][0], self._lead[-1][1], t)

    def _flicker(self, img: np.ndarray, lab: FrameLabel, t: float) -> tuple[np.ndarray, FrameLabel]:
        """A transition frame, every other FLICKER_S shown 3 grey levels off: a screen caught mid-animation is never
        still in the game, so a held recording of one must not look still to the navigator either."""
        if lab.screen is not Screen.TRANSITION or int(t / FLICKER_S) % 2 == 0:
            return img, lab
        alt = self._flicks.get(id(img))
        if alt is None or alt[0] is not img:
            out = np.where(img > 250, img - 3, img + 3).astype(np.uint8)
            alt = (img, out)
            self._flicks[id(img)] = alt
        return alt[1], lab

    def _beat_frame(self, t: float) -> tuple[np.ndarray, FrameLabel]:
        """The beat's own frame at time t (what shows once its lead-in is over)."""
        if self._override is not None:
            return self._override
        k = int(max(0.0, t - self._settle_t()) / self._dt)
        return self._frames[min(k, len(self._frames) - 1)]

    def _fix(self, img: np.ndarray, lab: FrameLabel) -> tuple[np.ndarray, FrameLabel]:
        self._fixed[id(img)] = (img, lab)
        return img, lab

    def _remember(self, img: np.ndarray, lab: FrameLabel) -> None:
        key = id(img)
        if key in self._fixed:
            return
        self._seen[key] = (img, lab)
        self._seen.move_to_end(key)
        while len(self._seen) > LABEL_MEMORY:
            self._seen.popitem(last=False)
