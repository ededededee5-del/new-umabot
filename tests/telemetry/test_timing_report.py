"""The timing report (speed roadmap S0): minutes per career, seconds per step by screen kind and by phase."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from umabot.telemetry.rundb import RunDb
from umabot.telemetry.timing_report import (
    career_times,
    kind_of,
    load_steps,
    render,
    summarize,
)

EDGES = {"train_speed": "training", "open_training": "career_turn", "event_next": "event_dialogue"}


def _jsonl(path: Path, rows: list[dict[str, object]]) -> None:
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def _timing_row(ts: str, label: str, s: float, **phases: float) -> dict[str, object]:
    row: dict[str, object] = {"ts": ts, "label": label, "s": s}
    row.update(dict.fromkeys(("capture", "classify", "read", "decide", "guard", "input", "wait", "other"), 0.0))
    row.update(phases)
    return row


def test_kind_of_names_the_screen_an_input_was_sent_on() -> None:
    assert kind_of("train_speed", EDGES) == "training"
    assert kind_of("cancel rest_confirm", EDGES) == "dialog:rest_confirm"
    assert kind_of("trophy_won:close", EDGES) == "dialog:trophy_won"
    assert kind_of("mystery", EDGES) == "mystery"


def test_steps_come_from_timing_jsonl_with_their_phases(tmp_path: Path) -> None:
    _jsonl(
        tmp_path / "timing.jsonl",
        [
            _timing_row("2026-11-21T00:20:11.000", "open_training", 2.0, capture=0.5, wait=1.5),
            _timing_row("2026-11-21T00:20:13.000", "train_speed", 4.0, classify=1.0, decide=3.0),
        ],
    )
    steps, source = load_steps(tmp_path)
    assert source == "timing.jsonl"
    assert [(s.label, s.s) for s in steps] == [("open_training", 2.0), ("train_speed", 4.0)]
    assert steps[1].phases is not None and steps[1].phases["decide"] == 3.0


def test_old_runs_fall_back_to_the_gaps_between_inputs_in_log_jsonl(tmp_path: Path) -> None:
    """The 11-21 soak has no timing.jsonl: a step is the time from one input line to the next."""
    lines = [
        ("2026-11-21T00:20:10.000", "bot: career abc: new"),
        ("2026-11-21T00:20:12.500", "nav: open_training: tap"),
        ("2026-11-21T00:20:13.000", "bot: open_training arrived on training"),
        ("2026-11-21T00:20:16.500", "nav: train_speed: tap (confirm) COMMIT"),
        ("2026-11-21T00:20:20.000", "nav: interrupt trophy_won (reward): tap close"),
        ("2026-11-21T00:20:21.000", "nav: interrupt rest_confirm (commit): Escape"),
        ("2026-11-21T00:20:30.000", "nav: boot_wait: wait"),  # no input: its time goes to the next input
        ("2026-11-21T00:20:31.000", "nav: event_next: Escape"),
    ]
    _jsonl(tmp_path / "log.jsonl", [{"ts": ts, "run_id": "r", "msg": m} for ts, m in lines])
    steps, source = load_steps(tmp_path)
    assert source == "log.jsonl"
    assert [(s.label, s.s) for s in steps] == [
        ("open_training", 2.5),
        ("train_speed", 4.0),
        ("trophy_won:close", 3.5),
        ("cancel rest_confirm", 1.0),
        ("event_next", 10.0),
    ]
    assert all(s.phases is None for s in steps)


def test_a_run_folder_with_neither_file_has_no_steps(tmp_path: Path) -> None:
    assert load_steps(tmp_path) == ([], "none")


def test_summarize_by_screen_kind_and_phase(tmp_path: Path) -> None:
    _jsonl(
        tmp_path / "timing.jsonl",
        [
            _timing_row("2026-11-21T00:00:01.000", "train_speed", 1.0, wait=1.0),
            _timing_row("2026-11-21T00:00:04.000", "train_speed", 3.0, wait=2.0, decide=1.0),
            _timing_row("2026-11-21T00:00:10.000", "open_training", 6.0, capture=6.0),
        ],
    )
    steps, _ = load_steps(tmp_path)
    s = summarize(steps, EDGES)
    assert s.total_s == 10.0
    by = {k.kind: k for k in s.kinds}
    assert by["training"].steps == 2 and by["training"].total_s == 4.0 and by["training"].mean_s == 2.0
    assert by["training"].p50_s == 2.0 and by["training"].p95_s == pytest.approx(2.9)
    assert by["training"].phases == {"wait": 1.5, "decide": 0.5, "capture": 0.0, "classify": 0.0, "read": 0.0,
                                     "guard": 0.0, "input": 0.0, "other": 0.0}  # fmt: skip
    assert [k.kind for k in s.kinds] == ["career_turn", "training"]  # biggest total first
    assert s.phases == {"capture": 6.0, "wait": 3.0, "decide": 1.0, "classify": 0.0, "read": 0.0, "guard": 0.0,
                        "input": 0.0, "other": 0.0}  # fmt: skip


def test_career_minutes_and_seconds_per_turn_by_year(tmp_path: Path) -> None:
    t = [1000.0]
    db = RunDb(tmp_path / "db.sqlite", clock=lambda: t[0])
    cid = db.open_career()
    for turn, at in ((1, 1000.0), (2, 1030.0), (25, 1100.0), (26, 1160.0), (73, 1200.0), (74, 1210.0)):
        t[0] = at
        db.seen(cid, turn, None, "career_turn")
    t[0] = 1000.0 + 3600.0
    db.end_career(cid)
    open_id = db.open_career()  # not finished: listed without minutes
    db.close()
    rows = career_times(tmp_path / "db.sqlite", since=0.0, until=10_000.0)
    by = {r.career_id: r for r in rows}
    done = by[cid]
    assert done.minutes == 60.0 and done.turns == 6
    assert done.s_per_turn == {"Junior": 30.0, "Classic": 60.0, "Finale": 10.0}  # the last turn of each year has none
    assert by[open_id].minutes is None
    assert career_times(tmp_path / "db.sqlite", since=5000.0, until=10_000.0) == []


def test_render_is_a_markdown_report(tmp_path: Path) -> None:
    _jsonl(tmp_path / "timing.jsonl", [_timing_row("2026-11-21T00:00:01.000", "train_speed", 2.0, wait=2.0)])
    steps, source = load_steps(tmp_path)
    text = render(summarize(steps, EDGES), [], [tmp_path.name], source)
    assert "| training |" in text and "| wait |" in text
    assert "timing.jsonl" in text
