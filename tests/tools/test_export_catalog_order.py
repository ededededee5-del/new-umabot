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
