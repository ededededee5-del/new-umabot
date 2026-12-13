"""The morning digest (E10): what the night's runs did, from the run DB only (read-only), as one notification.

`umabot digest --hours 12 --send` builds it; the owner can schedule it (Windows Task Scheduler) for the morning. It
lists the careers that ended in the window with their summary lines (rank, rating, minutes, SP left), the pauses with
their reasons, the game restarts, and the blind event picks (E7).

A blind event pick (E7) is an event choice the policy couldn't read and took choice 1 for (policy/flows/event.py, rule
`EVENT-DEFAULT`): kept, but never silent. `blind_picks` counts them for a career or since a time, for the loop's career
line, the digest and the app's Problems tab.
"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from collections.abc import Callable
from pathlib import Path

from umabot.telemetry.rundb import read_only_uri

BLIND_RULE = "EVENT-DEFAULT"  # policy/events/chooser.py DEFAULT_RULE: the top choice when the effects can't be read


def blind_picks(db: Path, career: str | None = None, since_t: float | None = None) -> int:
    """How many blind event picks the run DB holds for `career` and/or since `since_t` (0 when there is no DB)."""
    if not db.exists():
        return 0
    sql = "SELECT COUNT(*) FROM decisions WHERE layer = 'default' AND rules_json LIKE ?"
    args: list[object] = [f'%"{BLIND_RULE}"%']
    if career is not None:
        sql += " AND career_id = ?"
        args.append(career)
    if since_t is not None:
        sql += " AND t >= ?"
        args.append(since_t)
    con = sqlite3.connect(read_only_uri(db), uri=True)
    try:
        return int(con.execute(sql, args).fetchone()[0])
    finally:
        con.close()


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
    blind = blind_picks(db, since_t=since_t)
    if blind:
        out.append(_plural(blind, "blind event pick") + " (an event the bot couldn't read: choice 1)")
    return "\n".join(out)
