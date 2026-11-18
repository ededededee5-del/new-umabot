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


def test_cut_template_keeps_the_rest_of_the_file_as_written(tmp_path):
    # soak 2026-11-18: cutting retry_button re-dumped the whole templates.toml: every comment gone and an inline table
    # (coarse = {...}) written as a Python dict, so the library no longer loaded
    frame = np.zeros((1080, 1920, 3), np.uint8)
    src = tmp_path / "f.png"
    cv2.imwrite(str(src), frame)
    lib = tmp_path / "lib"
    lib.mkdir()
    before = (
        "# the library\n\n"
        "[cancel_button]  # Cancel on dialogs\n"
        "box = [370, 688, 100, 30]  # a note\n"
        "threshold = 0.85\n"
        "search = [150, 0, 810, 1080]\n"
        "coarse = {factor = 4, accept = 0.5}\n"
    )
    (lib / "templates.toml").write_text(before, encoding="utf-8")
    cut_template(src, "retry_button", (650, 688, 66, 36), lib)
    text = (lib / "templates.toml").read_text(encoding="utf-8")
    assert text.startswith(before)
    meta = tomllib.loads(text)
    assert meta["cancel_button"]["coarse"] == {"factor": 4, "accept": 0.5}
    assert meta["retry_button"]["box"] == [650, 688, 66, 36]
    cut_template(src, "cancel_button", (371, 689, 100, 30), lib)  # a re-cut changes its box and search lines only
    text = (lib / "templates.toml").read_text(encoding="utf-8")
    assert "[cancel_button]  # Cancel on dialogs" in text and "# the library" in text
    meta = tomllib.loads(text)
    assert meta["cancel_button"]["box"] == [371, 689, 100, 30]
    assert meta["cancel_button"]["coarse"] == {"factor": 4, "accept": 0.5}
