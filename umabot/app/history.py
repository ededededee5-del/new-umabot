"""Career history and rating trend for the History tab: pure functions over the run DB, read-only.

A finished career = a `careers` row with `ended` set. Its trainee, scenario, skills and last stats come from the latest
`memory` row (CareerMemory JSON); rank, rating and the final stats from `memory.final` (the Career Rank screen). A
career without a read rank screen still lists, with rank and rating None (never 0).
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from statistics import mean

BANDS = {"S": 14500, "S+": 15900}  # rating where a rank band starts (reference lines in the chart)
S_RATING = BANDS["S"]
ROLL = 10  # careers in the rolling mean
STATS = ("speed", "stamina", "power", "guts", "wit")

_SQL = (
    "SELECT c.career_id, c.started, c.ended, c.note, "
    "(SELECT m.data_json FROM memory m WHERE m.career_id = c.career_id ORDER BY m.rowid DESC LIMIT 1) "
    "FROM careers c WHERE c.ended IS NOT NULL AND c.note != 'shadow' ORDER BY c.ended DESC, c.rowid DESC"
)


def _row(career_id: str, started: float, ended: float, note: str, memory_json: str | None) -> dict:
    try:
        mem = json.loads(memory_json) if memory_json else {}
    except ValueError:
        mem = {}
    if not isinstance(mem, dict):
        mem = {}
    final = mem.get("final") if isinstance(mem.get("final"), dict) else None
    last = mem.get("last_state") if isinstance(mem.get("last_state"), dict) else {}
    stats = (final or {}).get("stats") or last.get("stats") or {}
    goal = mem.get("goal") if isinstance(mem.get("goal"), dict) else {}
    return {
        "career_id": career_id,
        "ended": ended,
        "started": started,
        "trainee": mem.get("trainee"),
        "scenario": mem.get("scenario"),
        "rank": final["rank"] if final else None,
        "rating": final["rating"] if final else None,
        "stats": {k: stats[k] for k in STATS if k in stats},
        "skills": len(mem.get("skills_bought") or []),
        "songs": mem.get("songs_learned"),
        "fans": last.get("fans") if last.get("fans") is not None else mem.get("fans"),
        "minutes": round(max(0.0, ended - started) / 60.0, 1),
        "turns": mem.get("turn"),
        # a career that reached the Career Rank screen is complete; one that ended without it is unfinished
        "result": "complete" if final else "unfinished",
        "goal": goal.get("race") or ("fans" if goal else None),  # the last goal seen
        "note": note,
    }


def history(db_path: Path | str) -> list[dict]:
    """Finished careers, newest first. A missing, empty or unreadable DB gives []."""
    path = Path(db_path)
    if not path.exists():
        return []
    try:
        con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=2.0)
    except sqlite3.Error:
        return []
    try:
        return [_row(*r) for r in con.execute(_SQL)]
    except sqlite3.Error:
        return []
    finally:
        con.close()


def rolling_mean(values: list[float], window: int = ROLL) -> list[float]:
    return [mean(values[max(0, i - window + 1) : i + 1]) for i in range(len(values))]


def rating_trend(rows: list[dict], trainee: str | None = None) -> dict:
    """Chart points (oldest first, only careers with a read rating) plus a rolling mean and per-trainee summaries.
    `rows` is `history()` output; `trainee` filters the points (the summary always lists every trainee)."""
    rated = [r for r in reversed(rows) if r.get("rating") is not None]
    by: dict[str, list[int]] = {}
    for r in rated:
        by.setdefault(r["trainee"] or "Unknown", []).append(r["rating"])
    summary = [
        {
            "trainee": name,
            "careers": len(v),
            "mean": round(mean(v)),
            "best": max(v),
            "s_rate": round(sum(1 for x in v if x >= S_RATING) / len(v), 3),
        }
        for name, v in sorted(by.items())
    ]
    pts = [r for r in rated if trainee is None or (r["trainee"] or "Unknown") == trainee]
    ratings = [r["rating"] for r in pts]
    roll = rolling_mean(ratings)
    return {
        "points": [
            {
                "n": i + 1,
                "career_id": r["career_id"],
                "ended": r["ended"],
                "trainee": r["trainee"],
                "rating": r["rating"],
                "rank": r["rank"],
                "mean": round(roll[i], 1),
            }
            for i, r in enumerate(pts)
        ],
        "bands": BANDS,
        "window": ROLL,
        "summary": summary,
        "trainees": [s["trainee"] for s in summary],
    }
