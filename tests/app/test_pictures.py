import time

from umabot.app.pictures import ICON, STAND, PictureCache

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"\0" * 64


class Fetch:
    def __init__(self, answers: dict[str, bytes | Exception]) -> None:
        self.answers = answers
        self.calls: list[str] = []

    def __call__(self, url: str) -> bytes:
        self.calls.append(url)
        a = self.answers.get(url, OSError("404"))
        if isinstance(a, Exception):
            raise a
        return a


def test_cached_picture_has_a_url_without_fetching(tmp_path):
    (tmp_path / "100402.png").write_bytes(PNG)
    fetch = Fetch({})
    assert PictureCache(tmp_path, fetch).url_for(100402) == "user/pictures/100402.png"
    assert fetch.calls == []


def test_first_source_404_falls_back_to_icon(tmp_path):
    fetch = Fetch({ICON.format(chara_id=1004): JPEG})
    cache = PictureCache(tmp_path, fetch)
    assert cache.ensure(100402) is True
    assert fetch.calls == [STAND.format(card_id=100402), ICON.format(chara_id=1004)]
    assert (tmp_path / "100402.png").read_bytes() == JPEG
    assert cache.url_for(100402) == "user/pictures/100402.png"


def test_non_image_bytes_are_not_saved(tmp_path):
    fetch = Fetch({STAND.format(card_id=100402): b"<html>not found</html>", ICON.format(chara_id=1004): b"x" * 3_000_000})
    assert PictureCache(tmp_path, fetch).ensure(100402) is False
    assert not (tmp_path / "100402.png").exists()


def test_a_failed_card_is_not_retried_this_session(tmp_path):
    fetch = Fetch({})
    cache = PictureCache(tmp_path, fetch)
    assert cache.ensure(100402) is False
    assert cache.ensure(100402) is False
    assert len(fetch.calls) == 2  # both sources once, then never again


def test_url_for_never_blocks(tmp_path):
    def slow(url: str) -> bytes:
        time.sleep(2)
        return PNG

    cache = PictureCache(tmp_path, slow)
    t0 = time.perf_counter()
    assert cache.url_for(100402) is None
    assert time.perf_counter() - t0 < 0.1


def test_api_picture_and_clear(tmp_path):
    from tests.app.test_history import api_for

    api = api_for(tmp_path, tmp_path / "none.sqlite")
    api._pictures = PictureCache(tmp_path / "pics", Fetch({}))
    (tmp_path / "pics").mkdir()
    (tmp_path / "pics" / "100402.png").write_bytes(PNG)
    assert api.picture(100402) == "user/pictures/100402.png"
    assert api.picture("bad") is None
    assert api.clear_pictures() == {"ok": True, "removed": 1}
