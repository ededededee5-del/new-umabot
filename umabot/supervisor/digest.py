"""The morning digest (E10): what the night's runs did, from the run DB only (read-only), as one notification.

`umabot digest --hours 12 --send` builds it; the owner can schedule it (Windows Task Scheduler) for the morning. It
lists the careers that ended in the window with their summary lines (rank, rating, minutes, SP left), the pauses with
their reasons, the game restarts, and the blind event picks (E7).
"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from collections.abc import Callable
from pathlib import Path

from umabot.telemetry.rundb import read_only_uri


def default_summaries(db: Path) -> Callable[[list[str]], list[str]]:
    """Summary lines per career id (telemetry/career_report.py); a career that can't be summarised says so."""

    def lines(ids: list[str]) -> list[str]:
        from umabot.telemetry.career_report import career_summary, summary_line

        out: list[str] = []
        for cid in ids:
            try:
                out.append(summary_line(career_summary(db, cid)))
            except Exception as e:  # a report, never fatal
                out.append(f"career {cid}: no summary ({e!r})")
        return out

    return lines


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def night_digest(
    db: Path, *, since_t: float, now: float, summaries: Callable[[list[str]], list[str]] | None = None
) -> str:
    """The digest text for events and careers between since_t and now (run DB wall time)."""
    con = sqlite3.connect(read_only_uri(db), uri=True)
    try:
        careers = [
            str(r[0])
            for r in con.execute(
                "SELECT career_id FROM careers WHERE ended IS NOT NULL AND ended >= ? AND ended <= ? ORDER BY ended",
                (since_t, now),
            ).fetchall()
        ]
        events = con.execute(
            "SELECT kind, data_json FROM events WHERE t >= ? AND t <= ? ORDER BY t", (since_t, now)
        ).fetchall()
    finally:
        con.close()
    kinds = Counter(str(k) for k, _ in events)
    pauses: list[str] = []
    for kind, raw in events:
        if kind != "pause":
            continue
        try:
            reason = str(json.loads(raw).get("reason", ""))
        except ValueError:
            reason = "?"
        pauses.append(reason[:160])
    hours = (now - since_t) / 3600
    out = [
        f"Umabot, last {hours:.0f} h: "
        + (_plural(len(careers), "career") + " finished" if careers else "no careers finished")
    ]
    if careers:
        out += [f"- {line}" for line in (summaries or default_summaries(db))(careers)]
    out.append(_plural(kinds["restart"], "game restart"))
    if pauses:
        out.append(_plural(len(pauses), "pause") + ":")
        out += [f"- {p}" for p in pauses[-5:]]
    else:
        out.append("no pauses")
    if kinds["blind_pick"]:
        out.append(_plural(kinds["blind_pick"], "blind event pick") + " (an event the bot couldn't read: choice 1)")
    return "\n".join(out)
