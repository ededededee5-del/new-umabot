"""E12: locked-PC and long-run hygiene. `umabot checkup` (and `umabot loop` at its start) warns about what stops a
night run: a locked session (the game stops rendering, research note 13), sleep, hibernate, a screen saver that
locks, a machine inactivity lock, Windows Update restarting outside its active hours, little disk for `runs/`, and
Discord in front (owner's 11-13 rule: minimise it, never close it). All readings here are fakes; the real probe is
read-only and is checked once to return without raising."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from umabot.supervisor.hygiene import (
    GB,
    HygieneStatus,
    dir_bytes,
    findings,
    night_uncovered,
    parse_powercfg_ac,
    probe,
)


def lines(**kw: object) -> list[str]:
    return findings(HygieneStatus(**kw))  # type: ignore[arg-type]


def test_nothing_known_is_no_finding() -> None:
    assert findings(HygieneStatus()) == []


def test_a_locked_session_is_named_first() -> None:
    out = lines(locked=True, sleep_after_s=600)
    assert "locked" in out[0] and "unlock" in out[0]


def test_sleep_and_hibernate_timers_warn() -> None:
    out = lines(sleep_after_s=1800, hibernate_after_s=3600)
    assert any("sleeps after 30 min" in s for s in out) and any("hibernates after 60 min" in s for s in out)


def test_never_sleeping_is_fine() -> None:
    assert lines(sleep_after_s=0, hibernate_after_s=0, lock_on_wake=True) == []


def test_a_screen_saver_that_locks_warns() -> None:
    out = lines(screensaver_lock_s=900)
    assert len(out) == 1 and "screen saver" in out[0] and "15 min" in out[0]


def test_a_machine_inactivity_lock_warns() -> None:
    out = lines(inactivity_lock_s=600)
    assert len(out) == 1 and "inactivity" in out[0] and "10 min" in out[0]


def test_active_hours_that_leave_the_night_open_warn() -> None:
    out = lines(active_hours=(8, 17))
    assert len(out) == 1 and "active hours 8-17" in out[0]


def test_active_hours_that_cover_the_night_are_fine() -> None:
    assert lines(active_hours=(18, 12)) == []  # 18:00 to 12:00 wraps past midnight: the whole night


@pytest.mark.parametrize(("start", "end", "open_hours"), [(8, 17, 8), (0, 18, 0), (22, 8, 0), (2, 20, 2), (6, 6, 0)])
def test_night_uncovered_counts_open_night_hours(start: int, end: int, open_hours: int) -> None:
    assert len(night_uncovered(start, end)) == open_hours


def test_a_pending_update_restart_warns() -> None:
    out = lines(reboot_pending=True)
    assert len(out) == 1 and "restart" in out[0]


def test_little_free_disk_warns() -> None:
    out = lines(disk_free_bytes=3 * GB)
    assert len(out) == 1 and "3.0 GB free" in out[0]


def test_a_big_runs_folder_warns() -> None:
    out = lines(runs_bytes=int(4.1 * GB), disk_free_bytes=200 * GB)
    assert len(out) == 1 and "runs/ holds 4.1 GB" in out[0]


def test_discord_in_front_says_minimise_never_close() -> None:
    out = lines(discord_front=True, discord_open=True)
    assert len(out) == 1 and "minimise" in out[0] and "close" in out[0]


def test_discord_open_behind_the_game_warns_too() -> None:
    out = lines(discord_front=False, discord_open=True)
    assert len(out) == 1 and "minimise" in out[0]


def test_a_minimised_game_warns() -> None:
    out = lines(game_minimised=True)
    assert len(out) == 1 and "minimised" in out[0]


def test_parse_powercfg_ac_reads_the_ac_index() -> None:
    text = (
        "Power Scheme GUID: 381b4222-f694-41f0-9685-ff5bb260df2e  (Balanced)\r\n"
        "  Subgroup GUID: 238c9fa8-0aad-41ed-83f4-97be242c8f20  (Sleep)\r\n"
        "    Power Setting GUID: 29f6c1db-86da-48c5-9fdb-f2b67b1f44da  (Sleep after)\r\n"
        "      Current AC Power Setting Index: 0x00000708\r\n"
        "      Current DC Power Setting Index: 0x00000384\r\n"
    )
    assert parse_powercfg_ac(text) == 1800
    assert parse_powercfg_ac("nothing here") is None


def test_dir_bytes_sums_files_below(tmp_path: Path) -> None:
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "f.bin").write_bytes(b"x" * 100)
    (tmp_path / "g.bin").write_bytes(b"x" * 23)
    assert dir_bytes(tmp_path) == 123
    assert dir_bytes(tmp_path / "missing") is None


def test_probe_with_every_reading_failing_is_all_unknown(tmp_path: Path) -> None:
    def broken(*a: object) -> object:
        raise OSError("nope")

    s = probe(tmp_path, "Umamusume", read=broken)
    assert findings(s) == []


@pytest.mark.real_hygiene
@pytest.mark.skipif(sys.platform != "win32", reason="Windows readings")
def test_the_real_probe_reads_without_raising(tmp_path: Path) -> None:
    s = probe(tmp_path, "Umamusume")  # read-only: powercfg /q, registry reads, window list, disk usage
    assert isinstance(findings(s), list) and s.disk_free_bytes is not None
