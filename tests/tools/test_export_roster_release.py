"""tools/export_roster.py: a trainee's first banner, and the files it writes (D1, 2026-12-07 refresh).

The 2026-12 master.mdb added permanent ticket gachas (ids 20009 and 20011: start 2023-02-24, end 2050) that list
about a hundred trainees each. MIN(start_date) over every gacha then gave 89 trainees a first banner of 2023-02-24.
A limited-time banner (one that ends before 2040) dates the card; only a card on permanent gachas alone (the launch
trainees, 2021-01-01 placeholders) falls back to them. That rule reproduces all 115 first banners of the 11-22 export.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import export_roster  # noqa: E402

LAUNCH, TICKET, BANNER = 1609513200, 1677240000, 1760400000  # 2021-01-01, 2023-02-24, 2025-10-14
FOREVER = 2524662000  # 2050


def _gachas(rows: list[tuple[int, int, int, int]]) -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE gacha_data (id INTEGER, start_date INTEGER, end_date INTEGER)")
    con.execute("CREATE TABLE gacha_available (gacha_id INTEGER, card_id INTEGER, card_type INTEGER)")
    for gacha, start, end, card in rows:
        con.execute("INSERT INTO gacha_data VALUES (?, ?, ?)", (gacha, start, end))
        con.execute("INSERT INTO gacha_available VALUES (?, ?, 1)", (gacha, card))
    return con


def test_a_limited_banner_dates_the_card_not_a_permanent_ticket_gacha() -> None:
    con = _gachas([(30100, BANNER, BANNER + 14 * 86400, 100102), (20009, TICKET, FOREVER, 100102)])
    assert export_roster.first_release(con, 100102) == BANNER


def test_a_card_only_on_permanent_gachas_keeps_their_earliest_start() -> None:
    con = _gachas([(10001, LAUNCH, FOREVER, 100101), (20009, TICKET, FOREVER, 100101)])
    assert export_roster.first_release(con, 100101) == LAUNCH


def test_a_card_on_no_gacha_has_no_release() -> None:
    assert export_roster.first_release(_gachas([]), 100101) is None
