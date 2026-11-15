"""The screen graph (ADR 0008): nodes are `Screen`s, edges are one input with the screens it may lead to.

Loaded from YAML (`config/graph.yaml`, Task 6):

    needs_policy: [event_choice, concert]   # screens left only by a commit edge: the policy decides
    edges:
      - id: open_training
        from: career_turn
        tap: {template: training_button}     # or {at: [x, y]} in reference px, or {facility: speed|...|selected}
        to: [training_preview]               # every screen the input may lead to
        timeout_s: 10                        # tap/back <= 30 s, wait <= 120 s (plan M3, call 14)
        # optional: retries (0..2, default 1), commit, confirm, change, opens, guard, arg

`back: {}` is the Escape key; `wait: {}` sends nothing (the game moves on by itself, e.g. loading);
`drag: {from: [x, y], to: [x, y]}` presses, slides and releases (scrolls a list: M4.3, the skill list). A drag
must start and end inside the game view and move far enough that the game never reads it as a tap.
Commit edges (train, rest, race entry, event choice, ...) spend a turn or a resource: path-finding never uses them,
only a policy's explicit request does (call 7). Dialogs, popups and carat dialogs belong to the dialog registry, not
the graph, so no edge leaves them; `transition` and `unknown` are labels, never a place to act on or arrive at.
Every load is validated; a mistake is a `GraphError` naming the edge or screen.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Collection
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError, model_validator

from umabot.core.geometry import REF_H, REF_W
from umabot.perception.classify.screens import Screen

GUARDS = frozenset(
    {"facility_selected", "facility_not_selected", "infirmary_active", "career_in_progress", "career_idle", "unlocked"}
)
REGISTRY_SCREENS = frozenset({Screen.DIALOG, Screen.POPUP, Screen.CARAT_DIALOG})
LABEL_ONLY = frozenset({Screen.TRANSITION, Screen.UNKNOWN})
MAX_TIMEOUT_S = {"tap": 30.0, "back": 30.0, "wait": 120.0, "drag": 30.0}  # seconds (plan M3, call 14)
MIN_DRAG_PX = 100  # a drag shorter than this could land as a tap on whatever is under it
MAX_RETRIES = 2
MAX_INDEX = 5  # Tap.index: the most rows any list we tap has (event choices)
_EDGE_KEYS = frozenset(
    {
        "id",
        "from",
        "tap",
        "back",
        "wait",
        "drag",
        "to",
        "timeout_s",
        "retries",
        "commit",
        "confirm",
        "change",
        "change_region",
        "change_diff",
        "on_unknown",
        "opens",
        "guard",
        "arg",
    }
)


class GraphError(ValueError):
    """The graph file is wrong; the message names the edge or screen."""


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Tap(_Frozen):
    """Tap one target: a template's match, a reference-pixel point, or a training facility's button."""

    template: str | None = None
    at: tuple[int, int] | None = None  # reference pixels (1920x1080)
    facility: Literal["speed", "stamina", "power", "guts", "wit", "selected"] | None = None
    pick: Literal["best", "top", "bottom"] = "best"  # top / bottom = the topmost / lowest of the template's matches
    index: int | None = None  # the n-th match from the top (1..5), for a template that matches several rows
    # Reference px added to the template match's centre: tap a row beside its anchor (the Borrow Card list: the
    # "Last Login" label marks each row; the row is tapped on its name, where the owner's old UmaBot tapped it).
    offset: tuple[int, int] = (0, 0)

    @model_validator(mode="after")
    def _offset_rules(self) -> Tap:
        if self.offset != (0, 0) and self.template is None:
            raise ValueError("offset needs a template")
        return self

    @model_validator(mode="after")
    def _index_rules(self) -> Tap:
        if self.index is not None:
            if self.template is None:
                raise ValueError("index needs a template")
            if not 1 <= self.index <= MAX_INDEX:
                raise ValueError(f"index {self.index} outside 1..{MAX_INDEX}")
            if self.pick != "best":
                raise ValueError(f"index and pick: {self.pick} are two ways to say which match; use one")
        return self

    @model_validator(mode="after")
    def _one_target(self) -> Tap:
        if sum(x is not None for x in (self.template, self.at, self.facility)) != 1:
            raise ValueError("a tap needs exactly one target: template, at or facility")
        if self.at is not None and not (0 <= self.at[0] < REF_W and 0 <= self.at[1] < REF_H):
            raise ValueError(f"at {self.at} is outside the {REF_W}x{REF_H} reference frame")
        return self


class Back(_Frozen):
    """The Escape key."""


class Wait(_Frozen):
    """No input: the game moves on by itself."""


class Drag(_Frozen):
    """Press at `start`, slide to `end`, release (reference pixels): scrolls a list, never taps anything."""

    start: tuple[int, int]
    end: tuple[int, int]

    @model_validator(mode="after")
    def _inside_and_long(self) -> Drag:
        for x, y in (self.start, self.end):
            if not (0 <= x < REF_W and 0 <= y < REF_H):
                raise ValueError(f"({x}, {y}) is outside the {REF_W}x{REF_H} reference frame")
        if abs(self.end[0] - self.start[0]) + abs(self.end[1] - self.start[1]) < MIN_DRAG_PX:
            raise ValueError(f"a drag moves at least {MIN_DRAG_PX} px (a shorter one may land as a tap)")
        return self


class Edge(_Frozen):
    id: str
    src: Screen
    action: Tap | Back | Wait | Drag
    dst: tuple[Screen, ...]
    timeout_s: float  # seconds
    retries: int = 1  # re-sends while the screen is still the source and unchanged
    commit: bool = False  # spends something: never used by path-finding
    confirm: bool = False  # send through Actor.confirm (full carat check)
    change: bool = False  # dst may be src; arrival = the frame changed
    # For a change edge whose input changes only a small area (an event's text box): arrival = the frame OR this area
    # (reference pixels x, y, w, h) changed. Live 2026-11-13: a new text page moved the whole frame by 1.45 only.
    change_region: tuple[int, int, int, int] | None = None
    change_diff: float | None = None  # this edge's bar for change_region (default: navigator region_change_diff)
    # What a wait for this edge does on an unknown or unidentified still screen (or a timeout on one): "recover" hands
    # it to the recovery ladder (which may press Escape); "pause" saves the frame and pauses, sending nothing. For
    # the edges after a race, where an uncatalogued screen may be a lost goal race's "Try Again" (ruling 3).
    on_unknown: Literal["recover", "pause"] = "recover"
    opens: str | None = None  # the dialog id this edge opens
    guard: str | None = None
    arg: str | None = None


def _action(edge_id: str, raw: dict[str, Any]) -> tuple[str, Tap | Back | Wait | Drag]:
    kinds = [k for k in ("tap", "back", "wait", "drag") if k in raw]
    if len(kinds) != 1:
        raise GraphError(f"edge {edge_id}: needs exactly one action (tap, back, wait or drag), got {kinds or 'none'}")
    kind = kinds[0]
    body = raw[kind] if raw[kind] is not None else {}
    if not isinstance(body, dict):
        raise GraphError(f"edge {edge_id}: {kind} must be a mapping")
    try:
        if kind == "tap":
            return kind, Tap.model_validate(body)
        if kind == "drag":
            if set(body) != {"from", "to"}:
                raise GraphError(f"edge {edge_id}: a drag needs exactly from and to, got {sorted(body)}")
            return kind, Drag.model_validate({"start": body["from"], "end": body["to"]})
        return kind, (Back if kind == "back" else Wait).model_validate(body)
    except ValidationError as e:
        raise GraphError(f"edge {edge_id}: bad {kind}: {_first_error(e)}") from e


def _first_error(e: ValidationError) -> str:
    err = e.errors()[0]
    where = ".".join(str(p) for p in err["loc"])
    return f"{where}: {err['msg']}" if where else str(err["msg"])


def _screen(edge_id: str, name: object) -> Screen:
    try:
        return Screen(str(name))
    except ValueError as e:
        raise GraphError(f"edge {edge_id}: unknown screen {name!r}") from e


def _edge(raw: object, templates: Collection[str] | None) -> Edge:
    if not isinstance(raw, dict) or "id" not in raw:
        raise GraphError(f"every edge needs to be a mapping with an id, got {raw!r}")
    eid = str(raw["id"])
    unknown = set(raw) - _EDGE_KEYS
    if unknown:
        raise GraphError(f"edge {eid}: unknown keys {sorted(unknown)}")
    kind, action = _action(eid, raw)
    src = _screen(eid, raw.get("from"))
    dst_raw = raw.get("to") or []
    if not isinstance(dst_raw, list) or not dst_raw:
        raise GraphError(f"edge {eid}: `to` is empty")
    dst = tuple(_screen(eid, d) for d in dst_raw)
    if src in LABEL_ONLY or any(d in LABEL_ONLY for d in dst):
        raise GraphError(f"edge {eid}: {sorted(LABEL_ONLY)} are labels, never an edge's source or destination")
    if src in REGISTRY_SCREENS:
        raise GraphError(f"edge {eid}: {src} belongs to the dialog registry, not the graph")
    if Screen.CARAT_DIALOG in dst:
        raise GraphError(f"edge {eid}: no edge may lead to a carat dialog")
    try:
        edge = Edge(
            id=eid,
            src=src,
            action=action,
            dst=dst,
            timeout_s=raw.get("timeout_s", 0),
            retries=raw.get("retries", 1),
            commit=raw.get("commit", False),
            confirm=raw.get("confirm", False),
            change=raw.get("change", False),
            change_region=raw.get("change_region"),
            change_diff=raw.get("change_diff"),
            on_unknown=raw.get("on_unknown", "recover"),
            opens=raw.get("opens"),
            guard=raw.get("guard"),
            arg=raw.get("arg"),
        )
    except ValidationError as e:
        raise GraphError(f"edge {eid}: {_first_error(e)}") from e
    if not 0 < edge.timeout_s <= MAX_TIMEOUT_S[kind]:
        raise GraphError(f"edge {eid}: timeout_s {edge.timeout_s} outside (0, {MAX_TIMEOUT_S[kind]:.0f}] for {kind}")
    if not 0 <= edge.retries <= MAX_RETRIES:
        raise GraphError(f"edge {eid}: retries {edge.retries} outside 0..{MAX_RETRIES}")
    if edge.change_diff is not None and (edge.change_region is None or edge.change_diff <= 0):
        raise GraphError(f"edge {eid}: change_diff needs a change_region and a value above 0")
    if edge.change_region is not None:
        x, y, w, h = edge.change_region
        if not edge.change:
            raise GraphError(f"edge {eid}: change_region needs change: true")
        if w <= 0 or h <= 0 or x < 0 or y < 0 or x + w > REF_W or y + h > REF_H:
            raise GraphError(f"edge {eid}: change_region {edge.change_region} is outside the {REF_W}x{REF_H} frame")
    if edge.guard is not None and edge.guard not in GUARDS:
        raise GraphError(f"edge {eid}: unknown guard {edge.guard!r} (known: {sorted(GUARDS)})")
    if edge.guard == "unlocked" and (edge.arg is None or (templates is not None and edge.arg not in templates)):
        raise GraphError(f"edge {eid}: guard unlocked needs arg naming its padlock template, got {edge.arg!r}")
    if edge.commit and kind != "tap":
        raise GraphError(f"edge {eid}: a commit edge must be a tap (a {kind} can't commit anything)")
    if edge.confirm and kind != "tap":
        raise GraphError(f"edge {eid}: confirm only applies to a tap")
    _check_facility_rules(edge)
    template = action.template if isinstance(action, Tap) else None
    if template is not None and templates is not None and template not in templates:
        raise GraphError(f"edge {eid}: template {template!r} is not in the template library")
    return edge


FACILITY_GUARDS = frozenset({"facility_selected", "facility_not_selected"})


def _check_facility_rules(edge: Edge) -> None:
    """Training opens with the last facility selected, so tapping it trains (Review Focus 2). Every facility tap
    therefore declares which way it goes: a select needs `facility_not_selected` and names its facility in `arg`;
    tapping the selected facility is the train itself: a commit guarded by `facility_selected`."""
    facility = edge.action.facility if isinstance(edge.action, Tap) else None
    if facility is None:
        if edge.guard in FACILITY_GUARDS:
            raise GraphError(f"edge {edge.id}: guard {edge.guard} only applies to a facility tap")
        return
    if facility == "selected":
        if not edge.commit or edge.guard != "facility_selected":
            raise GraphError(
                f"edge {edge.id}: tapping the selected facility trains: needs commit and facility_selected"
            )
        return
    if edge.guard != "facility_not_selected":
        raise GraphError(f"edge {edge.id}: a facility select needs guard facility_not_selected (else it may train)")
    if edge.commit:
        raise GraphError(f"edge {edge.id}: a facility select is not a commit (train is the selected-facility edge)")
    if edge.arg != facility:
        raise GraphError(f"edge {edge.id}: a facility select needs arg {facility!r}, got {edge.arg!r}")


class ScreenGraph:
    def __init__(self, edges: list[Edge], needs_policy: frozenset[Screen]) -> None:
        self.edges = list(edges)
        self.needs_policy = needs_policy
        self._by_id = {e.id: e for e in self.edges}

    @classmethod
    def load(
        cls,
        path: Path,
        templates: Collection[str] | None = None,
        screens: Collection[Screen] = tuple(Screen),
        home: Screen = Screen.CAREER_TURN,
    ) -> ScreenGraph:
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as e:
            raise GraphError(f"{path}: can't read the graph: {e}") from e
        if not isinstance(data, dict):
            raise GraphError(f"{path}: expected a mapping with `edges` (and `needs_policy`)")
        extra = set(data) - {"edges", "needs_policy"}
        if extra:
            raise GraphError(f"{path}: unknown keys {sorted(extra)}")
        needs: set[Screen] = set()
        for name in data.get("needs_policy") or []:
            try:
                needs.add(Screen(str(name)))
            except ValueError as e:
                raise GraphError(f"needs_policy: unknown screen {name!r}") from e
        edges: list[Edge] = []
        seen: set[str] = set()
        for raw in data.get("edges") or []:
            edge = _edge(raw, templates)
            if edge.id in seen:
                raise GraphError(f"duplicate edge id {edge.id}")
            seen.add(edge.id)
            edges.append(edge)
        graph = cls(edges, frozenset(needs))
        graph._check(screens, home)
        return graph

    def _check(self, screens: Collection[Screen], home: Screen) -> None:
        acted_on = [s for s in screens if s not in LABEL_ONLY and s not in REGISTRY_SCREENS]
        for s in acted_on:
            if not self.edges_from(s):
                raise GraphError(f"screen {s} has no outgoing edge")
        if Screen.LOADING in acted_on and not any(isinstance(e.action, Wait) for e in self.edges_from(Screen.LOADING)):
            raise GraphError(f"screen {Screen.LOADING} needs a wait edge (the game leaves it by itself)")
        for s in acted_on:
            if s not in self.needs_policy and self.path(s, home) is None:
                raise GraphError(f"screen {s} has no way back to {home} without a commit edge")

    def edges_from(self, src: Screen) -> list[Edge]:
        return [e for e in self.edges if e.src == src]

    def edge(self, edge_id: str) -> Edge:
        try:
            return self._by_id[edge_id]
        except KeyError:
            raise KeyError(f"no edge {edge_id!r} in the screen graph") from None

    def between(self, src: Screen, dst: Screen) -> list[Edge]:
        return [e for e in self.edges if e.src == src and dst in e.dst]

    def path(self, src: Screen, dst: Screen) -> list[Edge] | None:
        """Fewest non-commit edges from src to dst (ties: file order); [] when already there, None when no way."""
        if src == dst:
            return []
        came: dict[Screen, tuple[Screen, Edge]] = {}
        queue = deque([src])
        while queue:
            s = queue.popleft()
            for e in self.edges_from(s):
                if e.commit:
                    continue
                for d in e.dst:
                    if d in (s, src) or d in came:  # a change self-loop leads nowhere new
                        continue
                    came[d] = (s, e)
                    if d == dst:
                        out: list[Edge] = []
                        while d != src:
                            d, step = came[d]
                            out.append(step)
                        return out[::-1]
                    queue.append(d)
        return None
