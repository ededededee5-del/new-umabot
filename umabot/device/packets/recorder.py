"""Redacted messages as JSON lines (`packets.jsonl`) with a monotonic timestamp and request/response pairing."""

from __future__ import annotations

import json
from collections import deque
from collections.abc import Iterator
from pathlib import Path
from typing import Any, TextIO

from umabot.device.packets.decoder import Message
from umabot.device.packets.redact import redact

FILE_NAME = "packets.jsonl"


class PacketRecorder:
    """Writes one line per message: {"i", "t", "kind", "size", "reply_to", "body"}. `i` counts from 0; a response's
    `reply_to` is the `i` of the oldest request still unanswered (null when there is none)."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.count = 0
        self._pending: deque[int] = deque()
        self._fh: TextIO | None = path.open("a", encoding="utf-8")

    def record(self, msg: Message) -> dict[str, Any]:
        """Redact and append `msg`; returns the record written (the caller never sees the raw body again)."""
        i = self.count
        reply_to: int | None = None
        if msg.kind == "request":
            self._pending.append(i)
        elif self._pending:
            reply_to = self._pending.popleft()
        rec: dict[str, Any] = {
            "i": i,
            "t": round(msg.t, 6),
            "kind": msg.kind,
            "size": msg.size,
            "reply_to": reply_to,
            "body": redact(msg.body),
        }
        if self._fh is not None:
            self._fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            self._fh.flush()
        self.count += 1
        return rec

    def close(self) -> None:
        if self._fh is not None:
            self._fh.close()
            self._fh = None


def read_records(path: Path) -> Iterator[dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                rec = json.loads(line)
                if isinstance(rec, dict):
                    yield rec


def summarize(rec: dict[str, Any]) -> str:
    """One line: index, kind, size, and the top-level keys (a response: its `data` keys and response_code)."""
    body = rec.get("body")
    parts = [f"#{rec.get('i')}", str(rec.get("kind")), f"{rec.get('size')}B"]
    if rec.get("reply_to") is not None:
        parts.append(f"reply_to=#{rec['reply_to']}")
    if isinstance(body, dict):
        if rec.get("kind") == "response":
            if "response_code" in body:
                parts.append(f"code={body['response_code']}")
            data = body.get("data")
            keys = list(data) if isinstance(data, dict) else []
        else:
            keys = list(body)
        parts.append("keys=" + (",".join(keys) if keys else "-"))
    return " ".join(parts)
