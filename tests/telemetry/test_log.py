import json
from pathlib import Path

from umabot.telemetry.log import configure_logging, new_run


def test_new_run_creates_a_dir(tmp_path: Path) -> None:
    ctx = new_run(tmp_path)
    assert ctx.dir.is_dir() and ctx.dir.parent == tmp_path and ctx.run_id in ctx.dir.name


def test_log_lines_are_json_with_run_id(tmp_path: Path) -> None:
    ctx = new_run(tmp_path)
    log = configure_logging(ctx, console=False)
    log.info("hello", a=1)
    lines = (ctx.dir / "log.jsonl").read_text(encoding="utf-8").splitlines()
    rec = json.loads(lines[-1])
    assert rec["event"] == "hello" and rec["a"] == 1 and rec["run_id"] == ctx.run_id and "ts" in rec
