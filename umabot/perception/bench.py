"""The perception bench: screen accuracy, per-field exact-match rates and latency over a dataset split.

Scoring (plan Task 9):
- Screens: frames with a verified screen label. `transition` frames (fades, half-drawn) are counted on their own and
  left out of the accuracy; `transition_called` counts those the classifier still gave a concrete screen.
- Fields: each reader runs on the frames labelled with its screen. A frame labelled `settled: 0` was caught
  mid-animation: the reader must refuse it (every field Unsure); a value read there is a "moving" miss and counts as
  wrong on every scored field. Otherwise every labelled key the reader is scored on is exact, unsure or wrong.
- Latency: each classify and reader call, timed with `clock`; p50/p95 by nearest rank.
"""

from __future__ import annotations

import time
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict

from umabot.core.geometry import Rect, Viewport
from umabot.core.state import PERF, STATS, ConcertTurn, RaceListRead, TurnState
from umabot.device.port import Frame
from umabot.perception.classify.screens import Screen, ScreenGuess
from umabot.perception.dataset import Dataset, FieldValue
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.goal import goal_label, parse_goal
from umabot.perception.readers.race_list import rows_label

FieldRead = FieldValue | Unsure  # an Unsure instance means the reader refused that field
CLASSIFY = "classify"
NOT_CALLED = frozenset({Screen.UNKNOWN.value, Screen.LOADING.value, Screen.TRANSITION.value})
TURN_FIELDS = (
    *STATS,
    *(f"{s}_cap" for s in STATS),
    "sp",
    "turn",
    "concert_in",
    "goal_left",
    "mood",
    "infirmary",  # 1 when the Infirmary button is the active one, 0 when greyed (concert screens: 0)
    "goal",  # "race:<race>:<place|run>" or "fans:<n>" (readers/goal.py goal_label)
    *PERF,
)
EVENT_FIELDS = ("title", "effects")  # effects: "1:speed+20|2:energy+10,guts+10" (readers/event.py effects_label)
SKIP_QUICK_FIELDS = ("skip", "quick")  # 1 = on, 0 = off
EVENT_TITLE_MATCH = 98  # a title this close (rapidfuzz ratio) to its label is exact
CAREER_RANK_FIELDS = ("rating", "rank")  # the Career Rank screen (M4.1 Task 12): "11416" and "A"
CONCERT_RESULT_FIELDS = ("outcome",)  # "success" | "great_success" on a concert's result banner
TRAINING_FIELDS = (
    "facility",
    "level",
    *(f"g_{k}" for k in (*STATS, "sp")),
    "failure",
    "perf",
    "bonds",
    "hints",
)
# The race list (plan Task 11). `race` (the banner title) is labelled for people but not scored: it is the one slow
# read and the bot never decides on it (readers/race_list.py). `goal` is 1 when the selected row wears the Goal ribbon,
# `locked` counts the greyed goal-only rows.
RACE_LIST_FIELDS = ("fans", "grade", "rows", "goal", "locked")


@dataclass(frozen=True)
class BenchReader:
    name: str  # "turn", "training"
    screen: str  # dataset screen label it applies to
    fields: tuple[str, ...]  # label keys it is scored on
    read: Callable[[Frame], Mapping[str, FieldRead]]
    fuzzy: Mapping[str, int] = field(default_factory=dict)  # label key -> rapidfuzz ratio at or above which it's exact


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Confusion(_Frozen):
    label: str
    predicted: str
    count: int


class ScreenReport(_Frozen):
    n: int  # frames scored (verified label, not transition)
    correct: int
    accuracy: float | None  # None when n == 0
    transition_n: int
    transition_called: int  # transition frames classified as a concrete screen
    confusion: tuple[Confusion, ...]  # mismatches, most frequent first


class FieldScore(_Frozen):
    n: int
    exact: int
    unsure: int
    wrong: int
    rate: float | None  # exact / n; None when n == 0


class ReaderReport(_Frozen):
    name: str
    screen: str
    frames: int  # frames the reader ran on
    moving_n: int  # frames labelled settled: 0
    moving_read: int  # of those, frames where it returned a value anyway
    fields: dict[str, FieldScore]


class Latency(_Frozen):
    n: int
    p50_ms: float
    p95_ms: float


class Miss(_Frozen):
    frame: str
    kind: Literal["screen", "field", "moving"]
    what: str  # "screen", the field name, or the reader name for a moving miss
    expected: FieldValue
    got: FieldValue  # an unsure read shows as "unsure: <reason>"


class BenchReport(_Frozen):
    split: str
    session: str | None
    frames: int
    screens: ScreenReport | None  # None when no classifier was benched
    readers: dict[str, ReaderReport]
    latency: dict[str, Latency]
    misses: tuple[Miss, ...]


class Targets(_Frozen):
    """Plan Global Constraints, measured on the golden split only."""

    screen_accuracy: float = 0.995
    field_rate: float = 0.99  # exact-match rate, each field below
    fields: dict[str, tuple[str, ...]] = {
        "turn": (*STATS, "sp", "turn"),
        "training": (*(f"g_{k}" for k in (*STATS, "sp")), "failure", "bonds"),
    }
    fields_if_labelled: dict[str, tuple[str, ...]] = {
        "turn": (*(f"{s}_cap" for s in STATS), "infirmary", "goal"),
        "concert_turn": ("turn", "concert_in", "infirmary"),
        "race_list": RACE_LIST_FIELDS,
        "event": ("title", "effects"),
        "skip_quick": ("skip", "quick"),
        "career_rank": CAREER_RANK_FIELDS,
        "concert_result": CONCERT_RESULT_FIELDS,
    }
    latency_p95_ms: dict[str, float] = {
        CLASSIFY: 50.0,
        "turn": 300.0,
        "concert_turn": 300.0,
        "training": 200.0,
        "race_list": 600.0,
        "event": 1500.0,
        "skip_quick": 100.0,
        "career_rank": 300.0,  # OCR on two boxes, only on the final screen; other results stop at the header
        "concert_result": 100.0,  # two template searches
    }
    max_moving_reads: int = 0  # frames caught mid-animation that a reader may read anyway


@dataclass
class _Tally:
    n: int = 0
    exact: int = 0
    unsure: int = 0
    wrong: int = 0

    def score(self) -> FieldScore:
        return FieldScore(
            n=self.n,
            exact=self.exact,
            unsure=self.unsure,
            wrong=self.wrong,
            rate=self.exact / self.n if self.n else None,
        )


@dataclass
class _ReaderRun:
    frames: int = 0
    moving_n: int = 0
    moving_read: int = 0
    tallies: dict[str, _Tally] = field(default_factory=dict)


def _frame(img: np.ndarray, t: float) -> Frame:
    h, w = img.shape[:2]
    full = Rect(left=0, top=0, width=w, height=h)
    return Frame(image=img, t=t, viewport=Viewport(client=full, game=full))


def _nearest_rank(sorted_ms: Sequence[float], p: int) -> float:
    k = max(1, -(-p * len(sorted_ms) // 100))  # ceil(p/100 * n) in integers
    return round(sorted_ms[k - 1], 3)


def _latency(samples: list[float]) -> Latency:
    xs = sorted(samples)
    return Latency(n=len(xs), p50_ms=_nearest_rank(xs, 50), p95_ms=_nearest_rank(xs, 95))


def _unsure_text(e: Unsure) -> str:
    return f"unsure: {e}"


def bench(
    ds: Dataset,
    split: str,
    classify_fn: Callable[[Frame], ScreenGuess] | None,
    readers: Sequence[BenchReader],
    clock: Callable[[], float] = time.perf_counter,
    session: str | None = None,
) -> BenchReport:
    recs = ds.frames(split=split, session=session)
    times: dict[str, list[float]] = {}
    misses: list[Miss] = []
    runs = {r.name: _ReaderRun(tallies={k: _Tally() for k in r.fields}) for r in readers}
    n = correct = transition_n = transition_called = 0
    confusion: Counter[tuple[str, str]] = Counter()

    def timed[T](name: str, fn: Callable[[], T]) -> T:
        t0 = clock()
        try:
            return fn()
        finally:
            times.setdefault(name, []).append((clock() - t0) * 1000)

    for rec in recs:
        if rec.screen is None:
            continue
        frame = _frame(ds.image(rec.id), rec.t)
        if classify_fn is not None:
            pred = timed(CLASSIFY, _named(rec.id, CLASSIFY, partial(classify_fn, frame))).screen.value
            if rec.screen == Screen.TRANSITION.value:
                transition_n += 1
                transition_called += pred not in NOT_CALLED
            else:
                n += 1
                if pred == rec.screen:
                    correct += 1
                else:
                    confusion[(rec.screen, pred)] += 1
                    misses.append(Miss(frame=rec.id, kind="screen", what="screen", expected=rec.screen, got=pred))
        for reader in readers:
            if rec.screen == reader.screen:
                out = timed(reader.name, _named(rec.id, reader.name, _refusing(reader, frame)))
                misses += _score(reader, runs[reader.name], rec.id, rec.fields, out)

    screens = None
    if classify_fn is not None:
        screens = ScreenReport(
            n=n,
            correct=correct,
            accuracy=correct / n if n else None,
            transition_n=transition_n,
            transition_called=transition_called,
            confusion=tuple(
                Confusion(label=a, predicted=b, count=c)
                for (a, b), c in sorted(confusion.items(), key=lambda kv: (-kv[1], kv[0]))
            ),
        )
    return BenchReport(
        split=split,
        session=session,
        frames=len(recs),
        screens=screens,
        readers={
            r.name: ReaderReport(
                name=r.name,
                screen=r.screen,
                frames=runs[r.name].frames,
                moving_n=runs[r.name].moving_n,
                moving_read=runs[r.name].moving_read,
                fields={k: t.score() for k, t in runs[r.name].tallies.items()},
            )
            for r in readers
        },
        latency={name: _latency(xs) for name, xs in times.items()},
        misses=tuple(misses),
    )


def _refusing(reader: BenchReader, frame: Frame) -> Callable[[], Mapping[str, FieldRead]]:
    """The reader's call; a raised Unsure becomes Unsure on every field it is scored on."""

    def call() -> Mapping[str, FieldRead]:
        try:
            return reader.read(frame)
        except Unsure as e:
            return dict.fromkeys(reader.fields, e)

    return call


def _named[T](fid: str, what: str, fn: Callable[[], T]) -> Callable[[], T]:
    """`fn`, with the frame id noted on any error it raises (a reader bug, not a refusal)."""

    def call() -> T:
        try:
            return fn()
        except Exception as e:
            e.add_note(f"bench: {what} failed on frame {fid}")
            raise

    return call


def _fuzzy_equal(min_ratio: int | None, expected: FieldValue, got: FieldValue) -> bool:
    """A text label that matches at `min_ratio` (0..100) or better counts as exact (event titles: game symbols)."""
    if min_ratio is None or not isinstance(expected, str) or not isinstance(got, str):
        return False
    from rapidfuzz import fuzz

    return bool(fuzz.ratio(expected.lower(), got.lower()) >= min_ratio)


def _score(
    reader: BenchReader, run: _ReaderRun, fid: str, labels: Mapping[str, FieldValue], out: Mapping[str, FieldRead]
) -> list[Miss]:
    run.frames += 1
    if labels.get("settled") == 0:
        run.moving_n += 1
        read = {k: v for k, v in out.items() if not isinstance(v, Unsure)}
        if not read:
            return []
        run.moving_read += 1
        for t in run.tallies.values():
            t.n += 1
            t.wrong += 1
        got = ", ".join(f"{k}={v}" for k, v in read.items())
        return [Miss(frame=fid, kind="moving", what=reader.name, expected="unsure", got=got)]
    misses = []
    for k in reader.fields:
        if k not in labels:
            continue
        expected, t = labels[k], run.tallies[k]
        t.n += 1
        v = out.get(k, Unsure(k, "not returned"))
        if isinstance(v, Unsure):
            t.unsure += 1
            misses.append(Miss(frame=fid, kind="field", what=k, expected=expected, got=_unsure_text(v)))
        elif v == expected or _fuzzy_equal(reader.fuzzy.get(k), expected, v):
            t.exact += 1
        else:
            t.wrong += 1
            misses.append(Miss(frame=fid, kind="field", what=k, expected=expected, got=v))
    return misses


def misses_targets(report: BenchReport, targets: Targets) -> list[str]:
    """Each target the report misses, as a sentence; empty when all are met. Unmeasured counts as missed."""
    out = []
    s = report.screens
    if s is None:
        out.append("screens: not benched (no classifier)")
    elif s.accuracy is None:
        out.append("screens: no labelled frames")
    elif s.accuracy < targets.screen_accuracy:
        out.append(f"screen accuracy {s.accuracy:.4f} < {targets.screen_accuracy} ({s.correct}/{s.n} right)")
    for required, wanted in ((True, targets.fields), (False, targets.fields_if_labelled)):
        for reader, names in wanted.items():
            rr = report.readers.get(reader)
            for f in names:
                sc = rr.fields.get(f) if rr is not None else None
                if sc is None or sc.rate is None:
                    if required:
                        out.append(f"{reader}.{f}: no labelled frames")
                elif sc.rate < targets.field_rate:
                    out.append(
                        f"{reader}.{f}: exact rate {sc.rate:.4f} < {targets.field_rate} "
                        f"({sc.exact}/{sc.n} exact, {sc.unsure} unsure, {sc.wrong} wrong)"
                    )
    for name, limit in targets.latency_p95_ms.items():
        lat = report.latency.get(name)
        if lat is None or lat.n == 0:
            out.append(f"latency {name}: no timed calls")
        elif lat.p95_ms > limit:
            out.append(f"latency {name}: p95 {lat.p95_ms:.1f} ms > {limit:.0f} ms")
    for rr in report.readers.values():
        if rr.moving_read > targets.max_moving_reads:
            out.append(
                f"{rr.name}: read {rr.moving_read} of {rr.moving_n} frames caught mid-animation (must refuse them)"
            )
    return out


def _pct(x: float | None) -> str:
    return "-" if x is None else f"{x * 100:.2f}%"


def _table(rows: Iterable[Sequence[object]], head: Sequence[str]) -> list[str]:
    cells = [list(map(str, head)), *([str(c) for c in r] for r in rows)]
    widths = [max(len(r[i]) for r in cells) for i in range(len(head))]
    return [
        "  " + "  ".join(c.ljust(w) if i == 0 else c.rjust(w) for i, (c, w) in enumerate(zip(r, widths, strict=True)))
        for r in cells
    ]


def _miss_lines(misses: Sequence[Miss]) -> list[str]:
    """One line per miss, except that a frame's fields refused for the same reason share a line."""
    lines: list[str] = []
    group: list[Miss] = []

    def flush() -> None:
        if group:
            m = group[0]
            lines.append(f"  {m.frame} {m.kind} {', '.join(g.what for g in group)}: {m.got}")
            group.clear()

    for m in misses:
        unsure = m.kind == "field" and str(m.got).startswith("unsure: ")
        if group and not (unsure and (m.frame, m.got) == (group[0].frame, group[0].got)):
            flush()
        if unsure:
            group.append(m)
        else:
            lines.append(f"  {m.frame} {m.kind} {m.what}: expected {m.expected!r}, got {m.got!r}")
    flush()
    return lines


def format_report(report: BenchReport, missed: Sequence[str], max_misses: int = 15) -> str:
    """The report as text: screens, confusion, fields per reader, latency, misses, then the missed targets."""
    where = f"session {report.session}" if report.session else "all sessions"
    lines = [f"perception bench: split {report.split}, {where}, {report.frames} frames"]
    s = report.screens
    if s is None:
        lines.append("screens: not benched")
    else:
        lines.append(
            f"screens: {s.correct}/{s.n} right ({_pct(s.accuracy)}); transition frames {s.transition_n} "
            f"(called as a screen: {s.transition_called})"
        )
        if s.confusion:
            lines.append("confusion (label -> predicted: frames)")
            lines += [f"  {c.label} -> {c.predicted}: {c.count}" for c in s.confusion]
    for rr in report.readers.values():
        lines.append(
            f"{rr.name} ({rr.screen}): {rr.frames} frames, {rr.moving_n} caught moving, {rr.moving_read} of those read"
        )
        fields = [(k, f.n, f.exact, f.unsure, f.wrong, _pct(f.rate)) for k, f in rr.fields.items()]
        lines += _table(fields, ("field", "n", "exact", "unsure", "wrong", "rate"))
    if report.latency:
        lines.append("latency")
        calls = [(k, v.n, f"{v.p50_ms:.1f}", f"{v.p95_ms:.1f}") for k, v in report.latency.items()]
        lines += _table(calls, ("call", "n", "p50 ms", "p95 ms"))
    lines.append(f"misses: {len(report.misses)}")
    shown = _miss_lines(report.misses)
    lines += shown[:max_misses]
    if len(shown) > max_misses:
        lines.append(f"  ... {len(shown) - max_misses} more lines; every miss is in bench.json")
    lines.append("targets: all met" if not missed else f"targets missed: {len(missed)}")
    lines += [f"  {m}" for m in missed]
    return "\n".join(lines)


# --- the real classifier and readers ----------------------------------------------------------------------------


def turn_fields(s: TurnState | ConcertTurn) -> dict[str, FieldRead]:
    """A TurnState (or the concert screen's ConcertTurn) as dataset label keys. A goal line the parser refuses is an
    Unsure on the `goal` field only, so the other fields still score."""
    if isinstance(s, ConcertTurn):
        return {"turn": s.turn, "concert_in": s.concert_in, "infirmary": int(s.infirmary_active)}
    goal: FieldRead
    try:
        goal = goal_label(parse_goal(s.goal_text))
    except Unsure as e:
        goal = e
    return {
        **s.stats,
        **{f"{k}_cap": v for k, v in s.caps.items()},
        "sp": s.skill_pts,
        "turn": s.turn,
        "concert_in": s.concert_in,
        "goal_left": s.goal_turns_left,
        "mood": s.mood.name,
        "infirmary": int(s.infirmary_active),
        "goal": goal,
        **(s.performance or {}),
    }


def race_list_fields(r: RaceListRead) -> dict[str, FieldRead]:
    """A RaceListRead as dataset label keys (RACE_LIST_FIELDS)."""
    return {
        "fans": r.fans,
        "grade": r.selected_row.grade,
        "rows": rows_label(r.rows),
        "goal": int(r.selected_row.goal),
        "locked": r.locked_rows,
    }


def real_setup(templates_dir: Path, screens_yaml: Path) -> tuple[Callable[[Frame], ScreenGuess], list[BenchReader]]:
    """The screen classifier and the turn and training readers, warmed up so the first timed call isn't a load."""
    from umabot.perception.classify.screens import classify, load_feature_thresholds, load_rules
    from umabot.perception.match.templates import TemplateLibrary
    from umabot.perception.ocr.rapid import Ocr
    from umabot.perception.readers.career_rank import read_career_rank
    from umabot.perception.readers.concert import read_concert_result
    from umabot.perception.readers.event import effects_label, read_event, read_quick, read_skip, read_title
    from umabot.perception.readers.race_list import read_race_list
    from umabot.perception.readers.training import facility_fields, read_facility
    from umabot.perception.readers.turn import read_turn

    lib = TemplateLibrary(templates_dir)
    rules = load_rules(screens_yaml)
    features = load_feature_thresholds(screens_yaml)
    ocr = Ocr()

    def classify_fn(frame: Frame) -> ScreenGuess:
        return classify(frame, lib, rules, features)

    def turn(frame: Frame) -> Mapping[str, FieldRead]:
        try:
            return turn_fields(read_turn(frame, ocr, lib))
        except Unsure as e:
            return dict.fromkeys(TURN_FIELDS, e)

    def concert_turn(frame: Frame) -> Mapping[str, FieldRead]:
        try:
            return turn_fields(read_turn(frame, ocr, lib, screen="concert"))
        except Unsure as e:
            return dict.fromkeys(TURN_FIELDS, e)

    def training(frame: Frame) -> Mapping[str, FieldRead]:
        try:
            return facility_fields(read_facility(frame, ocr, lib))
        except Unsure as e:
            return dict.fromkeys(TRAINING_FIELDS, e)

    def race_list(frame: Frame) -> Mapping[str, FieldRead]:
        try:
            return race_list_fields(read_race_list(frame, ocr, lib))
        except Unsure as e:
            return dict.fromkeys(RACE_LIST_FIELDS, e)

    def event(frame: Frame) -> Mapping[str, FieldRead]:
        try:
            return {"title": read_title(frame, ocr, lib), "effects": effects_label(read_event(frame, ocr, lib))}
        except Unsure as e:
            if e.field == "moving":  # the panel is sliding in: the whole frame is refused
                return dict.fromkeys(EVENT_FIELDS, e)
            # the panel not shown or not matching its rows leaves the banner readable
            try:
                return {"title": read_title(frame, ocr, lib), "effects": e}
            except Unsure as t:
                return dict.fromkeys(EVENT_FIELDS, t)

    def skip_quick(frame: Frame) -> Mapping[str, FieldRead]:
        out: dict[str, FieldRead] = {}
        for key, read in (("skip", read_skip), ("quick", read_quick)):
            try:
                out[key] = int(read(frame, lib))
            except Unsure as e:
                out[key] = e
        return out

    def career_rank(frame: Frame) -> Mapping[str, FieldRead]:
        try:
            r = read_career_rank(frame, ocr, lib)
        except Unsure as e:
            return dict.fromkeys(CAREER_RANK_FIELDS, e)
        return {"rating": r.rating, "rank": r.rank}

    def concert_result(frame: Frame) -> Mapping[str, FieldRead]:
        try:
            return {"outcome": read_concert_result(frame, lib)}
        except Unsure as e:
            return dict.fromkeys(CONCERT_RESULT_FIELDS, e)

    blank = _frame(np.zeros((1080, 1920, 3), np.uint8), 0.0)
    classify_fn(blank)
    ocr.read_text(blank.image, (0, 0, 200, 40))  # loads the OCR model
    return classify_fn, [
        BenchReader("turn", Screen.CAREER_TURN.value, TURN_FIELDS, turn),
        BenchReader("concert_turn", Screen.CONCERT.value, TURN_FIELDS, concert_turn),
        BenchReader("training", Screen.TRAINING_PREVIEW.value, TRAINING_FIELDS, training),
        BenchReader("race_list", Screen.RACE_LIST.value, RACE_LIST_FIELDS, race_list),
        BenchReader("event", Screen.EVENT_CHOICE.value, EVENT_FIELDS, event, fuzzy={"title": EVENT_TITLE_MATCH}),
        BenchReader("skip_quick", Screen.EVENT_DIALOGUE.value, SKIP_QUICK_FIELDS, skip_quick),
        BenchReader("career_rank", Screen.RESULT.value, CAREER_RANK_FIELDS, career_rank),
        BenchReader("concert_result", Screen.RESULT.value, CONCERT_RESULT_FIELDS, concert_result),
    ]
