"""Redaction of account identifiers, applied BEFORE anything is written to disk.

A key is sensitive when its normalised name (lower case, letters and digits only: `viewer_id` -> `viewerid`) is in
`SENSITIVE_EXACT` or contains one of `SENSITIVE_PARTS`. The lists err on the side of redacting too much: a lost
game field is cheap, a leaked account id is not. The result is plain JSON-safe data (bytes become a size marker).
"""

from __future__ import annotations

import re
from typing import Any

import msgpack

REDACTED = "<redacted>"

# Whole normalised key names.
SENSITIVE_EXACT = frozenset(
    {
        "sid", "uid", "udid", "imei", "mac", "ip", "email", "mail", "comment", "name", "trainername", "username",
        "viewername", "nickname", "carrier", "keychain", "buttoninfo", "attestation", "nonce", "jwt", "otp",
        "userid", "ownerid", "trainerid", "friendid", "accountid", "playerid", "profileid", "gameid",
    }
)  # fmt: skip
# Substrings of a normalised key name.
SENSITIVE_PARTS = (
    "viewer", "device", "token", "session", "steam", "dmm", "auth", "password", "passwd", "secret", "cookie",
    "signature", "credential", "accesskey", "apikey", "privatekey", "platform", "ipaddress", "macaddress",
    "encryptionkey", "licence", "license", "ticket", "nickname", "emailaddress",
)  # fmt: skip

_NON_ALNUM = re.compile(r"[^a-z0-9]")


def is_sensitive(key: object) -> bool:
    k = _NON_ALNUM.sub("", str(key).lower())
    return k in SENSITIVE_EXACT or any(part in k for part in SENSITIVE_PARTS)


def redact(obj: Any) -> Any:
    """A JSON-safe copy of `obj` with the value of each sensitive key replaced by `REDACTED` (recursive)."""
    if isinstance(obj, dict):
        return {str(k): (REDACTED if is_sensitive(k) else redact(v)) for k, v in obj.items()}
    if isinstance(obj, msgpack.ExtType):
        return f"<ext {obj.code}>"
    if isinstance(obj, (list, tuple)):
        return [redact(v) for v in obj]
    if isinstance(obj, (bytes, bytearray, memoryview)):
        return f"<bytes {len(obj)}>"
    if obj is None or isinstance(obj, (bool, int, float, str)):
        return obj
    return f"<{type(obj).__name__}>"
