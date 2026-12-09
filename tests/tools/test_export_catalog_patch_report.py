"""D2: export_catalog's diff.md is the patch-day report: name changes, table shape changes, and the new items the
bot's data doesn't cover yet with the default the bot falls back to."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import export_catalog  # noqa: E402


def _mdb(path: Path, names: list[tuple[int, int, str]], extra_table: bool) -> Path:
    con = sqlite3.connect(path)
    con.execute('CREATE TABLE text_data (category INTEGER, "index" INTEGER, text TEXT)')
    con.executemany("INSERT INTO text_data VALUES (?, ?, ?)", names)
    if extra_table:
        con.execute("CREATE TABLE single_mode_gm_data (id INTEGER)")
    con.commit()
    con.close()
    return path


def test_the_second_version_reports_names_tables_and_uncovered_new_items(tmp_path: Path) -> None:
    out = tmp_path / "catalog"
    old = [(4, 100101, "[Special Dreamer] Special Week"), (47, 200362, "Straightaway Adept")]
    export_catalog.main(_mdb(tmp_path / "a.mdb", old, extra_table=False), out, root=tmp_path)
    new = [*old, (4, 110201, "[Turbo Booster] Twin Turbo"), (47, 210999, "Brand New Gold")]
    folder = export_catalog.main(_mdb(tmp_path / "b.mdb", new, extra_table=True), out, root=tmp_path)
    report = (folder / "diff.md").read_text(encoding="utf-8")
    assert "## trainees: added (1)" in report and "110201 [Turbo Booster] Twin Turbo" in report
    assert "## Tables" in report and "single_mode_gm_data (0 rows)" in report
    assert "## Not covered by the bot's data" in report
    # root=tmp_path has no data files, so every new item is uncovered; old ones aren't listed
    assert "trainees (1): no run plan" in report and "210999 Brand New Gold" in report
    new_items = report.split("## Not covered by the bot's data")[1].split("## All items")[0]
    assert "Special Week" not in new_items
    assert (folder / "tables.json").exists()


def test_names_filled_in_by_an_update_count_as_new(tmp_path: Path) -> None:
    # master.mdb ships a scenario's rows ahead of time with empty names (Grandmasters' events, 2026-11-15); the update
    # that opens it fills them in. Those are new content, not renames, and the bot's data doesn't know them either.
    out = tmp_path / "catalog"
    export_catalog.main(_mdb(tmp_path / "a.mdb", [(181, 400005001, "")], extra_table=False), out, root=tmp_path)
    named = [(181, 400005001, "Inheritors of a Great History")]
    folder = export_catalog.main(_mdb(tmp_path / "b.mdb", named, extra_table=False), out, root=tmp_path)
    report = (folder / "diff.md").read_text(encoding="utf-8")
    assert "## events: named (1)" in report and "## events: renamed" not in report
    gaps = report.split("## Not covered by the bot's data")[1]
    assert "400005001 Inheritors of a Great History" in gaps


def test_the_report_counts_everything_the_bot_data_lacks(tmp_path: Path) -> None:
    out = tmp_path / "catalog"
    old = [(4, 100101, "[Special Dreamer] Special Week")]
    export_catalog.main(_mdb(tmp_path / "a.mdb", old, extra_table=False), out, root=tmp_path)
    folder = export_catalog.main(_mdb(tmp_path / "b.mdb", [*old, (47, 1, "X")], extra_table=False), out, root=tmp_path)
    report = (folder / "diff.md").read_text(encoding="utf-8")
    assert "## All items the bot's data lacks" in report
    assert "- trainees: 1 of 1" in report and "  - 100101 [Special Dreamer] Special Week" in report


def test_catalog_files_are_written_with_lf_line_ends(tmp_path: Path) -> None:
    # the repo's data files are LF; on Windows write_text would turn every "\n" into CRLF and rewrite each line
    out = tmp_path / "catalog"
    export_catalog.main(_mdb(tmp_path / "a.mdb", [(4, 1, "A")], extra_table=False), out, root=tmp_path)
    folder = export_catalog.main(_mdb(tmp_path / "b.mdb", [(4, 2, "B")], extra_table=False), out, root=tmp_path)
    for name in ("catalog.json", "tables.json", "meta.json", "diff.md"):
        assert b"\r" not in (folder / name).read_bytes(), name
