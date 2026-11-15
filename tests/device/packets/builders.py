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
    return dg(0, encrypt(obj, key, iv))


def chunk_dgs(obj: Any, n: int = 3, key: bytes = KEY, iv: bytes = IV) -> list[bytes]:
    """`04 n` followed by n type-5 chunks that concatenate to the encrypted response."""
    blob = encrypt(obj, key, iv)
    size = -(-len(blob) // n)
    parts = [blob[i * size : (i + 1) * size] for i in range(n)]
    assert all(parts)
    return [bytes([4, n]), *[dg(5, p) for p in parts]]


RESPONSE = {
    "data_headers": {"viewer_id": 123456789, "sid": "abc", "servertime": 1700000000},
    "data": {"chara_info": {"talent_level": 5, "skill_points": 100}, "home_info": {"command_info_array": [1, 2]}},
    "response_code": 1,
}
REQUEST = {"viewer_id": 123456789, "device_id": "dev-1", "device_name": "PC", "dmm_onetime_token": "tok", "command": 7}
