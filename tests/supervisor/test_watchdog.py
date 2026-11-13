import os
import sys
import time
from pathlib import Path

import pytest

from umabot.core.config import WatchdogConfig
from umabot.supervisor import watchdog as wd_mod
from umabot.supervisor.codes import NO_RESTART, ExitCode
from umabot.supervisor.heartbeat import HeartbeatRecord, read_heartbeat
from umabot.supervisor.notify import Level
from umabot.supervisor.watchdog import Child, ProcessChild, Watchdog, direct_children, spawn_process

ROOT = Path(__file__).resolve().parents[2]
NO_GRACE = WatchdogConfig(startup_grace_s=0)


class Clock:
    def __init__(self) -> None:
        self.t = 1000.0

    def now(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:
        self.t += s


class Notes:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, Level]] = []

    def notify(self, title: str, body: str, level: Level) -> None:
        self.calls.append((title, body, level))


def write_beat(
    path: Path, pid: int, progress_t: float, alive_t: float, paused: bool = False, rss: float = 300.0, ppid: int = 1
) -> None:
    rec = HeartbeatRecord(
        pid=pid,
        ppid=ppid,
        progress_t=progress_t,
        alive_t=alive_t,
        screen="career_turn",
        turn=5,
        paused=paused,
        rss_mb=rss,
        note="",
    )
    path.write_text(rec.model_dump_json(), encoding="utf-8")


class FakeChild:
    """Exits with `code` once the clock reaches `exit_t`; when `beats`, writes a fresh heartbeat on every poll."""

    def __init__(
        self, pid: int, clk: Clock, hb: Path, code: int | None, life_s: float, beats: bool, launcher: bool = False
    ) -> None:
        self.pid = pid
        self.launcher = launcher  # like a venv's python.exe: the bot that beats is this process's child
        self.clk = clk
        self.hb = hb
        self.code = code
        self.exit_t = clk.t + life_s
        self.beats = beats
        self.killed = False

    def poll(self) -> int | None:
        if self.killed:
            return 1  # TerminateProcess
        if self.code is not None and self.clk.t >= self.exit_t:
            return self.code
        if self.beats and self.launcher:
            write_beat(self.hb, self.pid + 1000, self.clk.t, self.clk.t, ppid=self.pid)
        elif self.beats:
            write_beat(self.hb, self.pid, self.clk.t, self.clk.t)
        return None

    def kill(self) -> None:
        self.killed = True


class Rig:
    """Children are made from a script of (exit code or None, life in s, beats); spawn records the resume flag."""

    def __init__(
        self,
        tmp_path: Path,
        script: list[tuple[int | None, float, bool]],
        cfg: WatchdogConfig,
        launcher: bool = False,
        alive: bool = False,
    ) -> None:
        self.launcher = launcher
        self.clk = Clock()
        self.hb = tmp_path / "heartbeat.json"
        self.script = list(script)
        self.spawned: list[bool] = []
        self.spawn_t: list[float] = []
        self.children: list[FakeChild] = []
        self.notes = Notes()
        self.lines: list[str] = []
        self.wd = Watchdog(
            self.spawn,
            self.hb,
            cfg,
            self.notes,
            clock=self.clk.now,
            sleep=self.clk.sleep,
            log=self.lines.append,
            alive=lambda pid: alive,  # is a killed bot's own pid still running? (fake: never a real pid)
        )

    def spawn(self, resume: bool) -> Child:
        self.spawned.append(resume)
        self.spawn_t.append(self.clk.t)
        code, life, beats = self.script.pop(0)
        c = FakeChild(100 + len(self.children), self.clk, self.hb, code, life, beats, self.launcher)
        self.children.append(c)
        return c


def test_exit_codes() -> None:
    assert [int(c) for c in ExitCode] == [0, 1, 3, 4, 5]
    assert {ExitCode.OK, ExitCode.PAUSED, ExitCode.OWNER, ExitCode.STOPPED} == NO_RESTART


def test_watchdog_returns_paused_without_restart(tmp_path: Path) -> None:  # Review Focus 4: child exits 3
    rig = Rig(tmp_path, [(3, 10, True)], WatchdogConfig())
    assert rig.wd.run() == ExitCode.PAUSED and rig.spawned == [False] and rig.notes.calls == []


@pytest.mark.parametrize("code", [ExitCode.OK, ExitCode.OWNER, ExitCode.STOPPED])
def test_watchdog_never_restarts_a_deliberate_exit(tmp_path: Path, code: ExitCode) -> None:
    rig = Rig(tmp_path, [(int(code), 10, True)], WatchdogConfig())
    assert rig.wd.run() == code and rig.spawned == [False]


def test_watchdog_restarts_crash_with_resume(tmp_path: Path) -> None:
    rig = Rig(tmp_path, [(1, 10, True), (0, 10, True)], WatchdogConfig())
    assert rig.wd.run() == ExitCode.OK and rig.spawned == [False, True]
    assert [n[2] for n in rig.notes.calls] == ["warning"] and "code 1" in rig.notes.calls[0][1]


def test_watchdog_kills_hung_child(tmp_path: Path) -> None:  # progress_t 91 s old, not paused
    rig = Rig(tmp_path, [(None, 0, False), (0, 10, True)], NO_GRACE)
    write_beat(rig.hb, 100, progress_t=rig.clk.t - 86, alive_t=rig.clk.t)  # 91 s old at the first check (5 s)
    assert rig.wd.run() == ExitCode.OK
    assert rig.children[0].killed and rig.spawned[:2] == [False, True]
    assert "progress" in rig.notes.calls[0][1]


def test_watchdog_leaves_an_owner_pause_alone(tmp_path: Path) -> None:  # progress_t old, paused=True
    rig = Rig(tmp_path, [(0, 30, False)], NO_GRACE)
    write_beat(rig.hb, 100, progress_t=rig.clk.t - 500, alive_t=rig.clk.t, paused=True)
    assert rig.wd.run() == ExitCode.OK
    assert not rig.children[0].killed and rig.spawned == [False]


def test_stale_pause_flag_is_not_trusted(tmp_path: Path) -> None:  # the whole process froze while paused
    rig = Rig(tmp_path, [(None, 0, False), (0, 10, True)], NO_GRACE)
    write_beat(rig.hb, 100, progress_t=rig.clk.t - 500, alive_t=rig.clk.t - 200, paused=True)
    rig.wd.run()
    assert rig.children[0].killed


def test_watchdog_kills_on_memory(tmp_path: Path) -> None:
    rig = Rig(tmp_path, [(None, 0, False), (0, 10, True)], WatchdogConfig())
    write_beat(rig.hb, 100, progress_t=rig.clk.t + 1, alive_t=rig.clk.t + 1, rss=1600.0)  # fresh, but 1600 MB
    assert rig.wd.run() == ExitCode.OK
    assert rig.children[0].killed and "1600" in rig.notes.calls[0][1]


def test_startup_grace_protects_a_slow_start(tmp_path: Path) -> None:
    rig = Rig(tmp_path, [(0, 110, False)], WatchdogConfig(startup_grace_s=120))  # no beat for 110 s > hang_s
    assert rig.wd.run() == ExitCode.OK and not rig.children[0].killed


def test_child_that_never_beats_is_killed(tmp_path: Path) -> None:
    rig = Rig(tmp_path, [(None, 0, False), (0, 10, True)], WatchdogConfig())
    write_beat(rig.hb, 999, progress_t=rig.clk.t, alive_t=rig.clk.t)  # an older bot's record: not this child's
    rig.wd.run()
    assert rig.children[0].killed
    assert 90 < rig.spawn_t[1] - rig.spawn_t[0] <= 95  # counted from its start: hang_s, then the next check


def test_beats_from_the_childs_own_child_count(tmp_path: Path) -> None:  # the venv launcher case
    rig = Rig(tmp_path, [(0, 200, True)], WatchdogConfig(), launcher=True)
    assert rig.wd.run() == ExitCode.OK and not rig.children[0].killed


def test_one_unreadable_heartbeat_does_not_kill_a_healthy_bot(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rig = Rig(tmp_path, [(0, 300, True)], WatchdogConfig())
    real_read = wd_mod.read_heartbeat
    reads = [0]

    def flaky(path: Path) -> HeartbeatRecord | None:  # the file was being replaced at that moment (Windows)
        reads[0] += 1
        return None if reads[0] == 40 else real_read(path)  # read 40 is at 200 s, well past grace + hang_s

    monkeypatch.setattr(wd_mod, "read_heartbeat", flaky)
    assert rig.wd.run() == ExitCode.OK and not rig.children[0].killed and reads[0] > 40


class Proc:
    def __init__(self, pid: int = 123, code: int | None = None) -> None:
        self.pid = pid
        self.code = code
        self.killed = False

    def poll(self) -> int | None:
        return self.code

    def kill(self) -> None:
        self.killed = True


def test_process_child_kills_the_launchers_interpreter_then_the_launcher() -> None:
    ended: list[int] = []
    asked: list[int] = []
    proc = Proc()

    def children(pid: int) -> list[int]:
        asked.append(pid)
        return [555]

    ProcessChild(proc, end_pid=ended.append, children=children).kill()  # type: ignore[arg-type]
    assert asked == [123] and ended == [555] and proc.killed  # one level only: never Steam or the game below it


def test_process_child_leaves_children_alone_once_the_launcher_is_gone() -> None:  # its pid may be reused
    ended: list[int] = []
    proc = Proc(code=1)
    ProcessChild(proc, end_pid=ended.append, children=lambda pid: [555]).kill()  # type: ignore[arg-type]
    assert ended == [] and proc.killed


def test_watchdog_pauses_when_the_hung_bot_survives_the_kill(tmp_path: Path) -> None:  # never two bots at once
    rig = Rig(tmp_path, [(None, 0, False), (0, 10, True)], NO_GRACE, alive=True)
    write_beat(rig.hb, 1100, progress_t=rig.clk.t - 200, alive_t=rig.clk.t - 200, ppid=100)
    assert rig.wd.run() == ExitCode.PAUSED and rig.spawned == [False] and rig.children[0].killed
    assert rig.notes.calls[-1][2] == "pause" and "1100" in rig.notes.calls[-1][1]


def test_direct_children_finds_a_venv_interpreter() -> None:  # real processes: the launcher and its python
    p = spawn_process([sys.executable, "-c", "import time; time.sleep(20)"])
    try:
        deadline = time.monotonic() + 10
        kids: list[int] = []
        while time.monotonic() < deadline and not kids:
            kids = direct_children(p.pid)
            time.sleep(0.05)
        assert kids, "the venv launcher should run the interpreter as its child"
        assert os.getpid() not in kids and p.pid not in kids
        p.kill()
        assert p.poll() is not None or gone(p.pid)
        assert all(gone(k) for k in kids)
    finally:
        if p.poll() is None:
            p.kill()


def gone(pid: int, wait_s: float = 3.0) -> bool:
    """True when process `pid` has exited (or never existed) within wait_s."""
    import ctypes

    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
    if not h:
        return True
    try:
        return int(k32.WaitForSingleObject(h, int(wait_s * 1000))) == 0
    finally:
        k32.CloseHandle(h)


def test_watchdog_gives_up_after_three_restarts_in_an_hour(tmp_path: Path) -> None:
    rig = Rig(tmp_path, [(1, 10, True)] * 4, WatchdogConfig())
    assert rig.wd.run() == ExitCode.PAUSED and len(rig.spawned) == 4 and rig.notes.calls[-1][2] == "pause"
    assert [n[2] for n in rig.notes.calls] == ["warning", "warning", "warning", "pause"]


def test_restarts_older_than_the_window_do_not_count(tmp_path: Path) -> None:
    rig = Rig(tmp_path, [(1, 1300, True)] * 5 + [(0, 10, True)], WatchdogConfig())
    assert rig.wd.run() == ExitCode.OK and len(rig.spawned) == 6


def test_watchdog_real_child_hang(tmp_path: Path) -> None:
    hb = tmp_path / "heartbeat.json"
    procs: list[ProcessChild] = []
    t_restart: list[float] = []

    class Exits3:
        pid = 1

        def poll(self) -> int | None:
            return 3

        def kill(self) -> None:
            pass

    def spawn(resume: bool) -> Child:
        if resume:
            t_restart.append(time.monotonic())
            return Exits3()
        p = spawn_process([sys.executable, "-m", "tests.supervisor.hang_child", str(hb)], cwd=ROOT)
        procs.append(p)
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:  # Python's start-up isn't what is measured: wait for its beats
            rec = read_heartbeat(hb)
            if rec is not None and p.pid in (rec.pid, rec.ppid) and rec.note == "second":
                break
            time.sleep(0.02)
        t_started.append(time.monotonic())
        return p

    t_started: list[float] = []
    cfg = WatchdogConfig(hang_s=0.5, check_s=0.1, beat_s=0.1, startup_grace_s=0)
    try:
        code = Watchdog(spawn, hb, cfg, Notes(), log=lambda s: None).run()
    finally:
        for p in procs:
            if p.poll() is None:
                p.kill()
    assert code == ExitCode.PAUSED and procs[0].poll() is not None
    assert t_restart[0] - t_started[0] < 2.0
    rec = read_heartbeat(hb)
    assert rec is not None and procs[0].pid in (rec.pid, rec.ppid) and rec.pid != os.getpid()
    assert gone(rec.pid)  # the hung bot itself, not just a launcher in front of it
