"""E9: "no live run without the owner's yes" as a code gate (master prompt 2026-12, O8).

A live command needs a one-run approval token (`config/live_approval.json`): issued by the owner (`umabot approve-live`
in a terminal, or the app's Go Live), signed with a key kept outside the repo, single use, with an expiry. No token,
an expired one, a used one (a copy put back) and a tampered one are all refused. Only temp folders are touched here.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from umabot.supervisor.approval import ApprovalRefused, consume, issue

NOW = 1_800_000_000.0


@pytest.fixture
def paths(tmp_path: Path) -> tuple[Path, Path]:
    return tmp_path / "config" / "live_approval.json", tmp_path / "keys"


def test_an_issued_token_is_consumed_once_and_deleted(paths: tuple[Path, Path]) -> None:
    token, keys = paths
    issue(token, keys, hours=12, now=NOW)
    got = consume(token, keys, now=NOW + 60)
    assert got["expires"] == NOW + 12 * 3600 and not token.exists()


def test_no_token_is_refused(paths: tuple[Path, Path]) -> None:
    token, keys = paths
    with pytest.raises(ApprovalRefused, match="no live approval"):
        consume(token, keys, now=NOW)


def test_an_expired_token_is_refused_and_removed(paths: tuple[Path, Path]) -> None:
    token, keys = paths
    issue(token, keys, hours=1, now=NOW)
    with pytest.raises(ApprovalRefused, match="expired"):
        consume(token, keys, now=NOW + 3601)
    assert not token.exists()


def test_a_used_token_put_back_is_refused(paths: tuple[Path, Path]) -> None:
    token, keys = paths
    issue(token, keys, hours=12, now=NOW)
    copy = token.read_bytes()
    consume(token, keys, now=NOW)
    token.write_bytes(copy)
    with pytest.raises(ApprovalRefused, match="already used"):
        consume(token, keys, now=NOW + 1)


@pytest.mark.parametrize("field", ["expires", "issued", "nonce"])
def test_a_tampered_token_is_refused(field: str, paths: tuple[Path, Path]) -> None:
    token, keys = paths
    issue(token, keys, hours=1, now=NOW)
    data = json.loads(token.read_text(encoding="utf-8"))
    data[field] = data[field] + 999_999 if isinstance(data[field], float) else "f" * len(data[field])
    token.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ApprovalRefused, match="not signed"):
        consume(token, keys, now=NOW)


def test_a_token_written_by_hand_without_the_key_is_refused(paths: tuple[Path, Path]) -> None:
    token, keys = paths
    issue(token, keys, hours=1, now=NOW)  # a key exists
    token.write_text(
        json.dumps({"issued": NOW, "expires": NOW + 3600, "nonce": "ab" * 16, "mac": "00" * 32}), encoding="utf-8"
    )
    with pytest.raises(ApprovalRefused, match="not signed"):
        consume(token, keys, now=NOW)


def test_a_token_signed_with_another_key_is_refused(tmp_path: Path, paths: tuple[Path, Path]) -> None:
    token, keys = paths
    issue(token, tmp_path / "other-keys", hours=1, now=NOW)
    issue(tmp_path / "unused.json", keys, hours=1, now=NOW)  # this PC's key
    with pytest.raises(ApprovalRefused, match="not signed"):
        consume(token, keys, now=NOW)


def test_a_garbled_token_is_refused(paths: tuple[Path, Path]) -> None:
    token, keys = paths
    token.parent.mkdir(parents=True)
    token.write_text("{not json", encoding="utf-8")
    with pytest.raises(ApprovalRefused, match="unreadable"):
        consume(token, keys, now=NOW)


def test_no_key_on_this_pc_refuses(paths: tuple[Path, Path]) -> None:
    token, keys = paths
    token.parent.mkdir(parents=True)
    token.write_text(
        json.dumps({"issued": NOW, "expires": NOW + 3600, "nonce": "ab" * 16, "mac": "00" * 32}), encoding="utf-8"
    )
    with pytest.raises(ApprovalRefused, match="not signed"):
        consume(token, keys, now=NOW)


def test_issue_refuses_a_silly_expiry(paths: tuple[Path, Path]) -> None:
    token, keys = paths
    with pytest.raises(ValueError):
        issue(token, keys, hours=0, now=NOW)
    with pytest.raises(ValueError):
        issue(token, keys, hours=24 * 8, now=NOW)  # at most a week
