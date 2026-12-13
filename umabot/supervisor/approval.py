"""The owner's one-run approval for live play (E9, master prompt 2026-12; question O8).

"No live game run without the owner's yes for that run" used to rest on prompts, and Studio's full autonomy runs with
permissions off. Now every command that sends input to the game (`--live`, `loop`, `watch` of a live command) refuses
unless it can consume an approval token:

- `config/live_approval.json` (git-ignored): issued, expires, a random nonce, and an HMAC-SHA256 over them;
- the HMAC key lives outside the repo (`%LOCALAPPDATA%\\umabot\\approval.key`, made on the first approval), so a token
  can't be written by hand or carried to another PC;
- single use: the bot deletes the token when it starts and records its nonce, so a copy put back is refused;
- it expires (12 h by default, a week at most).

The owner issues one with `umabot approve-live` at a terminal (it asks for "yes"; it refuses without a terminal, so
an agent's shell can't click through it) or the app's Go Live. `umabot loop` and `umabot watch` consume one for their
whole run and name themselves in UMABOT_APPROVAL_OWNER for their own children, which is believed only when it is the
child's parent (the same check as the single-instance lock, supervisor/instance.py).

This is a gate against a live run nobody approved, not against someone who sets out to defeat it: whoever can read the
key folder can sign a token. Never weaken it to make a run start; ask the owner.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import time
from pathlib import Path
from typing import Any

from umabot.supervisor.instance import parent_named_in

APPROVAL_OWNER_ENV = "UMABOT_APPROVAL_OWNER"  # the pid of the loop or watchdog that consumed the run's approval
KEY_FILE = "approval.key"
USED_FILE = "approvals_used.txt"
MAX_HOURS = 24 * 7
FIELDS = ("issued", "expires", "nonce")


class ApprovalRefused(RuntimeError):
    """No usable approval: the reason says which (none, expired, already used, not signed, unreadable)."""


def now() -> float:
    return time.time()


def default_key_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    return Path(base) / "umabot"


def _key(key_dir: Path, create: bool) -> bytes | None:
    path = key_dir / KEY_FILE
    if path.exists():
        return path.read_bytes()
    if not create:
        return None
    key_dir.mkdir(parents=True, exist_ok=True)
    key = secrets.token_bytes(32)
    path.write_bytes(key)
    return key


def _mac(key: bytes, data: dict[str, Any]) -> str:
    body = json.dumps({f: data.get(f) for f in FIELDS}, sort_keys=True, separators=(",", ":")).encode()
    return hmac.new(key, body, hashlib.sha256).hexdigest()


def issue(token: Path, key_dir: Path, *, hours: float = 12.0, now: float) -> dict[str, Any]:
    """Write a fresh one-run approval to `token` (replacing any unused one). The owner's act; never the bot's."""
    if not 0 < hours <= MAX_HOURS:
        raise ValueError(f"an approval lasts more than 0 h and at most {MAX_HOURS} h, not {hours:g} h")
    key = _key(key_dir, create=True)
    assert key is not None
    data: dict[str, Any] = {"issued": float(now), "expires": float(now + hours * 3600), "nonce": secrets.token_hex(16)}
    data["mac"] = _mac(key, data)
    token.parent.mkdir(parents=True, exist_ok=True)
    token.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return data


def _used(key_dir: Path) -> set[str]:
    path = key_dir / USED_FILE
    if not path.exists():
        return set()
    return {ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()}


def consume(token: Path, key_dir: Path, *, now: float) -> dict[str, Any]:
    """Check the approval and use it up (delete the token, record its nonce). Raises `ApprovalRefused`."""
    if not token.exists():
        raise ApprovalRefused(f"no live approval ({token} is missing)")
    try:
        data = json.loads(token.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("not an object")
        mac = str(data["mac"])
        issued, expires, nonce = float(data["issued"]), float(data["expires"]), str(data["nonce"])
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise ApprovalRefused(f"the live approval is unreadable ({e})") from e
    key = _key(key_dir, create=False)
    if key is None or not hmac.compare_digest(_mac(key, data), mac):
        raise ApprovalRefused("the live approval is not signed by this PC's key (tampered, or written by hand)")
    if nonce in _used(key_dir):
        raise ApprovalRefused("the live approval was already used (each one is good for one run)")
    if now >= expires:
        token.unlink(missing_ok=True)
        raise ApprovalRefused(f"the live approval expired {(now - expires) / 60:.0f} min ago")
    if now < issued - 300:  # issued in the future: a clock that jumped, or a token not made here
        raise ApprovalRefused("the live approval was issued in the future")
    token.unlink()
    key_dir.mkdir(parents=True, exist_ok=True)
    with (key_dir / USED_FILE).open("a", encoding="utf-8") as f:
        f.write(nonce + "\n")
    return data


def approved_by_parent() -> bool:
    """True when this process's parent (a loop or watchdog that consumed the approval) names itself for it."""
    return parent_named_in(APPROVAL_OWNER_ENV)
