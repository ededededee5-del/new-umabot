import urllib.error
import urllib.request

import pytest

from umabot.app import media
from umabot.app.media import GifCache, SupportPictures


def test_gif_url_checks():
    assert GifCache.check_url("http://x/a.gif") == "the link must start with https://"
    assert "Use Copy image address on the GIF" in GifCache.check_url("https://tenor.com/view/funny-123")
    assert GifCache.check_url("https://media.tenor.com/abc/x.gif") is None


def test_gif_cached_by_magic_bytes(tmp_path):
    c = GifCache(tmp_path, fetch=lambda u: b"GIF89a" + b"\0" * 10)
    assert c.ensure("https://media.tenor.com/abc/x.gif") and c.url_for("https://media.tenor.com/abc/x.gif").endswith(".gif")


def test_gif_rejects_html_and_oversize(tmp_path):
    assert not GifCache(tmp_path, fetch=lambda u: b"<html>").ensure("https://a/b.gif")
    assert not GifCache(tmp_path, fetch=lambda u: b"GIF89a" + b"\0" * 10_000_000).ensure("https://a/c.gif")


def test_support_picture_cached(tmp_path):
    c = SupportPictures(tmp_path, fetch=lambda u: b"\x89PNG\r\n\x1a\n" + b"\0" * 10)
    assert c.ensure(30008) and (tmp_path / "s30008.png").exists()


def test_support_picture_offline(tmp_path):
    def down(u):
        raise OSError("offline")

    c = SupportPictures(tmp_path, fetch=down)
    assert c.ensure(30008) is False and c.url_for(30008) is None


def test_redirect_to_http_is_refused(tmp_path):
    handler = media._HttpsOnlyRedirect()
    req = urllib.request.Request("https://a/b.gif")
    with pytest.raises(urllib.error.URLError):
        handler.redirect_request(req, None, 302, "Found", {}, "http://192.168.0.1/x.gif")
    with pytest.raises(urllib.error.URLError):
        handler.redirect_request(req, None, 302, "Found", {}, "ftp://h/x.gif")
    assert handler.redirect_request(req, None, 302, "Found", {}, "https://c/x.gif") is not None
    assert any(isinstance(h, media._HttpsOnlyRedirect) for h in media._OPENER.handlers)

    def refused(u):
        raise urllib.error.URLError("refused a redirect")

    c = GifCache(tmp_path, fetch=refused)
    assert not c.ensure("https://a/b.gif") and list(tmp_path.iterdir()) == []


def test_gif_offline_then_online_retries(tmp_path):
    state = {"up": False}

    def fetch(u):
        if not state["up"]:
            raise OSError("offline")
        return b"GIF89a" + b"\x00" * 10

    c = GifCache(tmp_path, fetch=fetch)
    assert c.ensure("https://a/b.gif") is False
    state["up"] = True
    assert c.ensure("https://a/b.gif") is True


def test_gif_find_ignores_tmp(tmp_path):
    c = GifCache(tmp_path, fetch=lambda u: b"GIF89a" + b"\x00" * 10)
    (tmp_path / (GifCache._stem("https://a/b.gif") + ".tmp")).write_bytes(b"x")
    assert c._find("https://a/b.gif") is None
    assert c.ensure("https://a/b.gif") is True


def test_gif_failed_keyed_on_stripped_url(tmp_path):
    c = GifCache(tmp_path, fetch=lambda u: b"<html>")
    assert not c.ensure("https://a/b.gif ")
    assert "https://a/b.gif" in c._failed


def test_gif_host_match_is_exact_or_subdomain():
    assert GifCache.check_url("https://nottenor.com/view/x") is None
    assert GifCache.check_url("https://www.giphy.com/gifs/x")
