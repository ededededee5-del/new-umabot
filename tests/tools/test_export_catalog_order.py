"""tools/export_catalog.py: the catalog a new one is diffed against (M5 review minor)."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import export_catalog  # noqa: E402


def test_the_latest_catalog_is_the_newest_written_not_the_last_by_name(tmp_path: Path) -> None:
    # two data versions on one day: the folder names order by hash, which says nothing about which came first
    newer, older = tmp_path / "2026-11-19-0aaaaaaa", tmp_path / "2026-11-19-fbbbbbbb"
    for i, folder in enumerate((older, newer)):
        folder.mkdir()
        cat = folder / "catalog.json"
        cat.write_text("{}", encoding="utf-8")
        os.utime(cat, (1_000_000 + i * 60, 1_000_000 + i * 60))
    assert export_catalog.latest([older, newer]) == newer
    assert export_catalog.latest([]) is None


def test_the_write_time_kept_in_meta_wins_over_file_times(tmp_path: Path) -> None:
    # a git checkout sets every catalog.json's mtime to the checkout time: the order must come from what was recorded
    newer, older = tmp_path / "2026-12-07-0aaaaaaa", tmp_path / "2026-12-07-fbbbbbbb"
    for folder, written in ((older, 1_000.0), (newer, 2_000.0)):
        folder.mkdir()
        (folder / "catalog.json").write_text("{}", encoding="utf-8")
        (folder / "meta.json").write_text(f'{{"written": {written}}}', encoding="utf-8")
        os.utime(folder / "catalog.json", (5_000_000, 5_000_000))  # the same checkout time on both
    assert export_catalog.latest([older, newer]) == newer
    assert export_catalog.latest([newer, older]) == newer


def test_a_new_catalog_records_its_write_time_and_source(tmp_path: Path) -> None:
    import json
    import sqlite3

    mdb = tmp_path / "master.mdb"
    con = sqlite3.connect(mdb)
    con.execute('CREATE TABLE text_data (category INTEGER, "index" INTEGER, text TEXT)')
    con.execute("INSERT INTO text_data VALUES (4, 100101, '[Special Dreamer] Special Week')")
    con.commit()
    con.close()
    folder = export_catalog.main(mdb, tmp_path / "catalog")
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    assert isinstance(meta["written"], float) and meta["sha256"].startswith(folder.name[-8:])
