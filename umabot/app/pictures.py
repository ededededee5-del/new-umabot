"""Trainee pictures for the Dashboard and Roster cards, downloaded once from GameTora's public images and kept on disk.

Only the card id goes out (in the URL); the request carries a generic User-Agent and nothing about the owner. URLs are
the ones AkiraVD/uma-autoplay (images.py) and UmaLauncher use. A picture is saved only when its bytes are a PNG or
JPEG under 2 MB, and a card that failed is not tried again this session.
"""

from __future__ import annotations

import threading
import urllib.request
from collections.abc import Callable
from pathlib import Path

STAND = "https://gametora.com/images/umamusume/characters/thumb/chara_stand_{card_id}.png"
ICON = "https://gametora.com/images/umamusume/characters/icons/chr_icon_{chara_id}.png"
MAX_BYTES = 2_000_000
USER_AGENT = "Umabot/0.2"


def _urlopen_bytes(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=10) as r:  # noqa: S310 (fixed https URLs above)
        return r.read(MAX_BYTES + 1)


def _is_image(data: bytes) -> bool:
    return len(data) <= MAX_BYTES and (data.startswith(b"\x89PNG\r\n\x1a\n") or data.startswith(b"\xff\xd8\xff"))


class PictureCache:
    def __init__(self, directory: Path, fetch: Callable[[str], bytes] = _urlopen_bytes) -> None:
        self._dir = Path(directory)
        self._fetch = fetch
        self._failed: set[int] = set()
        self._pending: set[int] = set()
        self._lock = threading.Lock()

    def _path(self, card_id: int) -> Path:
        return self._dir / f"{int(card_id)}.png"

    def url_for(self, card_id: int) -> str | None:
        """The page's path to the cached picture, or None (a download starts in the background)."""
        if self._path(card_id).exists():
            return f"user/pictures/{int(card_id)}.png"
        with self._lock:
            if card_id in self._failed or card_id in self._pending:
                return None
            self._pending.add(card_id)
        threading.Thread(target=self.ensure, args=(card_id,), daemon=True, name=f"picture-{card_id}").start()
        return None

    def ensure(self, card_id: int) -> bool:
        """Download the picture now (the first source that gives an image). True when it is on disk."""
        path = self._path(card_id)
        try:
            if path.exists():
                return True
            with self._lock:
                if card_id in self._failed:
                    return False
            for url in (STAND.format(card_id=card_id), ICON.format(chara_id=card_id // 100)):
                try:
                    data = self._fetch(url)
                except Exception:  # noqa: BLE001 (404, offline, timeout: try the next source)
                    continue
                if _is_image(data):
                    self._dir.mkdir(parents=True, exist_ok=True)
                    tmp = path.with_suffix(".tmp")
                    tmp.write_bytes(data)
                    tmp.replace(path)
                    return True
            with self._lock:
                self._failed.add(card_id)
            return False
        finally:
            with self._lock:
                self._pending.discard(card_id)

    def clear(self) -> int:
        """Delete the cached pictures (Settings > Data). Returns how many were removed."""
        n = 0
        for p in self._dir.glob("*.png"):
            p.unlink(missing_ok=True)
            n += 1
        with self._lock:
            self._failed.clear()
        return n
