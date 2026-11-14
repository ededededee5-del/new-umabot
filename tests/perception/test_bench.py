"""The perception bench on a tiny synthetic dataset: fake classifier, fake readers, fake clock (no OCR)."""

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

import numpy as np
import pytest

from umabot.core.state import Mood, TurnState
from umabot.device.port import Frame
from umabot.perception.bench import (
    TRAINING_FIELDS,
    TURN_FIELDS,
    BenchReader,
    BenchReport,
    FieldRead,
    Targets,
    bench,
    format_report,
    misses_targets,
    turn_fields,
)
from umabot.perception.classify.screens import Screen, ScreenGuess
from umabot.perception.dataset import Dataset, FieldValue
from umabot.perception.readers.base import Unsure

Label = tuple[str | None, dict[str, FieldValue]]


class Clock:
    """Stands still until a fake classifier or reader advances it."""

    def __init__(self) -> None:
        self.t = 100.0

    def __call__(self) -> float:
        return self.t


def index(frame: Frame) -> int:
    return int(frame.image[0, 0, 0])  # each synthetic frame is one solid grey level = its position


def make_ds(tmp_path: Path, labels: Sequence[Label], session: str = "dev-t", split: str = "dev") -> Dataset:
    ds = Dataset(tmp_path / "ds")
    start = len(ds.frames())
    for i, (screen, fields) in enumerate(labels):
        rec = ds.add(np.full((18, 32, 3), start + i, np.uint8), session, split, t=float(start + i))
        assert rec is not None
        if screen is not None or fields:
            ds.label(rec.id, screen=screen, fields=fields or None)
    return ds


def fake_classify(
    preds: Sequence[str], clock: Clock, ms: Sequence[float] | None = None
) -> Callable[[Frame], ScreenGuess]:
    def classify(frame: Frame) -> ScreenGuess:
        i = index(frame)
        clock.t += (ms[i] if ms else 1.0) / 1000
        return ScreenGuess(Screen(preds[i]), 0.9)

    return classify


Out = Mapping[str, FieldRead] | Unsure


def fake_reader(
    name: str, screen: str, fields: tuple[str, ...], outs: Mapping[int, Out], clock: Clock, ms: float = 5.0
) -> BenchReader:
    def read(frame: Frame) -> Mapping[str, FieldRead]:
        clock.t += ms / 1000
        out = outs[index(frame)]
        if isinstance(out, Unsure):
            raise out
        return out

    return BenchReader(name=name, screen=screen, fields=fields, read=read)


# --- screens -----------------------------------------------------------------------------------------------------


SCREEN_LABELS: list[Label] = [
    ("career_turn", {}),
    ("career_turn", {}),
    ("career_turn", {}),
    ("training_preview", {}),
    ("event_dialogue", {}),
    ("unknown", {}),
    ("unknown", {}),
    ("transition", {}),
    ("transition", {}),
    ("transition", {}),
    (None, {}),  # not labelled: not scored, not even classified
]
SCREEN_PREDS = [
    "career_turn",
    "event_dialogue",
    "event_dialogue",
    "training_preview",
    "unknown",
    "unknown",
    "career_turn",
    "loading",
    "career_turn",
    "transition",
    "career_turn",
]


def test_screen_accuracy_excludes_transitions_and_unlabelled_frames(tmp_path: Path) -> None:
    clock = Clock()
    ds = make_ds(tmp_path, SCREEN_LABELS)
    r = bench(ds, "dev", fake_classify(SCREEN_PREDS, clock), [], clock=clock)
    assert r.screens is not None
    assert (r.screens.n, r.screens.correct) == (7, 3)  # career_turn, training_preview, unknown->unknown
    assert r.screens.accuracy == pytest.approx(3 / 7)
    assert (r.screens.transition_n, r.screens.transition_called) == (3, 1)  # loading/transition don't count as called
    assert r.latency["classify"].n == 10  # the unlabelled frame is never classified
    assert r.frames == 11


def test_confusion_pairs_sorted_by_count(tmp_path: Path) -> None:
    clock = Clock()
    r = bench(make_ds(tmp_path, SCREEN_LABELS), "dev", fake_classify(SCREEN_PREDS, clock), [], clock=clock)
    assert r.screens is not None
    assert [(c.label, c.predicted, c.count) for c in r.screens.confusion] == [
        ("career_turn", "event_dialogue", 2),
        ("event_dialogue", "unknown", 1),
        ("unknown", "career_turn", 1),
    ]
    screen_misses = [(m.kind, m.what, m.expected, m.got) for m in r.misses if m.kind == "screen"]
    assert len(screen_misses) == 4
    assert ("screen", "screen", "unknown", "career_turn") in screen_misses


def test_no_classifier_means_no_screen_section(tmp_path: Path) -> None:
    r = bench(make_ds(tmp_path, SCREEN_LABELS), "dev", None, [], clock=Clock())
    assert r.screens is None and "classify" not in r.latency


def test_split_and_session_filters(tmp_path: Path) -> None:
    make_ds(tmp_path, [("career_turn", {}), ("career_turn", {})], session="dev-a")
    make_ds(tmp_path, [("career_turn", {})], session="dev-b")
    ds = make_ds(tmp_path, [("home", {})], session="gold", split="golden")
    clock = Clock()
    preds = ["career_turn"] * 3 + ["home"]
    assert bench(ds, "dev", fake_classify(preds, clock), [], clock=clock).frames == 3
    assert bench(ds, "dev", fake_classify(preds, clock), [], clock=clock, session="dev-b").frames == 1
    g = bench(ds, "golden", fake_classify(preds, clock), [], clock=clock)
    assert g.frames == 1 and g.screens is not None and g.screens.accuracy == 1.0


# --- fields ------------------------------------------------------------------------------------------------------


def test_field_counts_exact_unsure_wrong_and_rate(tmp_path: Path) -> None:
    clock = Clock()
    ds = make_ds(
        tmp_path,
        [
            ("career_turn", {"speed": 100, "mood": "GOOD", "goal_left": None}),
            ("career_turn", {"speed": 200, "mood": "GREAT", "goal_left": 3}),
            ("career_turn", {"speed": 300}),
            ("training_preview", {"speed": 1}),  # another screen: the turn reader never sees it
        ],
    )
    outs: dict[int, Out] = {
        0: {"speed": 100, "mood": "GOOD", "goal_left": None, "sp": 5},
        1: {"speed": Unsure("speed", "smudged"), "mood": "GOOD", "goal_left": 3, "sp": 7},
        2: Unsure("date", "no date"),
    }
    reader = fake_reader("turn", "career_turn", ("speed", "mood", "goal_left", "sp"), outs, clock)
    r = bench(ds, "dev", None, [reader], clock=clock)
    rr = r.readers["turn"]
    assert rr.frames == 3 and rr.screen == "career_turn"
    got = {k: (s.n, s.exact, s.unsure, s.wrong) for k, s in rr.fields.items()}
    assert got == {"speed": (3, 1, 2, 0), "mood": (2, 1, 0, 1), "goal_left": (2, 2, 0, 0), "sp": (0, 0, 0, 0)}
    assert rr.fields["speed"].rate == pytest.approx(1 / 3)
    assert rr.fields["mood"].rate == 0.5 and rr.fields["goal_left"].rate == 1.0
    assert rr.fields["sp"].rate is None  # nothing labelled
    field_misses = sorted((m.what, m.expected, str(m.got)[:6]) for m in r.misses if m.kind == "field")
    assert field_misses == [("mood", "GREAT", "GOOD"), ("speed", 200, "unsure"), ("speed", 300, "unsure")]


def test_reader_raising_unsure_is_unsure_for_every_field(tmp_path: Path) -> None:
    clock = Clock()
    ds = make_ds(tmp_path, [("career_turn", {"speed": 1, "mood": "GOOD", "sp": 3})])
    reader = fake_reader("turn", "career_turn", ("speed", "mood", "sp"), {0: Unsure("mood")}, clock)
    rr = bench(ds, "dev", None, [reader], clock=clock).readers["turn"]
    assert {k: (s.n, s.unsure) for k, s in rr.fields.items()} == {"speed": (1, 1), "mood": (1, 1), "sp": (1, 1)}


def test_frame_caught_moving_must_be_refused(tmp_path: Path) -> None:
    clock = Clock()
    ds = make_ds(
        tmp_path,
        [
            ("training_preview", {"settled": 0, "hinted": ""}),
            ("training_preview", {"settled": 0, "hinted": "wit"}),
            ("training_preview", {"settled": 0, "hinted": ""}),
            ("training_preview", {"settled": 1, "failure": 5, "g_speed": 10}),
        ],
    )
    outs: dict[int, Out] = {
        0: {"failure": 0, "g_speed": Unsure("g_speed")},  # read a value mid-animation: a moving miss
        1: {"failure": Unsure("failure"), "g_speed": Unsure("failure")},  # refused: right
        2: Unsure("gains", "panel sliding"),  # refused: right
        3: {"failure": 5, "g_speed": 10},
    }
    reader = fake_reader("training", "training_preview", ("failure", "g_speed"), outs, clock)
    r = bench(ds, "dev", None, [reader], clock=clock)
    rr = r.readers["training"]
    assert (rr.moving_n, rr.moving_read) == (3, 1)
    got = {k: (s.n, s.exact, s.unsure, s.wrong) for k, s in rr.fields.items()}
    assert got == {"failure": (2, 1, 0, 1), "g_speed": (2, 1, 0, 1)}  # the moving read is wrong on every field
    moving = [m for m in r.misses if m.kind == "moving"]
    assert len(moving) == 1
    assert moving[0].what == "training" and moving[0].frame == ds.frames()[0].id
    assert "failure=0" in str(moving[0].got)


def test_other_reader_errors_name_the_frame(tmp_path: Path) -> None:
    ds = make_ds(tmp_path, [("career_turn", {"speed": 1})])

    def broken(frame: Frame) -> Mapping[str, FieldRead]:
        raise ValueError("bug")

    with pytest.raises(ValueError, match="bug") as e:
        bench(ds, "dev", None, [BenchReader("turn", "career_turn", ("speed",), broken)], clock=Clock())
    assert any(ds.frames()[0].id in n for n in e.value.__notes__)


# --- latency -----------------------------------------------------------------------------------------------------


def test_latency_nearest_rank_percentiles(tmp_path: Path) -> None:
    clock = Clock()
    labels: list[Label] = [("career_turn", {"speed": 1})] * 20
    ms = [float(v) for v in (7, 3, 20, 1, 15, 9, 11, 2, 18, 5, 4, 6, 8, 10, 12, 13, 14, 16, 17, 19)]  # 1..20 shuffled
    outs: dict[int, Out] = {i: ({"speed": 1} if i % 2 else Unsure("speed")) for i in range(20)}
    reader = fake_reader("turn", "career_turn", ("speed",), outs, clock, ms=40.0)
    r = bench(make_ds(tmp_path, labels), "dev", fake_classify(["career_turn"] * 20, clock, ms), [reader], clock=clock)
    c = r.latency["classify"]
    assert c.n == 20 and c.p50_ms == pytest.approx(10.0) and c.p95_ms == pytest.approx(19.0)
    t = r.latency["turn"]  # raising reads are timed too
    assert t.n == 20 and t.p50_ms == pytest.approx(40.0) and t.p95_ms == pytest.approx(40.0)


# --- targets -----------------------------------------------------------------------------------------------------


def test_default_targets_follow_the_plan() -> None:
    t = Targets()
    assert t.screen_accuracy == 0.995 and t.field_rate == 0.99
    assert t.fields["turn"] == ("speed", "stamina", "power", "guts", "wit", "sp", "turn")
    assert t.fields_if_labelled["turn"] == (
        "speed_cap",
        "stamina_cap",
        "power_cap",
        "guts_cap",
        "wit_cap",
        "infirmary",
        "goal",
    )
    assert t.fields_if_labelled["concert_turn"] == ("turn", "concert_in", "infirmary")
    assert t.fields["training"] == ("g_speed", "g_stamina", "g_power", "g_guts", "g_wit", "g_sp", "failure", "bonds")
    assert t.latency_p95_ms == {
        "classify": 50.0,
        "turn": 300.0,
        "concert_turn": 300.0,
        "training": 200.0,
        "race_list": 600.0,
        "event": 1500.0,
        "skip_quick": 100.0,
        "career_rank": 300.0,
        "concert_result": 100.0,
    }
    assert t.fields_if_labelled["race_list"] == ("fans", "grade", "rows", "goal", "locked")
    assert t.fields_if_labelled["event"] == ("title", "effects")
    assert t.fields_if_labelled["skip_quick"] == ("skip", "quick")
    assert t.fields_if_labelled["career_rank"] == ("rating", "rank")
    assert t.fields_if_labelled["concert_result"] == ("outcome",)
    assert t.max_moving_reads == 0


def test_fuzzy_keys_count_a_close_text_as_exact() -> None:
    from umabot.perception.bench import _fuzzy_equal

    assert _fuzzy_equal(98, "A Lady's Style", "a lady's style")  # case aside
    assert not _fuzzy_equal(98, "A Lady's Style", "A Lady's Stale")
    assert not _fuzzy_equal(None, "a", "a ")  # no tolerance declared: exact only
    assert not _fuzzy_equal(98, 5, 5)  # only text is compared this way


def _small_report(tmp_path: Path) -> BenchReport:
    """Screens 1/2 right; turn.speed 1 exact of 2; classify p95 20 ms, turn 5 ms; one moving training read."""
    clock = Clock()
    ds = make_ds(
        tmp_path,
        [
            ("career_turn", {"speed": 1}),
            ("career_turn", {"speed": 2}),
            ("training_preview", {"settled": 0}),
        ],
    )
    turn = fake_reader(
        "turn", "career_turn", ("speed", "stamina", "speed_cap"), {0: {"speed": 1}, 1: {"speed": 9}}, clock
    )
    training = fake_reader("training", "training_preview", ("failure",), {2: {"failure": 0}}, clock)
    classify = fake_classify(["career_turn", "home", "training_preview"], clock, [10.0, 20.0, 5.0])
    return bench(ds, "dev", classify, [turn, training], clock=clock)


def test_misses_targets_lists_every_failed_target(tmp_path: Path) -> None:
    r = _small_report(tmp_path)
    t = Targets(
        screen_accuracy=0.9,
        field_rate=0.9,
        fields={"turn": ("speed", "stamina"), "lessons": ("x",)},
        fields_if_labelled={"turn": ("speed_cap",)},  # unlabelled: skipped, not a failure
        latency_p95_ms={"classify": 15.0, "turn": 300.0, "skills": 100.0},
        max_moving_reads=0,
    )
    assert misses_targets(r, t) == [
        "screen accuracy 0.6667 < 0.9 (2/3 right)",
        "turn.speed: exact rate 0.5000 < 0.9 (1/2 exact, 0 unsure, 1 wrong)",
        "turn.stamina: no labelled frames",
        "lessons.x: no labelled frames",
        "latency classify: p95 20.0 ms > 15 ms",
        "latency skills: no timed calls",
        "training: read 1 of 1 frames caught mid-animation (must refuse them)",
    ]


def test_misses_targets_empty_when_all_met(tmp_path: Path) -> None:
    r = _small_report(tmp_path)
    t = Targets(
        screen_accuracy=0.5,
        field_rate=0.5,
        fields={"turn": ("speed",)},
        fields_if_labelled={},
        latency_p95_ms={"classify": 25.0},
        max_moving_reads=1,
    )
    assert misses_targets(r, t) == []


def test_screens_not_benched_or_unlabelled_is_a_failed_target(tmp_path: Path) -> None:
    t = Targets(fields={}, fields_if_labelled={}, latency_p95_ms={})
    ds = make_ds(tmp_path, [(None, {})])
    assert misses_targets(bench(ds, "dev", None, [], clock=Clock()), t) == ["screens: not benched (no classifier)"]
    clock = Clock()
    r = bench(ds, "dev", fake_classify(["home"], clock), [], clock=clock)
    assert misses_targets(r, t) == ["screens: no labelled frames"]


# --- report ------------------------------------------------------------------------------------------------------


def test_report_json_round_trip(tmp_path: Path) -> None:
    r = _small_report(tmp_path)
    assert BenchReport.model_validate_json(r.model_dump_json()) == r


def test_format_report_shows_each_section(tmp_path: Path) -> None:
    r = _small_report(tmp_path)
    text = format_report(r, misses_targets(r, Targets()))
    for part in ("screens", "career_turn -> home", "turn", "speed", "latency", "classify", "targets", "turn.speed"):
        assert part in text, part


def test_format_report_prints_one_line_per_frame_a_reader_refused(tmp_path: Path) -> None:
    clock = Clock()
    ds = make_ds(tmp_path, [("career_turn", {"speed": 1, "mood": "GOOD", "sp": 3})])
    reader = fake_reader("turn", "career_turn", ("speed", "mood", "sp"), {0: Unsure("date", "smudged")}, clock)
    r = bench(ds, "dev", None, [reader], clock=clock)
    assert len(r.misses) == 3  # the JSON keeps one miss per field
    lines = [ln for ln in format_report(r, []).splitlines() if ds.frames()[0].id in ln]
    assert lines == [f"  {ds.frames()[0].id} field speed, mood, sp: unsure: date: smudged"]


# --- the real readers' label mapping -----------------------------------------------------------------------------


def test_turn_fields_maps_a_turn_state_to_label_keys() -> None:
    s = TurnState(
        year="junior",
        turn=8,
        date_text="Junior Year Pre-Debut",
        goal_text="Run in Junior Make Debut",
        goal_turns_left=4,
        energy=100,
        mood=Mood.GOOD,
        stats={"speed": 233, "stamina": 74, "power": 126, "guts": 132, "wit": 173},
        caps={"speed": 1624, "stamina": 1300, "power": 1304, "guts": 1504, "wit": 1309},
        skill_pts=191,
        infirmary_active=False,
        concert_in=16,
        performance={"da": 10, "pa": 19, "vo": 23, "vi": 10, "co": 19},
    )
    assert turn_fields(s) == {
        "speed": 233,
        "stamina": 74,
        "power": 126,
        "guts": 132,
        "wit": 173,
        "speed_cap": 1624,
        "stamina_cap": 1300,
        "power_cap": 1304,
        "guts_cap": 1504,
        "wit_cap": 1309,
        "sp": 191,
        "turn": 8,
        "concert_in": 16,
        "goal_left": 4,
        "mood": "GOOD",
        "infirmary": 0,
        "goal": "race:Junior Make Debut:run",
        "da": 10,
        "pa": 19,
        "vo": 23,
        "vi": 10,
        "co": 19,
    }
    assert set(turn_fields(s)) == set(TURN_FIELDS)


def test_training_fields_are_the_facility_label_keys() -> None:
    assert TRAINING_FIELDS == (
        "facility",
        "level",
        "g_speed",
        "g_stamina",
        "g_power",
        "g_guts",
        "g_wit",
        "g_sp",
        "failure",
        "perf",
        "bonds",
        "hints",
    )


def test_turn_fields_goal_the_parser_refuses_is_unsure() -> None:
    s = TurnState(
        year="junior",
        turn=8,
        date_text="Junior Year Pre-Debut",
        goal_text="Collect 3 shiny horseshoes",
        goal_turns_left=4,
        energy=100,
        mood=Mood.GOOD,
        stats={"speed": 233, "stamina": 74, "power": 126, "guts": 132, "wit": 173},
        caps={"speed": 1624, "stamina": 1300, "power": 1304, "guts": 1504, "wit": 1309},
        skill_pts=191,
        infirmary_active=True,
        concert_in=16,
        performance={"da": 10, "pa": 19, "vo": 23, "vi": 10, "co": 19},
    )
    f = turn_fields(s)
    assert isinstance(f["goal"], Unsure) and f["infirmary"] == 1 and f["turn"] == 8


def test_concert_turn_fields_are_the_labels_the_screen_shows() -> None:
    from umabot.core.state import ConcertTurn

    c = ConcertTurn(year="junior", turn=24, concert_in=0, infirmary_active=False)
    assert turn_fields(c) == {"turn": 24, "concert_in": 0, "infirmary": 0}
    assert set(turn_fields(c)) <= set(TURN_FIELDS)


def test_bench_scores_goal_and_infirmary_when_labelled(tmp_path: Path) -> None:
    clock = Clock()
    ds = make_ds(
        tmp_path,
        [
            ("career_turn", {"speed": 1, "infirmary": 1, "goal": "fans:5000"}),
            ("career_turn", {"speed": 1, "infirmary": 0, "goal": "race:Arima Kinen:run"}),
            ("career_turn", {"speed": 1}),  # unlabelled: skipped
        ],
    )
    outs: dict[int, Out] = {
        0: {"speed": 1, "infirmary": 1, "goal": "fans:5000"},
        1: {"speed": 1, "infirmary": 1, "goal": Unsure("goal", "odd")},
        2: {"speed": 1, "infirmary": 0, "goal": "race:Arima Kinen:run"},
    }
    reader = fake_reader("turn", "career_turn", ("speed", "infirmary", "goal"), outs, clock)
    rr = bench(ds, "dev", None, [reader], clock=clock).readers["turn"]
    got = {k: (v.n, v.exact, v.unsure, v.wrong) for k, v in rr.fields.items()}
    assert got["infirmary"] == (2, 1, 0, 1) and got["goal"] == (2, 1, 1, 0)
