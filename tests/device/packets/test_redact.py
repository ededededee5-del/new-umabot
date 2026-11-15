from __future__ import annotations

import json

import msgpack
import pytest

from umabot.device.packets.redact import REDACTED, SENSITIVE_EXACT, SENSITIVE_PARTS, is_sensitive, redact


@pytest.mark.parametrize(
    "key",
    [
        "viewer_id", "device_id", "device_name", "graphics_device_name", "dmm_onetime_token", "dmm_viewer_id",
        "auth_key", "session_id", "sid", "steam_id", "SteamId", "friend_viewer_id", "access_token", "Password",
        "platform_os_version", "ip_address", "keychain", "carrier", "udid", "trainer_name", "attestation",
    ],
)  # fmt: skip
def test_account_keys_are_sensitive(key: str) -> None:
    assert is_sensitive(key)


@pytest.mark.parametrize("key", ["chara_info", "talent_level", "skill_points", "command_info_array", "response_code"])
def test_game_keys_are_kept(key: str) -> None:
    assert not is_sensitive(key)


def test_key_lists_are_frozen_and_lowercase() -> None:
    assert all(k == k.lower() and k.isalnum() for k in SENSITIVE_EXACT)
    assert all(p == p.lower() and p.isalnum() for p in SENSITIVE_PARTS)
    assert {"viewer", "device", "token", "session", "steam", "dmm", "auth"} <= set(SENSITIVE_PARTS)


def test_nested_dicts_and_lists_are_redacted() -> None:
    body = {
        "data_headers": {"viewer_id": 1, "sid": "s", "servertime": 5},
        "data": {
            "friends": [{"viewer_id": 2, "name": "Bob", "level": 3}, {"friend_viewer_id": 4, "level": 1}],
            "deep": {"a": [[{"steam_id": "76561"}]], "device_info": {"os": "win"}},
            "dmm_onetime_token": "t",
        },
        "response_code": 1,
    }
    out = redact(body)
    assert out["data_headers"] == {"viewer_id": REDACTED, "sid": REDACTED, "servertime": 5}
    assert out["data"]["friends"] == [
        {"viewer_id": REDACTED, "name": REDACTED, "level": 3},
        {"friend_viewer_id": REDACTED, "level": 1},
    ]
    assert out["data"]["deep"] == {"a": [[{"steam_id": REDACTED}]], "device_info": REDACTED}
    assert out["data"]["dmm_onetime_token"] == REDACTED
    assert out["response_code"] == 1
    text = json.dumps(out)
    for leaked in ("76561", "Bob", '"s"'):
        assert leaked not in text


def test_input_is_not_mutated() -> None:
    body = {"viewer_id": 1, "x": [{"sid": "a"}]}
    redact(body)
    assert body == {"viewer_id": 1, "x": [{"sid": "a"}]}


def test_output_is_json_safe() -> None:
    body = {1: b"\x00\x01", "t": (1, 2), "e": msgpack.ExtType(5, b"zz"), "o": object(), "n": None, "f": 1.5}
    out = redact(body)
    assert out == {"1": "<bytes 2>", "t": [1, 2], "e": "<ext 5>", "o": "<object>", "n": None, "f": 1.5}
    json.dumps(out)


def test_bytes_under_a_sensitive_key_are_redacted_not_sized() -> None:
    assert redact({"auth_key": b"secret"}) == {"auth_key": REDACTED}
