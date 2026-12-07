"""The career summary (speed and rank roadmap R0): rating split, turn shares, SP left, where the career fell behind."""

from __future__ import annotations

import json
from pathlib import Path

from tests.policy.states import turn_state
from umabot.telemetry.career_report import CHECKPOINTS, career_summary, finished_careers, summary_line
from umabot.telemetry.rundb import RunDb


def _career(tmp_path: Path, *, behind: bool = False, finished: bool = True) -> tuple[Path, str]:
    t = [1000.0]
    db = RunDb(tmp_path / "db.sqlite", clock=lambda: t[0])
    cid = db.open_career()
    db.save_memory(cid, 1, json.dumps({"career_id": cid, "trainee": "[Hot☆Summer Night] Maruzensky"}))
    speed_24 = 300 if behind else 450
    states = {
        24: {"speed": speed_24, "stamina": 200, "power": 250, "guts": 150, "wit": 300},
        48: {"speed": 950, "stamina": 300, "power": 650, "guts": 250, "wit": 650},
        58: {"speed": 1250, "stamina": 350, "power": 850, "guts": 300, "wit": 850},
        72: {"speed": 1400, "stamina": 400, "power": 1000, "guts": 350, "wit": 1000},
    }
    for turn, stats in states.items():
        t[0] += 60
        db.seen(cid, turn, turn_state(turn=turn, stats=stats, caps=dict.fromkeys(stats, 1600)), "career_turn")
    for turn, chosen, screen in (
        (24, "train:speed", "training_preview"),
        (25, "train:wit", "training_preview"),
        (26, "train:speed", "training_preview"),
        (27, "rest", "career_turn"),
    ):
        db.decision(cid, turn, screen, "value", {}, [], [], chosen, config_hash="h", playbook_commit="c", shadow=False)
    db.decision(cid, 26, "training_preview", "gate", {}, [], [], "back_training", config_hash="h",
                playbook_commit="c", shadow=False)  # fmt: skip  # not a turn action: not counted
    db.decision(
        cid, 77, "skill_list", "planner", {"points": 900, "offers": {"Corner Adept": 180, "Swinging Maestro": 300}},
        [], [], "skills:Corner Adept,Swinging Maestro", config_hash="h", playbook_commit="c", shadow=False,
    )  # fmt: skip
    if finished:
        final = {"rank": "S+", "rating": 16149, "stat_score": 11000, "residual": 5149, "stats": states[72]}
        db.decision(cid, 77, "result", "gate", final, [], [], "career_rank", config_hash="h", playbook_commit="c",
                    shadow=False)  # fmt: skip
        t[0] = 1000.0 + 90 * 60
        db.end_career(cid)
    db.close()
    return tmp_path / "db.sqlite", cid


def test_summary_has_the_rating_split_and_sp_left(tmp_path: Path) -> None:
    db, cid = _career(tmp_path)
    s = career_summary(db, cid)
    assert (s.rank, s.rating, s.stat_score, s.residual) == ("S+", 16149, 11000, 5149)
    assert s.trainee == "[Hot☆Summer Night] Maruzensky"
    assert s.minutes == 90.0
    assert s.sp_left == 900 - 180 - 300
    assert s.actions == {"train:speed": 2, "train:wit": 1, "rest": 1}


def test_checkpoints_compare_with_the_playbook_targets(tmp_path: Path) -> None:
    db, cid = _career(tmp_path)
    s = career_summary(db, cid)
    assert [c.turn for c in s.checkpoints] == [c.turn for c in CHECKPOINTS]
    assert all(not c.short for c in s.checkpoints)
    assert s.fell_behind is None


def test_the_first_short_stat_is_where_it_fell_behind(tmp_path: Path) -> None:
    db, cid = _career(tmp_path, behind=True)
    s = career_summary(db, cid)
    assert s.checkpoints[0].short == {"speed": (300, 400)}
    assert s.fell_behind == "turn 24: speed 300 < 400"


def test_summary_line_reads_in_one_line(tmp_path: Path) -> None:
    db, cid = _career(tmp_path, behind=True)
    line = summary_line(career_summary(db, cid))
    assert "\n" not in line
    for part in ("S+ 16,149", "stat score 11,000", "residual 5,149", "SP left 420", "90 min", "speed 50%",
                 "fell behind: turn 24: speed 300 < 400"):  # fmt: skip
        assert part in line, (part, line)


def test_finished_careers_lists_only_ended_ones_newest_first(tmp_path: Path) -> None:
    db, cid = _career(tmp_path)
    _, open_cid = _career(tmp_path, finished=False)
    assert finished_careers(db) == [cid]
    assert open_cid not in finished_careers(db)


def test_the_deck_is_in_the_summary_when_recorded(tmp_path: Path) -> None:  # master prompt 2026-12 R-1
    db, cid = _career(tmp_path)
    assert career_summary(db, cid).deck is None
    assert "deck" not in summary_line(career_summary(db, cid))  # older careers: the line as before
    rdb = RunDb(db)
    rdb.set_deck(cid, "Long-K")
    rdb.close()
    s = career_summary(db, cid)
    assert s.deck == "Long-K"
    assert "deck Long-K" in summary_line(s)
