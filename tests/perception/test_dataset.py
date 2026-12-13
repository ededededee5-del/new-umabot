from pathlib import Path

import numpy as np
import pytest

from umabot.perception.dataset import Dataset


def img(seed: int) -> np.ndarray:
    return np.random.default_rng(seed).integers(0, 255, (108, 192, 3), dtype=np.uint8)


def test_round_trip_is_lossless(tmp_path: Path) -> None:
    ds = Dataset(tmp_path)
    a = img(1)
    rec = ds.add(a, session="dev-a", split="dev", t=1.0)
    assert rec is not None
    assert np.array_equal(ds.image(rec.id), a)
    assert (tmp_path / "dev-a" / f"{rec.id}.webp").exists()


def test_same_pixels_stored_once(tmp_path: Path) -> None:
    ds = Dataset(tmp_path)
    assert ds.add(img(1), session="dev-a", split="dev", t=1.0) is not None
    assert ds.add(img(1), session="dev-a", split="dev", t=2.0) is None
    assert len(ds.frames()) == 1


def test_label_overrides_prediction(tmp_path: Path) -> None:
    ds = Dataset(tmp_path)
    rec = ds.add(img(1), session="dev-a", split="dev", t=1.0, screen_pred="home", confidence=0.9, pred={"sp": 191})
    assert rec is not None and rec.screen is None and rec.verified is False
    out = ds.label(rec.id, screen="career_turn", fields={"sp": 190})
    assert out.screen == "career_turn" and out.fields == {"sp": 190} and out.verified and out.screen_pred == "home"
    again = Dataset(tmp_path).frames()[0]  # reloaded from disk: the last line per id wins
    assert again.screen == "career_turn" and again.fields == {"sp": 190}


def test_frames_filter_by_split_screen_session(tmp_path: Path) -> None:
    ds = Dataset(tmp_path)
    a = ds.add(img(1), session="dev-a", split="dev", t=1.0, screen_pred="home")
    b = ds.add(img(2), session="golden-b", split="golden", t=2.0, screen_pred="home")
    assert a and b
    ds.label(b.id, screen="career_turn")
    assert [r.id for r in ds.frames(split="golden")] == [b.id]
    assert [r.id for r in ds.frames(session="dev-a")] == [a.id]
    assert [r.id for r in ds.frames(screen="career_turn")] == [b.id]
    assert ds.sessions() == {"dev-a": "dev", "golden-b": "golden"}


def test_session_split_is_fixed(tmp_path: Path) -> None:
    ds = Dataset(tmp_path)
    ds.add(img(1), session="dev-a", split="dev", t=1.0)
    with pytest.raises(ValueError, match="dev-a"):
        ds.add(img(2), session="dev-a", split="golden", t=2.0)


def test_retired_golden_session_becomes_dev_and_stays_dev(tmp_path: Path) -> None:
    ds = Dataset(tmp_path)
    ds.add(img(1), session="golden-b", split="golden", t=1.0)
    rec = ds.frames(session="golden-b")[0]
    ds.label(rec.id, screen="title")
    ds.retire_golden("golden-b")
    again = Dataset(tmp_path)  # survives a reload
    assert again.sessions()["golden-b"] == "dev"
    assert [r.id for r in again.frames(split="dev")] == [rec.id] and again.frames(split="golden") == []
    assert again.frames(split="dev")[0].screen == "title"  # labels kept
    again.add(img(2), session="golden-b", split="dev", t=2.0)  # now takes dev frames


def test_only_golden_sessions_can_be_retired(tmp_path: Path) -> None:
    ds = Dataset(tmp_path)
    ds.add(img(1), session="dev-a", split="dev", t=1.0)
    with pytest.raises(ValueError, match="dev-a"):
        ds.retire_golden("dev-a")
    with pytest.raises(KeyError):
        ds.retire_golden("nope")


def test_dev_never_returns_golden(tmp_path: Path) -> None:  # Review Focus 5
    ds = Dataset(tmp_path)
    for i in range(3):
        ds.add(img(i), session="golden-b", split="golden", t=float(i))
    ds.add(img(9), session="dev-a", split="dev", t=9.0)
    assert all(r.split == "dev" for r in ds.frames(split="dev"))
    assert len(ds.frames(split="dev")) == 1


def test_bad_split_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        Dataset(tmp_path).add(img(1), session="x", split="train", t=1.0)


# --- lost frames (master prompt T2: the 11-24 wipe took dev-m3's and dev-m4a's images, not their labels) ------------


def test_missing_lists_records_whose_image_is_gone(tmp_path: Path) -> None:
    ds = Dataset(tmp_path)
    a = ds.add(img(1), session="dev-a", split="dev", t=1.0)
    b = ds.add(img(2), session="dev-a", split="dev", t=2.0)
    assert a is not None and b is not None and ds.missing() == []
    (tmp_path / "dev-a" / f"{b.id}.webp").unlink()
    assert [r.id for r in Dataset(tmp_path).missing()] == [b.id]
    assert [r.id for r in Dataset(tmp_path).missing(session="dev-b")] == []


def test_restore_puts_back_the_exact_lost_frame_with_its_labels(tmp_path: Path) -> None:
    ds = Dataset(tmp_path)
    rec = ds.add(img(1), session="dev-a", split="dev", t=1.0)
    assert rec is not None
    ds.label(rec.id, screen="home")
    (tmp_path / "dev-a" / f"{rec.id}.webp").unlink()
    again = Dataset(tmp_path)
    out = again.restore(img(1))
    assert out is not None and out.id == rec.id and out.screen == "home" and out.session == "dev-a"
    assert np.array_equal(again.image(rec.id), img(1))  # lossless: the same pixels, so the same id
    assert again.missing() == []


def test_restore_refuses_anything_but_an_exact_lost_frame(tmp_path: Path) -> None:
    ds = Dataset(tmp_path)
    rec = ds.add(img(1), session="dev-a", split="dev", t=1.0)
    assert rec is not None
    assert ds.restore(img(1)) is None  # its image is still there: nothing to restore
    assert ds.restore(img(3)) is None  # unknown pixels are never added as a lost frame
    (tmp_path / "dev-a" / f"{rec.id}.webp").unlink()
    near = img(1).copy()
    near[0, 0, 0] ^= 1  # one value off is another frame
    assert Dataset(tmp_path).restore(near) is None
    assert len(Dataset(tmp_path).frames()) == 1
