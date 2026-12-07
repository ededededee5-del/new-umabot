"""tools/import_owned_supports.py: data/owned_supports.json from the game's own card list (D1).

The login response CarrotBlender records (`data.support_card_list` in packets.jsonl: support_card_id, exp,
limit_break_count) is the owner's real collection. Level comes from exp through master.mdb support_card_level, capped
by the limit break (SSR 30 + 5 per break, SR 25 + 5 per break); R cards are left out, as in the 2026-11-22 file.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import import_owned_supports as ios  # noqa: E402


def _mdb() -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    con.executescript(
        """
        CREATE TABLE support_card_data (id INTEGER, rarity INTEGER, command_id INTEGER, support_card_type INTEGER);
        CREATE TABLE support_card_level (id INTEGER, rarity INTEGER, level INTEGER, total_exp INTEGER);
        CREATE TABLE text_data (category INTEGER, "index" INTEGER, text TEXT);
        INSERT INTO support_card_data VALUES (30008, 3, 105, 1);
        INSERT INTO support_card_data VALUES (30036, 3, 0, 2);
        INSERT INTO support_card_data VALUES (20051, 2, 103, 1);
        INSERT INTO support_card_data VALUES (10001, 1, 103, 1);
        INSERT INTO text_data VALUES (75, 30008, '[Foolproof Plan] Seiun Sky');
        INSERT INTO text_data VALUES (75, 30036, '[Wave of Gratitude] Kitasan Black');
        INSERT INTO text_data VALUES (75, 20051, '[The 3rd Miracle] K.S.Miracle');
        INSERT INTO text_data VALUES (75, 10001, '[Tracen Academy] Special Week');
        """
    )
    for rarity in (1, 2, 3):
        con.executemany(
            "INSERT INTO support_card_level VALUES (?, ?, ?, ?)",
            [(rarity * 1000 + lv, rarity, lv, (lv - 1) * 100) for lv in range(1, 51)],
        )
    return con


def _packets(path: Path, lists: list[list[dict[str, int]]]) -> Path:
    lines = [{"i": 0, "kind": "request", "body": {"viewer_id": "<redacted>"}}]
    lines += [
        {"i": n + 1, "kind": "response", "body": {"data": {"support_card_list": cards}}} for n, cards in enumerate(lists)
    ]
    path.write_text("\n".join(json.dumps(x) for x in lines) + "\n", encoding="utf-8")
    return path


def test_the_last_list_in_the_file_is_the_one_read(tmp_path: Path) -> None:
    old = [{"support_card_id": 30008, "exp": 0, "limit_break_count": 0}]
    new = [*old, {"support_card_id": 20051, "exp": 0, "limit_break_count": 1}]
    assert ios.card_list(_packets(tmp_path / "packets.jsonl", [old, new])) == new


def test_a_file_without_a_card_list_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="support_card_list"):
        ios.card_list(_packets(tmp_path / "packets.jsonl", []))


def test_cards_get_level_cap_type_and_order_and_r_cards_are_left_out() -> None:
    cards = [
        {"support_card_id": 20051, "exp": 2900, "limit_break_count": 1},  # level 30 by exp, the cap is 30
        {"support_card_id": 30036, "exp": 99999, "limit_break_count": 1},  # level 50 by exp, capped at 35
        {"support_card_id": 30008, "exp": 0, "limit_break_count": 0},
        {"support_card_id": 10001, "exp": 0, "limit_break_count": 4},  # an R card
    ]
    assert ios.owned(_mdb(), cards) == [
        {"card": "[Foolproof Plan] Seiun Sky", "rarity": "SSR", "level": 1, "cap": 30, "lb": 0, "card_id": 30008,
         "type": "stamina"},
        {"card": "[Wave of Gratitude] Kitasan Black", "rarity": "SSR", "level": 35, "cap": 35, "lb": 1,
         "card_id": 30036, "type": "friend"},
        {"card": "[The 3rd Miracle] K.S.Miracle", "rarity": "SR", "level": 30, "cap": 30, "lb": 1, "card_id": 20051,
         "type": "guts"},
    ]


def test_a_card_master_mdb_does_not_know_is_refused() -> None:
    with pytest.raises(ValueError, match="99999"):
        ios.owned(_mdb(), [{"support_card_id": 99999, "exp": 0, "limit_break_count": 0}])
