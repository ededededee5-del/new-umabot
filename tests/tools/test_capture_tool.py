import tomllib

import cv2
import numpy as np

from umabot.tools.capture_tool import cut_template, save_frame


def test_save_frame_writes_png_under_label(tmp_path):
    frame = np.full((1080, 1920, 3), 50, np.uint8)
    p = save_frame(frame, "career_turn", tmp_path)
    assert p.parent == tmp_path / "career_turn"
    assert p.suffix == ".png"
    assert cv2.imread(str(p)).shape == (1080, 1920, 3)


def test_cut_template_writes_png_and_toml(tmp_path):
    rng = np.random.default_rng(0)
    frame = rng.integers(0, 255, (1080, 1920, 3), dtype=np.uint8)
    src = tmp_path / "f.png"
    cv2.imwrite(str(src), frame)
    lib = tmp_path / "lib"
    cut_template(src, "ok_button", (10, 20, 100, 40), lib, threshold=0.9, search_pad=40)
    png = cv2.imread(str(lib / "ok_button.png"))
    assert np.array_equal(png, frame[20:60, 10:110])
    meta = tomllib.loads((lib / "templates.toml").read_text(encoding="utf-8"))["ok_button"]
    assert meta["box"] == [10, 20, 100, 40]
    assert meta["threshold"] == 0.9
    assert meta["search"] == [0, 0, 150, 100]  # x-40 and y-40 clipped to 0; w, h grow to reach box+pad


def test_cut_template_updates_existing_entry(tmp_path):
    frame = np.zeros((1080, 1920, 3), np.uint8)
    src = tmp_path / "f.png"
    cv2.imwrite(str(src), frame)
    lib = tmp_path / "lib"
    cut_template(src, "a", (500, 500, 10, 10), lib)
    cut_template(src, "b", (600, 600, 10, 10), lib)
    cut_template(src, "a", (700, 700, 20, 20), lib)
    meta = tomllib.loads((lib / "templates.toml").read_text(encoding="utf-8"))
    assert set(meta) == {"a", "b"}
    assert meta["a"]["box"] == [700, 700, 20, 20]
