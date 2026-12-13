"""The frame dataset: game frames (lossless WebP) plus labels, one folder per recording session.

Layout under the root (git-ignored `datasets/`):
    sessions.json                 {session: "dev" | "golden"}, fixed when the session is created
    <session>/<id>.webp           lossless frame; id = sha1 of the pixels (first 12 hex digits)
    <session>/labels.jsonl        one FrameRecord per line; the last line per id wins

Sessions are split by whole session so a golden (held-out) frame never shapes development (plan Review Focus 5).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Literal

import cv2
import numpy as np
from pydantic import BaseModel, ConfigDict

Split = Literal["dev", "golden"]
FieldValue = int | str | None
_WEBP_LOSSLESS = [cv2.IMWRITE_WEBP_QUALITY, 101]  # quality > 100 = lossless in OpenCV


class FrameRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    session: str
    split: Split
    t: float
    screen: str | None = None  # verified label
    screen_pred: str | None = None  # what perception said when recorded
    confidence: float | None = None
    fields: dict[str, FieldValue] = {}  # verified field labels
    pred: dict[str, FieldValue] = {}  # predicted field values
    verified: bool = False
    queue: bool = False  # needs a human look (low confidence, unknown, transition)


def pixel_id(img: np.ndarray) -> str:
    return hashlib.sha1(np.ascontiguousarray(img).tobytes()).hexdigest()[:12]


class Dataset:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._records: dict[str, FrameRecord] = {}
        self._sessions: dict[str, str] = {}
        sp = self.root / "sessions.json"
        if sp.exists():
            self._sessions = json.loads(sp.read_text(encoding="utf-8"))
        for session in self._sessions:
            lf = self.root / session / "labels.jsonl"
            if lf.exists():
                for line in lf.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        rec = FrameRecord.model_validate_json(line)
                        self._records[rec.id] = rec

    # --- sessions -------------------------------------------------------------
    def sessions(self) -> dict[str, str]:
        return dict(self._sessions)

    def _ensure_session(self, session: str, split: str) -> None:
        if split not in ("dev", "golden"):
            raise ValueError(f"split must be 'dev' or 'golden', not {split!r}")
        known = self._sessions.get(session)
        if known is not None and known != split:
            raise ValueError(f"session {session} is {known}; it can't take {split} frames")
        if known is None:
            self._sessions[session] = split
            (self.root / session).mkdir(parents=True, exist_ok=True)
            (self.root / "sessions.json").write_text(json.dumps(self._sessions, indent=2), encoding="utf-8")

    def retire_golden(self, session: str) -> None:
        """Turn a measured golden session into dev data (plan Task 9: after a golden round, its misses are fixed on
        dev and a NEW golden session re-measures). One way only: a dev session never becomes golden."""
        if self._sessions[session] != "golden":
            raise ValueError(f"session {session} is {self._sessions[session]}, not golden")
        self._sessions[session] = "dev"
        (self.root / "sessions.json").write_text(json.dumps(self._sessions, indent=2), encoding="utf-8")
        for rec in list(self._records.values()):
            if rec.session == session:
                self._write(rec.model_copy(update={"split": "dev"}))

    def _write(self, rec: FrameRecord) -> FrameRecord:
        with (self.root / rec.session / "labels.jsonl").open("a", encoding="utf-8") as f:
            f.write(rec.model_dump_json() + "\n")
        self._records[rec.id] = rec
        return rec

    # --- frames ---------------------------------------------------------------
    def add(
        self,
        img: np.ndarray,
        session: str,
        split: str,
        t: float,
        screen_pred: str | None = None,
        confidence: float | None = None,
        pred: dict[str, FieldValue] | None = None,
        queue: bool = False,
    ) -> FrameRecord | None:
        self._ensure_session(session, split)
        fid = pixel_id(img)
        if fid in self._records:
            return None
        if not cv2.imwrite(str(self.root / session / f"{fid}.webp"), img, _WEBP_LOSSLESS):
            raise OSError(f"could not write frame {fid}")
        rec = FrameRecord(
            id=fid,
            session=session,
            split=self._sessions[session],
            t=t,
            screen_pred=screen_pred,
            confidence=confidence,
            pred=dict(pred or {}),
            queue=queue,
        )
        return self._write(rec)

    def missing(self, session: str | None = None) -> list[FrameRecord]:
        """Records whose frame image is gone (the 2026-11-24 wipe took dev-m3's and dev-m4a's images, not labels)."""
        return [r for r in self.frames(session=session) if not (self.root / r.session / f"{r.id}.webp").exists()]

    def restore(self, img: np.ndarray) -> FrameRecord | None:
        """Put back a lost frame from an exact copy (a fixture PNG, say): only when the pixels hash to a record whose
        image is missing, so it is that very frame. Written lossless, labels untouched. None otherwise: anything else
        is a new frame (`add`), never a stand-in for a lost one."""
        rec = self._records.get(pixel_id(img))
        path = None if rec is None else self.root / rec.session / f"{rec.id}.webp"
        if rec is None or path is None or path.exists():
            return None
        if not cv2.imwrite(str(path), img, _WEBP_LOSSLESS):
            raise OSError(f"could not write frame {rec.id}")
        return rec

    def image(self, fid: str) -> np.ndarray:
        rec = self._records[fid]
        img = cv2.imread(str(self.root / rec.session / f"{fid}.webp"), cv2.IMREAD_COLOR)
        if img is None:
            raise FileNotFoundError(fid)
        return img

    def frames(
        self, split: str | None = None, screen: str | None = None, session: str | None = None
    ) -> list[FrameRecord]:
        out = [
            r
            for r in self._records.values()
            if (split is None or r.split == split)
            and (screen is None or r.screen == screen)
            and (session is None or r.session == session)
        ]
        return sorted(out, key=lambda r: (r.session, r.t))

    def label(
        self,
        fid: str,
        screen: str | None = None,
        fields: dict[str, FieldValue] | None = None,
        verified: bool = True,
    ) -> FrameRecord:
        rec = self._records[fid]
        update: dict[str, object] = {"verified": verified, "queue": False}
        if screen is not None:
            update["screen"] = screen
        if fields is not None:
            update["fields"] = {**rec.fields, **fields}
        return self._write(rec.model_copy(update=update))
