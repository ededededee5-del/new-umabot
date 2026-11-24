from umabot.app.media import GifCache, SupportPictures


def test_gif_url_checks():
    assert GifCache.check_url("http://x/a.gif") == "the link must start with https://"
    assert "Copy image address" in GifCache.check_url("https://tenor.com/view/funny-123")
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
