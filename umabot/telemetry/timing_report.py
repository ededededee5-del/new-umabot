"""The timing report (speed roadmap S0): minutes per career, and where a step's seconds go, by screen kind and phase.

A step runs from one input to the next. Runs since S0 write `timing.jsonl` (umabot/telemetry/timing.py), with each
step's phases. Older runs (the 11-21 soak) have only `log.jsonl`: a step is then the time from one input line to the
next (the navigator logs each input just before sending it), with no phase split. Careers come from the run DB, read
from a read-only connection (a live bot may be writing it).
"""

from __future__ import annotations

import itertools
import json
import re
import sqlite3
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import yaml

from umabot.telemetry.rundb import read_only_uri
from umabot.telemetry.timing import FILE_NAME, PHASES

ALL_PHASES = (*PHASES, "other")
MAX_TURN_GAP = 3  # turn screens this far apart still give seconds per turn (race days show none); wider gaps don't

# "nav: <edge>: tap ..." / ": Escape" / ": drag ...", and "nav: interrupt <id> (<kind>): tap <button>" / ": Escape" /
# ": tap its item's Use" (umabot/navigation/navigator.py). "nav: <edge>: wait" sends nothing and isn't a step.
_EDGE = re.compile(r"^nav: (?P<edge>[\w.-]+): (?:tap|Escape|drag)\b")
_INTERRUPT = re.compile(r"^nav: interrupt (?P<id>[\w.-]+) \((?P<kind>\w+)\): (?P<what>.+)$")


@dataclass(frozen=True)
class Step:
    ts: datetime
    label: str
    s: float
    phases: dict[str, float] | None  # None: an old run's step (log.jsonl), total only


@dataclass(frozen=True)
class KindRow:
    kind: str
    steps: int
    total_s: float
    mean_s: float
    p50_s: float
    p95_s: float
    phases: dict[str, float] | None  # mean seconds per step in each phase


@dataclass(frozen=True)
class Summary:
    total_s: float
    steps: int
    kinds: list[KindRow]  # biggest total first
    phases: dict[str, float] | None  # total seconds in each phase


@dataclass(frozen=True)
class CareerTime:
    career_id: str
    started: float
    minutes: float | None  # None while the career is open
    turns: int
    s_per_turn: dict[str, float]  # by year: Junior, Classic, Senior, Finale


def edge_screens(graph_yaml: Path) -> dict[str, str]:
    """Each graph edge's id -> the screen it starts from."""
    data = yaml.safe_load(graph_yaml.read_text(encoding="utf-8")) or {}
    return {str(e["id"]): str(e["from"]) for e in data.get("edges", []) if "id" in e and "from" in e}


def kind_of(label: str, edges: Mapping[str, str]) -> str:
    """The screen kind of an input label: the edge's screen, or `dialog:<id>` for a dialog's input."""
    if label in edges:
        return edges[label]
    if label.startswith("cancel "):
        return f"dialog:{label.removeprefix('cancel ')}"
    if ":" in label:
        return f"dialog:{label.split(':', 1)[0]}"
    return label


def _interrupt_label(spec_id: str, kind: str, what: str) -> str:
    """The label `Navigator._interrupt` passes with the input it logged as `what`."""
    if what == "Escape":
        return f"cancel {spec_id}" if kind == "commit" else f"{spec_id}:escape"
    if what.startswith("tap its item"):
        return f"{spec_id}:use"
    return f"{spec_id}:{what.removeprefix('tap ')}"


def _read_jsonl(path: Path) -> Iterable[dict[str, object]]:
    with path.open(encoding="utf-8") as f:
        for line in f:
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue  # a line cut by a crash
            if isinstance(row, dict):
                yield row


def _steps_from_timing(path: Path) -> list[Step]:
    steps = []
    for r in _read_jsonl(path):
        try:
            phases = {p: float(r.get(p, 0.0)) for p in ALL_PHASES}  # type: ignore[arg-type]
            steps.append(Step(datetime.fromisoformat(str(r["ts"])), str(r["label"]), float(r["s"]), phases))  # type: ignore[arg-type]
        except (KeyError, TypeError, ValueError):
            continue
    return steps


def _steps_from_log(path: Path) -> list[Step]:
    steps: list[Step] = []
    prev: datetime | None = None
    for r in _read_jsonl(path):
        try:
            ts = datetime.fromisoformat(str(r["ts"]))
        except (KeyError, ValueError):
            continue
        if prev is None:
            prev = ts
        msg = str(r.get("msg", ""))
        m = _INTERRUPT.match(msg)
        label = None
        if m is not None:
            label = _interrupt_label(m["id"], m["kind"], m["what"])
        else:
            e = _EDGE.match(msg)
            if e is not None:
                label = e["edge"]
        if label is not None:
            steps.append(Step(ts, label, (ts - prev).total_seconds(), None))
            prev = ts
    return steps


def load_steps(run_dir: Path) -> tuple[list[Step], str]:
    """A run folder's steps, and where they came from (`timing.jsonl`, `log.jsonl` or `none`)."""
    run_dir = Path(run_dir)
    if (run_dir / FILE_NAME).exists():
        return _steps_from_timing(run_dir / FILE_NAME), FILE_NAME
    if (run_dir / "log.jsonl").exists():
        return _steps_from_log(run_dir / "log.jsonl"), "log.jsonl"
    return [], "none"


def _quantile(xs: Sequence[float], q: float) -> float:
    """Linear interpolation between order statistics (numpy's default)."""
    s = sorted(xs)
    if not s:
        return 0.0
    pos = (len(s) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def summarize(steps: Sequence[Step], edges: Mapping[str, str]) -> Summary:
    groups: dict[str, list[Step]] = defaultdict(list)
    for st in steps:
        groups[kind_of(st.label, edges)].append(st)
    timed = bool(steps) and all(st.phases is not None for st in steps)
    rows = []
    for kind, ss in groups.items():
        xs = [st.s for st in ss]
        phases = None
        if timed:
            phases = {p: sum(st.phases[p] for st in ss if st.phases is not None) / len(ss) for p in ALL_PHASES}
        rows.append(KindRow(kind, len(ss), sum(xs), sum(xs) / len(xs), _quantile(xs, 0.5), _quantile(xs, 0.95), phases))
    rows.sort(key=lambda k: (-k.total_s, k.kind))
    totals = None
    if timed:
        totals = {p: sum(st.phases[p] for st in steps if st.phases is not None) for p in ALL_PHASES}
    return Summary(sum(st.s for st in steps), len(steps), rows, totals)


def _year(turn: int) -> str:
    return "Junior" if turn <= 24 else "Classic" if turn <= 48 else "Senior" if turn <= 72 else "Finale"


def career_times(db: Path, since: float, until: float) -> list[CareerTime]:
    """Careers started between `since` and `until` (wall seconds), oldest first."""
    con = sqlite3.connect(read_only_uri(db), uri=True)
    try:
        careers = con.execute(
            "SELECT career_id, started, ended FROM careers WHERE started >= ? AND started <= ? ORDER BY started",
            (since, until),
        ).fetchall()
        out = []
        for cid, started, ended in careers:
            seen = con.execute(
                "SELECT turn, MIN(t) FROM turns WHERE career_id = ? AND phase = 'seen' GROUP BY turn ORDER BY turn",
                (cid,),
            ).fetchall()
            secs: dict[str, float] = defaultdict(float)
            turns_in: dict[str, int] = defaultdict(int)
            for (t0, a), (t1, b) in itertools.pairwise(seen):
                if 0 < t1 - t0 <= MAX_TURN_GAP and b >= a:
                    secs[_year(t0)] += b - a
                    turns_in[_year(t0)] += t1 - t0
            per = {y: secs[y] / turns_in[y] for y in ("Junior", "Classic", "Senior", "Finale") if turns_in[y]}
            minutes = None if ended is None else (ended - started) / 60.0
            out.append(CareerTime(str(cid), float(started), minutes, len(seen), per))
        return out
    finally:
        con.close()


def _f(x: float) -> str:
    return f"{x:.2f}"


def render(summary: Summary, careers: Sequence[CareerTime], runs: Sequence[str], source: str) -> str:
    out = [f"# Timing: {len(runs)} run(s), steps from {source}", ""]
    out.append(f"Runs: {', '.join(runs)}")
    out.append("")
    out.append("## Careers")
    out.append("")
    if careers:
        out.append("| Career | Minutes | Turns seen | s/turn Junior | Classic | Senior | Finale |")
        out.append("|---|---|---|---|---|---|---|")
        for c in careers:
            mins = "open" if c.minutes is None else f"{c.minutes:.1f}"
            years = [
                _f(c.s_per_turn[y]) if y in c.s_per_turn else "-" for y in ("Junior", "Classic", "Senior", "Finale")
            ]
            out.append(f"| {c.career_id} | {mins} | {c.turns} | " + " | ".join(years) + " |")
        done = [c.minutes for c in careers if c.minutes is not None]
        if done:
            out.append("")
            out.append(f"Finished careers: {len(done)}, mean {sum(done) / len(done):.1f} min, "
                       f"median {_quantile(done, 0.5):.1f} min")  # fmt: skip
    else:
        out.append("No careers in the run DB for these runs.")
    out.append("")
    out.append(f"## Steps by screen kind ({summary.steps} steps, {summary.total_s / 60:.1f} min)")
    out.append("")
    head = "| Screen | Steps | Total min | Share | Mean s | p50 s | p95 s |"
    rule = "|---|---|---|---|---|---|---|"
    if summary.phases is not None:
        head += " " + " | ".join(ALL_PHASES) + " |"
        rule += "---|" * len(ALL_PHASES)
    out += [head, rule]
    for k in summary.kinds:
        share = k.total_s / summary.total_s if summary.total_s else 0.0
        line = (f"| {k.kind} | {k.steps} | {k.total_s / 60:.1f} | {share:.1%} | {_f(k.mean_s)} | {_f(k.p50_s)} | "
                f"{_f(k.p95_s)} |")  # fmt: skip
        if k.phases is not None:
            line += " " + " | ".join(_f(k.phases[p]) for p in ALL_PHASES) + " |"
        out.append(line)
    if summary.phases is not None:
        out += ["", "## By phase", "", "| Phase | Total min | Share | Mean s/step |", "|---|---|---|---|"]
        phases = summary.phases
        for p in sorted(ALL_PHASES, key=lambda p: -phases[p]):
            tot = phases[p]
            share = tot / summary.total_s if summary.total_s else 0.0
            out.append(f"| {p} | {tot / 60:.1f} | {share:.1%} | {_f(tot / summary.steps) if summary.steps else '-'} |")
    else:
        out += ["", "(No phase split: these runs predate timing.jsonl. Each step is the gap between two input lines.)"]
    return "\n".join(out) + "\n"
