import pytest
from PIL import Image

from umabot.app import assets
from umabot.app.assets import AssetError, default_icon_path, import_background, import_icon


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("UMABOT_DATA_DIR", str(tmp_path / "data"))
    return tmp_path / "data"


def _png(path, size=(64, 48)):
    Image.new("RGB", size, (20, 30, 90)).save(path)
    return path


def test_import_picture_copies_into_data_dir(tmp_path, data_dir):
    out = import_background(_png(tmp_path / "bg.png"), "picture")
    assert out.parent == data_dir / "web_user" / "backgrounds"
    assert out.suffix == ".png" and out.exists()


def test_same_file_twice_gives_same_name(tmp_path):
    src = _png(tmp_path / "bg.png")
    assert import_background(src, "picture") == import_background(src, "picture")


def test_rejects_wrong_type(tmp_path):
    bad = tmp_path / "evil.exe"
    bad.write_bytes(b"MZ")
    with pytest.raises(AssetError):
        import_background(bad, "picture")


def test_picture_kind_rejects_video(tmp_path):
    v = tmp_path / "clip.mp4"
    v.write_bytes(b"\x00" * 10)
    with pytest.raises(AssetError):
        import_background(v, "picture")


def test_gif_kind_accepts_mp4(tmp_path):
    v = tmp_path / "clip.mp4"
    v.write_bytes(b"\x00" * 10)
    assert import_background(v, "gif").suffix == ".mp4"


def test_rejects_huge_file(tmp_path, monkeypatch):
    monkeypatch.setattr(assets, "MAX_BACKGROUND_BYTES", 10)
    with pytest.raises(AssetError):
        import_background(_png(tmp_path / "big.png"), "picture")


def test_missing_file_rejected(tmp_path):
    with pytest.raises(AssetError):
        import_background(tmp_path / "nope.png", "picture")


def test_import_icon_writes_multisize_ico(tmp_path, data_dir):
    out = import_icon(_png(tmp_path / "icon.png", (300, 300)))
    assert out == data_dir / "icons" / "app.ico"
    with Image.open(out) as im:
        assert (256, 256) in im.info["sizes"] and (16, 16) in im.info["sizes"]


def test_import_icon_rejects_text(tmp_path):
    t = tmp_path / "x.txt"
    t.write_text("hi")
    with pytest.raises(AssetError):
        import_icon(t)


def test_default_icon_exists_after_call():
    p = default_icon_path()
    assert p.exists()
    with Image.open(p) as im:
        assert (256, 256) in im.info["sizes"]


def test_import_icon_writes_preview_png(tmp_path, data_dir):
    import_icon(_png(tmp_path / "icon.png", (300, 300)))
    assert (data_dir / "web_user" / "icon.png").exists()


def test_decompression_bomb_icon_is_an_asset_error(tmp_path, monkeypatch):
    from PIL import Image as PILImage

    from umabot.app import assets

    monkeypatch.setenv("UMABOT_DATA_DIR", str(tmp_path / "data"))
    src = tmp_path / "big.png"
    PILImage.new("RGB", (64, 64)).save(src)
    monkeypatch.setattr(PILImage, "MAX_IMAGE_PIXELS", 100)
    with pytest.raises(assets.AssetError):
        assets.import_icon(src)
