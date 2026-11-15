from __future__ import annotations

import pytest
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from tests.device.packets.builders import (
    IV,
    IV2,
    KEY,
    KEY2,
    REQUEST,
    RESPONSE,
    chunk_dgs,
    dg,
    framed,
    iv_dg,
    key_dg,
    request_dg,
    response_dg,
)
from umabot.device.packets.decoder import Decoder


def decoder() -> tuple[Decoder, list[str]]:
    logs: list[str] = []
    d = Decoder(log=logs.append, clock=lambda: 5.0)
    d.feed(key_dg())
    d.feed(iv_dg())
    return d, logs


def test_request_is_plain_msgpack() -> None:
    d, _ = decoder()
    [m] = d.feed(request_dg(REQUEST))
    assert m.kind == "request" and m.body == REQUEST and m.t == 5.0 and m.size > 0


def test_whole_response_decrypts() -> None:
    d, _ = decoder()
    [m] = d.feed(response_dg(RESPONSE))
    assert m.kind == "response" and m.body == RESPONSE


def test_chunked_response_reassembles() -> None:
    d, logs = decoder()
    out = [m for datagram in chunk_dgs(RESPONSE, 3) for m in d.feed(datagram)]
    assert len(out) == 1 and out[0].body == RESPONSE and not logs


def test_key_change_mid_stream_uses_the_latest() -> None:
    d, _ = decoder()
    assert d.feed(response_dg(RESPONSE))[0].body == RESPONSE
    d.feed(key_dg(KEY2))
    d.feed(iv_dg(IV2))
    assert d.feed(response_dg(RESPONSE, KEY2, IV2))[0].body == RESPONSE
    assert d.feed(response_dg(RESPONSE, KEY, IV)) == []  # the old key no longer decrypts
    assert d.dropped == 1


def test_response_before_key_is_dropped() -> None:
    logs: list[str] = []
    d = Decoder(log=logs.append)
    assert d.feed(response_dg(RESPONSE)) == [] and "before any key" in logs[0]


def test_bad_padding_is_dropped_and_decoder_survives() -> None:
    d, logs = decoder()
    plain = framed(RESPONSE)
    plain += b"\x00" * (16 - len(plain) % 16 - 1) + b"\x00"  # last byte 0 is never valid PKCS7
    enc = Cipher(algorithms.AES(KEY), modes.CBC(IV)).encryptor()
    assert d.feed(dg(0, enc.update(plain) + enc.finalize())) == []
    assert "bad padding" in logs[0]
    assert d.feed(response_dg(RESPONSE))[0].body == RESPONSE


def test_wrong_key_never_yields_a_message() -> None:
    d, logs = decoder()
    d.feed(key_dg(KEY2))
    for _ in range(20):
        assert d.feed(response_dg(RESPONSE)) == []
    assert len(logs) == 20


def test_ciphertext_not_a_block_multiple_is_dropped() -> None:
    d, logs = decoder()
    assert d.feed(dg(0, b"x" * 17)) == [] and "multiple of 16" in logs[0]


def test_truncated_datagram_is_dropped() -> None:
    d, logs = decoder()
    full = response_dg(RESPONSE)
    assert d.feed(full[:-5]) == [] and "truncated" in logs[0]
    assert d.feed(full[:2]) == []
    assert d.feed(b"") == []
    assert d.feed(request_dg(REQUEST)[:-3]) == []


def test_truncated_inner_length_is_dropped() -> None:
    d, logs = decoder()
    bad = (999).to_bytes(4, "little") + b"\x80"
    assert d.feed(dg(3, bad)) == [] and "truncated" in logs[-1]


def test_invalid_msgpack_is_dropped() -> None:
    d, _ = decoder()
    payload = (2).to_bytes(4, "little") + b"\xc1\xc1"  # 0xc1 is never valid msgpack
    assert d.feed(dg(3, payload)) == []


def test_missing_chunk_is_dropped_when_the_next_message_arrives() -> None:
    d, logs = decoder()
    parts = chunk_dgs(RESPONSE, 3)
    for datagram in parts[:-1]:  # the last chunk never arrives
        assert d.feed(datagram) == []
    [m] = d.feed(request_dg(REQUEST))  # the request is still decoded
    assert m.kind == "request"
    assert any("abandoned" in line for line in logs)
    assert d.feed(response_dg(RESPONSE))[0].body == RESPONSE  # and the stream recovers


def test_chunk_without_announcement_and_extra_chunk_are_dropped() -> None:
    d, logs = decoder()
    parts = chunk_dgs(RESPONSE, 2)
    assert d.feed(parts[1]) == [] and "without an announcement" in logs[0]
    for datagram in parts:
        d.feed(datagram)
    assert d.feed(parts[1]) == []  # one more than announced


def test_new_announcement_abandons_the_old_one() -> None:
    d, logs = decoder()
    parts = chunk_dgs(RESPONSE, 3)
    d.feed(parts[0])
    d.feed(parts[1])
    out = [m for datagram in chunk_dgs(RESPONSE, 2) for m in d.feed(datagram)]
    assert len(out) == 1 and any("abandoned" in line for line in logs)


def test_bad_key_and_iv_lengths_and_unknown_type_are_ignored() -> None:
    d, logs = decoder()
    d.feed(dg(1, b"short"))
    d.feed(dg(2, b"short"))
    d.feed(dg(9, b"zz"))
    d.feed(bytes([4, 0]))
    assert d.key == KEY and d.iv == IV and len(logs) == 4


@pytest.mark.parametrize("junk", [b"\x00", b"\xff" * 7, bytes(range(256)), b"\x03\xff\xff" + b"a" * 10])
def test_garbage_never_raises(junk: bytes) -> None:
    d, _ = decoder()
    assert d.feed(junk) == []
