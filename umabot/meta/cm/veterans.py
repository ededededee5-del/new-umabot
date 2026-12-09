"""Finished careers (veterans) from the run DB, read from a copy, read-only.

A veteran is the last `memory` row of a career whose memory says `finished` and has its `final` block (the Career
Rank screen's read: rank, rating, stats) and `skills_bought`. The bot writes the run DB in WAL mode while it plays,
so `copy_db` copies the database with its `-wal` and `-shm` files to a temporary folder first; the live file is never
opened.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import tempfile
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from umabot.meta.cm.plan import STATS


class Veteran(BaseModel):
    model_config = ConfigDict(frozen=True)

    career_id: str
    trainee: str  # card name, as the career's memory records it
    rank: str
    rating: int
    stats: dict[str, int]
    skills: tuple[str, ...]
    ended: float | None  # careers.ended (epoch s), None if the career row was never closed
    # CM23 C3: recorded from the packets (memory `aptitudes`, `legacy_ids`); None for careers before the recording
    aptitudes: dict[str, str] | None = None
    legacy_ids: tuple[int, int] | None = None


@contextmanager
def copy_db(path: Path) -> Generator[Path]:
    """A temporary copy of the run DB (with its WAL), removed afterwards."""
    if not path.is_file():
        raise FileNotFoundError(path)
    with tempfile.TemporaryDirectory(prefix="umabot-cm-") as tmp:
        dst = Path(tmp) / path.name
        for suffix in ("", "-wal", "-shm"):
            src = path.with_name(path.name + suffix)
            if src.is_file():
                shutil.copy2(src, dst.with_name(dst.name + suffix))
        yield dst


def _connect_ro(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)


def _read(path: Path) -> list[Veteran]:
    con = _connect_ro(path)
    try:
        rows = con.execute(
            "SELECT m.career_id, m.data_json, c.ended FROM memory m LEFT JOIN careers c USING (career_id) "
            "WHERE m.rowid = (SELECT MAX(rowid) FROM memory WHERE career_id = m.career_id) ORDER BY m.t"
        ).fetchall()
    finally:
        con.close()
    out = []
    for career_id, data_json, ended in rows:
        d = json.loads(data_json)
        final = d.get("final")
        if not d.get("finished") or not isinstance(final, dict) or not d.get("trainee"):
            continue
        stats = final.get("stats") or {}
        if set(stats) != set(STATS):
            continue  # a career rank read without all five stats is no basis for a team
        out.append(
            Veteran(
                career_id=career_id,
                trainee=d["trainee"],
                rank=str(final.get("rank", "")),
                rating=int(final.get("rating") or 0),
                stats={k: int(v) for k, v in stats.items()},
                skills=tuple(d.get("skills_bought") or ()),
                ended=ended,
                aptitudes=_aptitudes(d.get("aptitudes")),
                legacy_ids=_ids(d.get("legacy_ids")),
            )
        )
    return out


def _aptitudes(v: object) -> dict[str, str] | None:
    return {str(k): str(g) for k, g in v.items()} if isinstance(v, dict) and v else None


def _ids(v: object) -> tuple[int, int] | None:
    if isinstance(v, list) and len(v) == 2 and all(isinstance(x, int) for x in v):
        return (v[0], v[1])
    return None


def load_veterans(path: Path, copy: bool = True) -> list[Veteran]:
    """Every finished career in the run DB at `path`, oldest first. `copy=False` reads `path` itself (already a
    copy)."""
    if not copy:
        return _read(path)
    with copy_db(path) as c:
        return _read(c)
