"""Recorded sessions as beats, and how well the screen graph and the dialog registry explain them (plan M3, Task 6).

A recording is a list of labelled frames in time order (`datasets/<session>/labels.jsonl`). `beats_from_session` turns
the verified ones into beats: a run of frames with the same (screen, dialog) is one beat; `transition` frames (caught
mid-animation) become the next beat's `lead_in` and end the run, so two beats of one screen with an animation between
them stay two beats (a facility select, an event's next page, a result's next page: the replay harness of Task 9 waits
for the input that caused it). Transition frames after the last beat lead nowhere and are dropped.

`graph_gaps` checks every consecutive pair of beats (a, b). The pair is explained (`explain` names how) when:

- edge:       an edge of the graph goes from a's screen to b's screen (one that opens b's dialog, or opens none);
- then:       a is a registered dialog whose `then` lists b's screen;
- cancel:     a is a commit dialog and b's screen is where an edge opens it (the recording cancelled it);
- interrupt:  b carries a dialog: a registered dialog or popup appeared over whatever was there;
- unidentified: a or b is a screen nothing can name: `unknown` without a dialog, or a dialog/popup the registry
              doesn't know. Those beats are listed by `unknown_runs` (the M3 report lists them) instead of being gaps;
- hidden:     b's first frame is in `hidden` (default `HIDDEN_STEPS`) and one step the recorder never caught settled
              fits the graph: a -> that screen by an edge, then -> b by an edge; or a -> that dialog by the edge that
              opens it, then -> b by the dialog's `then` (or its cancel).

Anything else is a `Gap`: the graph or the registry is missing something.

Golden sessions are held out and never replayed: `read_dev_sessions` reads only the named sessions' label files and
refuses any session that sessions.json doesn't call dev, so a golden file is never opened (`Dataset()` reads every
session's labels when it starts).
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Protocol

from umabot.navigation.dialogs import DialogRegistry, DialogSpec
from umabot.navigation.graph import REGISTRY_SCREENS, ScreenGraph
from umabot.perception.classify.screens import Screen
from umabot.perception.dataset import FrameRecord

# Steps the recorder never caught settled (it keeps a frame every 2-5 s, so a screen shown briefly between two inputs
# can be missing, or caught only half drawn and labelled `transition`). Key: the first frame of the beat after the
# hidden step; value: the hidden screen or dialog id. Each was checked by eye on the frames named (2026-11-13). Every
# entry must still fit the graph (`explain`); the replay test fails on an entry that is no longer needed.
HIDDEN_STEPS: dict[str, str] = {
    # golden-c: train (turn 3) -> the next turn screen, only caught half drawn (5ae8f0307396) -> Lessons
    "f06ac0921625": "career_turn",
    # golden-c: event's last page -> the race-day screen, only caught half drawn (b0de2db4041f) -> race list
    "d63ff4e418f0": "race_day",
    # golden-b: event after training -> the next turn screen (never caught; 72ad1ecbe433 is the training screen
    # sliding in) -> Training
    "817a78b341ce": "career_turn",
    # golden-c: an event on the turn screen -> the turn screen (never caught; f3a77cefcfa4 is the training screen
    # sliding in, same turn) -> Training
    "b50c1d65eadc": "career_turn",
    # golden-d: the career's opening events -> the first turn screen (never caught, 5.6 s) -> Training
    "b4e41a20ce67": "career_turn",
    # golden-c, golden-d: the race's loading -> the paddock, only caught with View Results pressed (6fb9e29a9022,
    # 559e4bd983db) -> the placing splash
    "3c669290c19c": "paddock",
    "68d756362a2b": "paddock",
    # golden-c: concert skipped -> its SUCCESS result, only caught animating (41b1623047a2) -> the scenario event
    "1687b53b4d13": "result",
    # golden-d: turn screen -> the Rest confirm, only caught fading in and with OK pressed (e42c088f0826,
    # 867398ef0843) -> the event that follows the rest
    "f419f3c8aec7": "rest_confirm",
    # golden-d: Lessons -> the lesson confirm, only caught fading in and with Learn pressed (9e73e72cb07c,
    # 6fc1de237300) -> Lessons with the lesson learned
    "3467a9f48828": "lesson_confirm",
}


@dataclass(frozen=True)
class Beat:
    screen: Screen
    frames: tuple[str, ...]  # frame ids, in time order
    lead_in: tuple[str, ...]  # the transition frames recorded just before it
    t0: float  # time of the first frame (s, the recording's clock)
    t1: float  # time of the last frame
    dialog: str | None  # fields.dialog: the registry id of the dialog shown
    turn: int | None  # fields.turn of the last frame
    facility: str | None  # fields.facility of the last frame (training preview: the selected facility)


@dataclass(frozen=True)
class Gap:
    """A pair of consecutive beats nothing explains: `src` (with `dialog`, when it is a dialog) followed by `dst`,
    whose first frame is `frame`."""

    src: Screen
    dst: Screen
    dialog: str | None
    frame: str


class Records(Protocol):
    """What `beats_from_session` reads: `Dataset`, or the dev sessions read by `read_dev_sessions`."""

    def frames(
        self, split: str | None = None, screen: str | None = None, session: str | None = None
    ) -> list[FrameRecord]: ...


@dataclass(frozen=True)
class SessionLabels:
    """The labels of some dev sessions, the last line per frame id winning (as in `Dataset`)."""

    records: tuple[FrameRecord, ...]

    def frames(
        self, split: str | None = None, screen: str | None = None, session: str | None = None
    ) -> list[FrameRecord]:
        out = [
            r
            for r in self.records
            if (split is None or r.split == split)
            and (screen is None or r.screen == screen)
            and (session is None or r.session == session)
        ]
        return sorted(out, key=lambda r: (r.session, r.t))


def read_dev_sessions(root: Path, sessions: Sequence[str]) -> SessionLabels:
    """Read the labels of the named sessions only. Raises ValueError, before reading any label, when one of them is
    not a dev session in `<root>/sessions.json` (golden sessions are held out: never replayed, never scored)."""
    splits = json.loads((Path(root) / "sessions.json").read_text(encoding="utf-8"))
    for session in sessions:
        if splits.get(session) != "dev":
            raise ValueError(f"session {session} is {splits.get(session, 'not in sessions.json')}, not dev")
    latest: dict[str, FrameRecord] = {}
    for session in sessions:
        path = Path(root) / session / "labels.jsonl"
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = FrameRecord.model_validate_json(line)
                latest[rec.id] = rec
    return SessionLabels(tuple(latest.values()))


def _screen(rec: FrameRecord) -> Screen:
    try:
        return Screen(str(rec.screen))
    except ValueError as e:
        raise ValueError(f"frame {rec.id} ({rec.session}): unknown screen label {rec.screen!r}") from e


def _int(v: object) -> int | None:
    return v if isinstance(v, int) else None


def _str(v: object) -> str | None:
    return v if isinstance(v, str) else None


def _beat(run: list[FrameRecord], lead_in: list[FrameRecord]) -> Beat:
    last = run[-1]
    return Beat(
        screen=_screen(run[0]),
        frames=tuple(r.id for r in run),
        lead_in=tuple(r.id for r in lead_in),
        t0=run[0].t,
        t1=last.t,
        dialog=_str(run[0].fields.get("dialog")),
        turn=_int(last.fields.get("turn")),
        facility=_str(last.fields.get("facility")),
    )


def beats_from_session(ds: Records, session: str) -> list[Beat]:
    """The session's verified frames in time order, as beats (module docstring)."""
    beats: list[Beat] = []
    run: list[FrameRecord] = []
    run_lead: list[FrameRecord] = []
    lead: list[FrameRecord] = []
    for rec in ds.frames(session=session):
        if not rec.verified or rec.screen is None:
            continue
        if _screen(rec) is Screen.TRANSITION:
            lead.append(rec)
            continue
        key = (_screen(rec), _str(rec.fields.get("dialog")))
        if run and not lead and key == (_screen(run[0]), _str(run[0].fields.get("dialog"))):
            run.append(rec)
            continue
        if run:
            beats.append(_beat(run, run_lead))
        run, run_lead, lead = [rec], lead, []
    if run:
        beats.append(_beat(run, run_lead))
    return beats


def unidentified(b: Beat) -> bool:
    """Nothing can name this beat: `unknown` without a dialog, or a dialog/popup the registry doesn't know."""
    return b.dialog is None and (b.screen is Screen.UNKNOWN or b.screen in REGISTRY_SCREENS)


def unknown_runs(beats: Iterable[Beat]) -> list[Beat]:
    """The beats nothing can name (listed in the M3 report instead of counted as gaps)."""
    return [b for b in beats if unidentified(b)]


def _spec(registry: DialogRegistry, dialog_id: str | None) -> DialogSpec | None:
    if dialog_id is None:
        return None
    return next((s for s in registry.specs if s.id == dialog_id), None)


def _edge_to(graph: ScreenGraph, src: Screen, dst: Screen, dialog: str | None) -> str | None:
    for e in graph.between(src, dst):
        # `opens` names the dialog an edge may land on; an arrival on a plain screen (tap_placing's result) is free
        if e.opens is None or e.opens == dialog or dst not in (Screen.DIALOG, Screen.POPUP, Screen.CARAT_DIALOG):
            return e.id
    return None


def _after_dialog(graph: ScreenGraph, spec: DialogSpec, dst: Screen) -> str | None:
    """How the recording may leave this dialog for `dst`: its action's `then`, or a commit dialog's cancel back to
    the screen where an edge opens it."""
    if dst in spec.then:
        return "then"
    if spec.kind == "commit" and any(e.opens == spec.id and e.src == dst for e in graph.edges):
        return "cancel"
    return None


def _hidden(graph: ScreenGraph, registry: DialogRegistry, a: Beat, b: Beat, middle: str) -> bool:
    if a.dialog is not None or unidentified(a):
        return False
    spec = _spec(registry, middle)
    if spec is not None:  # a dialog the recorder missed: opened from a, left for b
        opened = any(e.src == a.screen and e.opens == spec.id for e in graph.edges)
        return opened and _after_dialog(graph, spec, b.screen) is not None
    try:
        m = Screen(middle)
    except ValueError:
        return False
    if m in (a.screen, b.screen):
        return False
    return _edge_to(graph, a.screen, m, None) is not None and _edge_to(graph, m, b.screen, b.dialog) is not None


def explain(
    graph: ScreenGraph,
    registry: DialogRegistry,
    a: Beat,
    b: Beat,
    hidden: Mapping[str, str] = HIDDEN_STEPS,
) -> str | None:
    """Why the recording may go from beat a to beat b ("edge <id>", "then <dialog>", "cancel <dialog>",
    "interrupt <dialog>", "unidentified", "hidden <screen or dialog>"), or None: a gap."""
    if a.dialog is None and not unidentified(a):
        eid = _edge_to(graph, a.screen, b.screen, b.dialog)
        if eid is not None:
            return f"edge {eid}"
    spec = _spec(registry, a.dialog)
    if spec is not None:
        how = _after_dialog(graph, spec, b.screen)
        if how is not None:
            return f"{how} {spec.id}"
    if b.dialog is not None and _spec(registry, b.dialog) is not None:
        return f"interrupt {b.dialog}"
    if unidentified(a) or unidentified(b):
        return "unidentified"
    middle = hidden.get(b.frames[0])
    if middle is not None and _hidden(graph, registry, a, b, middle):
        return f"hidden {middle}"
    return None


def graph_gaps(
    graph: ScreenGraph,
    registry: DialogRegistry,
    beats: Sequence[Beat],
    hidden: Mapping[str, str] = HIDDEN_STEPS,
) -> list[Gap]:
    """Every consecutive pair of beats that `explain` can't explain, in recording order."""
    return [
        Gap(src=a.screen, dst=b.screen, dialog=a.dialog, frame=b.frames[0])
        for a, b in pairwise(beats)
        if explain(graph, registry, a, b, hidden) is None
    ]
