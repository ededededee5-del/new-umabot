from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tests.device.packets.builders import career_body
from umabot.core.state import Mood, TurnState
from umabot.device.packets.redact import redact
from umabot.device.packets.turn import (
    PacketStateError,
    PacketTurnReader,
    cross_check,
    describe,
    parse_turn,
    turn_logger,
)


def rec(body: dict[str, Any], i: int = 0, t: float = 1.0, kind: str = "response") -> dict[str, Any]:
    """A record as PacketRecorder writes it: the body is redacted first."""
    return {"i": i, "t": t, "kind": kind, "size": 10, "reply_to": None, "body": redact(body)}


def test_parses_the_turn_from_a_redacted_record() -> None:
    pt = parse_turn(redact(career_body()), t=2.5)
    assert pt is not None
    assert (pt.turn, pt.year, pt.t, pt.scenario_id, pt.card_id) == (30, "classic", 2.5, 3, 106801)
    assert (pt.energy, pt.max_energy, pt.energy_pct, pt.mood) == (72, 100, 72, Mood.GOOD)
    assert pt.stats == {"speed": 420, "stamina": 300, "power": 280, "guts": 150, "wit": 260}
    assert pt.caps == dict.fromkeys(("speed", "stamina", "power", "guts", "wit"), 1200)
    assert (pt.skill_pts, pt.fans, pt.effects) == (345, 12000, (3,))


def test_facilities_carry_gains_failure_partners_bonds_and_hints() -> None:
    pt = parse_turn(career_body())
    assert pt is not None
    assert [f.facility for f in pt.facilities] == ["speed", "stamina", "power", "guts", "wit"]  # rest is not one
    speed = pt.facility("speed")
    assert speed is not None
    assert speed.gains == {"speed": 14, "stamina": 0, "power": 5, "guts": 0, "wit": 0, "sp": 4}
    assert (speed.energy, speed.failure, speed.level, speed.enabled) == (-20, 6, 2, True)
    assert (speed.partners, speed.bonds, speed.hints) == ((1, 102), (85, 20), (1,))
    assert speed.performance_gain == {"da": 3}
    wit, stamina = pt.facility("wit"), pt.facility("stamina")
    assert wit is not None and wit.performance_gain == {"co": 2} and wit.energy == 5
    assert stamina is not None and stamina.performance_gain == {}


def test_summer_camp_commands_map_to_the_same_facilities() -> None:
    body = career_body()
    summer = {101: 601, 105: 602, 102: 603, 103: 604, 106: 605}
    for c in body["data"]["home_info"]["command_info_array"]:
        c["command_id"] = summer.get(c["command_id"], c["command_id"])
    pt = parse_turn(body)
    assert pt is not None and [f.command_id for f in pt.facilities] == [601, 602, 603, 604, 605]


def test_events_and_their_choices() -> None:
    pt = parse_turn(career_body())
    assert pt is not None
    [ev] = pt.events
    assert (ev.event_id, ev.story_id, ev.chara_id, ev.support_card_id) == (8003, 830003001, 1068, 30036)
    assert ev.choices == (1, 2)


def test_resume_load_wraps_the_state_in_single_mode_load_common() -> None:
    body = career_body()
    body["data"] = {"single_mode_load_common": body["data"]}
    pt = parse_turn(body)
    assert pt is not None and pt.turn == 30


@pytest.mark.parametrize(
    "body",
    [
        {"data": {"user_info": {}}, "response_code": 1},  # not a career message
        {"viewer_id": 1, "command_id": 101},  # a request
        {"data": None},
        {},
    ],
)
def test_messages_without_turn_state_give_none(body: dict[str, Any]) -> None:
    assert parse_turn(body) is None


@pytest.mark.parametrize(
    ("field", "value"),
    [("turn", 0), ("turn", 99), ("vital", 150), ("motivation", 7), ("speed", 1300), ("speed", "x"), ("max_vital", 0)],
)
def test_impossible_values_raise_never_guess(field: str, value: object) -> None:
    bad: dict[str, Any] = {field: value}
    with pytest.raises(PacketStateError):
        parse_turn(career_body(**bad))


def test_missing_stat_raises() -> None:
    body = career_body()
    del body["data"]["chara_info"]["wiz"]
    with pytest.raises(PacketStateError, match="wiz"):
        parse_turn(body)


def test_reader_keeps_the_latest_turn_and_forgets_it_on_a_bad_one() -> None:
    logs: list[str] = []
    r = PacketTurnReader(log=logs.append)
    assert r.feed(rec({"viewer_id": 1}, kind="request")) is None
    first = r.feed(rec(career_body(turn=30), i=1, t=1.0))
    assert first is not None and r.latest is first
    assert r.feed(rec({"data": {"user_info": {}}}, i=2)) is None and r.latest is first  # unrelated: kept
    assert r.feed(rec(career_body(turn=31, vital=500), i=3)) is None
    assert r.latest is None and r.errors == 1 and "#3" in logs[0]  # stale state is never served after a bad read


def test_reader_fresh_checks_age() -> None:
    r = PacketTurnReader()
    r.feed(rec(career_body(), t=10.0))
    assert r.fresh(now=12.0, max_age=5.0) is not None
    assert r.fresh(now=20.0, max_age=5.0) is None


def test_reader_reads_a_recording(tmp_path: Path) -> None:
    path = tmp_path / "packets.jsonl"
    lines = [rec({"viewer_id": 1}, i=0, kind="request"), rec(career_body(turn=5), i=1), rec(career_body(turn=6), i=2)]
    path.write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")
    assert [pt.turn for pt in PacketTurnReader.read_file(path)] == [5, 6]


def screen(**kw: Any) -> TurnState:
    base: dict[str, Any] = {
        "year": "classic", "turn": 30, "date_text": "Classic Year Early Jun", "goal_text": "", "energy": 72,
        "mood": Mood.GOOD, "stats": {"speed": 420, "stamina": 300, "power": 280, "guts": 150, "wit": 260},
        "caps": dict.fromkeys(("speed", "stamina", "power", "guts", "wit"), 1200), "skill_pts": 345,
        "infirmary_active": False,
    }  # fmt: skip
    base.update(kw)
    return TurnState(**base)


def test_cross_check_agrees_with_the_screen() -> None:
    pt = parse_turn(career_body())
    assert pt is not None
    assert cross_check(pt, screen()) == []
    assert cross_check(pt, screen(energy=70)) == []  # the energy bar reads within a few percent


def test_cross_check_lists_every_disagreement() -> None:
    pt = parse_turn(career_body())
    assert pt is not None
    stats = {"speed": 421, "stamina": 300, "power": 280, "guts": 150, "wit": 260}
    got = cross_check(pt, screen(turn=31, energy=50, mood=Mood.GREAT, skill_pts=300, stats=stats))
    assert len(got) == 5 and any("speed" in g for g in got) and any("turn" in g for g in got)


def test_describe_is_one_line_with_the_numbers() -> None:
    pt = parse_turn(career_body())
    assert pt is not None
    line = describe(pt)
    assert "\n" not in line and line.startswith("turn 30 energy 72/100 mood good spe 420")
    assert "speed 14spe+5pow+4sp fail 6%" in line and "event 8003" in line


def test_turn_logger_logs_turns_and_bad_reads_only() -> None:
    logs: list[str] = []
    on_record = turn_logger(logs.append)
    on_record(rec({"viewer_id": 1}, kind="request"))
    on_record(rec(career_body()))
    on_record(rec(career_body(vital=500), i=2))
    assert len(logs) == 2 and logs[0].startswith("packets: turn 30") and "unreadable" in logs[1]


def test_cli_turns(tmp_path: Path) -> None:
    from typer.testing import CliRunner

    from umabot.cli.main import app

    path = tmp_path / "packets.jsonl"
    path.write_text(json.dumps(rec(career_body(turn=7))) + "\n", encoding="utf-8")
    result = CliRunner().invoke(app, ["packets", "turns", str(path)])
    assert result.exit_code == 0 and "turn 7 energy" in result.output and "1 turn states" in result.output
    assert CliRunner().invoke(app, ["packets", "turns", str(tmp_path / "nope.jsonl")]).exit_code == 1


def test_a_resume_seeds_the_reader_from_the_last_run_that_recorded_packets(tmp_path: Path) -> None:
    """Live 2026-11-22 (Maruzensky turn 77): a resumed run in the middle of a turn records no packet until the game's
    next server call, so the scan had no packet for the turn on screen. The newest earlier run's recording seeds the
    reader; the scan still uses it only for the turn on screen, and only once the screen agrees with it."""
    import os

    from umabot.device.packets.turn import seed_from_previous

    old, newer, empty, current = (
        tmp_path / n for n in ("20261122-1200-a", "20261122-1300-b", "20261122-1400-c", "now")
    )
    for d in (old, newer, empty, current):
        d.mkdir()
    (old / "packets.jsonl").write_text(json.dumps(rec(career_body(turn=40), i=1)) + "\n", encoding="utf-8")
    (newer / "packets.jsonl").write_text(
        "".join(json.dumps(rec(career_body(turn=t), i=t)) + "\n" for t in (76, 77)), encoding="utf-8"
    )
    (empty / "packets.jsonl").write_text("", encoding="utf-8")  # the paused run's own: nothing recorded
    for i, d in enumerate((old, newer, empty)):
        os.utime(d / "packets.jsonl", (1000 + i, 1000 + i))
    reader = PacketTurnReader()
    assert seed_from_previous(reader, tmp_path, current) == newer / "packets.jsonl"
    assert reader.latest is not None and reader.latest.turn == 77


def test_no_earlier_recording_leaves_the_reader_empty(tmp_path: Path) -> None:
    from umabot.device.packets.turn import seed_from_previous

    (tmp_path / "now").mkdir()
    reader = PacketTurnReader()
    assert seed_from_previous(reader, tmp_path, tmp_path / "now") is None and reader.latest is None


# --- CM23 C3: the career's legacies and aptitudes (records only) ------------------------------------------------------

PROPER = {
    "proper_ground_turf": 7, "proper_ground_dirt": 1, "proper_distance_short": 3, "proper_distance_mile": 5,
    "proper_distance_middle": 7, "proper_distance_long": 8, "proper_running_style_nige": 7,
    "proper_running_style_senko": 6, "proper_running_style_sashi": 5, "proper_running_style_oikomi": 1,
}  # fmt: skip


def test_legacy_ids_and_aptitudes_are_read_when_present() -> None:
    body = career_body(**PROPER, succession_trained_chara_id_1=41, succession_trained_chara_id_2=57)
    pt = parse_turn(redact(body))
    assert pt is not None
    assert pt.legacy_ids == (41, 57)
    assert pt.aptitudes == {
        "Turf": "A", "Dirt": "G", "Sprint": "E", "Mile": "C", "Medium": "A", "Long": "S",
        "Front": "A", "Pace": "B", "Late": "C", "End": "G",
    }  # fmt: skip


def test_missing_or_bad_legacy_fields_are_none_never_an_error() -> None:
    pt = parse_turn(career_body())
    assert pt is not None and pt.legacy_ids is None and pt.aptitudes is None
    over_s = {**PROPER, "proper_ground_turf": 9}
    bad = parse_turn(career_body(**over_s, succession_trained_chara_id_1=41, succession_trained_chara_id_2=0))
    assert bad is not None and bad.legacy_ids is None and bad.aptitudes is None  # an empty slot, a grade past S
    partial = dict(PROPER)
    del partial["proper_distance_long"]
    pt2 = parse_turn(career_body(**partial))
    assert pt2 is not None and pt2.aptitudes is None  # never a partial set
