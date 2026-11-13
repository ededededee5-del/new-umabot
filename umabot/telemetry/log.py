"""Structured JSON logs, one folder per run (prompt §13)."""

from __future__ import annotations

import logging
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, TextIO
from uuid import uuid4

import structlog


@dataclass(frozen=True)
class RunContext:
    run_id: str
    dir: Path


def new_run(runs_dir: Path) -> RunContext:
    run_id = uuid4().hex[:8]
    d = Path(runs_dir) / f"{datetime.now():%Y%m%d-%H%M%S}-{run_id}"
    d.mkdir(parents=True, exist_ok=True)
    return RunContext(run_id, d)


class _Tee:
    def __init__(self, streams: list[TextIO]) -> None:
        self.streams = streams

    def write(self, s: str) -> int:
        for st in self.streams:
            st.write(s)
            st.flush()
        return len(s)

    def flush(self) -> None:
        for st in self.streams:
            st.flush()


def configure_logging(ctx: RunContext, console: bool = True) -> Any:
    """JSON lines to `<run dir>/log.jsonl` (and the console); every line carries the run id and a timestamp."""
    file = (ctx.dir / "log.jsonl").open("a", encoding="utf-8")
    streams: list[TextIO] = [file, sys.stdout] if console else [file]
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", key="ts"),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        logger_factory=structlog.PrintLoggerFactory(file=_Tee(streams)),  # type: ignore[arg-type]
        cache_logger_on_first_use=False,
    )
    return structlog.get_logger().bind(run_id=ctx.run_id)
