"""M10: the desktop app drives the new bot (umabot run / umabot loop) through LoopBridge."""

from __future__ import annotations

import time
from pathlib import Path

from umabot.app.loop_bridge import LoopBridge, live_config


class FakeProc:
    def __init__(self, argv: list[str], lines: list[str]) -> None:
        self.argv = argv
        self.lines = list(lines)
        self.killed = False
        self.returncode: int | None = None

    def stdout_lines(self):  # what LoopBridge reads
        yield from self.lines
        self.returncode = 0

    def poll(self) -> int | None:
        return self.returncode

    def kill(self) -> None:
        self.killed = True
        self.returncode = -9


class Spawner:
    def __init__(self, lines: list[str]) -> None:
        self.lines = lines
        self.procs: list[FakeProc] = []

    def __call__(self, argv: list[str]) -> FakeProc:
        p = FakeProc(argv, self.lines)
        self.procs.append(p)
        return p


def bridge(tmp_path: Path, spawn: Spawner, live_allowed: bool = False) -> LoopBridge:
    cfg = tmp_path / "umabot.yaml"
    cfg.write_text("safety:\n  dry_run: true\ninput:\n  frame_wait_s: 3.0\n", encoding="utf-8")
    live = tmp_path / "app_live.yaml"
    if live_allowed:
        live_config(cfg, live)
    return LoopBridge(lambda: "[Gilded Shrine to Glory] Kitasan Black", cfg, live, spawn=spawn)


def drain(b: LoopBridge, until: str = "stopped", timeout: float = 5.0) -> list:
    out: list = []
    t0 = time.time()
    while time.time() - t0 < timeout:
        out += b.poll()
        if any(e.kind == until for e in out):
            return out
        time.sleep(0.02)
    return out


def test_start_is_a_shadow_run_with_no_input(tmp_path: Path) -> None:
    s = Spawner(["bot: do train (on career_turn)", "bot: turn 12: train done"])
    b = bridge(tmp_path, s)
    assert b.start() and not b.live_session
    events = drain(b)
    argv = s.procs[0].argv
    assert "run" in argv and "--live" not in argv and "loop" not in argv  # shadow: decides, never clicks
    assert any(e.kind == "screen" and e.text == "career_turn" for e in events)
    assert any(e.kind == "log" and "turn 12" in e.text for e in events)


def test_go_live_needs_the_permission(tmp_path: Path) -> None:
    b = bridge(tmp_path, Spawner([]))
    b.start()
    ok, msg = b.go_live()
    assert not ok and "Safety" in msg and not b.live_session


def test_go_live_runs_the_career_loop_with_the_live_config(tmp_path: Path) -> None:
    s = Spawner(["loop: a new career (finished 0)"])
    b = bridge(tmp_path, s, live_allowed=True)
    b.start()
    ok, _ = b.go_live()
    assert ok and b.live_session
    argv = s.procs[-1].argv
    assert "loop" in argv and str(tmp_path / "app_live.yaml") in argv
    assert s.procs[0].killed  # the shadow run made way


def test_the_live_config_is_the_owner_config_with_live_clicks_and_the_plugin(tmp_path: Path) -> None:
    src = tmp_path / "umabot.yaml"
    src.write_text("safety:\n  dry_run: true\ninput:\n  frame_wait_s: 3.0\n", encoding="utf-8")
    out = tmp_path / "live.yaml"
    live_config(src, out)
    import yaml

    d = yaml.safe_load(out.read_text(encoding="utf-8"))
    assert d["safety"]["dry_run"] is False and d["input"]["backend"] == "plugin"
    assert yaml.safe_load(src.read_text(encoding="utf-8"))["safety"]["dry_run"] is True  # the owner's file untouched


def test_stop_ends_the_process(tmp_path: Path) -> None:
    s = Spawner(["x"] * 3)
    b = bridge(tmp_path, s)
    b.start()
    b.stop()
    assert s.procs[0].killed and not b.live_session


# --- a trainee rotation (umabot loop --trainee A --trainee B ...; 5329472) ----------------------------------------

KITA, MARU = "[Gilded Shrine to Glory] Kitasan Black", "[Hot☆Summer Night] Maruzensky"


def rotation_bridge(tmp_path: Path, spawn: Spawner) -> LoopBridge:
    cfg = tmp_path / "umabot.yaml"
    cfg.write_text("safety:\n  dry_run: true\n", encoding="utf-8")
    live = live_config(cfg, tmp_path / "app_live.yaml")
    return LoopBridge(lambda: [KITA, MARU], cfg, live, spawn=spawn)


def test_go_live_gives_the_loop_every_card_of_a_rotation(tmp_path: Path) -> None:
    s = Spawner(["loop: a new career (finished 0)"])
    b = rotation_bridge(tmp_path, s)
    b.start()
    ok, _ = b.go_live()
    argv = s.procs[-1].argv
    assert ok and argv.count("--trainee") == 2
    assert argv[argv.index("--trainee") + 1] == KITA and argv[len(argv) - argv[::-1].index("--trainee")] == MARU


def test_the_shadow_run_of_a_rotation_watches_with_its_first_card(tmp_path: Path) -> None:
    s = Spawner(["bot: do x (on career_turn)"])
    b = rotation_bridge(tmp_path, s)
    b.start()
    argv = s.procs[0].argv
    assert "run" in argv and argv.count("--trainee") == 1 and argv[argv.index("--trainee") + 1] == KITA


def test_an_empty_rotation_refuses_to_start(tmp_path: Path) -> None:
    s = Spawner([])
    cfg = tmp_path / "umabot.yaml"
    cfg.write_text("safety:\n  dry_run: true\n", encoding="utf-8")
    b = LoopBridge(lambda: [], cfg, tmp_path / "app_live.yaml", spawn=s)
    assert not b.start() and s.procs == []


def test_start_uses_the_dry_config(tmp_path: Path) -> None:
    spawn = Spawner(["x"])
    cfg = tmp_path / "umabot.yaml"
    cfg.write_text("safety:\n  dry_run: true\n", encoding="utf-8")
    b = LoopBridge(lambda: "[Gilded Shrine to Glory] Kitasan Black", cfg, tmp_path / "app_live.yaml",
                   spawn=spawn, dry=tmp_path / "app_dry.yaml")
    assert b.start()
    drain(b)
    argv = spawn.procs[0].argv
    assert argv[argv.index("--config") + 1].endswith("app_dry.yaml")
