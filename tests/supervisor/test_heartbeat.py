import os
import time
from pathlib import Path

import pytest

from umabot.supervisor import heartbeat as hb_mod
from umabot.supervisor.heartbeat import Heartbeat, HeartbeatRecord, read_heartbeat, rss_mb


class Clock:
    def __init__(self, t: float = 100.0) -> None:
        self.t = t

    def now(self) -> float:
        return self.t


def test_rss_reading_is_real() -> None:
    assert 10 < rss_mb() < 4096  # this Python process uses tens of MB


def test_beat_writes_progress(tmp_path: Path) -> None:
    clk = Clock()
    path = tmp_path / "heartbeat.json"
    Heartbeat(path, clock=clk.now, rss=lambda: 321.0).beat("career_turn", 30, "turn seen")
    rec = read_heartbeat(path)
    assert rec == HeartbeatRecord(
        pid=os.getpid(),
        ppid=os.getppid(),  # a venv's python.exe is a launcher: the watchdog's child is this process's parent
        progress_t=100.0,
        alive_t=100.0,
        screen="career_turn",
        turn=30,
        paused=False,
        rss_mb=321.0,
        note="turn seen",
    )


def test_heartbeat_write_is_atomic(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "heartbeat.json"
    seen: list[tuple[Path, Path, HeartbeatRecord | None]] = []
    real_replace = os.replace

    def spy(src: str | Path, dst: str | Path) -> None:
        seen.append((Path(src), Path(dst), read_heartbeat(Path(src))))  # complete before it takes the real name
        real_replace(src, dst)

    monkeypatch.setattr(hb_mod.os, "replace", spy)
    Heartbeat(path, clock=Clock().now, rss=lambda: 1.0).beat("home", None)
    (src, dst, rec) = seen[0]
    assert dst == path and src != path and rec is not None and rec.screen == "home"
    assert not src.exists() and read_heartbeat(path) == rec


def test_heartbeat_write_retries_a_locked_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "heartbeat.json"
    real_replace = os.replace
    fails = [2]

    def locked(src: str | Path, dst: str | Path) -> None:  # the watchdog had the file open for a moment
        if fails[0]:
            fails[0] -= 1
            raise PermissionError(13, "in use")
        real_replace(src, dst)

    monkeypatch.setattr(hb_mod.os, "replace", locked)
    Heartbeat(path, clock=Clock().now, rss=lambda: 1.0, sleep=lambda s: None).beat("home", None)
    assert read_heartbeat(path) is not None


def test_heartbeat_write_never_raises(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def always_locked(src: str | Path, dst: str | Path) -> None:
        raise PermissionError(13, "in use")

    monkeypatch.setattr(hb_mod.os, "replace", always_locked)
    lines: list[str] = []
    hb = Heartbeat(tmp_path / "hb.json", clock=Clock().now, rss=lambda: 1.0, sleep=lambda s: None, log=lines.append)
    hb.beat("home", None)  # the bot loop must not die of a heartbeat
    assert read_heartbeat(tmp_path / "hb.json") is None and lines


def test_read_heartbeat_missing_or_garbage(tmp_path: Path) -> None:
    assert read_heartbeat(tmp_path / "none.json") is None
    (tmp_path / "bad.json").write_text("{not json", encoding="utf-8")
    assert read_heartbeat(tmp_path / "bad.json") is None


def test_background_thread_never_moves_progress(tmp_path: Path) -> None:
    clk = Clock()
    paused = [False]
    path = tmp_path / "heartbeat.json"
    hb = Heartbeat(path, clock=clk.now, paused=lambda: paused[0], rss=lambda: 500.0)
    hb.beat("career_turn", 12)
    clk.t, paused[0] = 250.0, True
    hb.alive()  # what the thread does every beat_s
    rec = read_heartbeat(path)
    assert rec is not None and rec.progress_t == 100.0 and rec.alive_t == 250.0 and rec.paused
    assert rec.screen == "career_turn" and rec.turn == 12 and rec.rss_mb == 500.0


def test_background_thread_runs_until_stopped(tmp_path: Path) -> None:
    t0 = time.time()
    path = tmp_path / "heartbeat.json"
    hb = Heartbeat(path, rss=lambda: 1.0)
    hb.start(every_s=0.01)
    try:
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline:
            rec = read_heartbeat(path)
            if rec is not None and rec.alive_t > rec.progress_t:
                break
            time.sleep(0.01)
    finally:
        hb.stop()
    rec = read_heartbeat(path)
    assert rec is not None and rec.alive_t > rec.progress_t >= t0 - 1
    assert hb.running is False


def test_progress_before_the_first_beat_is_the_start_time(tmp_path: Path) -> None:
    clk = Clock(50.0)
    hb = Heartbeat(tmp_path / "hb.json", clock=clk.now, rss=lambda: 1.0)
    clk.t = 70.0
    hb.alive()
    rec = read_heartbeat(tmp_path / "hb.json")
    assert rec is not None and rec.progress_t == 50.0 and rec.alive_t == 70.0 and rec.screen == ""
