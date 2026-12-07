"""Phase G5: the Grandmasters block (`venus_data_set`) of a career response, read from the redacted records.

No Global Grandmasters recording exists yet (runs/*/packets.jsonl are all from before 2026-12-01): the field names
are the JP client's (UmamusumeResponseAnalyzer Gallop/SingleModeVenus*.cs). These tests pin the reader to that schema
and to the stop-when-unsure rule; a live recording must confirm them before anything acts on it.
"""

from __future__ import annotations

import pytest

from umabot.device.packets.venus import VenusStateError, read_venus

BLOCK = {
    "spirit_info_array": [
        {"spirit_num": 1, "spirit_id": 1, "effect_group_id": 11},
        {"spirit_num": 2, "spirit_id": 9, "effect_group_id": 11},
        {"spirit_num": 9, "spirit_id": 1, "effect_group_id": 13},  # a crystal (past the eight fragment slots)
    ],
    "venus_chara_info_array": [
        {"chara_id": 9040, "venus_level": 2},
        {"chara_id": 9041, "venus_level": 0},
        {"chara_id": 9042, "venus_level": 1},
    ],
    "venus_chara_command_info_array": [
        {"command_type": 1, "command_id": 101, "spirit_id": 17, "is_boost": 1},
        {"command_type": 1, "command_id": 106, "spirit_id": 4, "is_boost": 0},
    ],
    "venus_spirit_active_effect_info_array": [
        {"chara_id": 9042, "effect_group_id": 421, "begin_turn": 30, "end_turn": 30},
    ],
}


def test_reads_levels_fragments_previews_and_active_effect() -> None:
    v = read_venus({"data": {"venus_data_set": BLOCK}}, turn=30)
    assert v is not None
    assert v.levels == {"darley": 2, "barb": 0, "byerley": 1}
    assert [(f.slot, f.goddess, f.kind) for f in v.fragments] == [(1, "darley", "speed"), (2, "barb", "speed")]
    assert v.crystals == 1
    assert v.previews["speed"].goddess == "byerley" and v.previews["speed"].double
    assert v.previews["wit"].goddess == "darley" and not v.previews["wit"].double
    assert v.active == "byerley"


def test_no_block_is_none() -> None:
    assert read_venus({"data": {"chara_info": {}}}, turn=5) is None


def test_active_effect_outside_its_turns_is_not_active() -> None:
    v = read_venus({"data": {"venus_data_set": BLOCK}}, turn=31)
    assert v is not None and v.active is None


@pytest.mark.parametrize(
    "bad",
    [
        {"venus_chara_info_array": [{"chara_id": 9040, "venus_level": 6}]},  # level past 5
        {"venus_chara_info_array": [{"chara_id": 1234, "venus_level": 1}]},  # unknown goddess
        {"spirit_info_array": [{"spirit_num": 1, "spirit_id": 99, "effect_group_id": 11}]},  # unknown fragment
        {"spirit_info_array": [{"spirit_num": 1, "spirit_id": 1, "effect_group_id": 11}] * 2},  # a slot twice
        {"venus_chara_command_info_array": [{"command_type": 1, "command_id": 999, "spirit_id": 1, "is_boost": 0}]},
    ],
)
def test_impossible_blocks_stop(bad: dict[str, object]) -> None:
    with pytest.raises(VenusStateError):
        read_venus({"data": {"venus_data_set": {**BLOCK, **bad}}}, turn=30)
