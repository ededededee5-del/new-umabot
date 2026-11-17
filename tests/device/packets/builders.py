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
