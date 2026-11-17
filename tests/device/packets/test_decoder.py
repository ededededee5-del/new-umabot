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
    response_dgs,
)
from umabot.device.packets.decoder import Decoder, Message


def decoder() -> tuple[Decoder, list[str]]:
    logs: list[str] = []
    return Decoder(log=logs.append, clock=lambda: 5.0), logs


def feed_all(d: Decoder, datagrams: list[bytes]) -> list[Message]:
    return [m for datagram in datagrams for m in d.feed(datagram)]


def test_request_is_plain_msgpack() -> None:
    d, _ = decoder()
    [m] = d.feed(request_dg(REQUEST))
    assert m.kind == "request" and m.body == REQUEST and m.t == 5.0 and m.size > 0


def test_whole_response_decrypts_when_its_iv_arrives() -> None:
    d, logs = decoder()
    data, key, iv = response_dgs(RESPONSE)
    assert d.feed(data) == [] and d.feed(key) == []
    [m] = d.feed(iv)
    assert m.kind == "response" and m.body == RESPONSE and not logs


def test_stale_iv_from_the_previous_response_is_never_used() -> None:
    """The bug in the 42 recorded runs: each response was decrypted on arrival with the previous response's iv, so
    its first block was garbage and msgpack failed. The data must wait for its own key and iv."""
    d, logs = decoder()
    first = feed_all(d, response_dgs(RESPONSE, KEY, IV))
    second = feed_all(d, response_dgs(RESPONSE, KEY, IV2))
    assert [m.body for m in first + second] == [RESPONSE, RESPONSE] and not logs


def test_chunked_response_reassembles() -> None:
    d, logs = decoder()
    out = feed_all(d, chunk_dgs(RESPONSE, 3))
    assert len(out) == 1 and out[0].body == RESPONSE and not logs


def test_each_response_uses_its_own_key() -> None:
    d, logs = decoder()
    assert feed_all(d, response_dgs(RESPONSE, KEY, IV))[0].body == RESPONSE
    assert feed_all(d, response_dgs(RESPONSE, KEY2, IV2))[0].body == RESPONSE
    assert not logs and d.key is None and d.iv is None  # used up: never carried into the next response


def test_request_between_data_and_key_does_not_lose_the_response() -> None:
    d, _ = decoder()
    data, key, iv = response_dgs(RESPONSE)
    out = feed_all(d, [data, request_dg(REQUEST), key, iv])
    assert [m.kind for m in out] == ["request", "response"]


def test_iv_with_no_response_waiting_is_dropped() -> None:
    d, logs = decoder()
    assert feed_all(d, [key_dg(), iv_dg()]) == [] and "no response waiting" in logs[0]


def test_iv_without_a_key_is_dropped() -> None:
    d, logs = decoder()
    assert feed_all(d, [response_dg(RESPONSE), iv_dg()]) == [] and "without a key" in logs[0]
    assert feed_all(d, response_dgs(RESPONSE))[0].body == RESPONSE  # and the stream recovers


def test_unanswered_response_is_dropped_when_the_next_one_arrives() -> None:
    d, logs = decoder()
    d.feed(response_dg(RESPONSE))  # its key and iv never arrive
    assert feed_all(d, response_dgs(RESPONSE))[0].body == RESPONSE
    assert d.dropped == 1 and "never got its key and iv" in logs[0]


def test_bad_padding_is_dropped_and_decoder_survives() -> None:
    d, logs = decoder()
    plain = framed(RESPONSE)
    plain += b"\x00" * (16 - len(plain) % 16 - 1) + b"\x00"  # last byte 0 is never valid PKCS7
    enc = Cipher(algorithms.AES(KEY), modes.CBC(IV)).encryptor()
    assert feed_all(d, [dg(0, enc.update(plain) + enc.finalize()), key_dg(), iv_dg()]) == []
    assert "bad padding" in logs[0]
    assert feed_all(d, response_dgs(RESPONSE))[0].body == RESPONSE


def test_wrong_key_never_yields_a_message() -> None:
    d, logs = decoder()
    for _ in range(20):
        assert feed_all(d, [response_dg(RESPONSE), key_dg(KEY2), iv_dg()]) == []
    assert len(logs) == 20


def test_trailing_bytes_after_the_message_are_ignored() -> None:
    """UmaLauncher reads the first msgpack object after the 4-byte prefix and ignores the rest."""
    d, _ = decoder()
    [m] = d.feed(dg(3, framed(REQUEST) + b"\x00\x00"))
    assert m.body == REQUEST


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


def test_truncated_message_is_dropped() -> None:
    d, logs = decoder()
    bad = (999).to_bytes(4, "little") + b"\x81\xa1k"  # a one-entry map whose value is missing
    assert d.feed(dg(3, bad)) == [] and "truncated" in logs[-1]


def test_message_that_is_not_a_map_is_dropped() -> None:
    d, logs = decoder()
    assert d.feed(dg(3, (1).to_bytes(4, "little") + b"\x07")) == [] and "not a map" in logs[-1]


def test_invalid_msgpack_is_dropped() -> None:
    d, _ = decoder()
    payload = (2).to_bytes(4, "little") + b"\xc1\xc1"  # 0xc1 is never valid msgpack
    assert d.feed(dg(3, payload)) == []


def test_missing_chunk_is_dropped_when_the_next_message_arrives() -> None:
    d, logs = decoder()
    parts = chunk_dgs(RESPONSE, 3)
    for datagram in parts[:3]:  # announcement and 2 of 3 chunks: the last chunk never arrives
        assert d.feed(datagram) == []
    [m] = d.feed(request_dg(REQUEST))  # the request is still decoded
    assert m.kind == "request"
    assert any("abandoned" in line for line in logs)
    assert feed_all(d, response_dgs(RESPONSE))[0].body == RESPONSE  # and the stream recovers


def test_chunk_without_announcement_and_extra_chunk_are_dropped() -> None:
    d, logs = decoder()
    parts = chunk_dgs(RESPONSE, 2)
    assert d.feed(parts[1]) == [] and "without an announcement" in logs[0]
    feed_all(d, parts)
    assert d.feed(parts[1]) == []  # one more than announced


def test_new_announcement_abandons_the_old_one() -> None:
    d, logs = decoder()
    parts = chunk_dgs(RESPONSE, 3)
    d.feed(parts[0])
    d.feed(parts[1])
    out = feed_all(d, chunk_dgs(RESPONSE, 2))
    assert len(out) == 1 and any("abandoned" in line for line in logs)


def test_bad_key_and_iv_lengths_and_unknown_type_are_ignored() -> None:
    d, logs = decoder()
    d.feed(dg(1, b"short"))
    d.feed(dg(2, b"short"))
    d.feed(dg(9, b"zz"))
    d.feed(bytes([4, 0]))
    assert d.key is None and d.iv is None and len(logs) == 4


@pytest.mark.parametrize("junk", [b"\x00", b"\xff" * 7, bytes(range(256)), b"\x03\xff\xff" + b"a" * 10])
def test_garbage_never_raises(junk: bytes) -> None:
    d, _ = decoder()
    assert d.feed(junk) == []
