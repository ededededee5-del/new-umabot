"""Exit codes of the bot process, as the watchdog reads them (plan M3, call 6)."""

from __future__ import annotations

from enum import IntEnum


class ExitCode(IntEnum):
    OK = 0  # finished what it was asked to do
    CRASH = 1  # an unexpected error
    PAUSED = 3  # paused and notified: needs the owner (`umabot run --resume` continues)
    OWNER = 4  # the owner moved the mouse or took focus
    STOPPED = 5  # the stop key


# Exits the watchdog never restarts: only a crash or a hang is the watchdog's business.
NO_RESTART = frozenset({ExitCode.OK, ExitCode.PAUSED, ExitCode.OWNER, ExitCode.STOPPED})
