"""Test helper for tests/supervisor/test_watchdog.py: beat twice, then hang (no more progress).

Run as `python -m tests.supervisor.hang_child <heartbeat path>` from the repository root.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

from umabot.supervisor.heartbeat import Heartbeat


def main(path: str) -> None:
    hb = Heartbeat(Path(path), rss=lambda: 1.0)
    hb.beat("career_turn", 1, "first")
    hb.beat("career_turn", 1, "second")
    time.sleep(60)  # hung: the watchdog must kill this long before it wakes


if __name__ == "__main__":
    main(sys.argv[1])
