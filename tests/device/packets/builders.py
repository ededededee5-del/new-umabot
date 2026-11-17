"""Synthetic CarrotBlender datagrams for the tests (built here with the cryptography library; never real captures)."""

from __future__ import annotations

from typing import Any

import msgpack
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

KEY = b"K" * 32
IV = b"I" * 16
KEY2 = b"Z" * 32
IV2 = b"Y" * 16


def dg(kind: int, payload: bytes) -> bytes:
    return bytes([kind]) + len(payload).to_bytes(2, "big") + payload


def key_dg(key: bytes = KEY) -> bytes:
    return dg(1, key)


def iv_dg(iv: bytes = IV) -> bytes:
    return dg(2, iv)


def framed(obj: Any) -> bytes:
    raw = msgpack.packb(obj, use_bin_type=True)
    return len(raw).to_bytes(4, "little") + raw


def request_dg(obj: Any) -> bytes:
    return dg(3, framed(obj))


def encrypt(obj: Any, key: bytes = KEY, iv: bytes = IV) -> bytes:
    padder = padding.PKCS7(128).padder()
    padded = padder.update(framed(obj)) + padder.finalize()
    enc = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
    return enc.update(padded) + enc.finalize()


def response_dg(obj: Any, key: bytes = KEY, iv: bytes = IV) -> bytes:
    """The type-0 ciphertext datagram alone (the key and iv follow it: see `response_dgs`)."""
    return dg(0, encrypt(obj, key, iv))


def response_dgs(obj: Any, key: bytes = KEY, iv: bytes = IV) -> list[bytes]:
    """A whole response as CarrotBlender sends it: ciphertext, then its key, then its iv (UmaLauncher
    carrotjuicer.py decrypts when the iv arrives)."""
    return [response_dg(obj, key, iv), key_dg(key), iv_dg(iv)]


def chunk_dgs(obj: Any, n: int = 3, key: bytes = KEY, iv: bytes = IV) -> list[bytes]:
    """`04 n`, n type-5 chunks that concatenate to the encrypted response, then its key and iv."""
    blob = encrypt(obj, key, iv)
    size = -(-len(blob) // n)
    parts = [blob[i * size : (i + 1) * size] for i in range(n)]
    assert all(parts)
    return [bytes([4, n]), *[dg(5, p) for p in parts], key_dg(key), iv_dg(iv)]


RESPONSE = {
    "data_headers": {"viewer_id": 123456789, "sid": "abc", "servertime": 1700000000},
    "data": {"chara_info": {"talent_level": 5, "skill_points": 100}, "home_info": {"command_info_array": [1, 2]}},
    "response_code": 1,
}
REQUEST = {"viewer_id": 123456789, "device_id": "dev-1", "device_name": "PC", "dmm_onetime_token": "tok", "command": 7}


def _command(
    cid: int, partners: list[int], gains: list[tuple[int, int]], fail: int, hints: list[int] | None = None
) -> dict[str, Any]:
    return {
        "command_type": 1, "command_id": cid, "is_enable": 1, "level": 2, "failure_rate": fail,
        "training_partner_array": partners, "tips_event_partner_array": hints or [],
        "params_inc_dec_info_array": [{"target_type": t, "value": v} for t, v in gains],
    }  # fmt: skip


def career_body(turn: int = 30, **chara: Any) -> dict[str, Any]:
    """A synthetic Career home response (Grand Live, scenario 3) with the field names UmaLauncher reads
    (qwcan/UmaLauncher helper_table.py, training_tracker.py, constants.py) and honse-tracker's Global example
    (jalbarrang/honse-tracker docs/idle-career-format.example.json). All values are made up."""
    info: dict[str, Any] = {
        "turn": turn, "card_id": 106801, "scenario_id": 3, "vital": 72, "max_vital": 100, "motivation": 4,
        "speed": 420, "stamina": 300, "power": 280, "guts": 150, "wiz": 260,
        "max_speed": 1200, "max_stamina": 1200, "max_power": 1200, "max_guts": 1200, "max_wiz": 1200,
        "skill_point": 345, "fans": 12000, "chara_effect_id_array": [3],
        "evaluation_info_array": [
            {"training_partner_id": 1, "evaluation": 85}, {"training_partner_id": 2, "evaluation": 40},
            {"training_partner_id": 102, "evaluation": 20},
        ],
        "viewer_id": 123456789,
    }  # fmt: skip
    info.update(chara)
    commands = [
        _command(101, [1, 102], [(1, 14), (3, 5), (30, 4), (10, -20)], 6, hints=[1]),
        _command(105, [], [(2, 9), (4, 3), (30, 2), (10, -22)], 8),
        _command(102, [2], [(3, 10), (2, 4), (30, 3), (10, -21)], 7),
        _command(103, [], [(4, 8), (1, 4), (3, 4), (30, 2), (10, -23)], 9),
        _command(106, [], [(5, 9), (1, 2), (30, 5), (10, 5)], 0),
        {"command_type": 7, "command_id": 701, "is_enable": 1, "params_inc_dec_info_array": []},
    ]
    live = [
        {"command_id": 101, "performance_inc_dec_info_array": [{"performance_type": 1, "value": 3}]},
        {"command_id": 106, "performance_inc_dec_info_array": [{"performance_type": 5, "value": 2}]},
    ]
    event = {
        "event_id": 8003, "chara_id": 1068, "story_id": 830003001, "play_timing": 1,
        "event_contents_info": {
            "support_card_id": 30036, "show_clear": 0,
            "choice_array": [{"select_index": 1, "receive_item_id": 0}, {"select_index": 2, "receive_item_id": 0}],
        },
    }  # fmt: skip
    return {
        "data_headers": {"viewer_id": 123456789, "sid": "abc", "servertime": 1700000000},
        "data": {
            "chara_info": info,
            "home_info": {"command_info_array": commands},
            "live_data_set": {"command_info_array": live},
            "unchecked_event_array": [event],
        },
        "response_code": 1,
    }
