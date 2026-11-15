"""CarrotBlender datagrams -> requests and responses. Never raises on bad input: a bad message is dropped and logged.

Datagram: 1 byte type, 2 bytes big-endian length, payload. Types: 0 whole encrypted response, 1 AES-256 key (32 B),
2 IV (16 B), 3 plain request, 4 `04 n` (2 bytes only) announcing n chunks, 5 one chunk. Request = 4-byte little-endian
length + msgpack. Response = AES-256-CBC (PKCS7) of 4-byte little-endian length + msgpack. The latest key/IV win.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

import msgpack
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

T_RESPONSE, T_KEY, T_IV, T_REQUEST, T_CHUNKS, T_CHUNK = 0, 1, 2, 3, 4, 5
KEY_LEN, IV_LEN = 32, 16


@dataclass(frozen=True)
class Message:
    """One decoded request or response. `body` is the raw, UNREDACTED data: redact it before it leaves memory."""

    kind: Literal["request", "response"]
    body: Any
    size: int  # bytes of msgpack
    t: float  # time.monotonic() when decoded


def _default_log(msg: str) -> None:
    logging.getLogger("umabot.packets").warning(msg)


class Decoder:
    def __init__(self, log: Callable[[str], None] = _default_log, clock: Callable[[], float] = time.monotonic) -> None:
        self.log = log
        self.clock = clock
        self.key: bytes | None = None
        self.iv: bytes | None = None
        self.dropped = 0
        self._expect = 0  # chunks announced and not yet complete
        self._chunks: list[bytes] = []

    def feed(self, datagram: bytes) -> list[Message]:
        """Decode one datagram: zero or one message."""
        try:
            return self._feed(datagram)
        except Exception as e:  # a hostile or garbled datagram must never kill the listener
            return self._drop(f"undecodable datagram ({type(e).__name__}: {e})")

    def _drop(self, why: str) -> list[Message]:
        self.dropped += 1
        self.log(f"packet dropped: {why}")
        return []

    def _abandon_chunks(self, why: str) -> None:
        if self._expect:
            self.dropped += 1
            self.log(f"packet dropped: chunked response abandoned ({why}; got {len(self._chunks)} of {self._expect})")
            self._expect, self._chunks = 0, []

    def _feed(self, dg: bytes) -> list[Message]:
        if not dg:
            return self._drop("empty datagram")
        kind = dg[0]
        if kind == T_CHUNKS and len(dg) == 2:
            self._abandon_chunks("a new chunked response was announced")
            if dg[1] == 0:
                return self._drop("announced 0 chunks")
            self._expect, self._chunks = dg[1], []
            return []
        if len(dg) < 3:
            return self._drop(f"datagram of {len(dg)} bytes is shorter than its header")
        n = int.from_bytes(dg[1:3], "big")
        payload = dg[3:]
        if len(payload) != n:
            return self._drop(f"type {kind}: header says {n} bytes, datagram has {len(payload)} (truncated?)")
        if kind != T_CHUNK:
            self._abandon_chunks(f"type {kind} datagram arrived first")
        if kind == T_KEY:
            return self._set(payload, KEY_LEN, "key")
        if kind == T_IV:
            return self._set(payload, IV_LEN, "iv")
        if kind == T_REQUEST:
            return self._plain(payload, "request")
        if kind == T_RESPONSE:
            return self._encrypted(payload)
        if kind == T_CHUNK:
            if not self._expect:
                return self._drop("chunk without an announcement")
            self._chunks.append(payload)
            if len(self._chunks) < self._expect:
                return []
            whole = b"".join(self._chunks)
            self._expect, self._chunks = 0, []
            return self._encrypted(whole)
        return self._drop(f"unknown datagram type {kind}")

    def _set(self, payload: bytes, want: int, what: str) -> list[Message]:
        if len(payload) != want:
            return self._drop(f"{what} of {len(payload)} bytes, expected {want}")
        if what == "key":
            self.key = payload
        else:
            self.iv = payload
        return []

    def _plain(self, data: bytes, kind: Literal["request", "response"]) -> list[Message]:
        if len(data) < 4:
            return self._drop(f"{kind} shorter than its length prefix")
        n = int.from_bytes(data[:4], "little")
        if n > len(data) - 4:
            return self._drop(f"{kind} truncated: prefix says {n} bytes, {len(data) - 4} present")
        try:
            body = msgpack.unpackb(data[4 : 4 + n], raw=False, strict_map_key=False)
        except Exception as e:  # msgpack raises several unrelated exception types
            return self._drop(f"{kind} is not valid msgpack ({type(e).__name__})")
        return [Message(kind, body, n, self.clock())]

    def _encrypted(self, data: bytes) -> list[Message]:
        if self.key is None or self.iv is None:
            return self._drop("response before any key and iv arrived")
        if not data or len(data) % 16:
            return self._drop(f"ciphertext of {len(data)} bytes is not a multiple of 16")
        try:
            dec = Cipher(algorithms.AES(self.key), modes.CBC(self.iv)).decryptor()
            padded = dec.update(data) + dec.finalize()
            unpadder = padding.PKCS7(128).unpadder()
            plain = unpadder.update(padded) + unpadder.finalize()
        except ValueError:
            return self._drop("response failed to decrypt (bad padding: wrong key or iv?)")
        return self._plain(plain, "response")
