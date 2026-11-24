"""Support card pictures and per-trainee GIFs for the Set up build page, downloaded once and kept on disk.

Follows `pictures.py`: a generic User-Agent, a 10 s timeout, a background download, a temp file then replace, and an id or
link that failed is not tried again this session. Only the card id goes out for a support picture. A GIF link is one the
owner pasted, so it is fetched as given, and saved only when the bytes look like an image and are under GIF_MAX_BYTES.
"""

from __future__ import annotations

import hashlib
import threading
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path

# Checked 2026-11-23: support_card_s_20002 / 30028 / 30014 all return image/png (about 11 KB). The tex_support_card_{id}
# file is the 100 KB full-size card; the small one is enough for the page.
SUPPORT = "https://gametora.com/images/umamusume/supports/support_card_s_{card_id}.png"
GIF_MAX_BYTES = 10_000_000
USER_AGENT = "Umabot/0.2"
_PNG = b"\x89PNG\r\n\x1a\n"


class _HttpsOnlyRedirect(urllib.request.HTTPRedirectHandler):
    """Refuses a redirect to anything but https, so "https only" holds for every request."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        if not newurl.lower().startswith("https://"):
            raise urllib.error.URLError(f"refused a redirect to a non-https address: {newurl}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_HttpsOnlyRedirect)


def _urlopen_bytes(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with _OPENER.open(req, timeout=10) as r:  # https only: the callers check the link, the handler checks redirects
        return r.read(GIF_MAX_BYTES + 1)


def _image_ext(data: bytes) -> str | None:
    """The file extension for image bytes (by magic number), or None when they are not an image we keep."""
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if data.startswith(_PNG):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def _save(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


class SupportPictures:
    def __init__(self, directory: Path, fetch: Callable[[str], bytes] = _urlopen_bytes) -> None:
        self._dir = Path(directory)
        self._fetch = fetch
        self._failed: set[int] = set()
        self._pending: set[int] = set()
        self._lock = threading.Lock()

    def _path(self, support_id: int) -> Path:
        return self._dir / f"s{int(support_id)}.png"

    def url_for(self, support_id: int) -> str | None:
        """The page's path to the cached picture, or None (a download starts in the background)."""
        support_id = int(support_id)
        if self._path(support_id).exists():
            return f"user/supports/s{support_id}.png"
        with self._lock:
            if support_id in self._failed or support_id in self._pending:
                return None
            self._pending.add(support_id)
        threading.Thread(target=self.ensure, args=(support_id,), daemon=True, name=f"support-{support_id}").start()
        return None

    def ensure(self, support_id: int) -> bool:
        """Download the picture now. True when it is on disk."""
        support_id = int(support_id)
        path = self._path(support_id)
        try:
            if path.exists():
                return True
            with self._lock:
                if support_id in self._failed:
                    return False
            try:
                data = self._fetch(SUPPORT.format(card_id=support_id))
            except Exception:  # noqa: BLE001 (404, offline, timeout)
                data = b""
            if data.startswith(_PNG) and len(data) <= GIF_MAX_BYTES:
                _save(path, data)
                return True
            with self._lock:
                self._failed.add(support_id)
            return False
        finally:
            with self._lock:
                self._pending.discard(support_id)


class GifCache:
    def __init__(self, directory: Path, fetch: Callable[[str], bytes] = _urlopen_bytes) -> None:
        self._dir = Path(directory)
        self._fetch = fetch
        self._failed: set[str] = set()
        self._pending: set[str] = set()
        self._lock = threading.Lock()

    @staticmethod
    def check_url(url: str) -> str | None:
        """An error message for a link that cannot work, or None."""
        url = (url or "").strip()
        if not url.lower().startswith("https://"):
            return "the link must start with https://"
        parts = urllib.parse.urlparse(url)
        host = (parts.hostname or "").lower()
        if not host:
            return "that does not look like a link"
        def on(domain: str) -> bool:
            return host == domain or host.endswith("." + domain)

        if (on("tenor.com") and parts.path.startswith("/view/")) or (
            on("giphy.com") and parts.path.startswith("/gifs/")
        ):
            return "that is a web page, not the picture. Use Copy image address on the GIF"
        return None

    @staticmethod
    def _stem(url: str) -> str:
        return hashlib.sha1(url.strip().encode("utf-8")).hexdigest()  # noqa: S324 (a file name, not security)

    def _find(self, url: str) -> Path | None:
        if not self._dir.is_dir():
            return None
        return next((p for p in self._dir.glob(self._stem(url) + ".*") if p.suffix != ".tmp"), None)

    def url_for(self, url: str) -> str | None:
        """The page's path to the cached GIF, or None (a download starts in the background)."""
        url = (url or "").strip()
        found = self._find(url)
        if found is not None:
            return f"user/gifs/{found.name}"
        if self.check_url(url) is not None:
            return None
        with self._lock:
            if url in self._failed or url in self._pending:
                return None
            self._pending.add(url)
        threading.Thread(target=self.ensure, args=(url,), daemon=True, name="gif-download").start()
        return None

    def ensure(self, url: str) -> bool:
        """Download the GIF now. True when it is on disk. A link that fetched but is not an image (or is too big) is
        not tried again this session; a network error is, since the owner may simply have been offline."""
        url = (url or "").strip()
        try:
            found = self._find(url)
            if found is not None:
                return True
            if self.check_url(url) is not None:
                return False
            with self._lock:
                if url in self._failed:
                    return False
            try:
                data = self._fetch(url)
            except Exception:  # noqa: BLE001 (404, offline, timeout): not remembered, so the next try can succeed
                return False
            ext = _image_ext(data) if len(data) <= GIF_MAX_BYTES else None
            if ext is not None:
                _save(self._dir / f"{self._stem(url)}.{ext}", data)
                return True
            with self._lock:
                self._failed.add(url)
            return False
        finally:
            with self._lock:
                self._pending.discard(url)
