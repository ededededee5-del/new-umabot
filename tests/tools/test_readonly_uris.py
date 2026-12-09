"""master.mdb copies are opened read-only through `Path.as_uri()` (D3, M5 review minor).

A URI built as f"file:{path.as_posix()}?mode=ro" (or from a raw Windows path) is cut at a '#' in a folder name: SQLite
reads the rest as a fragment, the `?mode=ro` is lost and the copy opens writable. Every tool that opens master.mdb goes
through `umabot.telemetry.rundb.read_only_uri` instead.
"""

from __future__ import annotations

import re
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import export_grand_concert  # noqa: E402
import export_roster  # noqa: E402


def _db(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "master.mdb"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE t (x INTEGER)")
    con.commit()
    con.close()
    return path


def _is_read_only(con: sqlite3.Connection) -> bool:
    try:
        con.execute("INSERT INTO t VALUES (1)")
    except sqlite3.OperationalError as e:
        return "readonly" in str(e)
    return False


def test_export_roster_opens_its_copy_read_only_in_a_folder_with_a_hash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    src = _db(tmp_path / "src")
    temp = tmp_path / "temp #1"
    temp.mkdir()
    monkeypatch.setattr(export_roster.tempfile, "gettempdir", lambda: str(temp))
    con = export_roster.open_copy(src)
    try:
        assert _is_read_only(con)
    finally:
        con.close()


def test_export_grand_concert_opens_a_copy_read_only_in_a_folder_with_a_hash(tmp_path: Path) -> None:
    con = export_grand_concert.open_readonly(_db(tmp_path / "copies #2"))
    try:
        assert _is_read_only(con)
    finally:
        con.close()


def test_no_tool_builds_a_read_only_uri_by_hand() -> None:
    # f"file:{...}?mode=ro" is the shape that loses mode=ro on a '#'; read_only_uri is the one way in
    by_hand = re.compile(r"""f["']file:\{[^}]*\}\?mode=ro""")
    offenders = [
        f"{p.relative_to(ROOT).as_posix()}:{n}"
        for folder in ("tools", "umabot")
        for p in (ROOT / folder).rglob("*.py")
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
        if by_hand.search(line)
    ]
    assert offenders == []
